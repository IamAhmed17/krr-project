"""Behavior checks for real retrieval, query parameters, proof paths and API limits.

Run: python -B -m unittest discover -s Tests -v
LLM integration is exercised separately by Source/evaluate_iteration2.py.
"""
from collections import Counter
from pathlib import Path
import json
import unittest
from unittest.mock import patch
import httpx
from rdflib import URIRef
from App.config import ROOT
from App.config import Settings
from App.graph import KnowledgeGraph, N, E
from App.retrieval import Retriever
from App.llm import LLM
from App.evaluation import validate_reasoning, rubric, assess
from App.competency import REVISIONS


def canonical(rows):
    from decimal import Decimal, InvalidOperation
    def value(v):
        try:
            return str(Decimal(v).normalize())
        except InvalidOperation:
            return v
    return Counter(tuple(sorted((k, value(v)) for k, v in row.items())) for row in rows)


class GraphBehavior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kg = KnowledgeGraph()
        cls.r = Retriever(cls.kg)

    def test_all_original_questions_match_saved_query_results(self):
        for i, cq in self.r.cqs.items():
            with self.subTest(cq=i):
                result = self.r.retrieve(cq['question'])
                payload = json.loads((ROOT / f'Results/GraphDB/Q{i:02}.json').read_text())
                expected = [{k: v['value'] for k, v in row.items()} for row in payload['results']['bindings']]
                self.assertEqual(canonical(result['rows']), canonical(expected))

    def test_broader_questions_keep_the_graph_operation_and_disclose_its_scope(self):
        for number, revision in REVISIONS.items():
            with self.subTest(cq=number):
                result = self.r.retrieve(revision['question'])
                self.assertTrue(result['plan']['conceptual'])
                self.assertEqual(result['plan']['cq'], number)
                self.assertEqual(result['facts']['graph_scope'], revision['graph_scope'])
                self.assertIn('GRAPH ILLUSTRATION SCOPE', result['context'])
        narrow = self.r.retrieve('Find compounds with pIC50 above 7 and MW under 400')
        self.assertFalse(narrow['plan'].get('conceptual', False))

    def test_general_explanation_uses_the_same_checks_without_private_graph_counts(self):
        retrieval = self.r.retrieve(REVISIONS[12]['question'])
        generation = {'answer': 'Different IC50 values can reflect experimental variability. Review the assay conditions and repeat measurements; they do not automatically prove an error.',
                      'evidence_ids': [], 'invalid_evidence_ids': [], 'unsupported_entities': [], 'unsupported_numbers': []}
        checks = rubric(12, retrieval)
        baseline = assess(generation, checks)
        grounded = assess(generation, checks, retrieval)
        self.assertTrue(baseline['correct'])
        self.assertTrue(grounded['correct'])
        self.assertEqual(baseline['checks'], grounded['checks'])
        self.assertFalse(grounded['graph_application_correct'])

    def test_concept_checks_reject_explicit_false_equivalences(self):
        cases = {
            12: 'Different IC50 values always prove an error, so review the experimental variability.',
            15: 'IC50, Ki and percentage inhibition are all identical and interchangeable measurements with different names.',
        }
        for number, answer in cases.items():
            retrieval = self.r.retrieve(REVISIONS[number]['question'])
            generation = {'answer': answer, 'evidence_ids': [], 'invalid_evidence_ids': [], 'unsupported_entities': []}
            assessment = assess(generation, rubric(number, retrieval))
            self.assertFalse(assessment['correct'])
            self.assertTrue(assessment['contradictions'])

    def test_broader_generation_separates_general_background_from_graph_claims(self):
        retrieval = self.r.retrieve(REVISIONS[15]['question'])
        answer = ('IC50 is a concentration for half-maximal inhibition (50%); Ki is an inhibition constant, '
                  'and percentage inhibition is a response at given conditions. They are different measurements. '
                  'In this graph, 60 observations are excluded from exact IC50-in-nM comparison; measurement 100298 reports Inhibition 30.0 percent [E1].')
        payload = {'choices': [{'message': {'content': json.dumps({'answer': answer, 'evidence_ids': ['E1']})}, 'finish_reason': 'stop'}]}
        response = httpx.Response(200, json=payload, request=httpx.Request('POST', 'http://test/chat'))
        with patch('App.llm.httpx.post', return_value=response) as post:
            generation = LLM(Settings()).generate(retrieval['question'], retrieval)
        system = post.call_args.kwargs['json']['messages'][0]['content']
        self.assertIn('First answer the general biomedical concept', system)
        self.assertNotIn('Use ONLY the supplied graph context', system)
        self.assertEqual(generation['unsupported_numbers'], [])
        self.assertTrue(generation['concept_checks_passed'])
        self.assertTrue(generation['graph_application_correct'])

    def test_changed_thresholds_are_executed_and_match_independent_source_filter(self):
        import csv
        from decimal import Decimal as D
        with (ROOT / 'Dataset/raw/bace.csv').open(encoding='utf-8-sig', newline='') as f:
            expected = {r['CID'] for r in csv.DictReader(f) if D(r['pIC50']) > 7 and D(r['MW']) < 400 and D(r['AlogP']) <= 5 and D(r['HBA']) <= 10 and D(r['HBD']) <= 5}
        actual = self.r.retrieve('Find compounds with pIC50 above 7 and MW under 400')
        self.assertEqual({r['compound'].split('/')[-1] for r in actual['rows']}, expected)
        self.assertIn('?pIC50 > 7', actual['sparql'])
        self.assertIn('?mw < 400', actual['sparql'])

    def test_entity_linked_paths_keep_intermediate_entities(self):
        actual = self.r.retrieve('Trace the assay and publication evidence for CHEMBL39451')
        self.assertEqual(actual['total_rows'], 1)
        self.assertEqual(actual['paths'][0]['hops'], 3)
        self.assertTrue(actual['paths'][0]['verified'])
        self.assertEqual(actual['rows'][0]['assay'].split('/')[-1], 'CHEMBL653504')
        self.assertEqual(actual['rows'][0]['publication'].split('/')[-1], 'CHEMBL1149106')

    def test_entity_follow_up_resolves_previous_record(self):
        actual = self.r.retrieve('Show its publication evidence', [{'role': 'user', 'content': 'Tell me about CHEMBL39451'}])
        self.assertEqual(actual['plan']['entity'], str(E['compound/chembl/CHEMBL39451']))

    def test_source_record_without_assay_does_not_acquire_fake_provenance(self):
        actual = self.r.retrieve('Trace publication evidence for BACE_1')
        self.assertEqual(actual['total_rows'], 1)
        self.assertNotIn('publication', actual['rows'][0])
        self.assertEqual(actual['paths'], [])

    def test_chembl_properties_are_retrieved_without_substituting_bace_activity(self):
        actual = self.r.retrieve('What is the molecular weight of CHEMBL39451?')
        self.assertEqual(actual['plan']['cq'], 0)
        properties = actual['facts']['entity']['properties']
        self.assertTrue(any(p['label'] == 'molecularWeight' for p in properties))
        unsupported = self.r.retrieve('Find ChEMBL compounds with pIC50 above 7')
        self.assertEqual(unsupported['status'], 'insufficient_evidence')

    def test_inferred_class_nodes_can_be_inspected(self):
        detail = self.kg.detail(str(N.Compound))
        self.assertEqual(detail['kind'], 'class')
        self.assertEqual(detail['short'], 'Compound')

    def test_out_of_scope_and_unknown_entities_return_no_fake_evidence(self):
        for q in ['What dose should a patient take?', 'Show evidence for CHEMBL999999999', 'Who won the football match?']:
            with self.subTest(question=q):
                result = self.r.retrieve(q)
                self.assertEqual(result['status'], 'insufficient_evidence')
                self.assertEqual(result['evidence'], [])
                self.assertEqual(result['sparql'], '')

    def test_numeric_input_cannot_inject_a_query(self):
        result = self.r.retrieve('Find compounds with MW <= 400; DROP ALL; pIC50 >= 7')
        self.assertNotIn('DROP', result['sparql'])
        self.assertTrue(result['sparql'].split('SELECT', 1)[1])

    def test_no_matches_are_a_valid_result(self):
        result = self.r.retrieve('Find compounds with pIC50 >= 99')
        self.assertEqual(result['status'], 'no_matches')
        self.assertEqual(result['total_rows'], 0)

    def test_schema_inference_has_an_explicit_witness(self):
        triple = (E['measurement/chembl/35255'], N.supportedByPublication, E['publication/CHEMBL1149106'])
        self.assertNotIn(triple, self.kg.explicit)
        self.assertIn(triple, self.kg.reasoned)
        proof = self.kg.proof(triple)
        self.assertEqual(proof['hops'], 2)
        self.assertTrue(proof['verified'])

    def test_neighborhood_does_not_expand_shared_dataset_into_unrelated_compounds(self):
        graph = self.kg.neighborhood('CHEMBL39451')
        compounds = [n for n in graph['nodes'] if n['kind'] == 'compound']
        self.assertEqual(len(compounds), 1)
        self.assertLess(len(graph['nodes']), 15)

    def test_independent_multi_hop_validation_and_edge_negative_control(self):
        before = len(self.kg.explicit)
        result = validate_reasoning(self.r)
        self.assertTrue(result['passed'])
        self.assertEqual(len(self.kg.explicit), before)

    def test_llm_cannot_claim_an_unknown_citation_or_entity_is_verified(self):
        retrieval = self.r.retrieve('Trace evidence for CHEMBL39451')
        payload = {'choices': [{'message': {'content': json.dumps({'answer': 'CHEMBL999999999 [E99]', 'evidence_ids': ['E99']})}, 'finish_reason': 'stop'}]}
        response = httpx.Response(200, json=payload, request=httpx.Request('POST', 'http://test/chat'))
        with patch('App.llm.httpx.post', return_value=response):
            result = LLM(Settings()).generate('Test citation validation', retrieval)
        self.assertEqual(result['evidence_ids'], [])
        self.assertEqual(result['invalid_evidence_ids'], ['E99'])
        self.assertEqual(result['unsupported_entities'], ['CHEMBL999999999'])
        self.assertTrue(result['warnings'])

    def test_openrouter_uses_a_strict_schema_and_does_not_record_credentials(self):
        retrieval = self.r.retrieve(self.r.cqs[1]['question'])
        payload = {'model': 'example/model', 'provider': 'Test provider', 'choices': [{'message': {'content': json.dumps({'answer': 'Human BACE1 in Homo sapiens [E1]', 'evidence_ids': ['E1']})}, 'finish_reason': 'stop'}]}
        response = httpx.Response(200, json=payload, request=httpx.Request('POST', 'https://openrouter.ai/api/v1/chat/completions'))
        settings = Settings(llm_url='https://openrouter.ai/api/v1', model='example/model:free', api_key_env='UNIT_API_KEY')
        with patch.dict('os.environ', {'UNIT_API_KEY': 'unit-test-token'}), patch('App.llm.httpx.post', return_value=response) as post:
            result = LLM(settings).generate(retrieval['question'], retrieval)
        sent = post.call_args.kwargs['json']
        self.assertEqual(sent['response_format']['type'], 'json_schema')
        self.assertTrue(sent['response_format']['json_schema']['strict'])
        self.assertEqual(sent['provider']['max_price'], {'prompt': 0, 'completion': 0})
        self.assertNotIn('unit-test-token', json.dumps(result))

    def test_encrypted_key_is_not_sent_to_a_lookalike_host(self):
        settings = Settings(llm_url='https://openrouter.ai.example.invalid/v1', api_key_env='UNSET_TEST_KEY')
        with patch.dict('os.environ', {'UNSET_TEST_KEY': ''}), patch('App.secrets.openrouter_key', return_value='unit-test-token') as secret:
            self.assertEqual(LLM(settings).headers(), {})
            secret.assert_not_called()


class APIBehavior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from App.main import app
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_static_app_and_query_api(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/static/app.js').status_code, 200)
        self.assertEqual(len(self.client.get('/api/catalog').json()), 15)
        result = self.client.get('/api/queries/Q09?infer=false').json()
        self.assertEqual(result['rows'][0]['count'], '0')

    def test_previous_experiment_is_labelled_historical_after_question_revisions(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'evaluation.json').write_text(json.dumps({'items': [
                {'cq': 'CQ-02', 'question': 'Which BACE compounds meet the original thresholds?'}
            ]}), encoding='utf-8')
            with patch('App.evaluation.OUT', path):
                result = self.client.get('/api/evaluation').json()['result']
        self.assertFalse(result['question_set_current'])
        self.assertIn('Historical comparison', result['question_set_note'])
        query = self.client.get('/api/queries/Q02').json()
        self.assertEqual(query['question'], REVISIONS[2]['question'])
        self.assertIn('project defaults', query['graph_scope'])

    def test_invalid_inputs_are_rejected(self):
        for data in [{'question': ''}, {'question': 'x' * 2001}, {'question': 'A question', 'mode': 'invent_answers'}]:
            self.assertEqual(self.client.post('/api/retrieve', json=data).status_code, 422)
        self.assertEqual(self.client.get('/api/queries/Q99').status_code, 404)
        self.assertEqual(self.client.get('/api/entity?uri=CHEMBL999999999').status_code, 404)
        self.assertEqual(self.client.get('/api/download/secrets.toml').status_code, 404)

    def test_ontology_browser_exposes_schema_axioms_and_real_class_membership(self):
        response = self.client.get('/api/ontology')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['read_only'])
        self.assertEqual(data['counts'], {'classes': 17, 'object_properties': 11,
                                          'data_properties': 25, 'schema_triples': 244})
        classes = {r['name']: r for r in data['classes']}
        objects = {r['name']: r for r in data['object_properties']}
        values = {r['name']: r for r in data['data_properties']}
        self.assertEqual(classes['Compound']['parents'][0]['name'], 'ChemicalEntity')
        self.assertEqual(classes['Compound']['disjoint_with'][0]['name'], 'Measurement')
        self.assertEqual(classes['Compound']['explicit_instances'], 0)
        self.assertEqual(classes['Compound']['inferred_instances'], 1606)
        self.assertTrue(any(p['property']['name'] == 'hasMeasurement' and p['inherited']
                            for p in classes['BACEActiveLabelCompound']['properties']))
        restriction = classes['Measurement']['restrictions'][0]
        self.assertEqual((restriction['property']['name'], restriction['operator'], restriction['value']['name']),
                         ('measuredTarget', 'someValuesFrom', 'Target'))
        self.assertEqual(set(objects['hasMeasurement']['characteristics']),
                         {'Asymmetric', 'Inverse functional', 'Irreflexive'})
        chain = objects['supportedByPublication']['chains'][0]
        self.assertEqual([r['name'] for r in chain], ['measuredInAssay', 'reportedIn'])
        self.assertEqual(values['pIC50']['ranges'][0]['name'], 'xsd:decimal')
        self.assertEqual(values['pIC50']['characteristics'], ['Functional'])
        self.assertTrue(values['pIC50']['examples'])

    def test_ontology_downloads_are_exact_source_files_and_allowlisted(self):
        for extension in ['ttl', 'owl']:
            response = self.client.get('/api/ontology/download/' + extension)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, (ROOT / f'Ontology/neurolead.{extension}').read_bytes())
        self.assertEqual(self.client.get('/api/ontology/download/config.toml').status_code, 404)

    def test_hosted_evaluation_is_read_only_and_saved_results_remain_available(self):
        with patch.dict('os.environ', {'VERCEL': '1'}):
            response = self.client.get('/api/evaluation')
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.json()['can_run'])
            self.assertEqual(len(response.json()['result']['items']), 10)
            with patch.object(self.client.app.state.evaluator, 'run') as run:
                self.assertEqual(self.client.post('/api/evaluation/run').status_code, 403)
                run.assert_not_called()
            self.assertEqual(self.client.get('/api/download/evaluation.csv').status_code, 200)

    def test_retrieval_is_usable_without_a_model(self):
        result = self.client.post('/api/retrieve', json={'question': 'Q12'}).json()
        self.assertEqual(result['total_rows'], 1)
        self.assertEqual(result['rows'][0]['low'], '50.0')

    def test_answer_modes_control_whether_graph_context_reaches_the_llm(self):
        question = 'Which observations lack assay provenance in the imported graph?'
        for mode in ['llm_only', 'kg_grounded']:
            with self.subTest(mode=mode), patch.object(self.client.app.state.llm, 'generate',
                    return_value={'answer': 'A test response', 'mode': mode}) as generate:
                response = self.client.post('/api/chat', json={'question': question, 'mode': mode})
                self.assertEqual(response.status_code, 200)
                sent_question, context = generate.call_args.args
                self.assertEqual(sent_question, question)
                if mode == 'llm_only':
                    self.assertIsNone(context)
                    self.assertIsNone(response.json()['retrieval'])
                else:
                    self.assertEqual(context['total_rows'], 1513)
                    self.assertTrue(context['sparql'])
                    self.assertTrue(context['evidence'])
                    self.assertIn('VERIFIED QUERY FACTS', context['context'])

    def test_interactive_path_tracing_uses_explicit_edges(self):
        r = self.client.post('/api/reason', json={'entity': 'CHEMBL39451', 'destination': 'publication'}).json()
        self.assertEqual(r['total_paths'], 1)
        self.assertEqual(r['paths'][0]['hops'], 3)
        self.assertTrue(r['paths'][0]['verified'])
        self.assertFalse(r['predicted'])
        r = self.client.post('/api/reason', json={'entity': 'BACE_1', 'destination': 'publication'}).json()
        self.assertEqual(r['total_paths'], 0)


class CloudSettings(unittest.TestCase):
    def test_environment_overrides_local_settings_with_correct_types(self):
        with patch.dict('os.environ', {'NEUROLEAD_LLM_URL': 'https://openrouter.ai/api/v1',
                                      'NEUROLEAD_API_KEY_ENV': 'NEUROLEAD_LLM_API_KEY',
                                      'NEUROLEAD_MAX_TOKENS': '640',
                                      'NEUROLEAD_TEMPERATURE': '0.0',
                                      'NEUROLEAD_TIMEOUT_SECONDS': '180'}):
            settings = Settings.load()
        self.assertEqual(settings.llm_url, 'https://openrouter.ai/api/v1')
        self.assertEqual(settings.api_key_env, 'NEUROLEAD_LLM_API_KEY')
        self.assertEqual(settings.max_tokens, 640)
        self.assertIsInstance(settings.max_tokens, int)
        self.assertIsInstance(settings.temperature, float)
        self.assertEqual(settings.timeout_seconds, 180)


if __name__ == '__main__':
    unittest.main()
