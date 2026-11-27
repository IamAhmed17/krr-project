"""Create a dedicated repository, append explicit source triples, run all CQs.

Never clears or deletes repositories. Re-importing the same RDF is idempotent for
IRI triples, but ontology blank nodes may duplicate on repeat imports. By default
refuse to import into a nonempty repository; use --verify-only to run again.
"""
from pathlib import Path
import argparse
import csv
import json
import hashlib
from collections import Counter
import requests

ROOT=Path(__file__).resolve().parents[1]


def normalized(payload):
    # Canonicalize values rather than lexical forms (50 vs 50.0) for comparison.
    from decimal import Decimal
    numeric={'integer','decimal','double','float','long','int','nonNegativeInteger'}
    rows=[]
    for row in payload['results']['bindings']:
        result=[]
        for key in payload['head']['vars']:
            v=row.get(key)
            if v is None: result.append((key,None));continue
            value=v['value']
            dtype=v.get('datatype','').split('#')[-1]
            if dtype in numeric:value=Decimal(value).normalize()
            result.append((key,v['type'],value,v.get('xml:lang')))
        rows.append(tuple(result))
    return Counter(rows)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--url',default='http://localhost:7201')
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    base=args.url.rstrip('/'); repo='neurolead-iteration1-owlrl'; endpoint=base+'/repositories/'+repo
    session=requests.Session()
    def query(q,infer=True):
        r=session.post(endpoint,data={'query':q,'infer':str(infer).lower()},headers={'Accept':'application/sparql-results+json'},timeout=120)
        r.raise_for_status();return r.json()
    repos=session.get(base+'/rest/repositories',timeout=20);repos.raise_for_status()
    if repo not in {x['id'] for x in repos.json()}:
        with (ROOT/'GraphDB/neurolead-config.ttl').open('rb') as f:
            r=session.post(base+'/rest/repositories',files={'config':('neurolead-config.ttl',f,'text/turtle')},timeout=60)
            r.raise_for_status()
    config=session.get(base+'/rest/repositories/'+repo,timeout=20);config.raise_for_status()
    assert config.json()['params']['ruleset']['value']=='owl2-rl', 'GraphDB must use owl2-rl'
    countq='SELECT (COUNT(*) AS ?count) WHERE {?s ?p ?o}'
    before=query(countq,False)
    count=int(before['results']['bindings'][0]['count']['value'])
    if not args.verify_only:
        if count:raise RuntimeError('Repository is not empty; use --verify-only to avoid duplicate ontology blank nodes.')
        r=session.post(endpoint+'/statements',data=(ROOT/'RDF_Knowledge_Graph/explicit_combined.ttl').read_bytes(),headers={'Content-Type':'text/turtle'},timeout=180)
        r.raise_for_status()
    output=ROOT/'Results/GraphDB';output.mkdir(parents=True,exist_ok=True)
    summary=[]
    for p in sorted((ROOT/'SPARQL_Queries').glob('Q*.rq')):
        result=query(p.read_text())
        (output/(p.stem+'.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
        with (output/(p.stem+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
            fields=result['head']['vars'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
            w.writerows({k:row.get(k,{}).get('value','') for k in fields} for row in result['results']['bindings'])
        local=json.loads((ROOT/'Results/Local'/(p.stem+'.json')).read_text())
        equal=normalized(local)==normalized(result)
        summary.append({'query':p.stem,'rows':len(result['results']['bindings']),'matches_local':equal,'query_sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
        print(p.stem,len(result['results']['bindings']),'rows; matches local:',equal,flush=True)
        assert equal,p.stem+' differs from local result'
    checks=json.loads((ROOT/'Results/inference_checks.json').read_text())
    from rdflib import URIRef
    for check in checks:
        triple=' '.join(URIRef(n).n3() for n in check['triple'])
        ask='ASK { '+triple+' }'
        before=query(ask,False)['boolean'];after=query(ask,True)['boolean']
        assert not before and after,check['name']
        check['graphdb_explicit']=before;check['graphdb_inferred']=after
    stats={'url':base,'repository':repo,'ruleset':'owl2-rl','explicit_triples':int(query(countq,False)['results']['bindings'][0]['count']['value']),'visible_triples':int(query(countq,True)['results']['bindings'][0]['count']['value']),'queries':summary,'inference_examples':checks}
    (output/'verification.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
    print('GraphDB verification passed',json.dumps({k:v for k,v in stats.items() if k not in ['queries','inference_examples']}),flush=True)


if __name__=='__main__':main()
