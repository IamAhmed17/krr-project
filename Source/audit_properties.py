"""Generate isolated fixtures and run the installed HermiT reasoner on each.

Requires the existing Protégé and GraphDB Desktop Java runtimes. Does not change
the production data, repository, or any UI state. Cases contain synthetic test
individuals, clearly outside the scientific dataset.
"""
from pathlib import Path
import subprocess, json, os, argparse, shutil
from rdflib import Graph, Namespace, Literal, URIRef
from rdflib.namespace import RDF, OWL, XSD, DCTERMS
from decimal import Decimal
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
N=Namespace('https://w3id.org/neurolead/schema#')
T=Namespace('https://w3id.org/neurolead/test#')
parser=argparse.ArgumentParser(description='Run HermiT consistency and inference checks.')
parser.add_argument('--java',type=Path,help='Path to a Java 17 or newer executable')
parser.add_argument('--protege',type=Path,help='Protégé installation folder containing plugins and bundles')
args=parser.parse_args()
default_java=Path.home()/'AppData/Local/GraphDB Desktop/runtime/bin/java.exe'
JAVA=args.java or (default_java if default_java.is_file() else Path(shutil.which('java') or 'java'))
PROTEGE=args.protege or Path.home()/'Downloads/Protege-5.6.9-win/Protege-5.6.9'
if not (PROTEGE/'plugins/org.semanticweb.hermit-1.4.3.456.jar').is_file():
    parser.error('Use --protege to select a Protégé installation with HermiT 1.4.3.456.')
LIB=ROOT/'.runtime/hermit_libs';LIB.mkdir(parents=True,exist_ok=True)
for archive in [PROTEGE/'plugins/org.semanticweb.hermit-1.4.3.456.jar', PROTEGE/'bundles/owlapi-osgidistribution.jar']:
    with ZipFile(archive) as z:
        for n in z.namelist():
            if n.endswith('.jar'):(LIB/Path(n).name).write_bytes(z.read(n))
CP=os.pathsep.join(str(p) for p in [PROTEGE/'plugins/org.semanticweb.hermit-1.4.3.456.jar',PROTEGE/'bundles/*',LIB/'*'])
OUT=ROOT/'Results/Reasoner';OUT.mkdir(parents=True,exist_ok=True)
TESTS=ROOT/'Ontology/Reasoner_Tests';TESTS.mkdir(parents=True,exist_ok=True)
schema=Graph().parse(ROOT/'Ontology/neurolead.ttl')
def base(name):
    g=Graph()
    for p,ns in schema.namespaces():g.bind(p,ns)
    g.bind('test',T)
    for s,p,o in schema:
        if s!=URIRef('https://w3id.org/neurolead/schema'):g.add((s,p,o))
    iri=URIRef('https://w3id.org/neurolead/tests/'+name)
    g.add((iri,RDF.type,OWL.Ontology))
    g.add((iri,DCTERMS.title,Literal('Synthetic reasoner test: '+name)))
    return g

cases=[]
def fixture(name,extras,expected,explanation):
    g=base(name)
    for t in extras:g.add(t)
    p=TESTS/(name+'.owl');g.serialize(p,format='xml')
    cases.append((name,p,expected,explanation))

common=[(T.Observation,RDF.type,N.IC50Measurement),(T.Observation,N.measuredTarget,T.TargetA),(T.TargetA,RDF.type,N.ProteinTarget)]
fixture('valid_control',common+[(T.Observation,N.measuredInAssay,T.AssayA)],True,'One assay per observation is consistent.')
two=[(T.Observation,N.measuredInAssay,T.AssayA),(T.Observation,N.measuredInAssay,T.AssayB)]
fixture('functional_equality',common+two,True,'Two named assay values need not be different; functionality entails AssayA sameAs AssayB.')
fixture('wrong_two_distinct_assays',common+two+[(T.AssayA,OWL.differentFrom,T.AssayB)],False,'Functional measuredInAssay cannot have two explicitly different fillers.')
fixture('wrong_two_pic50_values',common+[(T.Observation,N.pIC50,Literal(Decimal('7'),datatype=XSD.decimal)),(T.Observation,N.pIC50,Literal(Decimal('8'),datatype=XSD.decimal))],False,'Functional pIC50 cannot have two unequal decimal values on one observation.')
fixture('wrong_shared_observation',common+[(T.CompoundA,N.hasMeasurement,T.Observation),(T.CompoundB,N.hasMeasurement,T.Observation),(T.CompoundA,OWL.differentFrom,T.CompoundB)],False,'Inverse-functional hasMeasurement cannot assign one observation to two explicitly different compound records.')
fixture('wrong_self_measurement',[(T.CompoundA,N.hasMeasurement,T.CompoundA)],False,'Self-link violates irreflexivity and also causes disjoint Compound/Measurement typing.')
cases.insert(0,('production_graph',ROOT/'RDF_Knowledge_Graph/explicit_combined.ttl',True,'Full revised schema and all archived instance records.'))

results=[]
for name,p,expected,explanation in cases:
    command=[str(JAVA),'-Xmx2g','-Dlogback.configurationFile='+str(ROOT/'Source/hermit-logback.xml'),'--class-path',CP,str(ROOT/'Source/HermitAudit.java'),str(p)]
    print('Running HermiT:',name,flush=True)
    result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
    log='HermiT 1.4.3.456 (installed Protégé plugin)\n'+result.stdout+'\nSTDERR\n'+result.stderr
    (OUT/(name+'.txt')).write_text(log,encoding='utf-8')
    if result.returncode:raise RuntimeError(name+' failed to execute; see '+str(OUT/(name+'.txt'))+'\n'+log[-2500:])
    consistent='CONSISTENT: true' in result.stdout
    assert 'OWL2_DL: true' in result.stdout,log
    assert 'CONSISTENT:' in result.stdout and consistent==expected,log
    if name=='functional_equality':assert 'ASSAYS_SAME_INFERRED: true' in result.stdout,log
    if name=='production_graph':assert 'PUBLICATION_CHAIN_ENTAILED: true' in result.stdout,log
    results.append({'case':name,'file':p.relative_to(ROOT).as_posix(),'expected_consistent':expected,'actual_consistent':consistent,'owl2_dl':True,'passed':True,'explanation':explanation,'log':(OUT/(name+'.txt')).relative_to(ROOT).as_posix()})
    print(result.stdout.strip(),flush=True)
(OUT/'summary.json').write_text(json.dumps({'reasoner':'HermiT 1.4.3.456','execution':'Installed Java reasoner, command line; no GUI screenshot claimed','cases':results},indent=2),encoding='utf-8')
print('All HermiT reasoner cases passed.',flush=True)
