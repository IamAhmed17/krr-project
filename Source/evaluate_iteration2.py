"""Run actual paired generations and save evaluation / provenance outputs."""
from pathlib import Path
import sys
import json
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from App.graph import KnowledgeGraph
from App.retrieval import Retriever
from App.llm import LLM
from App.evaluation import Evaluator, validate_reasoning

if __name__ == '__main__':
    graph = KnowledgeGraph()
    retriever = Retriever(graph)
    validation = validate_reasoning(retriever)
    print('Multi-hop validation:', validation['passed'], flush=True)
    assert validation['passed']
    llm = LLM()
    assert llm.status()['ready'], 'Start the LLM server before evaluation.'
    evaluator = Evaluator(retriever, llm)
    result = evaluator.run()
    print(json.dumps(result['summary'], indent=2), flush=True)
