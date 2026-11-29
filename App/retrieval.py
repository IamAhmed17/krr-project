"""Question planning, parameterized live SPARQL and verifiable graph evidence.

The planner uses an explicit, inspectable domain vocabulary. It supports the
original CQs, new numeric thresholds and entity-focused follow-up questions.
It never executes SPARQL produced by a language model.
"""
from collections import Counter
import csv
import json
import re
import time
from rdflib import URIRef, Literal
from rdflib.namespace import RDF
from .config import ROOT
from .graph import N, E, short
from .competency import REVISIONS

PREFIX = 'PREFIX nl: <https://w3id.org/neurolead/schema#>\n'
TITLES = {
    1: 'Target and organism', 2: 'Compound shortlist', 3: 'Activity and publication evidence',
    4: 'Human-target evidence paths', 5: 'Inferred publication support', 6: 'Endpoint distribution',
    7: 'Missing assay provenance', 8: 'Source dataset', 9: 'Inferred compound membership',
    10: 'Inferred target associations', 11: 'Assay coverage', 12: 'Differing IC50 observations',
    13: 'BACE label distribution', 14: 'Publication timeline', 15: 'IC50 comparison eligibility',
}
KEYWORDS = {
    1: ['target organism', 'which target', 'biological target', 'what protein', 'what organism'],
    2: ['shortlist', 'molecular weight', 'drug like', 'lipinski', 'threshold', 'alogp', 'hba', 'hbd', 'mw'],
    3: ['potent compounds', 'activity evidence', 'ic50 below', 'ic50 under', 'ic50 <=', 'supporting publications', 'assays and publications'],
    4: ['human protein', 'human target', 'human organism', 'targeting a human'],
    5: ['inferred publication', 'publication support', 'support each', 'assay provenance', 'supportedbypublication'],
    6: ['endpoint', 'measurement types', 'by source', 'per source', 'per endpoint'],
    7: ['lack assay', 'lack an assay', 'missing assay', 'without assay', 'missing provenance', 'lack provenance'],
    8: ['source dataset', 'which dataset', 'reachable dataset', 'where does', 'source of'],
    9: ['general compounds', 'after reasoning', 'subclass', 'compound membership', 'recognized as'],
    10: ['associatedwithtarget', 'broader', 'subproperty', 'target associations'],
    11: ['each assay', 'per assay', 'assay coverage', 'distinct compounds and observations'],
    12: ['conflict', 'different values', 'differing', 'disagree', 'inconsistent measurements', 'same assay', 'same compound'],
    13: ['class labels', 'source labels', 'label distribution', 'above and below', 'distribute'],
    14: ['dated', 'before 2005', '2004', 'publication year', 'published before', 'publications before'],
    15: ['cannot be used', 'not eligible', 'ineligible', 'unsuitable', 'not exact', 'not usable', 'excluded observations'],
}


def normalized(s):
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9]+', ' ', s.lower())).strip()


class Retriever:
    def __init__(self, graph):
        self.kg = graph
        with (ROOT / 'Report/competency_questions.csv').open(encoding='utf-8-sig', newline='') as f:
            self.cqs = {int(row['id'][2:]): row for row in csv.DictReader(f)}
        self.queries = {i: (ROOT / f'SPARQL_Queries/Q{i:02}.rq').read_text(encoding='utf-8') for i in self.cqs}

    def plan(self, question, history=None):
        q = question.lower()
        for i, row in self.cqs.items():
            if normalized(question) == normalized(row['question']):
                return {'cq': i, 'method': 'competency-question match',
                        'conceptual': i in REVISIONS and row['question'] == REVISIONS[i]['question']}
        match = re.fullmatch(r'\s*(?:cq|q)[ -]?0?(\d{1,2})\s*', q)
        if match and int(match[1]) in self.cqs:
            i = int(match[1])
            return {'cq': i, 'method': 'query identifier',
                    'conceptual': i in REVISIONS and self.cqs[i]['question'] == REVISIONS[i]['question']}
        if re.search(r'\b(cure|dosage|dose|prescri\w*|patient|side effects?|pregnan\w*)\b', q):
            return {'cq': None, 'reason': 'The graph contains research observations, not clinical evidence or prescribing information.'}
        ids = re.findall(r'CHEMBL\d+|BACE[_ -]\d+', question, re.I)
        if not ids and re.search(r'\b(it|its|that compound|this compound|those results)\b', q):
            for message in reversed(history or []):
                ids = re.findall(r'CHEMBL\d+|BACE[_ -]\d+', message.get('content', ''), re.I)
                if ids:
                    break
        entity = self.kg.resolve(ids[0]) if ids else None
        if ids and entity is None:
            return {'cq': None, 'reason': f'{ids[0]} is not present in the archived graph.'}
        scores = {i: sum(3 + len(phrase.split()) for phrase in phrases if phrase in q) for i, phrases in KEYWORDS.items()}
        if 'pic50' in q and not ('label' in q or 'distribution' in q):
            scores[2] += 4
        if 'ic50' in q and any(x in q for x in ['below', 'under', '<', 'at most', 'less than', 'nm']):
            scores[3] += 4
        if ('publication' in q or 'paper' in q) and ('infer' in q or 'provenance' in q):
            scores[5] += 5
        if entity and re.search(r'evidence|trace|support|publication|paper|path|assay', q) and scores[12] < 4:
            has_activity_filter = bool(re.search(r'ic50\s*(?:[<>=]|below|above|under|over|at most|at least|less than|greater than)', q))
            return {'cq': 3, 'entity': str(entity), 'method': 'entity-linked evidence traversal', 'entity_only': not has_activity_filter}
        best = max(scores, key=scores.get)
        if best == 2 and scores[best] > 0 and ('chembl' in q or (entity and '/chembl/' in str(entity))):
            if entity and 'pic50' not in q:
                return {'cq': 0, 'entity': str(entity), 'method': 'entity and molecular-profile lookup'}
            return {'cq': None, 'reason': 'The shortlist operation uses BACE pIC50 records; ChEMBL pIC50 is not stored. For ChEMBL, ask for exact IC50 evidence or inspect a specific compound and its molecular properties.'}
        if scores[best] > 0:
            return {'cq': best, 'entity': str(entity) if entity else None, 'method': 'domain vocabulary and numeric constraints'}
        if entity:
            return {'cq': 0, 'entity': str(entity), 'method': 'entity lookup'}
        if any(x in q for x in ['bace1', 'beta-secretase', 'organism']):
            return {'cq': 1, 'method': 'target vocabulary'}
        return {'cq': None, 'reason': 'No supported graph operation or known entity was identified. Ask about BACE1 compounds, activity thresholds, assays, publications, missing evidence or inferred relationships.'}

    def numeric_parameters(self, question):
        q = question.lower().replace('≥', '>=').replace('≤', '<=')
        result = {'pic50': 6.0, 'mw': 500.0, 'logp': 5.0, 'hba': 10.0, 'hbd': 5.0, 'ic50': 1000.0, 'year': 2004}
        fields = {'pic50': r'p\s*ic50', 'mw': r'(?:molecular\s+weight|mw)', 'logp': r'(?:alogp|logp)', 'hba': r'(?:hba|acceptors?)', 'hbd': r'(?:hbd|donors?)', 'ic50': r'(?<!p)\bic50'}
        operators = {'>=': '>=', '<=': '<=', '>': '>', '<': '<', '=': '=', 'at least': '>=', 'at most': '<=', 'below': '<', 'above': '>', 'under': '<', 'over': '>', 'less than': '<', 'greater than': '>', 'no greater than': '<=', 'no less than': '>='}
        for key, name in fields.items():
            result[key + '_op'] = '>=' if key == 'pic50' else '<='
            m = re.search(name + r'\s*(?:of\s+)?(>=|<=|>|<|=|at least|at most|below|above|under|over|less than|greater than|no greater than|no less than)?\s*([0-9]+(?:\.[0-9]+)?)', q)
            if m:
                value = float(m[2])
                if value > 1e8:
                    raise ValueError('The requested numerical threshold is outside the supported range.')
                result[key] = value
                if m[1]:
                    result[key + '_op'] = operators[m[1]]
        year = re.search(r'(?:before|earlier than|dated|through|until|in or before)\s+(\d{4})', q)
        if year:
            result['year'] = int(year[1]) - (1 if 'before ' in year[0] and 'in or before' not in year[0] else 0)
        return result

    def query_for(self, plan, params):
        i = plan['cq']
        if i == 0:
            return PREFIX + f'SELECT ?property ?value WHERE {{ {URIRef(plan["entity"]).n3()} ?property ?value . }} ORDER BY ?property'
        query = self.queries[i]
        if i == 2:
            for variable, key, default, op in [('pIC50', 'pic50', 6, params['pic50_op']), ('mw', 'mw', 500, params['mw_op']), ('logP', 'logp', 5, params['logp_op']), ('hba', 'hba', 10, params['hba_op']), ('hbd', 'hbd', 5, params['hbd_op'])]:
                query = re.sub(r'\?' + variable + r'\s*(?:>=|<=)\s*' + str(default) + r'\b', f'?{variable} {op} {params[key]:g}', query)
        if i == 3:
            if plan.get('entity_only'):
                query = re.sub(r'\s*FILTER\(\?nM <= 1000\)', '', query)
                query = query.replace('?measurement nl:ic50nM ?nM .', 'OPTIONAL { ?measurement nl:ic50nM ?nM . }')
                # BACE has measurements but no individual assay/publication links.
                query = query.replace('?measurement nl:measuredInAssay ?assay .\n  ?assay nl:reportedIn ?publication .\n  OPTIONAL { ?publication nl:doi ?doi . }', 'OPTIONAL { ?measurement nl:measuredInAssay ?assay . OPTIONAL { ?assay nl:reportedIn ?publication . OPTIONAL { ?publication nl:doi ?doi . } } }')
            else:
                query = query.replace('?nM <= 1000', f'?nM {params["ic50_op"]} {params["ic50"]:g}')
        if i == 14:
            query = query.replace('?year <= 2004', f'?year <= {params["year"]}')
        if plan.get('entity') and i in [2, 3, 4, 11, 12, 14]:
            uri = URIRef(plan['entity'])
            kind = self.kg.node(uri)['kind']
            variable = {'compound': 'compound', 'measurement': 'measurement' if i in [3] else 'm', 'assay': 'assay', 'publication': 'publication', 'target': 'target'}.get(kind)
            if variable and re.search(r'\?' + variable + r'\b', query):
                position = query.index('{', query.index('WHERE')) + 1
                query = query[:position] + f'\n  VALUES ?{variable} {{ {uri.n3()} }}' + query[position:]
        return query

    def traces(self, i, rows, limit=3):
        paths = []
        for row in rows:
            triples = []
            if i in [3, 14] and row.get('measurement') and row.get('assay') and row.get('publication'):
                triples = [(URIRef(row['compound']), N.hasMeasurement, URIRef(row['measurement'])), (URIRef(row['measurement']), N.measuredInAssay, URIRef(row['assay'])), (URIRef(row['assay']), N.reportedIn, URIRef(row['publication']))]
            elif i in [3, 14] and row.get('compound') and row.get('publication'):
                candidates = self.kg.walk([URIRef(row['compound'])], [N.hasMeasurement, N.measuredInAssay, N.reportedIn])
                triples = next((p for p in candidates if str(p[-1][2]) == row['publication']), [])
            elif i == 4:
                candidates = self.kg.walk([URIRef(row['compound'])], [N.hasMeasurement, N.measuredInAssay, N.hasTarget, N.inOrganism])
                triples = next((p for p in candidates if str(p[-1][2]) == row['organism']), [])
            elif i == 5:
                proof = self.kg.proof((URIRef(row['measurement']), N.supportedByPublication, URIRef(row['publication'])))
                if proof:
                    proof['conclusion'] = self.kg.edge((URIRef(row['measurement']), N.supportedByPublication, URIRef(row['publication'])))
                    paths.append(proof)
            elif i == 9:
                proof = self.kg.proof((E['compound/bace/BACE_1'], RDF.type, N.Compound))
                if proof:
                    proof['conclusion'] = self.kg.edge((E['compound/bace/BACE_1'], RDF.type, N.Compound))
                    paths.append(proof)
            elif i == 10:
                proof = self.kg.proof((E['measurement/chembl/35255'], N.associatedWithTarget, E['target/CHEMBL4822']))
                if proof:
                    proof['conclusion'] = self.kg.edge((E['measurement/chembl/35255'], N.associatedWithTarget, E['target/CHEMBL4822']))
                    paths.append(proof)
            elif i == 12:
                c, a = URIRef(row['compound']), URIRef(row['assay'])
                triples = [(c, N.hasMeasurement, URIRef(row['m1'])), (URIRef(row['m1']), N.measuredInAssay, a), (c, N.hasMeasurement, URIRef(row['m2'])), (URIRef(row['m2']), N.measuredInAssay, a)]
            elif i == 2:
                c = URIRef(row['compound'])
                m = next(self.kg.explicit.objects(c, N.hasMeasurement), None)
                profile = next(self.kg.explicit.objects(c, N.hasPropertyProfile), None)
                if m and profile:
                    triples = [(c, N.hasMeasurement, m), (c, N.hasPropertyProfile, profile)]
            if triples:
                paths.append(self.kg.path(triples))
            if len(paths) >= limit:
                break
        return paths

    def readable_facts(self, i, rows, facts):
        """Render query-derived context with explicit units and aggregation semantics.

        These are computed retrieval facts, not a generated or cached answer.
        Full result tables remain available separately from representative rows.
        """
        lines = []
        if not rows:
            return ['The executed query returned zero matching rows in this graph snapshot.']
        if i == 1:
            lines = [f"Target: {r['label']} ({short(r['target'])}); organism: {r['organism']}." for r in rows]
        elif i == 2:
            lines = [f"Exactly {len(rows)} BACE compound records satisfy the requested activity and molecular-property thresholds.",
                     'Representative matching compound IDs: ' + ', '.join(short(r['compound']) for r in rows[:3]) + '.']
        elif i == 3:
            lines = [f"The query returned {len(rows)} compound-observation evidence rows, representing {facts['distinct_compound_records']} distinct compound records."]
            for r in rows[:3]:
                lines.append(f"Compound {short(r['compound'])}, observation {short(r['measurement'])}: " +
                             (f"IC50 {r['nM']} nM; " if 'nM' in r else 'no eligible exact IC50-in-nM value; ') +
                             (f"assay {short(r['assay'])}; " if 'assay' in r else 'no assay link in this snapshot; ') +
                             (f"publication {short(r['publication'])}." if 'publication' in r else 'no individual publication link in this snapshot.'))
        elif i == 5:
            lines = [f"Exactly {len(rows)} observation-to-publication support relationships are inferred through assay provenance.",
                     'Representative inferred links: ' + '; '.join(short(r['measurement']) + ' -> ' + short(r['publication']) for r in rows[:3]) + '.',
                     'Rule: measuredInAssay followed by reportedIn implies supportedByPublication. These direct support links are absent from the explicit graph.']
        elif i == 6:
            lines = [f'The query returns {len(rows)} source/endpoint groups; this is not the number of observations.']
            lines += [f"Source {short(r['dataset'])}, endpoint {r['endpoint']}: {r['count']} observations." for r in rows]
        elif i == 7:
            lines = [f"Exactly {len(rows)} observations lack an individual assay link in this imported snapshot.",
                     'This is missing graph evidence, not proof that the assays do not exist.',
                     'Source datasets in those rows: ' + ', '.join(sorted({short(r['dataset']) for r in rows if 'dataset' in r})) + '.']
        elif i == 8:
            lines = ['Reachable source datasets: ' + ', '.join(short(r['dataset']) for r in rows) + '.']
        elif i == 9:
            lines = [f"The inferred count is {rows[0]['count']} BACE compound records. The query returns one aggregate row, not one compound.",
                     'Subclass reasoning recognizes these records as general Compound instances. The explicit-only aggregate count is ' + str(facts['explicit_only_results'][0]['count']) + '.']
        elif i == 10:
            lines = [f"Target {short(r['target'])} is associated with {r['count']} measurement observations through the inferred associatedWithTarget property." for r in rows]
            lines += [f'There are {len(rows)} target groups. The counts describe observations, not different targets.',
                      'Subproperty rule: measuredTarget is a subproperty of associatedWithTarget.']
        elif i == 12:
            lines = [f"The query found {len(rows)} pair(s) of differing exact positive IC50 observations."]
            for r in rows[:5]:
                lines.append(f"Compound {short(r['compound'])}, assay {short(r['assay'])}: observation {short(r['m1'])} has {r['low']} nM; observation {short(r['m2'])} has {r['high']} nM.")
            lines.append('These are different observations requiring review; they are not a proven error.')
        elif i == 15:
            lines = [f"Exactly {len(rows)} ChEMBL observations cannot be used as exact positive IC50-in-nM values.",
                     'Eligible means endpoint IC50, relation =, units nM, positive numeric value. Other endpoints, censored values and missing data fail this comparison criterion.']
        else:
            lines = [f'The executed query returned {len(rows)} rows.']
        return lines

    def retrieve(self, question, history=None):
        start = time.perf_counter()
        plan = self.plan(question, history)
        if plan['cq'] is None:
            return {'question': question, 'status': 'insufficient_evidence', 'reason': plan['reason'], 'plan': plan,
                    'rows': [], 'paths': [], 'evidence': [], 'context': 'INSUFFICIENT EVIDENCE: ' + plan['reason'], 'sparql': '', 'total_rows': 0, 'retrieval_ms': round((time.perf_counter() - start) * 1000)}
        params = self.numeric_parameters(question)
        query = self.query_for(plan, params)
        if plan['method'] not in ['competency-question match', 'query identifier']:
            query = '# Live parameterized retrieval; base operation: ' + TITLES.get(plan['cq'], 'Entity lookup') + '\n' + '\n'.join(line for line in query.splitlines() if not line.lstrip().startswith('#'))
        rows = self.kg.query(query)
        i = plan['cq']
        paths = self.traces(i, rows)
        facts = {'query': f'Q{i:02}' if i else 'entity', 'operation': TITLES.get(i, 'Entity details'), 'result_rows': len(rows)}
        if plan.get('conceptual'):
            facts['graph_scope'] = REVISIONS[i]['graph_scope']
        if i in [2, 3, 4, 12, 14]:
            facts['distinct_compound_records'] = len({r['compound'] for r in rows if 'compound' in r})
        if i == 2:
            facts['thresholds'] = {k: params[k] for k in ['pic50', 'pic50_op', 'mw', 'logp', 'hba', 'hbd']}
            facts['matching_compound_count'] = len(rows)
        if i == 3:
            facts['ic50_threshold_nM'] = None if plan.get('entity_only') else {'operator': params['ic50_op'], 'value': params['ic50']}
            facts['rows_with_publication'] = sum('publication' in r for r in rows)
        if i == 5:
            facts['inferred_publication_support_count'] = len(rows)
            facts['rule'] = 'measuredInAssay followed by reportedIn implies supportedByPublication'
        if i == 7:
            facts['missing_assay_link_count'] = len(rows)
            facts['meaning'] = 'Missing from the imported snapshot; not proof that assays do not exist.'
        if i in [9, 10]:
            facts['aggregate_results'] = rows
            facts['explicit_only_results'] = self.kg.query(query, infer=False)
        if i == 12:
            facts['meaning'] = 'Different observations are flagged for review; a difference does not establish an error.'
        if i == 14:
            facts['publication_year_maximum'] = params['year']
        if i == 15:
            facts['ineligible_observation_count'] = len(rows)
            facts['eligibility'] = 'Exact positive IC50, units nM, relation =; other endpoints, censored and missing values are excluded.'
        facts['results' if len(rows) <= 12 else 'representative_rows'] = rows if len(rows) <= 12 else rows[:3]
        if i == 0:
            detail = self.kg.detail(plan['entity'])
            facts['entity'] = detail
        evidence = [{'id': 'E1', 'title': TITLES.get(i, 'Entity facts'), 'kind': 'inferred' if i in [5, 9, 10] else 'query_result',
                     'facts': facts, 'source': 'Live SPARQL over ' + ('GraphDB' if self.kg.settings.graphdb_url else 'the supplied RDF graph'),
                     'file': f'SPARQL_Queries/Q{i:02}.rq' if i else 'RDF_Knowledge_Graph/explicit_combined.ttl'}]
        if i == 0:
            evidence[0]['source'] = 'Live query and explicit entity/property-profile lookup'
        for j, path in enumerate(paths):
            evidence.append({'id': f'E{j + 2}', 'title': f'Verified evidence path · {path["hops"]} edges', 'kind': 'explicit',
                             'facts': [{'subject': short(e['subject']), 'relation': e['label'], 'object': short(e['object'])} for e in path['edges']],
                             'conclusion': path.get('conclusion'), 'source': 'Explicit graph edges; schema edges are shown for inheritance proofs.', 'file': 'RDF_Knowledge_Graph/explicit_combined.ttl'})
        context_evidence = [{k: e[k] for k in ['id', 'title', 'kind', 'facts']} for e in evidence]
        readable = self.readable_facts(i, rows, facts)
        if plan.get('conceptual'):
            readable.insert(0, 'GRAPH ILLUSTRATION SCOPE: ' + REVISIONS[i]['graph_scope'])
        structured = 'STRUCTURED EVIDENCE AND PATHS:\n' + json.dumps(context_evidence, ensure_ascii=False, indent=1)
        readable_block = '\n\nVERIFIED QUERY FACTS [E1]:\n' + '\n'.join('- ' + line for line in readable)
        # Entity details can contain many long descriptions; retain complete evidence in
        # the API and disclose prompt truncation rather than silently claiming coverage.
        context_truncated = len(structured) + len(readable_block) > 14000
        if context_truncated:
            structured = structured[:max(0, 13900 - len(readable_block))] + '\n[Structured context truncated; full evidence is available in the evidence panel.]'
        context = structured + readable_block
        status = 'supported' if rows else 'no_matches'
        return {'question': question, 'status': status, 'plan': {**plan, 'title': TITLES.get(i, 'Entity details'), 'parameters': params},
                'facts': facts, 'readable_facts': readable, 'rows': rows, 'columns': list(dict.fromkeys(k for row in rows for k in row)), 'total_rows': len(rows),
                'paths': paths, 'evidence': evidence, 'context': context, 'context_truncated': context_truncated, 'sparql': query,
                'graph_fingerprint': self.kg.fingerprint, 'retrieval_ms': round((time.perf_counter() - start) * 1000)}
