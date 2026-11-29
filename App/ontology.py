"""Expose the actual ontology as a read-only catalogue for the browser."""
from rdflib import BNode, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, OWL, DCTERMS, XSD
from .graph import short


CHARACTERISTICS = {
    OWL.FunctionalProperty: 'Functional',
    OWL.InverseFunctionalProperty: 'Inverse functional',
    OWL.TransitiveProperty: 'Transitive',
    OWL.SymmetricProperty: 'Symmetric',
    OWL.AsymmetricProperty: 'Asymmetric',
    OWL.ReflexiveProperty: 'Reflexive',
    OWL.IrreflexiveProperty: 'Irreflexive',
}


def describe_ontology(kg):
    schema = kg.schema

    def term(uri):
        name = short(uri)
        if str(uri).startswith(str(XSD)):
            name = 'xsd:' + name
        return {'id': str(uri), 'name': name,
                'label': str(next(schema.objects(uri, RDFS.label), name))}

    def terms(subject, predicate):
        return [term(x) for x in sorted(set(schema.objects(subject, predicate)), key=str)
                if isinstance(x, URIRef)]

    def base(uri):
        return {**term(uri), 'description': str(next(schema.objects(uri, RDFS.comment), ''))}

    def examples(uri, maximum=3):
        rows = []
        for subject, value in sorted(kg.explicit.subject_objects(uri), key=lambda row: tuple(map(str, row)))[:maximum]:
            rows.append({'subject': term(subject),
                         'value': str(value) if isinstance(value, Literal) else term(value)['name'],
                         'object_id': str(value) if isinstance(value, URIRef) else None,
                         'datatype': str(value.datatype) if isinstance(value, Literal) and value.datatype else None})
        return rows

    def property_row(uri, kind):
        return {**base(uri), 'kind': kind, 'domains': terms(uri, RDFS.domain),
                'ranges': terms(uri, RDFS.range), 'parent_properties': terms(uri, RDFS.subPropertyOf),
                'characteristics': [label for axiom, label in CHARACTERISTICS.items()
                                    if (uri, RDF.type, axiom) in schema],
                'chains': [[term(x) for x in Collection(schema, head)]
                           for head in schema.objects(uri, OWL.propertyChainAxiom)],
                'examples': examples(uri)}

    objects = [property_row(uri, 'object') for uri in sorted(set(schema.subjects(RDF.type, OWL.ObjectProperty)), key=str)]
    data = [property_row(uri, 'data') for uri in sorted(set(schema.subjects(RDF.type, OWL.DatatypeProperty)), key=str)]
    classes = []
    for uri in sorted(set(schema.subjects(RDF.type, OWL.Class)), key=str):
        ancestors, queue = {uri}, [uri]
        while queue:
            current = queue.pop()
            for parent in schema.objects(current, RDFS.subClassOf):
                if isinstance(parent, URIRef) and parent not in ancestors:
                    ancestors.add(parent)
                    queue.append(parent)
        restrictions = []
        for node in schema.objects(uri, RDFS.subClassOf):
            if not isinstance(node, BNode) or (node, RDF.type, OWL.Restriction) not in schema:
                continue
            prop = next(schema.objects(node, OWL.onProperty), None)
            for operator in [OWL.someValuesFrom, OWL.allValuesFrom, OWL.hasValue]:
                for value in schema.objects(node, operator):
                    restrictions.append({'property': term(prop), 'operator': short(operator),
                                         'value': term(value) if isinstance(value, URIRef) else {'name': str(value), 'id': None}})
        disjoint = set(schema.objects(uri, OWL.disjointWith)) | set(schema.subjects(OWL.disjointWith, uri))
        members = sorted(set(kg.reasoned.subjects(RDF.type, uri)), key=str)
        applicable = []
        for prop in objects + data:
            domains = [d for d in prop['domains'] if URIRef(d['id']) in ancestors]
            if domains:
                applicable.append({'property': {'id': prop['id'], 'name': prop['name']},
                                   'kind': prop['kind'], 'declared_on': domains,
                                   'inherited': all(d['id'] != str(uri) for d in domains)})
        classes.append({**base(uri), 'parents': terms(uri, RDFS.subClassOf),
                        'disjoint_with': [term(x) for x in sorted(disjoint, key=str)],
                        'restrictions': restrictions, 'properties': applicable,
                        'explicit_instances': len(set(kg.explicit.subjects(RDF.type, uri))),
                        'inferred_instances': len(members),
                        'examples': [kg.node(x) for x in members[:3]]})
    ontology = next(schema.subjects(RDF.type, OWL.Ontology), None)
    return {'title': str(next(schema.objects(ontology, DCTERMS.title), 'NeuroLead ontology')),
            'iri': str(ontology), 'version': str(next(schema.objects(ontology, OWL.versionInfo), '')),
            'source': 'Ontology/neurolead.ttl', 'read_only': True,
            'counts': {'classes': len(classes), 'object_properties': len(objects),
                       'data_properties': len(data), 'schema_triples': len(schema)},
            'classes': classes, 'object_properties': objects, 'data_properties': data}
