"""Independent data and requirement checks for the built submission."""
from pathlib import Path
import csv
import hashlib
import json
from decimal import Decimal
from rdflib import Graph, Namespace
from rdflib.namespace import RDF, OWL
from rdflib.compare import isomorphic
from pyshacl import validate

ROOT=Path(__file__).resolve().parents[1]
N=Namespace('https://w3id.org/neurolead/schema#')
E=Namespace('https://w3id.org/neurolead/resource/')
checks=[]

def check(name, condition):
    assert condition,name
    checks.append({'check':name,'passed':True})


for item in json.loads((ROOT/'Dataset/download_manifest.json').read_text()):
    check('Archived source checksum '+item['file'],hashlib.sha256((ROOT/'Dataset/raw'/item['file']).read_bytes()).hexdigest()==item['sha256'])
schema=Graph().parse(ROOT/'Ontology/neurolead.ttl')
xml=Graph().parse(ROOT/'Ontology/neurolead.owl',format='xml')
check('OWL RDF/XML and Turtle schema are isomorphic',isomorphic(schema,xml))
g=Graph().parse(ROOT/'RDF_Knowledge_Graph/instances.ttl')
check('At least 500 asserted instance triples',len(g)>=500)
check('At least 10 classes',len(set(schema.subjects(RDF.type,OWL.Class)))>=10)
check('At least 8 object properties',len(set(schema.subjects(RDF.type,OWL.ObjectProperty)))>=8)
with (ROOT/'Dataset/raw/bace.csv').open(newline='',encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
expected={r['CID'] for r in rows if Decimal(r['pIC50'])>=6 and Decimal(r['MW'])<=500 and Decimal(r['AlogP'])<=5 and Decimal(r['HBA'])<=10 and Decimal(r['HBD'])<=5}
q02=json.loads((ROOT/'Results/Local/Q02.json').read_text())
actual={r['compound']['value'].split('/')[-1] for r in q02['results']['bindings']}
check('SPARQL shortlist equals independent CSV filtering',actual==expected)
raw=json.loads((ROOT/'Dataset/raw/chembl_bace1_activities.json').read_text())['activities']
eligible={str(r['activity_id']) for r in raw if r.get('standard_type')=='IC50' and r.get('standard_units')=='nM' and r.get('standard_relation')=='=' and r.get('standard_value') is not None and Decimal(r['standard_value'])>0}
check('IC50 normalized fields match eligible exact nM source rows',{str(s).split('/')[-1] for s in g.subjects(N.ic50nM,None)}==eligible)
for resource,key in [('molecules','molecule_chembl_id'),('assays','assay_chembl_id'),('documents','document_chembl_id')]:
    records=json.loads((ROOT/f'Dataset/raw/chembl_bace1_{resource}.json').read_text())[resource]
    check('All ChEMBL '+resource+' references resolve',{r[key] for r in raw}.issubset({r[key] for r in records}))
inference=json.loads((ROOT/'Results/inference_checks.json').read_text())
check('Four independently verified local inference conclusions',len(inference)==4 and all(not r['before'] and r['after'] for r in inference))
remote=json.loads((ROOT/'Results/GraphDB/verification.json').read_text())
check('All 15 GraphDB queries match local results',len(remote['queries'])==15 and all(x['matches_local'] for x in remote['queries']))
check('Four GraphDB conclusions absent explicitly and present with inference',len(remote['inference_examples'])==4 and all(not r['graphdb_explicit'] and r['graphdb_inferred'] for r in remote['inference_examples']))
check('Imported explicit count matches schema plus ABox',remote['explicit_triples']==len(Graph().parse(ROOT/'RDF_Knowledge_Graph/explicit_combined.ttl')))
shapes=Graph().parse(ROOT/'Ontology/shapes.ttl')
# Negative control: a missing required target must be caught rather than silently passing.
small=Graph();m=E['measurement/bace/BACE_1'];t=E['target/CHEMBL4822'];ds=E['dataset/bace']
small.add((m,RDF.type,N.Measurement));small.add((t,RDF.type,N.Target));small.add((ds,RDF.type,N.Dataset))
for p in [N.measuredTarget,N.fromDataset,N.endpoint]:
    for o in g.objects(m,p):small.add((m,p,o))
check('SHACL valid minimal measurement passes',validate(small,shacl_graph=shapes)[0])
small.remove((m,N.measuredTarget,None))
check('SHACL detects a missing required measurement target',not validate(small,shacl_graph=shapes)[0])
(ROOT/'Results/submission_checks.json').write_text(json.dumps({'passed':True,'checks':checks},indent=2),encoding='utf-8')
print(f'All {len(checks)} submission checks passed.')
