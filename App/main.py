from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
import json
import os
import threading
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .config import ROOT, Settings
from .graph import KnowledgeGraph
from .graph import N
from .retrieval import Retriever
from .llm import LLM, ModelUnavailable
from .evaluation import Evaluator, validate_reasoning
from .ontology import describe_ontology
from .competency import REVISIONS


class HistoryMessage(BaseModel):
    role: Literal['user', 'assistant']
    content: str = Field(max_length=5000)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=12)
    mode: Literal['kg_grounded', 'llm_only'] = 'kg_grounded'


class PathQuestion(BaseModel):
    entity: str = Field(min_length=1, max_length=300)
    destination: Literal['publication', 'target', 'organism'] = 'publication'
    limit: int = Field(default=8, ge=1, le=20)


@asynccontextmanager
async def lifespan(app):
    settings = Settings.load()
    app.state.kg = KnowledgeGraph(settings)
    app.state.ontology = describe_ontology(app.state.kg)
    app.state.retriever = Retriever(app.state.kg)
    app.state.llm = LLM(settings)
    app.state.evaluator = Evaluator(app.state.retriever, app.state.llm)
    app.state.eval_thread = None
    yield


app = FastAPI(title='NeuroLead', version='2.0.0', lifespan=lifespan,
              description='BACE1 graph retrieval, transparent multi-hop reasoning and grounded generation.')
app.mount('/static', StaticFiles(directory=ROOT / 'App/static'), name='static')


@app.get('/', include_in_schema=False)
def index():
    return FileResponse(ROOT / 'App/static/index.html')


@app.get('/api/health')
def health():
    return {'ready': True, 'graph': app.state.kg.stats(), 'llm': app.state.llm.status()}


@app.get('/api/catalog')
def catalog():
    return [{'id': f'Q{i:02}', **row} for i, row in app.state.retriever.cqs.items()]


@app.get('/api/ontology')
def ontology():
    return app.state.ontology


@app.get('/api/ontology/download/{format}')
def download_ontology(format: str):
    formats = {'ttl': ('neurolead.ttl', 'text/turtle'),
               'owl': ('neurolead.owl', 'application/rdf+xml')}
    if format not in formats:
        raise HTTPException(404, 'Choose the Turtle or OWL ontology.')
    filename, media_type = formats[format]
    return FileResponse(ROOT / 'Ontology' / filename, filename=filename, media_type=media_type)


@app.post('/api/retrieve')
def retrieve(request: Question):
    try:
        return app.state.retriever.retrieve(request.question.strip(), [m.model_dump() for m in request.history])
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post('/api/chat')
def chat(request: Question):
    retrieval = retrieve(request) if request.mode == 'kg_grounded' else None
    try:
        generation = app.state.llm.generate(request.question.strip(), retrieval)
    except ModelUnavailable as exc:
        raise HTTPException(503, {'message': str(exc), 'retrieval': retrieval}) from exc
    return {'generation': generation, 'retrieval': retrieval}


@app.get('/api/entities')
def entities(search: str = Query(default='', max_length=100), kind: str = Query(default='', max_length=30), limit: int = Query(default=30, ge=1, le=100)):
    return app.state.kg.search(search, kind, limit)


@app.get('/api/entity')
def entity(uri: str = Query(max_length=300)):
    detail = app.state.kg.detail(uri)
    if detail is None:
        raise HTTPException(404, 'Entity not found in this graph.')
    return detail


@app.get('/api/graph')
def graph(entity: str = 'CHEMBL39451', depth: int = Query(default=2, ge=1, le=3)):
    result = app.state.kg.neighborhood(entity, depth)
    if result is None:
        raise HTTPException(404, 'Entity not found in this graph.')
    return result


@app.get('/api/queries/{query_id}')
def query(query_id: str, infer: bool = True):
    if not query_id.startswith('Q') or not query_id[1:].isdigit() or int(query_id[1:]) not in app.state.retriever.queries:
        raise HTTPException(404, 'Unknown query.')
    i = int(query_id[1:])
    sparql = app.state.retriever.queries[i]
    return {'id': query_id, 'question': app.state.retriever.cqs[i]['question'], 'sparql': sparql,
            'graph_scope': REVISIONS[i]['graph_scope'] if i in REVISIONS else '',
            'infer': infer, 'rows': app.state.kg.query(sparql, infer)}


@app.post('/api/reason')
def reason(request: PathQuestion):
    kg = app.state.kg
    entity = kg.resolve(request.entity)
    if entity is None:
        raise HTTPException(404, 'Entity not found in this graph.')
    start_kind = kg.node(entity)['kind']
    prefix = {'compound': [N.hasMeasurement, N.measuredInAssay], 'measurement': [N.measuredInAssay], 'assay': []}
    tails = {'publication': [N.reportedIn], 'target': [N.hasTarget], 'organism': [N.hasTarget, N.inOrganism]}
    if start_kind == 'target' and request.destination == 'organism':
        relations = [N.inOrganism]
    elif start_kind in prefix:
        relations = prefix[start_kind] + tails[request.destination]
    else:
        raise HTTPException(400, 'Choose a compound, measurement or assay as the starting record.')
    paths = kg.walk([entity], relations)
    return {'start': kg.node(entity), 'destination': request.destination,
            'relation_plan': [str(p) for p in relations], 'total_paths': len(paths),
            'paths': [kg.path(p) for p in paths[:request.limit]], 'shown_paths': min(request.limit, len(paths)),
            'method': 'Relation-constrained breadth-first traversal', 'predicted': False}


@app.get('/api/evaluation')
def evaluation():
    hosted = os.environ.get('VERCEL') == '1'
    return {'progress': app.state.evaluator.progress, 'result': app.state.evaluator.latest(),
            'can_run': not hosted,
            'run_note': 'Saved evaluation results are available here. Run new comparisons in the local app.' if hosted else ''}


@app.post('/api/evaluation/run', status_code=202)
def run_evaluation():
    if os.environ.get('VERCEL') == '1':
        raise HTTPException(403, 'Run new comparisons in the local app. Saved results remain available here.')
    if app.state.eval_thread and app.state.eval_thread.is_alive():
        raise HTTPException(409, 'An evaluation is already running.')
    if not app.state.llm.status()['ready']:
        raise HTTPException(503, 'Start or configure the LLM before running the paired experiment.')
    def run():
        try:
            app.state.evaluator.run()
        except Exception:
            # The evaluator exposes the actual error in its job status.
            pass
    app.state.evaluator.progress = {'state': 'running', 'completed': 0, 'total': 10, 'phase': 'Starting'}
    app.state.eval_thread = threading.Thread(target=run, daemon=True)
    app.state.eval_thread.start()
    return {'state': 'running', 'total': 10}


@app.get('/api/reasoning')
def reasoning():
    path = ROOT / 'Results/Iteration2/reasoning_validation.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'passed': None, 'checks': []}


@app.get('/api/method')
def method():
    return {'selected_option': 'C — Multi-hop KG reasoning',
            'planner': 'Controlled domain vocabulary, entity linking and numeric parameter extraction',
            'retrieval': 'Live SPARQL over the selected graph; no saved query answers are used for chat.',
            'reasoning': 'Relation-constrained breadth-first traversal over explicit edges, with schema-backed inference proofs.',
            'generation': 'Retrieved facts and paths are passed to a real instruction model. Prompt and generated output remain inspectable.',
            'limits': ['BACE1 evidence only; no clinical evidence, dosing or treatment recommendations.',
                       'ChEMBL is an archived first-page subset, not the full database.',
                       'No cross-source compound identity reconciliation.',
                       'The controlled planner supports domain operations, not unrestricted natural-language SPARQL.',
                       'A citation check is not a complete factuality guarantee; inspect the evidence and recorded evaluation errors.'],
            'references': json.loads((ROOT / 'App/references.json').read_text(encoding='utf-8'))}


@app.get('/api/download/{name}')
def download(name: str):
    allowed = {'evaluation.csv', 'evaluation.json', 'reasoning_validation.json', 'explainability_examples.json'}
    if name not in allowed:
        raise HTTPException(404, 'Unknown result file.')
    path = ROOT / 'Results/Iteration2' / name
    if not path.is_file():
        raise HTTPException(404, 'Run the corresponding experiment first.')
    return FileResponse(path, filename=name)
