# Property characteristics and reasoner audit

The characteristics panel contains logical axioms, not required checkboxes. The revised ontology adds only characteristics justified by the source-record model. Unchecked characteristics remain intentional. Class counts and property counts do not change: a characteristic adds a statement about an existing property, not a new property.

## Applied axioms

| Property | Characteristics | Modeling justification |
|---|---|---|
| measuredInAssay | Functional | An observation record is assigned to at most one assay record. |
| measuredTarget | Functional | An observation record has at most one source-assigned target entity. |
| hasPropertyProfile | Functional | Each source-specific compound record has at most one descriptor profile in this model. |
| hasMeasurement | Inverse functional, asymmetric, irreflexive | One observation record belongs to at most one compound record; the relation is directional and cannot link an entity to itself. A compound may still have many measurements. |
| pIC50 | Functional datatype property | One observation has at most one pIC50 value. |
| standardValue | Functional datatype property | One observation has at most one standard value. |
| ic50nM | Functional datatype property | One eligible observation has at most one exact IC50-in-nM value. |

The asymmetric and irreflexive declarations also follow from hasMeasurement's Compound/Measurement domain/range and the disjointness of those classes. Making them explicit documents the intended direction; they are not claimed to add independent scientific evidence. Source records with different conditions or replicate observations must be represented as separate Measurement individuals rather than several conflicting values on one observation.

## Characteristics intentionally not used

- hasMeasurement is not functional: a compound can have multiple observations.
- None of the scientific relationships is symmetric or reflexive: assay/target and compound/measurement links must not reverse or apply universally to self.
- None is transitive: following hasMeasurement twice does not describe the intended data model. The multi-step provenance relationships use explicit OWL property chains instead.
- fromDataset remains many-valued so that provenance can be extended. reportedIn and the general associatedWithTarget relation are not unnecessarily restricted to one value.
- supportedByPublication and hasAssayEvidenceForTarget are property-chain superproperties, hence non-simple in OWL 2 DL. Functional, inverse-functional, asymmetric and irreflexive restrictions are not placed on them. OWL 2 DL restricts these uses to simple object properties.

## Important interpretation

Functional means **at most one** value, not exactly one. It does not require a field to be present; SHACL still checks required fields. OWL has no general unique-name assumption. With two assay names on a functional measuredInAssay property, the reasoner can infer that those assays are the same individual. An inconsistency arises when they are also explicitly different. Unequal numeric data values, such as decimal 7 and 8 on functional pIC50, cannot be reconciled in that way.

## Actual HermiT tests

Source/audit_properties.py runs the installed HermiT 1.4.3.456 plugin through a small Java helper. Source/HermitAudit.java loads each ontology, checks the OWL 2 DL profile, and invokes isConsistent. No inconsistent fixture is imported into the scientific GraphDB repository.

| Case | Expected | Actual verified result |
|---|---|---|
| Full revised graph | Consistent | Consistent; publication property-chain conclusion entailed |
| Valid one-assay control | Consistent | Consistent |
| Two named assays, no difference assertion | Consistent | Consistent; AssayA sameAs AssayB inferred |
| Two explicitly different assays on one observation | Inconsistent | Inconsistent |
| Two unequal pIC50 values on one observation | Inconsistent | Inconsistent |
| Two explicitly different compound owners of one observation | Inconsistent | Inconsistent |
| Self hasMeasurement link | Inconsistent | Inconsistent; irreflexivity and disjoint typing are violated |

The synthetic cases are stored under Ontology/Reasoner_Tests. The full case results and actual console output are in Results/Reasoner/summary.json and its individual .txt files. These results are genuine command-line HermiT execution, not screenshots of a ProtÃ©gÃ© dialog. A returned CONSISTENT: false is the expected detection of an inconsistent test, not a software crash.

The profile check also found an undeclared dct:title annotation property; its explicit declaration was added. The revision therefore adds nine characteristic assertions and one annotation declaration: the schema grows from 234 to 244 triples, and the combined graph from 35,953 to 35,963. The 35,719 instance triples are unchanged. Ontology version 1.1 identifies this audit. Existing screenshots of the earlier import and unchecked characteristics remain historical observations, not evidence of the new settings.

For a manual consistency demonstration, open a separate file from `Ontology/Reasoner_Tests` in Protégé and start HermiT. Close the test before returning to the production ontology.

Reference: W3C OWL 2 Structural Specification, object/data property axioms and global restrictions on simple properties: https://www.w3.org/TR/owl2-syntax/ .
