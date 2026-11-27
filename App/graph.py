"""Read-only graph access, bounded relation-path traversal and explicit proofs."""
from collections import deque
from pathlib import Path
from threading import RLock
import hashlib
import httpx
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, OWL
from .config import ROOT, Settings

N = Namespace('https://w3id.org/neurolead/schema#')
E = Namespace('https://w3id.org/neurolead/resource/')


def short(value):
    return str(value).rsplit('#', 1)[-1].rsplit('/', 1)[-1]


class KnowledgeGraph:
    def __init__(self, settings=None):
        self.settings = settings or Settings.load()
        self.lock = RLock()
        self.explicit = Graph().parse(ROOT / 'RDF_Knowledge_Graph/explicit_combined.ttl')
        self.reasoned = Graph().parse(ROOT / 'RDF_Knowledge_Graph/reasoned_combined.ttl')
        self.schema = Graph().parse(ROOT / 'Ontology/neurolead.ttl')
        self.entities = sorted({s for s in self.explicit.subjects() if isinstance(s, URIRef) and str(s).startswith(str(E))}, key=str)
        self.ids = {str(s).lower(): s for s in self.entities}
        self.by_short = {}
        for s in self.entities:
            self.by_short.setdefault(short(s).upper(), []).append(s)
        self.fingerprint = hashlib.sha256((ROOT / 'RDF_Knowledge_Graph/explicit_combined.ttl').read_bytes()).hexdigest()

    def label(self, node):
        if isinstance(node, Literal):
            return str(node)
        return str(next(self.explicit.objects(node, RDFS.label), short(node)))

    def node(self, uri):
        uri = URIRef(uri)
        tail = str(uri).removeprefix(str(E)).split('/')
        kind = tail[0] if str(uri).startswith(str(E)) else 'class'
        return {'id': str(uri), 'label': self.label(uri), 'short': short(uri), 'kind': kind,
                'types': sorted(short(x) for x in self.explicit.objects(uri, RDF.type))}

    def resolve(self, value, kind=None):
        candidate = URIRef(value)
        if str(candidate).startswith(str(N)) and any(self.schema.triples((candidate, None, None))):
            return candidate
        if value.lower() in self.ids:
            return self.ids[value.lower()]
        matches = self.by_short.get(value.upper().replace('BACE-', 'BACE_').replace('BACE ', 'BACE_'), [])
        if kind:
            matches = [s for s in matches if f'/{kind}/' in str(s)]
        return next(iter(sorted(matches, key=lambda s: (not ('/compound/' in str(s)), str(s)))), None)

    def search(self, text='', kind='', limit=30):
        tokens = text.lower().split()
        found = []
        for s in self.entities:
            node = self.node(s)
            if kind and node['kind'] != kind:
                continue
            if all(t in (str(s) + ' ' + node['label']).lower() for t in tokens):
                found.append(node)
                if len(found) == limit:
                    break
        return found

    def query(self, sparql, infer=True):
        if self.settings.graphdb_url:
            endpoint = self.settings.graphdb_url.rstrip('/') + '/repositories/' + self.settings.repository
            response = httpx.post(endpoint, data={'query': sparql, 'infer': str(infer).lower()}, headers={'Accept': 'application/sparql-results+json'}, timeout=90)
            response.raise_for_status()
            payload = response.json()
            return [{k: value['value'] for k, value in row.items()} for row in payload['results']['bindings']]
        with self.lock:
            result = (self.reasoned if infer else self.explicit).query(sparql)
            return [{str(key): str(value) for key, value in row.asdict().items()} for row in result]

    def edge(self, triple):
        s, p, o = triple
        return {'subject': str(s), 'predicate': str(p), 'object': str(o), 'label': short(p),
                'subject_label': self.label(s), 'object_label': self.label(o),
                'status': 'explicit' if triple in self.explicit else 'inferred',
                'literal': isinstance(o, Literal)}

    def path(self, triples):
        nodes = {}
        for s, _, o in triples:
            if isinstance(s, URIRef):
                nodes[str(s)] = self.node(s)
            if isinstance(o, URIRef):
                nodes[str(o)] = self.node(o)
        return {'nodes': list(nodes.values()), 'edges': [self.edge(t) for t in triples], 'hops': len(triples),
                'verified': all(t in self.explicit or t in self.schema for t in triples)}

    def walk(self, starts, relations, limit=10000):
        """Relation-constrained breadth-first traversal; retain every intermediate node.

        Only explicit graph edges are traversed. The depth is bounded by the plan;
        there is no link prediction or fabricated intermediate relationship.
        """
        queue = deque((s, []) for s in sorted(set(starts), key=str))
        paths = []
        while queue and len(paths) < limit:
            node, triples = queue.popleft()
            depth = len(triples)
            if depth == len(relations):
                paths.append(triples)
                continue
            predicate = relations[depth]
            for obj in sorted(self.explicit.objects(node, predicate), key=str):
                if isinstance(obj, URIRef):
                    queue.append((obj, triples + [(node, predicate, obj)]))
        return paths

    def proof(self, triple):
        s, p, o = triple
        if triple in self.explicit:
            return self.path([triple])
        if p == N.supportedByPublication:
            paths = self.walk([s], [N.measuredInAssay, N.reportedIn])
        elif p == N.hasAssayEvidenceForTarget:
            paths = self.walk([s], [N.hasMeasurement, N.measuredInAssay, N.hasTarget])
        elif p == N.associatedWithTarget and (s, N.measuredTarget, o) in self.explicit:
            return self.path([(s, N.measuredTarget, o), (N.measuredTarget, RDFS.subPropertyOf, N.associatedWithTarget)])
        elif p == RDF.type:
            for t in self.explicit.objects(s, RDF.type):
                queue = deque([(t, [(s, RDF.type, t)])])
                visited = set()
                while queue:
                    node, steps = queue.popleft()
                    if node == o:
                        return self.path(steps)
                    if node in visited:
                        continue
                    visited.add(node)
                    for parent in self.schema.objects(node, RDFS.subClassOf):
                        if isinstance(parent, URIRef):
                            queue.append((parent, steps + [(node, RDFS.subClassOf, parent)]))
            return None
        else:
            return None
        for path in paths:
            if path[-1][2] == o:
                return self.path(path)
        return None

    def detail(self, value):
        uri = self.resolve(value)
        if uri is None:
            return None
        data = self.node(uri)
        data['properties'] = [self.edge(t) for t in sorted(self.explicit.triples((uri, None, None)), key=lambda t: (str(t[1]), str(t[2]))) if isinstance(t[2], Literal)]
        for profile in self.explicit.objects(uri, N.hasPropertyProfile):
            data['properties'] += [self.edge(t) for t in sorted(self.explicit.triples((profile, None, None)), key=lambda t: str(t[1])) if isinstance(t[2], Literal) and t[1] != RDFS.label]
        data['relations'] = [self.edge(t) for t in sorted(self.explicit.triples((uri, None, None)), key=lambda t: (str(t[1]), str(t[2]))) if isinstance(t[2], URIRef)]
        suffix = str(uri).removeprefix(str(E))
        if '/bace/' in suffix:
            data['source'] = {'file': 'Dataset/raw/bace.csv', 'record': short(uri)}
            row = next(self.explicit.objects(uri, N.sourceRow), None)
            if row is not None:
                data['source']['csv_row'] = int(row)
        else:
            files = {'compound': 'chembl_bace1_molecules.json', 'profile': 'chembl_bace1_molecules.json',
                     'measurement': 'chembl_bace1_activities.json', 'assay': 'chembl_bace1_assays.json',
                     'publication': 'chembl_bace1_documents.json', 'target': 'chembl_bace1_target.json'}
            if data['kind'] in files:
                data['source'] = {'file': 'Dataset/raw/' + files[data['kind']], 'record': short(uri)}
        return data

    def neighborhood(self, value, depth=2, limit=45):
        uri = self.resolve(value)
        if uri is None:
            return None
        queue = deque([(uri, 0)])
        seen = {uri}
        triples = []
        while queue and len(seen) < limit:
            current, level = queue.popleft()
            if level >= depth:
                continue
            candidates = list(self.explicit.triples((current, None, None)))
            # Follow incoming links only at the selected root. Expanding a shared
            # Dataset node backwards would swamp a compound's evidence with
            # thousands of unrelated records from the same source.
            if current == uri:
                candidates += list(self.explicit.triples((None, None, current)))[:12]
            for triple in sorted(candidates, key=lambda t: tuple(map(str, t))):
                s, p, o = triple
                if not (str(p).startswith(str(N)) or (p == RDFS.subClassOf and self.node(uri)['kind'] == 'class')) or not isinstance(o, URIRef):
                    continue
                if triple not in triples:
                    triples.append(triple)
                other = o if s == current else s
                if other not in seen and len(seen) < limit:
                    seen.add(other)
                    queue.append((other, level + 1))
        triples = [t for t in triples if t[0] in seen and t[2] in seen]
        return self.path(triples)

    def stats(self):
        return {'explicit_triples': len(self.explicit), 'local_reasoned_triples': len(self.reasoned),
                'schema_triples': len(self.schema), 'classes': len(set(self.schema.subjects(RDF.type, OWL.Class))),
                'object_properties': len(set(self.schema.subjects(RDF.type, OWL.ObjectProperty))),
                'datatype_properties': len(set(self.schema.subjects(RDF.type, OWL.DatatypeProperty))),
                'compounds': len(set(self.reasoned.subjects(RDF.type, N.Compound))),
                'measurements': len(set(self.reasoned.subjects(RDF.type, N.Measurement))),
                'assays': len(set(self.reasoned.subjects(RDF.type, N.Assay))),
                'publications': len(set(self.reasoned.subjects(RDF.type, N.Publication))),
                'fingerprint': self.fingerprint, 'backend': 'GraphDB' if self.settings.graphdb_url else 'Local RDF',
                'namespace': str(N)}
