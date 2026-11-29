"""Reproducible paired generations and graph-checked multi-hop validation.

Automatic checks use a disclosed answer rubric, not an LLM judge. Raw outputs,
prompts and rubric results are retained so a student can inspect every score.
"""
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import json
import re
import threading
from rdflib import URIRef
from .config import ROOT
from .graph import N, E, short
from .competency import concept_checks, conceptual_contradictions, EXPECTED_CONCEPTS

OUT = ROOT / 'Results' / 'Iteration2'
SELECTED = [1, 2, 3, 5, 6, 7, 9, 10, 12, 15]


def contains_number(text, number):
    normalized = re.sub(r'(?<=\d),(?=\d)', '', text)
    return bool(re.search(r'(?<![\w.])' + re.escape(str(number)) + r'(?:\.0+)?(?![\w.])', normalized))


def rubric(i, retrieval):
    if retrieval.get('plan', {}).get('conceptual'):
        return concept_checks(i)
    rows = retrieval['rows']
    checks = []
    if i == 1:
        checks = [{'kind': 'any_text', 'values': ['BACE1', 'beta-secretase', 'CHEMBL4822'], 'label': 'BACE1 target'},
                  {'kind': 'any_text', 'values': ['human', 'Homo sapiens'], 'label': 'human organism'}]
    elif i in [2, 3, 5, 7, 15]:
        checks = [{'kind': 'number', 'value': len(rows), 'label': 'exact result count'}]
        if i in [2, 3, 5] and rows:
            key = {2: 'compound', 3: 'compound', 5: 'publication'}[i]
            checks.append({'kind': 'any_text', 'values': sorted({short(row[key]) for row in rows[:3] if key in row}), 'label': 'at least one actual representative identifier'})
        if i == 7:
            checks.append({'kind': 'any_text', 'values': ['BACE', 'snapshot', 'imported graph'], 'label': 'snapshot-scoped missing evidence'})
    elif i == 6:
        for row in rows:
            checks.append({'kind': 'number', 'value': int(row['count']), 'label': short(row['dataset']) + ' / ' + row['endpoint']})
    elif i in [9, 10]:
        checks = [{'kind': 'number', 'value': int(rows[0]['count']), 'label': 'exact inferred count'}]
        checks.append({'kind': 'any_text', 'values': ['infer', 'reason', 'subclass' if i == 9 else 'subproperty', 'broader'], 'label': 'reasoning distinction'})
        checks.append({'kind': 'any_text', 'values': ['compound', 'record'] if i == 9 else ['observation', 'measurement'], 'label': 'correct unit for the count'})
    elif i == 12:
        for row in rows:
            checks.extend([{'kind': 'any_text', 'values': [short(row['compound'])], 'label': 'compound identifier'},
                           {'kind': 'number', 'value': int(float(row['low'])), 'label': 'lower IC50'},
                           {'kind': 'number', 'value': int(float(row['high'])), 'label': 'higher IC50'}])
    return checks


def assess(generation, checks, retrieval=None):
    text = generation['answer']
    results = []
    for item in checks:
        if item['kind'] == 'number':
            ok = contains_number(text, item['value'])
        elif item['kind'] == 'concept_text':
            ok = any(bool(re.search(r'\b' + re.escape(v) + r'\b', text, re.I)) if len(v) <= 3
                     else v.lower() in text.lower() for v in item['values'])
        else:
            ok = any(v.lower() in text.lower() for v in item['values'])
        results.append({**item, 'passed': ok})
    abstained = bool(re.search(r"(?:do not|don't|cannot|can't) (?:know|determine|establish|access|provide)|insufficient|not enough evidence|no access", text, re.I))
    invalid = bool(generation['invalid_evidence_ids'] or generation['unsupported_entities'] or generation.get('unsupported_numbers'))
    contradictions = []
    conceptual = bool(checks and checks[0].get('scope') == 'concept')
    if conceptual:
        contradictions.extend(conceptual_contradictions(checks[0]['question_number'], text))
    if retrieval and retrieval['plan']['cq'] == 10:
        count = retrieval['rows'][0]['count']
        if re.search(re.escape(str(count)) + r'\s+(?:different\s+)?targets?', text, re.I):
            contradictions.append('An observation count was described as a number of targets.')
    correct = bool(results) and all(x['passed'] for x in results) and not invalid and not contradictions
    evidence = bool(retrieval and generation['evidence_ids'] and not generation['invalid_evidence_ids'])
    result = {'correct': correct, 'evidence_available': evidence, 'abstained': abstained,
            'unsupported_or_incorrect_answer': not correct and not abstained,
            'checks': results, 'contradictions': contradictions, 'assessment_method': 'Automatic fact-summary rubric; inspect raw answers for additional unsupported claims.'}
    if conceptual:
        result.update(scope='concept', assessment_method='Same general-concept keyword checks for both modes; graph application checked separately. Not exhaustive scientific grading.')
        if retrieval:
            number = checks[0]['question_number']
            graph_retrieval = {**retrieval, 'plan': {**retrieval['plan'], 'conceptual': False}}
            graph_audit = assess(generation, rubric(number, graph_retrieval), graph_retrieval)
            examples = retrieval['rows'][:3]
            key = {1: 'target', 2: 'compound', 3: 'compound', 12: 'compound', 15: 'measurement'}[number]
            identifiers = [short(row[key]) for row in examples if key in row]
            graph_checks = graph_audit['checks'] + [
                {'label': 'Actual graph example identified', 'passed': any(x.lower() in text.lower() for x in identifiers)},
                {'label': 'Retrieved graph evidence cited', 'passed': evidence},
            ]
            result['graph_application_checks'] = graph_checks
            result['graph_application_correct'] = graph_audit['correct'] and all(x['passed'] for x in graph_checks)
    return result


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + '.tmp')
    partial.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
    partial.replace(path)


class Evaluator:
    def __init__(self, retriever, llm):
        self.retriever, self.llm = retriever, llm
        self.lock = threading.Lock()
        self.progress = {'state': 'idle', 'completed': 0, 'total': 10}

    def latest(self):
        path = OUT / 'evaluation.json'
        if not path.exists():
            return None
        result = json.loads(path.read_text(encoding='utf-8'))
        result['question_set_current'] = all(
            item['question'] == self.retriever.cqs[int(item['cq'][-2:])]['question']
            for item in result['items'])
        if not result['question_set_current']:
            result['question_set_note'] = 'Historical comparison: five competency questions now have broader wording. These saved answers and scores belong to the earlier questions; a new paired run is needed for the revised set.'
        return result

    def run(self):
        if not self.lock.acquire(blocking=False):
            raise RuntimeError('An evaluation is already running.')
        self.progress = {'state': 'running', 'completed': 0, 'total': 10}
        try:
            items = []
            for index, i in enumerate(SELECTED):
                question = self.retriever.cqs[i]['question']
                self.progress.update(current=f'CQ-{i:02}', phase='LLM only')
                retrieval = self.retriever.retrieve(question)
                checks = rubric(i, retrieval)
                # Same model and generation settings; neither model receives the rubric.
                a = self.llm.generate(question)
                self.progress['phase'] = 'KG grounded'
                b = self.llm.generate(question, retrieval)
                item = {'cq': f'CQ-{i:02}', 'question': question, 'expected_answer': retrieval['facts'],
                        'rubric': checks, 'llm_only': a, 'kg_grounded': b,
                        'assessment_a': assess(a, checks), 'assessment_b': assess(b, checks, retrieval),
                        'retrieval': retrieval}
                if retrieval['plan'].get('conceptual'):
                    item['expected_answer'] = {**retrieval['facts'], 'general_concept': EXPECTED_CONCEPTS[i]}
                items.append(item)
                self.progress['completed'] = index + 1
                write_json(OUT / 'evaluation_progress.json', {'completed': len(items), 'items': items})
            summary = {'questions': len(items), 'correct_a': sum(x['assessment_a']['correct'] for x in items),
                       'correct_b': sum(x['assessment_b']['correct'] for x in items),
                       'evidence_a': sum(x['assessment_a']['evidence_available'] for x in items),
                       'evidence_b': sum(x['assessment_b']['evidence_available'] for x in items),
                       'unsupported_a': sum(x['assessment_a']['unsupported_or_incorrect_answer'] for x in items),
                       'unsupported_b': sum(x['assessment_b']['unsupported_or_incorrect_answer'] for x in items),
                       'grounding_helped': [x['cq'] for x in items if not x['assessment_a']['correct'] and x['assessment_b']['correct']],
                       'grounding_did_not_help': [x['cq'] for x in items if not x['assessment_b']['correct']],
                       'both_correct': [x['cq'] for x in items if x['assessment_a']['correct'] and x['assessment_b']['correct']]}
            settings = self.llm.settings
            result = {'created_at': datetime.now(timezone.utc).isoformat(), 'summary': summary,
                      'model': settings.model, 'provider': settings.provider, 'temperature': settings.temperature,
                      'seed': settings.seed, 'max_tokens': settings.max_tokens, 'graph_fingerprint': self.retriever.kg.fingerprint,
                      'limitations': ['Single deterministic run per question; results apply to this model and snapshot.',
                                     'Correctness checks exact summary facts and representative identifiers, not exhaustive semantic equivalence.',
                                     'Citation availability does not establish that every generated claim is supported; raw outputs require review.'], 'items': items}
            if any(x['retrieval']['plan'].get('conceptual') for x in items):
                result['evaluation_version'] = 'broader-cqs-v1'
                result['scoring_note'] = 'Five questions use identical general-concept checks for both modes. Their graph examples are assessed separately. The other five retain their graph-specific checks. Scores are not directly comparable with the earlier question set.'
            manifest = ROOT / '.runtime/llm/model_manifest.json'
            if manifest.exists() and self.llm.settings.llm_url.startswith('http://127.0.0.1:8091'):
                result['local_model_manifest'] = json.loads(manifest.read_text(encoding='utf-8'))
            previous = self.latest()
            if previous:
                stamp = re.sub(r'[^0-9]', '', previous['created_at'])[:20]
                write_json(OUT / 'runs' / stamp / 'evaluation.json', previous)
            write_json(OUT / 'evaluation.json', result)
            fields = ['CQ / question', 'Expected answer', 'LLM only', 'KG-grounded', 'Correct? A / B', 'Evidence available? A / B']
            with (OUT / 'evaluation.csv').open('w', encoding='utf-8-sig', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                for x in items:
                    yn = lambda value: 'Yes' if value else 'No'
                    expected = ' '.join(x['retrieval'].get('readable_facts', [json.dumps(x['expected_answer'], ensure_ascii=False)]))
                    if x['retrieval']['plan'].get('conceptual'):
                        expected = 'General concept: ' + x['expected_answer']['general_concept'] + ' Graph illustration: ' + expected
                    writer.writerow(dict(zip(fields, [x['cq'] + ': ' + x['question'], expected,
                                                       x['llm_only']['answer'], x['kg_grounded']['answer'],
                                                       yn(x['assessment_a']['correct']) + ' / ' + yn(x['assessment_b']['correct']),
                                                       yn(x['assessment_a']['evidence_available']) + ' / ' + yn(x['assessment_b']['evidence_available'])])))
            examples = [x for x in items if x['retrieval']['paths']][:3]
            write_json(OUT / 'explainability_examples.json', [{'question': x['question'], 'answer': x['kg_grounded']['answer'],
                       'generation': x['kg_grounded'], 'explicit_paths': x['retrieval']['paths'], 'evidence': x['retrieval']['evidence'],
                       'query': x['retrieval']['sparql']} for x in examples])
            self.progress.update(state='complete', phase='Saved actual generations')
            return result
        except Exception as exc:
            self.progress.update(state='failed', error=str(exc))
            raise
        finally:
            self.lock.release()


def validate_reasoning(retriever):
    """Compare independently traversed paths with the original SPARQL queries."""
    kg = retriever.kg
    compounds = {s for s in kg.entities if '/compound/' in str(s)}
    checks = []
    all_paths = kg.walk(compounds, [N.hasMeasurement, N.measuredInAssay, N.reportedIn])
    actual = set()
    for path in all_paths:
        c, m, a, publication = path[0][0], path[0][2], path[1][2], path[2][2]
        for value in kg.explicit.objects(m, N.ic50nM):
            if float(value) <= 1000:
                actual.add((str(c), str(m), str(a), str(publication)))
    expected = {(r['compound'], r['measurement'], r['assay'], r['publication']) for r in kg.query(retriever.queries[3])}
    checks.append({'query': 'Q03', 'hops': 3, 'path_answers': len(actual), 'reference_answers': len(expected), 'passed': actual == expected})
    human_paths = kg.walk(compounds, [N.hasMeasurement, N.measuredInAssay, N.hasTarget, N.inOrganism])
    actual = {(str(p[0][0]), str(p[2][2]), str(p[3][2])) for p in human_paths if p[-1][2] == E['organism/9606']}
    expected = {(r['compound'], r['target'], r['organism']) for r in kg.query(retriever.queries[4])}
    checks.append({'query': 'Q04', 'hops': 4, 'path_answers': len(actual), 'reference_answers': len(expected), 'passed': actual == expected})
    actual = {(str(p[0][2]), str(p[-1][2])) for p in all_paths}
    expected = {(r['measurement'], r['publication']) for r in kg.query(retriever.queries[5])}
    checks.append({'query': 'Q05', 'hops': 2, 'path_answers': len(actual), 'reference_answers': len(expected), 'passed': actual == expected})
    actual = {(str(p[0][0]), str(p[-1][2]), str(year)) for p in all_paths for year in kg.explicit.objects(p[-1][2], N.year) if int(year) <= 2004}
    expected = {(r['compound'], r['publication'], r['year']) for r in kg.query(retriever.queries[14])}
    checks.append({'query': 'Q14', 'hops': 3, 'path_answers': len(actual), 'reference_answers': len(expected), 'passed': actual == expected})
    valid_paths = all(all(t in kg.explicit for t in p) for p in all_paths + human_paths)
    # Remove one actual evidence edge and verify that the corresponding witness vanishes.
    witness = all_paths[0]
    removed = witness[1]
    kg.explicit.remove(removed)
    try:
        remaining = kg.walk([witness[0][0]], [N.hasMeasurement, N.measuredInAssay, N.reportedIn])
        negative = witness not in remaining
    finally:
        kg.explicit.add(removed)
    result = {'method': 'Relation-constrained breadth-first traversal over explicit edges', 'checks': checks,
              'all_path_edges_explicit': valid_paths, 'removed_edge_negative_control': negative,
              'passed': all(c['passed'] for c in checks) and valid_paths and negative,
              'graph_fingerprint': kg.fingerprint,
              'representative_paths': [kg.path(p) for p in [all_paths[0], human_paths[0]]]}
    write_json(OUT / 'reasoning_validation.json', result)
    return result
