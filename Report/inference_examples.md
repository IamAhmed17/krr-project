# Verified symbolic inference examples

Only schema and explicit instances are imported into GraphDB. The inferred-only file is a local reasoning output and must not be imported as asserted data. Each conclusion below was checked absent before reasoning and present after reasoning. These are structural/provenance facts, not predictions of drug efficacy.

## Subclass inheritance

Explicit facts

```turtle
<https://w3id.org/neurolead/resource/compound/bace/BACE_1> rdf:type nl:BACEActiveLabelCompound .
```

Schema knowledge: BACEActiveLabelCompound subClassOf BACECompound; BACECompound subClassOf Compound

Inferred fact

```turtle
<https://w3id.org/neurolead/resource/compound/bace/BACE_1> rdf:type nl:Compound .
```

Before reasoning: absent. After reasoning: present.

## Subproperty inference

Explicit facts

```turtle
<https://w3id.org/neurolead/resource/measurement/chembl/35255> nl:measuredTarget <https://w3id.org/neurolead/resource/target/CHEMBL4822> .
```

Schema knowledge: measuredTarget subPropertyOf associatedWithTarget

Inferred fact

```turtle
<https://w3id.org/neurolead/resource/measurement/chembl/35255> nl:associatedWithTarget <https://w3id.org/neurolead/resource/target/CHEMBL4822> .
```

Before reasoning: absent. After reasoning: present.

## Publication provenance chain

Explicit facts

```turtle
<https://w3id.org/neurolead/resource/measurement/chembl/35255> nl:measuredInAssay <https://w3id.org/neurolead/resource/assay/CHEMBL653504> .
<https://w3id.org/neurolead/resource/assay/CHEMBL653504> nl:reportedIn <https://w3id.org/neurolead/resource/publication/CHEMBL1149106> .
```

Schema knowledge: supportedByPublication propertyChainAxiom (measuredInAssay reportedIn)

Inferred fact

```turtle
<https://w3id.org/neurolead/resource/measurement/chembl/35255> nl:supportedByPublication <https://w3id.org/neurolead/resource/publication/CHEMBL1149106> .
```

Before reasoning: absent. After reasoning: present.

## Compound target evidence chain

Explicit facts

```turtle
<https://w3id.org/neurolead/resource/compound/chembl/CHEMBL39451> nl:hasMeasurement <https://w3id.org/neurolead/resource/measurement/chembl/35255> .
<https://w3id.org/neurolead/resource/measurement/chembl/35255> nl:measuredInAssay <https://w3id.org/neurolead/resource/assay/CHEMBL653504> .
<https://w3id.org/neurolead/resource/assay/CHEMBL653504> nl:hasTarget <https://w3id.org/neurolead/resource/target/CHEMBL4822> .
```

Schema knowledge: hasAssayEvidenceForTarget propertyChainAxiom (hasMeasurement measuredInAssay hasTarget)

Inferred fact

```turtle
<https://w3id.org/neurolead/resource/compound/chembl/CHEMBL39451> nl:hasAssayEvidenceForTarget <https://w3id.org/neurolead/resource/target/CHEMBL4822> .
```

Before reasoning: absent. After reasoning: present.

