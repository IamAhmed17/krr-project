"""Five conceptual CQs with graph illustrations, separate from graph-only tasks.

Both answer modes use the same concept checks. Snapshot-specific checks are
reported separately and are not prerequisites for a correct general explanation.
These are disclosed keyword checks, not exhaustive scientific grading.
"""

REVISIONS = {
    1: {
        'question': 'What is a biological target, and what does it mean that BACE1 is a human protein target?',
        'category': 'Concept explanation; Target and organism',
        'graph_scope': 'Q01 illustrates the explanation with the target and organism represented in the archive.',
        'checks': [
            ('Biological target explained', ['protein', 'enzyme', 'biological molecule']),
            ('Compound-target interaction explained', ['interact', 'bind', 'inhibit', 'modulat', 'affect']),
            ('BACE1 and human context identified', ['bace1', 'beta-secretase']),
            ('Species context identified', ['human', 'homo sapiens']),
        ],
    },
    2: {
        'question': 'How can potency and molecular properties help researchers shortlist BACE1 compounds for further investigation?',
        'category': 'Concept explanation; Filtering; Graph illustration',
        'graph_scope': 'Q02 is an illustration using project defaults: pIC50 >= 6, MW <= 500, ALogP <= 5, HBA <= 10 and HBD <= 5. The question itself does not prescribe these limits.',
        'checks': [
            ('Potency considered', ['potency', 'ic50', 'inhibitory activity']),
            ('Molecular properties considered', ['molecular weight', 'lipophilic', 'logp', 'hydrogen bond', 'hydrogen-bond']),
            ('Research shortlist rather than a treatment conclusion', ['further', 'investigat', 'research', 'candidate', 'screen', 'not guarantee', 'not establish']),
        ],
    },
    3: {
        'question': "Why should a compound's activity measurements be traced to its assay and publication before it is shortlisted?",
        'category': 'Concept explanation; Multi-hop; Provenance',
        'graph_scope': 'Q03 illustrates provenance using exact IC50 <= 1000 nM observations. This is the query default, not a limit specified by the broader question.',
        'checks': [
            ('Assay context considered', ['assay', 'experimental condition', 'test condition']),
            ('Publication provenance considered', ['publication', 'paper', 'literature', 'original source']),
            ('Reason for tracing explained', ['verif', 'traceab', 'reliab', 'reproduc', 'interpret', 'comparab', 'credib', 'validat']),
        ],
    },
    12: {
        'question': 'How should researchers interpret different IC50 values reported for the same compound in the same assay?',
        'category': 'Concept explanation; Filtering; Evidence audit',
        'graph_scope': 'Q12 supplies actual pairs of different exact positive IC50 observations for the same compound and assay.',
        'checks': [
            ('Different observations recognized', ['different', 'differing', 'variation', 'variability', 'discrepan']),
            ('Experimental context or further review considered', ['condition', 'variab', 'repeat', 'review', 'investigat', 'replicat', 'protocol']),
            ('IC50 activity discussed', ['ic50', 'inhibitory concentration', 'potency']),
        ],
    },
    15: {
        'question': 'Why should IC50, Ki and percentage inhibition results not be treated as interchangeable measurements?',
        'category': 'Concept explanation; Missing evidence; OPTIONAL',
        'graph_scope': 'Q15 illustrates the distinction with archived observations that do not qualify as exact positive IC50 in nM.',
        'checks': [
            ('IC50 discussed', ['ic50', 'half-maximal inhibitory']),
            ('Ki discussed', ['ki', 'inhibition constant']),
            ('Percentage inhibition discussed', ['percentage', 'percent', '%']),
            ('Different meanings or conditions recognized', ['different', 'distinct', 'not interchangeable', 'not equivalent', 'cannot', 'not directly']),
        ],
    },
}

EXPECTED_CONCEPTS = {
    1: 'A biological target is an entity whose interaction with a compound is studied. BACE1 is a human protein/enzyme; this does not itself establish clinical benefit.',
    2: 'Use comparable potency measurements and molecular descriptors to prioritize records for further research, without treating screening criteria as proof of a suitable medicine.',
    3: 'The assay supplies experimental context and the publication supplies provenance for checking interpretation, comparability and traceability.',
    12: 'Different observations can reflect experimental variability or conditions. Review the source and replication; different values do not automatically prove an error.',
    15: 'IC50 describes an inhibitory concentration, Ki an inhibition constant, and percentage inhibition a response at stated test conditions. Their endpoints, units and interpretation differ.',
}


def concept_checks(number):
    return [{'kind': 'concept_text', 'scope': 'concept', 'question_number': number,
             'values': values, 'label': label}
            for label, values in REVISIONS[number]['checks']]


def conceptual_contradictions(number, text):
    """Catch a few explicit false equivalences without claiming semantic coverage."""
    import re
    patterns = {
        12: r'\b(?:different|differing)\b.{0,70}\b(?:always|necessarily)\b.{0,25}\b(?:error|wrong|contradiction)\b',
        15: r'\b(?:ic50|ki|percentage inhibition)\b.{0,65}\b(?:are|is)\s+(?:all\s+)?(?:identical|interchangeable|equivalent)\b',
    }
    pattern = patterns.get(number)
    if not pattern:
        return []
    for sentence in re.split(r'[.!?\n]', text.lower()):
        if re.search(pattern, sentence) and not re.search(r"\b(?:not|never|cannot|can't|doesn't|isn't|aren't)\b", sentence):
            return ['The explanation asserts an unsupported equivalence or automatic error conclusion.']
    return []
