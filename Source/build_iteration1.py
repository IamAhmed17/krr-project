"""Rebuild the NeuroLead Iteration 1 artifacts from archived source records.

Run from any directory: python Source/build_iteration1.py
Raw source files are never modified. No network is needed for this build.
"""
from pathlib import Path
from decimal import Decimal, InvalidOperation
from collections import Counter
import csv
import hashlib
import html
import json
import platform
import sys

from rdflib import Graph, Namespace, URIRef, Literal, BNode
from rdflib.namespace import RDF, RDFS, OWL, XSD, DCTERMS
from rdflib.collection import Collection
from owlrl import DeductiveClosure, OWLRL_Semantics
from pyshacl import validate

ROOT = Path(__file__).resolve().parents[1]
N = Namespace('https://w3id.org/neurolead/schema#')
E = Namespace('https://w3id.org/neurolead/resource/')
SH = Namespace('http://www.w3.org/ns/shacl#')
PREFIX = '''PREFIX nl: <https://w3id.org/neurolead/schema#>
PREFIX res: <https://w3id.org/neurolead/resource/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
'''


def graph():
    g = Graph()
    for p, uri in [('nl', N), ('res', E), ('owl', OWL), ('dct', DCTERMS), ('sh', SH)]:
        g.bind(p, uri)
    return g


def write(path, text):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def dump(path, value):
    write(path, json.dumps(value, indent=2, ensure_ascii=False))


def load(name, key=None):
    value = json.loads((ROOT / 'Dataset/raw' / name).read_text(encoding='utf-8'))
    return value[key] if key else value


def csvout(path, fields, rows):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def number(value):
    if value is None or str(value).strip() == '':
        return None
    try:
        v = Decimal(str(value))
        return v if v.is_finite() else None
    except InvalidOperation:
        return None


def ontology():
    s = graph()
    ont = URIRef('https://w3id.org/neurolead/schema')
    s.add((ont, RDF.type, OWL.Ontology))
    s.add((DCTERMS.title, RDF.type, OWL.AnnotationProperty))
    s.add((ont, DCTERMS.title, Literal('NeuroLead BACE1 evidence ontology')))
    s.add((ont, OWL.versionInfo, Literal('Iteration 1 version 1.1 property audit')))
    classes = {
        'ChemicalEntity': (None, 'A chemical entity represented by a source record.'),
        'Compound': ('ChemicalEntity', 'A compound record; separate source identifiers do not assert identity.'),
        'BACECompound': ('Compound', 'A compound record in the MoleculeNet BACE CSV.'),
        'BACEActiveLabelCompound': ('BACECompound', 'A BACE record with source Class equal to 1; not a clinical efficacy claim.'),
        'ChEMBLCompound': ('Compound', 'A compound record identified by ChEMBL.'),
        'MolecularPropertyProfile': (None, 'Source-specific computed molecular descriptors for a compound.'),
        'Target': (None, 'The biological entity assigned as a measurement or assay target.'),
        'ProteinTarget': ('Target', 'A protein target.'),
        'Assay': (None, 'An assay recorded in ChEMBL.'),
        'BindingAssay': ('Assay', 'A source assay with assay_type B.'),
        'FunctionalAssay': ('Assay', 'A source assay with assay_type F.'),
        'Measurement': (None, 'A source activity observation, preserving endpoint, relation and units.'),
        'IC50Measurement': ('Measurement', 'An observation whose source endpoint is IC50.'),
        'KiMeasurement': ('Measurement', 'An observation whose source endpoint is Ki.'),
        'Publication': (None, 'A publication identified by a ChEMBL document record.'),
        'Dataset': (None, 'An archived source dataset or API subset.'),
        'Organism': (None, 'A biological organism associated with a target.'),
    }
    for name, (parent, desc) in classes.items():
        s.add((N[name], RDF.type, OWL.Class))
        s.add((N[name], RDFS.label, Literal(name)))
        s.add((N[name], RDFS.comment, Literal(desc)))
        if parent:
            s.add((N[name], RDFS.subClassOf, N[parent]))
    obj = {
        'hasMeasurement': ('Compound', 'Measurement', 'Links a compound to an activity observation.'),
        'hasPropertyProfile': ('Compound', 'MolecularPropertyProfile', 'Links source molecular descriptors.'),
        'measuredTarget': ('Measurement', 'Target', 'Target assigned to this observation by its source.'),
        'associatedWithTarget': ('Measurement', 'Target', 'General association inferred from measuredTarget.'),
        'measuredInAssay': ('Measurement', 'Assay', 'Assay in which an observation was recorded.'),
        'hasTarget': ('Assay', 'Target', 'Target assigned to an assay.'),
        'reportedIn': ('Assay', 'Publication', 'Publication reporting an assay.'),
        'inOrganism': ('Target', 'Organism', 'Organism of a target.'),
        'fromDataset': (None, 'Dataset', 'Source membership of a record.'),
        'supportedByPublication': ('Measurement', 'Publication', 'Inferred through measuredInAssay followed by reportedIn.'),
        'hasAssayEvidenceForTarget': ('Compound', 'Target', 'Inferred from compound to measurement to assay to target.'),
    }
    for name, (domain, ran, desc) in obj.items():
        s.add((N[name], RDF.type, OWL.ObjectProperty))
        s.add((N[name], RDFS.label, Literal(name)))
        s.add((N[name], RDFS.comment, Literal(desc)))
        if domain:
            s.add((N[name], RDFS.domain, N[domain]))
        s.add((N[name], RDFS.range, N[ran]))
    s.add((N.measuredTarget, RDFS.subPropertyOf, N.associatedWithTarget))
    for prop, chain in [
        ('supportedByPublication', [N.measuredInAssay, N.reportedIn]),
        ('hasAssayEvidenceForTarget', [N.hasMeasurement, N.measuredInAssay, N.hasTarget]),
    ]:
        b = BNode()
        Collection(s, b, chain)
        s.add((N[prop], OWL.propertyChainAxiom, b))
    data = {
        'sourceId': (None, XSD.string), 'smiles': ('Compound', XSD.string),
        'sourceRow': ('BACECompound', XSD.integer),
        'sourceClass': ('BACECompound', XSD.integer),
        'pIC50': ('Measurement', XSD.decimal),
        'endpoint': ('Measurement', XSD.string),
        'standardValue': ('Measurement', XSD.decimal),
        'standardRelation': ('Measurement', XSD.string),
        'standardUnits': ('Measurement', XSD.string),
        'ic50nM': ('IC50Measurement', XSD.decimal),
        'activityComment': ('Measurement', XSD.string),
        'validityComment': ('Measurement', XSD.string),
        'potentialDuplicate': ('Measurement', XSD.integer),
        'molecularWeight': ('MolecularPropertyProfile', XSD.decimal),
        'alogP': ('MolecularPropertyProfile', XSD.decimal),
        'hba': ('MolecularPropertyProfile', XSD.integer),
        'hbd': ('MolecularPropertyProfile', XSD.integer),
        'psa': ('MolecularPropertyProfile', XSD.decimal),
        'assayDescription': ('Assay', XSD.string),
        'assayType': ('Assay', XSD.string),
        'confidenceScore': ('Assay', XSD.integer),
        'doi': ('Publication', XSD.string), 'year': ('Publication', XSD.integer),
        'journal': ('Publication', XSD.string), 'title': ('Publication', XSD.string),
    }
    for name, (domain, ran) in data.items():
        s.add((N[name], RDF.type, OWL.DatatypeProperty))
        s.add((N[name], RDFS.label, Literal(name)))
        if domain:
            s.add((N[name], RDFS.domain, N[domain]))
        s.add((N[name], RDFS.range, ran))
    # Meaningful existential restriction; SHACL separately checks source completeness.
    restriction = BNode()
    s.add((restriction, RDF.type, OWL.Restriction))
    s.add((restriction, OWL.onProperty, N.measuredTarget))
    s.add((restriction, OWL.someValuesFrom, N.Target))
    s.add((N.Measurement, RDFS.subClassOf, restriction))
    s.add((N.Compound, OWL.disjointWith, N.Measurement))
    # At most one value per source-specific record; these do not require a value to exist.
    for prop in [N.measuredInAssay, N.measuredTarget, N.hasPropertyProfile]:
        s.add((prop, RDF.type, OWL.FunctionalProperty))
    # An observation record belongs to at most one compound record.
    for characteristic in [OWL.InverseFunctionalProperty, OWL.AsymmetricProperty, OWL.IrreflexiveProperty]:
        s.add((N.hasMeasurement, RDF.type, characteristic))
    for prop in [N.pIC50, N.standardValue, N.ic50nM]:
        s.add((prop, RDF.type, OWL.FunctionalProperty))
    s.serialize(ROOT / 'Ontology/neurolead.ttl', format='turtle')
    s.serialize(ROOT / 'Ontology/neurolead.owl', format='xml')
    return s, classes, obj, data


def instances():
    g = graph()
    events = []
    def add(s, p, v, dtype=None):
        if v is not None and str(v).strip() != '':
            g.add((s, p, Literal(v, datatype=dtype)))
    def dec(s, p, value, context):
        v = number(value)
        if v is not None:
            add(s, p, v, XSD.decimal)
        elif value is not None and str(value).strip():
            events.append({'record':context,'field':str(p),'issue':'Invalid/non-finite number omitted','value':str(value)})
    def integer(s,p,value):
        v=number(value)
        if v is not None and v == v.to_integral_value():
            add(s,p,int(v),XSD.integer)
    for name, label in [('dataset/bace','MoleculeNet BACE CSV'),('dataset/chembl','ChEMBL BACE1 first 100 activity records and linked metadata')]:
        g.add((E[name], RDF.type, N.Dataset))
        g.add((E[name], RDFS.label, Literal(label)))
    target = E['target/CHEMBL4822']
    g.add((target,RDF.type,N.ProteinTarget))
    g.add((target,RDFS.label,Literal('Human beta-secretase 1 BACE1')))
    add(target,N.sourceId,'CHEMBL4822',XSD.string)
    g.add((target,N.fromDataset,E['dataset/chembl']))
    g.add((target,RDFS.seeAlso,URIRef('https://www.ebi.ac.uk/chembl/explore/target/CHEMBL4822')))
    organism=E['organism/9606']
    g.add((organism,RDF.type,N.Organism))
    g.add((organism,RDFS.label,Literal('Homo sapiens')))
    g.add((target,N.inOrganism,organism))
    with (ROOT/'Dataset/raw/bace.csv').open(newline='',encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    assert len({r['CID'] for r in rows}) == len(rows), 'Duplicate BACE source IDs'
    for i,r in enumerate(rows,2):
        c=E['compound/bace/'+r['CID']]
        m=E['measurement/bace/'+r['CID']]
        p=E['profile/bace/'+r['CID']]
        cls=N.BACEActiveLabelCompound if r['Class']=='1' else N.BACECompound
        g.add((c,RDF.type,cls))
        add(c,RDFS.label,r['CID'])
        add(c,N.sourceId,r['CID'],XSD.string)
        add(c,N.smiles,r['mol'].strip(),XSD.string)
        integer(c,N.sourceRow,i)
        integer(c,N.sourceClass,r['Class'])
        g.add((c,N.fromDataset,E['dataset/bace']))
        g.add((c,N.hasMeasurement,m))
        g.add((c,N.hasPropertyProfile,p))
        g.add((p,RDF.type,N.MolecularPropertyProfile))
        g.add((p,N.fromDataset,E['dataset/bace']))
        for field,prop in [('MW','molecularWeight'),('AlogP','alogP'),('PSA','psa')]:
            dec(p,N[prop],r[field],r['CID'])
        for field,prop in [('HBA','hba'),('HBD','hbd')]:
            integer(p,N[prop],r[field])
        g.add((m,RDF.type,N.IC50Measurement))
        g.add((m,N.measuredTarget,target))
        g.add((m,N.fromDataset,E['dataset/bace']))
        add(m,N.sourceId,r['CID'],XSD.string)
        add(m,N.endpoint,'IC50',XSD.string)
        dec(m,N.pIC50,r['pIC50'],r['CID'])
        # Do not fabricate per-row assay/publication metadata or convert pIC50 into source IC50.
    molecules=load('chembl_bace1_molecules.json','molecules')
    for r in molecules:
        cid=r['molecule_chembl_id']; c=E['compound/chembl/'+cid]; p=E['profile/chembl/'+cid]
        g.add((c,RDF.type,N.ChEMBLCompound))
        add(c,RDFS.label,r.get('pref_name') or cid)
        add(c,N.sourceId,cid,XSD.string)
        g.add((c,N.fromDataset,E['dataset/chembl']))
        add(c,N.smiles,(r.get('molecule_structures') or {}).get('canonical_smiles'),XSD.string)
        g.add((c,N.hasPropertyProfile,p)); g.add((p,RDF.type,N.MolecularPropertyProfile))
        g.add((p,N.fromDataset,E['dataset/chembl']))
        props=r.get('molecule_properties') or {}
        for field,prop in [('full_mwt','molecularWeight'),('alogp','alogP'),('psa','psa')]:
            dec(p,N[prop],props.get(field),cid)
        for field,prop in [('hba','hba'),('hbd','hbd')]: integer(p,N[prop],props.get(field))
    assays=load('chembl_bace1_assays.json','assays')
    for r in assays:
        aid=r['assay_chembl_id']; a=E['assay/'+aid]
        g.add((a,RDF.type,{'B':N.BindingAssay,'F':N.FunctionalAssay}.get(r['assay_type'],N.Assay)))
        add(a,RDFS.label,aid)
        add(a,N.sourceId,aid,XSD.string)
        add(a,N.assayDescription,r.get('description'),XSD.string)
        add(a,N.assayType,r.get('assay_type'),XSD.string)
        integer(a,N.confidenceScore,r.get('confidence_score'))
        assert r['target_chembl_id']=='CHEMBL4822'
        g.add((a,N.hasTarget,target))
        if r.get('document_chembl_id'):
            g.add((a,N.reportedIn,E['publication/'+r['document_chembl_id']]))
        g.add((a,N.fromDataset,E['dataset/chembl']))
    documents=load('chembl_bace1_documents.json','documents')
    for r in documents:
        doc=E['publication/'+r['document_chembl_id']]
        g.add((doc,RDF.type,N.Publication))
        add(doc,RDFS.label,r['document_chembl_id'])
        add(doc,N.sourceId,r['document_chembl_id'],XSD.string)
        for field in ['doi','journal','title']: add(doc,N[field],r.get(field),XSD.string)
        integer(doc,N.year,r.get('year'))
        g.add((doc,N.fromDataset,E['dataset/chembl']))
    activities=load('chembl_bace1_activities.json','activities')
    for r in activities:
        aid=str(r['activity_id']); m=E['measurement/chembl/'+aid]
        g.add((m,RDF.type,{'IC50':N.IC50Measurement,'Ki':N.KiMeasurement}.get(r.get('standard_type'),N.Measurement)))
        add(m,N.sourceId,aid,XSD.string)
        add(m,N.endpoint,r.get('standard_type'),XSD.string)
        dec(m,N.standardValue,r.get('standard_value'),aid)
        add(m,N.standardRelation,r.get('standard_relation'),XSD.string)
        add(m,N.standardUnits,r.get('standard_units'),XSD.string)
        add(m,N.activityComment,r.get('activity_comment'),XSD.string)
        add(m,N.validityComment,r.get('data_validity_comment'),XSD.string)
        integer(m,N.potentialDuplicate,r.get('potential_duplicate'))
        # Store a normalized field only for exact, positive IC50 observations in nM.
        if r.get('standard_type')=='IC50' and r.get('standard_units')=='nM' and r.get('standard_relation')=='=' and number(r.get('standard_value')) is not None and number(r['standard_value'])>0:
            dec(m,N.ic50nM,r['standard_value'],aid)
        g.add((m,N.measuredTarget,target))
        g.add((m,N.measuredInAssay,E['assay/'+r['assay_chembl_id']]))
        g.add((m,N.fromDataset,E['dataset/chembl']))
        g.add((E['compound/chembl/'+r['molecule_chembl_id']],N.hasMeasurement,m))
    g.serialize(ROOT/'RDF_Knowledge_Graph/instances.ttl',format='turtle')
    csvout('Results/cleaning_issues.csv',['record','field','issue','value'],events)
    return g, rows, activities


from lecture_queries import QUERY_BODIES, LECTURE_SLIDES

QUESTION_SPECS = [('01',
  'Which biological target and organism are represented?',
  'Basic',
  'ProteinTarget > Target; inOrganism > Organism',
  'None'),
 ('02',
  'Which BACE compounds have pIC50 >= 6, MW <= 500, ALogP <= 5, HBA <= 10 and HBD <= 5?',
  'Filtering; KG-specific',
  'BACECompound; hasMeasurement/pIC50; hasPropertyProfile and descriptors',
  'BACECompound subclass inference'),
 ('03',
  'Which ChEMBL compounds have exact IC50 <= 1000 nM and which assays and publications support those '
  'observations?',
  'Multi-hop; Filtering',
  'Compound > hasMeasurement > IC50Measurement > measuredInAssay > Assay > reportedIn > Publication',
  'Compound superclass typing'),
 ('04',
  'Which compounds have an observation for an assay targeting a human protein?',
  'Multi-hop; Property path',
  'Compound > hasMeasurement > measuredInAssay > hasTarget > inOrganism > Organism',
  'None'),
 ('05',
  'Which publications support each ChEMBL observation through inferred assay provenance?',
  'Multi-hop; Inference',
  'Measurement > supportedByPublication > Publication',
  'OWL chain: measuredInAssay o reportedIn'),
 ('06',
  'How many observations exist per endpoint and source?',
  'Aggregation',
  'Measurement; endpoint; fromDataset',
  'Measurement superclass typing'),
 ('07',
  'Which observations lack assay provenance in the imported graph?',
  'Missing evidence; KG-specific',
  'Measurement; measuredInAssay; fromDataset',
  'Measurement superclass typing; scoped absence'),
 ('08',
  'Which source datasets can be reached from compound BACE_1 through measurements or property profiles?',
  'Property path',
  '(hasMeasurement|hasPropertyProfile)/fromDataset',
  'None'),
 ('09',
  'How many BACE source records are recognized as general compounds only after reasoning?',
  'Inference; Aggregation',
  'BACEActiveLabelCompound > BACECompound > Compound',
  'rdfs:subClassOf'),
 ('10',
  'Which targets are associated with measurements through the broader inferred relationship?',
  'Inference',
  'Measurement > associatedWithTarget > Target',
  'measuredTarget rdfs:subPropertyOf associatedWithTarget'),
 ('11',
  'How many distinct compounds and observations are linked to each assay?',
  'Aggregation; Multi-hop',
  'Compound > hasMeasurement > measuredInAssay > Assay',
  'None'),
 ('12',
  'Which pairs of exact positive IC50 observations for the same compound in the same assay have different '
  'values?',
  'Filtering; Evidence audit',
  'Compound > two measurements; same measuredInAssay; ic50nM',
  'None; different values flag evidence for review, not a proven contradiction'),
 ('13',
  'How do BACE source class labels distribute above and below an illustrative pIC50 cutoff of 6?',
  'Aggregation; Filtering',
  'sourceClass; hasMeasurement/pIC50',
  'None; cutoff is project-defined'),
 ('14',
  'Which compounds link to publications dated 2004 or earlier through measurement and assay evidence?',
  'Multi-hop; Property path',
  'Compound > hasMeasurement > measuredInAssay > reportedIn > Publication > year',
  'None'),
 ('15',
  'Which ChEMBL observations cannot be used as exact positive IC50 in nM, and what values or comments are '
  'available?',
  'Missing evidence; OPTIONAL; KG-specific',
  'Measurement; endpoint; standardValue; standardRelation; standardUnits; activityComment',
  'Measurement superclass typing; scoped absence')]

# Keep the graph operation and its executable query stable while broadening five CQs.
GRAPH_QUESTION_LABELS = {spec[0]: spec[1] for spec in QUESTION_SPECS}
sys.path.insert(0, str(ROOT))
from App.competency import REVISIONS
QUESTION_SPECS = [(ident, REVISIONS[int(ident)]['question'], REVISIONS[int(ident)]['category'], model, rule)
                  if int(ident) in REVISIONS else (ident, question, category, model, rule)
                  for ident, question, category, model, rule in QUESTION_SPECS]
QUESTIONS = [(*spec, QUERY_BODIES[spec[0]]) for spec in QUESTION_SPECS]


def fix_res(q):
    # Slash is not a valid unescaped SPARQL prefixed-name local character.
    import re
    return re.sub(r'res:([A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)+)',lambda m:'<'+str(E)+m.group(1)+'>',q)


def queries(explicit, closure):
    mapping=[]; summaries=[]
    for ident, question, category, model, rule, body in QUESTIONS:
        slide_refs=', '.join(map(str,LECTURE_SLIDES[ident]))
        header=f'# Q{ident}: {GRAPH_QUESTION_LABELS[ident]}\n# Lecture slides: {slide_refs}. See Report/query_lecture_alignment.md.\n'
        prefixes='PREFIX nl: <https://w3id.org/neurolead/schema#>\n'
        if 'rdfs:' in body:
            prefixes+='PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n'
        query=header+prefixes+'\n'+fix_res(body)+'\n'
        write(f'SPARQL_Queries/Q{ident}.rq',query)
        mapping.append(dict(id='CQ'+ident,question=question,category=category,kg_mapping=model,reasoning=rule,query='Q'+ident+'.rq'))
        result=closure.query(query)
        payload=json.loads(result.serialize(format='json'))
        dump(f'Results/Local/Q{ident}.json',payload)
        fields=[str(v) for v in result.vars]
        records=[{field:row.get(field,{}).get('value','') for field in fields} for row in payload['results']['bindings']]
        csvout(f'Results/Local/Q{ident}.csv',fields,records)
        # Demonstrate explicit-only comparison for inference queries.
        before=list(explicit.query(query)) if ident in ['05','09','10'] else None
        summaries.append({'query':'Q'+ident,'rows':len(records),'explicit_only_rows':len(before) if before is not None else None,'explicit_only_count':str(before[0][0]) if ident=='09' else None})
    csvout('Report/competency_questions.csv',mapping[0].keys(),mapping)
    dump('Results/query_summary.json',summaries)
    md='# Competency questions and knowledge graph mapping\n\nEach CQ has an executable query and saved CSV and SPARQL JSON results. The local default is the OWL RL closure; GraphDB uses its OWL2 RL ruleset. Questions about missing facts refer only to the imported snapshot.\n\n'
    for m in mapping:
        md+=f"## {m['id']}\n\n{m['question']}\n\n- Category: {m['category']}\n- Model/path: {m['kg_mapping']}\n- Rule/schema: {m['reasoning']}\n- Executable query: SPARQL_Queries/{m['query']}\n\n"
    for number, revision in REVISIONS.items():
        marker=f'- Executable query: SPARQL_Queries/Q{number:02}.rq'
        md=md.replace(marker, marker+'\n- Graph illustration scope: '+revision['graph_scope'])
    write('Report/competency_questions.md',md)
    return summaries


def shapes():
    text='''@prefix nl: <https://w3id.org/neurolead/schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix shape: <https://w3id.org/neurolead/shapes#> .
shape:MeasurementShape a sh:NodeShape; sh:targetClass nl:Measurement;
 sh:property [ sh:path nl:measuredTarget; sh:minCount 1; sh:maxCount 1; sh:class nl:Target ];
 sh:property [ sh:path nl:fromDataset; sh:minCount 1; sh:maxCount 1; sh:class nl:Dataset ];
 sh:property [ sh:path nl:endpoint; sh:minCount 1; sh:datatype xsd:string ];
 sh:property [ sh:path nl:pIC50; sh:datatype xsd:decimal ];
 sh:property [ sh:path nl:ic50nM; sh:datatype xsd:decimal; sh:minExclusive 0 ] .
shape:CompoundShape a sh:NodeShape; sh:targetClass nl:Compound;
 sh:property [ sh:path nl:sourceId; sh:minCount 1; sh:maxCount 1; sh:datatype xsd:string ];
 sh:property [ sh:path nl:hasMeasurement; sh:minCount 1; sh:class nl:Measurement ];
 sh:property [ sh:path nl:hasPropertyProfile; sh:minCount 1; sh:maxCount 1; sh:class nl:MolecularPropertyProfile ] .
shape:AssayShape a sh:NodeShape; sh:targetClass nl:Assay;
 sh:property [ sh:path nl:hasTarget; sh:minCount 1; sh:maxCount 1; sh:class nl:Target ];
 sh:property [ sh:path nl:reportedIn; sh:minCount 1; sh:class nl:Publication ];
 sh:property [ sh:path nl:confidenceScore; sh:minInclusive 0; sh:maxInclusive 9; sh:datatype xsd:integer ] .
shape:ProfileShape a sh:NodeShape; sh:targetClass nl:MolecularPropertyProfile;
 sh:property [ sh:path nl:molecularWeight; sh:datatype xsd:decimal; sh:minExclusive 0 ];
 sh:property [ sh:path nl:hba; sh:datatype xsd:integer; sh:minInclusive 0 ];
 sh:property [ sh:path nl:hbd; sh:datatype xsd:integer; sh:minInclusive 0 ] .
'''
    write('Ontology/shapes.ttl',text)
    return Graph().parse(data=text,format='turtle')


def evidence(explicit, closure):
    c=E['compound/bace/BACE_1']; m=E['measurement/chembl/35255']; a=E['assay/CHEMBL653504']
    pub=next(explicit.objects(a,N.reportedIn))
    examples=[
        ('Subclass inheritance',(c,RDF.type,N.Compound),[(c,RDF.type,N.BACEActiveLabelCompound)],'BACEActiveLabelCompound subClassOf BACECompound; BACECompound subClassOf Compound'),
        ('Subproperty inference',(m,N.associatedWithTarget,E['target/CHEMBL4822']),[(m,N.measuredTarget,E['target/CHEMBL4822'])],'measuredTarget subPropertyOf associatedWithTarget'),
        ('Publication provenance chain',(m,N.supportedByPublication,pub),[(m,N.measuredInAssay,a),(a,N.reportedIn,pub)],'supportedByPublication propertyChainAxiom (measuredInAssay reportedIn)'),
        ('Compound target evidence chain',(E['compound/chembl/CHEMBL39451'],N.hasAssayEvidenceForTarget,E['target/CHEMBL4822']),[(E['compound/chembl/CHEMBL39451'],N.hasMeasurement,m),(m,N.measuredInAssay,a),(a,N.hasTarget,E['target/CHEMBL4822'])],'hasAssayEvidenceForTarget propertyChainAxiom (hasMeasurement measuredInAssay hasTarget)'),
    ]
    md='# Verified symbolic inference examples\n\nOnly schema and explicit instances are imported into GraphDB. The inferred-only file is a local reasoning output and must not be imported as asserted data. Each conclusion below was checked absent before reasoning and present after reasoning. These are structural/provenance facts, not predictions of drug efficacy.\n\n'
    records=[]
    for title,triple,facts,rule in examples:
        assert triple not in explicit and triple in closure, title
        assert all(t in explicit for t in facts)
        fmt=lambda t:' '.join(n.n3(explicit.namespace_manager) for n in t)+' .'
        md+=f'## {title}\n\nExplicit facts\n\n```turtle\n'+ '\n'.join(map(fmt,facts))+'\n```\n\nSchema knowledge: '+rule+'\n\nInferred fact\n\n```turtle\n'+fmt(triple)+'\n```\n\nBefore reasoning: absent. After reasoning: present.\n\n'
        records.append({'name':title,'triple':[str(n) for n in triple],'explicit_facts':[[str(n) for n in t] for t in facts],'rule':rule,'before':False,'after':True})
    write('Report/inference_examples.md',md)
    dump('Results/inference_checks.json',records)


def visualize(explicit, schema):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import networkx as nx
    # Evidence subgraph is selected from real triples, never illustrative fabricated instances.
    m=E['measurement/chembl/35255']; c=E['compound/chembl/CHEMBL39451']
    a=next(explicit.objects(m,N.measuredInAssay)); pub=next(explicit.objects(a,N.reportedIn))
    target=next(explicit.objects(a,N.hasTarget)); org=next(explicit.objects(target,N.inOrganism))
    profile=next(explicit.objects(c,N.hasPropertyProfile))
    edges=[(c,N.hasMeasurement,m),(c,N.hasPropertyProfile,profile),(m,N.measuredInAssay,a),(a,N.hasTarget,target),(a,N.reportedIn,pub),(target,N.inOrganism,org),(m,N.measuredTarget,target)]
    assert all(t in explicit for t in edges)
    sub=graph()
    for t in edges: sub.add(t)
    for node in {t[0] for t in edges}|{t[2] for t in edges}:
        for p in [RDF.type,RDFS.label]:
            for obj in explicit.objects(node,p): sub.add((node,p,obj))
    sub.serialize(ROOT/'Visualization/evidence_subgraph.ttl',format='turtle')
    labels={c:'Compound\nCHEMBL39451',m:'Observation\n35255',a:'Assay\n'+str(a).split('/')[-1],pub:'Publication\n'+str(pub).split('/')[-1],target:'Target\nBACE1',org:'Organism\nHomo sapiens',profile:'Molecular\nproperty profile'}
    pos={c:(0,1),m:(2.5,1),a:(5,1),pub:(7.6,2.5),target:(7.6,-.2),org:(10,-.2),profile:(0,3)}
    G=nx.DiGraph()
    for s,p,o in edges:G.add_edge(s,o,label=str(p).split('#')[-1])
    fig,ax=plt.subplots(figsize=(16,7.3),facecolor='white')
    colors=['#d9eaf8' if n in [c,m] else '#e3efdf' if n in [a,target,org] else '#f7e6ca' for n in G.nodes]
    nx.draw_networkx_nodes(G,pos,node_size=4200,node_color=colors,edgecolors='#385167',ax=ax)
    nx.draw_networkx_labels(G,pos,labels,font_size=9,ax=ax)
    nx.draw_networkx_edges(G,pos,arrows=True,arrowsize=20,node_size=4200,ax=ax)
    nx.draw_networkx_edge_labels(G,pos,nx.get_edge_attributes(G,'label'),font_size=8,rotate=False,ax=ax)
    ax.set_title('NeuroLead actual evidence subgraph',fontsize=20,pad=25,loc='left')
    ax.text(0,-.12,'Seven explicit relationships from the saved ChEMBL snapshot. The full graph is stored separately.',transform=ax.transAxes,fontsize=11,color='#485563')
    ax.set_xlim(-1.5,11.5);ax.set_ylim(-1.3,4);ax.axis('off');fig.tight_layout()
    fig.savefig(ROOT/'Visualization/evidence_graph.png',dpi=180,bbox_inches='tight')
    fig.savefig(ROOT/'Visualization/evidence_graph.svg',bbox_inches='tight');plt.close(fig)
    # Conceptual diagram with labeled object property paths.
    G=nx.DiGraph()
    conceptual=[('Compound','hasMeasurement','Measurement'),('Compound','hasPropertyProfile','MolecularPropertyProfile'),('Measurement','measuredInAssay','Assay'),('Measurement','measuredTarget','Target'),('Assay','hasTarget','Target'),('Assay','reportedIn','Publication'),('Target','inOrganism','Organism'),('Measurement','fromDataset','Dataset')]
    for s,p,o in conceptual:G.add_edge(s,o,label=p)
    pos={'Compound':(0,1),'MolecularPropertyProfile':(0,3),'Measurement':(3,1),'Assay':(6,1),'Publication':(9,2.5),'Target':(9,-.5),'Organism':(12,-.5),'Dataset':(3,-1.8)}
    labels={n:n.replace('MolecularPropertyProfile','Molecular property\nprofile') for n in G.nodes}
    fig,ax=plt.subplots(figsize=(16,8),facecolor='white')
    nx.draw_networkx_nodes(G,pos,node_size=4100,node_color='#e1edf7',edgecolors='#385167',ax=ax)
    nx.draw_networkx_labels(G,pos,labels,font_size=9,ax=ax)
    nx.draw_networkx_edges(G,pos,arrows=True,arrowsize=20,node_size=4100,ax=ax)
    nx.draw_networkx_edge_labels(G,pos,nx.get_edge_attributes(G,'label'),font_size=8,rotate=False,ax=ax)
    ax.set_title('NeuroLead conceptual knowledge model',fontsize=20,pad=25,loc='left')
    ax.text(0,-.10,'Core object relationships shown. Class hierarchy, datatype properties and constraints are defined in Ontology/.',transform=ax.transAxes,fontsize=10,color='#485563')
    ax.set_xlim(-1.7,13.5);ax.set_ylim(-2.7,4);ax.axis('off');fig.tight_layout()
    fig.savefig(ROOT/'Visualization/conceptual_model.png',dpi=180,bbox_inches='tight');plt.close(fig)


def main():
    for directory in ['Ontology','RDF_Knowledge_Graph','Results/Local','Visualization','Report','SPARQL_Queries']:
        (ROOT/directory).mkdir(parents=True,exist_ok=True)
    # Verify archived sources before building anything from them.
    for item in load_manifest():
        p=ROOT/'Dataset/raw'/item['file']
        assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256'],f'Source changed: {p.name}'
    schema, classes, obj, data=ontology()
    abox, bace, activities=instances()
    explicit=graph()
    for g in [schema,abox]:
        for triple in g:explicit.add(triple)
    explicit.serialize(ROOT/'RDF_Knowledge_Graph/explicit_combined.ttl',format='turtle')
    closure=graph()
    for t in explicit: closure.add(t)
    print('Computing OWL RL closure over',len(explicit),'explicit triples',flush=True)
    DeductiveClosure(OWLRL_Semantics,axiomatic_triples=False,datatype_axioms=False).expand(closure)
    inferred=graph()
    for t in closure:
        if t not in explicit:inferred.add(t)
    inferred.serialize(ROOT/'RDF_Knowledge_Graph/inferred_only.ttl',format='turtle')
    closure.serialize(ROOT/'RDF_Knowledge_Graph/reasoned_combined.ttl',format='turtle')
    shape_graph=shapes()
    conforms, validation_graph, validation_text=validate(closure,shacl_graph=shape_graph,inference='none',advanced=False)
    validation_graph.serialize(ROOT/'Results/shacl_validation.ttl',format='turtle')
    write('Results/shacl_validation.txt',validation_text)
    assert conforms,validation_text
    assert len(abox)>=500 and len(classes)>=10 and len(obj)>=8
    # Regression checks target requirements and guard against false inferred-as-explicit evidence.
    assert len(set(abox.subjects(N.pIC50,None)))==len(bace)
    assert len(set(abox.subjects(N.measuredInAssay,None)))==len(activities)
    assert not list(abox.triples((None,N.supportedByPublication,None)))
    for left,right in schema.subject_objects(OWL.disjointWith):
        assert not (set(closure.subjects(RDF.type,left)) & set(closure.subjects(RDF.type,right)))
    summaries=queries(explicit,closure)
    evidence(explicit,closure)
    visualize(explicit,schema)
    stats={'team':'krr-42-neurolead','bace_records':len(bace),'chembl_activities':len(activities),'chembl_compounds':93,'assays':12,'publications':8,'classes':len(classes),'object_properties':len(obj),'datatype_properties':len(data),'schema_triples':len(schema),'instance_triples':len(abox),'explicit_combined_triples':len(explicit),'inferred_triples_including_schema_closure':len(inferred),'reasoned_combined_triples':len(closure),'shacl_conforms':bool(conforms),'queries':len(summaries),'inference_examples':4,'python':sys.version.split()[0],'platform':platform.platform()}
    dump('Results/build_summary.json',stats)
    dump('Results/model_inventory.json',{'classes':classes,'object_properties':obj,'datatype_properties':{k:[v[0],str(v[1])] for k,v in data.items()}})
    print(json.dumps(stats,indent=2),flush=True)


def load_manifest():
    return json.loads((ROOT/'Dataset/download_manifest.json').read_text(encoding='utf-8'))


if __name__=='__main__':main()
