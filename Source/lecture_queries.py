"""SPARQL queries using features taught in the supplied 39-slide lecture.

Slide numbers are physical slide positions in SPARQL_KRR_Lecture (2) (2).pptx.
Ontology vocabulary is project-specific; these references concern query syntax.
"""

LECTURE_SLIDES = {
    '01': [3, 4, 5, 12],
    '02': [4, 5, 7, 12, 25],
    '03': [5, 7, 9, 12, 25],
    '04': [6, 7, 12, 15, 32],
    '05': [2, 4, 9, 12],
    '06': [4, 12, 13, 26],
    '07': [4, 12, 16],
    '08': [6, 12, 15, 32, 34],
    '09': [2, 4, 6, 13],
    '10': [2, 4, 6, 12, 13],
    '11': [5, 6, 12, 13],
    '12': [5, 7, 12],
    '13': [7, 11, 12, 13, 32],
    '14': [6, 7, 12, 15, 32],
    '15': [4, 9, 12, 16],
}

QUERY_BODIES = {
    '01': '''SELECT ?target ?label ?organism
WHERE {
  ?target a nl:ProteinTarget .
  ?target rdfs:label ?label .
  ?target nl:inOrganism ?organismEntity .
  ?organismEntity rdfs:label ?organism .
}
ORDER BY ?target''',
    '02': '''SELECT ?compound ?pIC50 ?mw ?logP ?hba ?hbd
WHERE {
  ?compound a nl:BACECompound .
  ?compound nl:hasMeasurement ?measurement .
  ?measurement nl:pIC50 ?pIC50 .
  ?compound nl:hasPropertyProfile ?profile .
  ?profile nl:molecularWeight ?mw .
  ?profile nl:alogP ?logP .
  ?profile nl:hba ?hba .
  ?profile nl:hbd ?hbd .
  FILTER(?pIC50 >= 6 && ?mw <= 500 && ?logP <= 5 && ?hba <= 10 && ?hbd <= 5)
}
ORDER BY DESC(?pIC50) ?compound''',
    '03': '''SELECT ?compound ?measurement ?nM ?assay ?publication ?doi
WHERE {
  ?compound a nl:Compound .
  ?compound nl:hasMeasurement ?measurement .
  ?measurement nl:ic50nM ?nM .
  ?measurement nl:measuredInAssay ?assay .
  ?assay nl:reportedIn ?publication .
  OPTIONAL { ?publication nl:doi ?doi . }
  FILTER(?nM <= 1000)
}
ORDER BY ?nM ?compound''',
    '04': '''SELECT DISTINCT ?compound ?target ?organism
WHERE {
  ?compound nl:hasMeasurement/nl:measuredInAssay/nl:hasTarget ?target .
  ?target nl:inOrganism ?organism .
  FILTER(?organism = <https://w3id.org/neurolead/resource/organism/9606>)
}
ORDER BY ?compound''',
    '05': '''SELECT ?measurement ?publication ?year
WHERE {
  ?measurement nl:supportedByPublication ?publication .
  OPTIONAL { ?publication nl:year ?year . }
}
ORDER BY ?measurement ?publication''',
    '06': '''SELECT ?dataset ?endpoint (COUNT(?m) AS ?count)
WHERE {
  ?m a nl:Measurement .
  ?m nl:fromDataset ?dataset .
  ?m nl:endpoint ?endpoint .
}
GROUP BY ?dataset ?endpoint
ORDER BY ?dataset ?endpoint''',
    '07': '''SELECT ?measurement ?dataset
WHERE {
  ?measurement a nl:Measurement .
  ?measurement nl:fromDataset ?dataset .
  FILTER NOT EXISTS {
    ?measurement nl:measuredInAssay ?assay .
  }
}
ORDER BY ?measurement''',
    '08': '''SELECT DISTINCT ?dataset
WHERE {
  <https://w3id.org/neurolead/resource/compound/bace/BACE_1>
    (nl:hasMeasurement|nl:hasPropertyProfile)/nl:fromDataset ?dataset .
}
ORDER BY ?dataset''',
    '09': '''SELECT (COUNT(DISTINCT ?compound) AS ?count)
WHERE {
  ?compound a nl:Compound .
  ?compound nl:fromDataset <https://w3id.org/neurolead/resource/dataset/bace> .
}''',
    '10': '''SELECT ?target (COUNT(DISTINCT ?measurement) AS ?count)
WHERE {
  ?measurement nl:associatedWithTarget ?target .
}
GROUP BY ?target
ORDER BY ?target''',
    '11': '''SELECT ?assay (COUNT(DISTINCT ?compound) AS ?compounds)
              (COUNT(DISTINCT ?m) AS ?observations)
WHERE {
  ?compound nl:hasMeasurement ?m .
  ?m nl:measuredInAssay ?assay .
}
GROUP BY ?assay
ORDER BY DESC(?observations) ?assay''',
    '12': '''SELECT ?compound ?assay ?m1 ?m2 ?low ?high
WHERE {
  ?compound nl:hasMeasurement ?m1 .
  ?compound nl:hasMeasurement ?m2 .
  ?m1 nl:measuredInAssay ?assay .
  ?m1 nl:ic50nM ?low .
  ?m2 nl:measuredInAssay ?assay .
  ?m2 nl:ic50nM ?high .
  FILTER(?high > ?low && ?low > 0)
}
ORDER BY ?compound ?assay ?low ?high''',
    '13': '''SELECT ?sourceClass ?aboveCutoff (COUNT(?compound) AS ?count)
WHERE {
  ?compound nl:sourceClass ?sourceClass .
  ?compound nl:hasMeasurement/nl:pIC50 ?p .
  BIND(?p >= 6 AS ?aboveCutoff)
}
GROUP BY ?sourceClass ?aboveCutoff
ORDER BY ?sourceClass ?aboveCutoff''',
    '14': '''SELECT DISTINCT ?compound ?publication ?year
WHERE {
  ?compound nl:hasMeasurement/nl:measuredInAssay/nl:reportedIn ?publication .
  ?publication nl:year ?year .
  FILTER(?year <= 2004)
}
ORDER BY ?year ?compound ?publication''',
    '15': '''SELECT ?measurement ?endpoint ?value ?relation ?units ?comment
WHERE {
  ?measurement a nl:Measurement .
  ?measurement nl:fromDataset <https://w3id.org/neurolead/resource/dataset/chembl> .
  ?measurement nl:endpoint ?endpoint .
  FILTER NOT EXISTS { ?measurement nl:ic50nM ?nM . }
  OPTIONAL { ?measurement nl:standardValue ?value . }
  OPTIONAL { ?measurement nl:standardRelation ?relation . }
  OPTIONAL { ?measurement nl:standardUnits ?units . }
  OPTIONAL { ?measurement nl:activityComment ?comment . }
}
ORDER BY ?measurement''',
}
