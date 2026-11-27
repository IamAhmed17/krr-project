# Data transformation and URI design

NeuroLead preserves two source populations: 1,513 MoleculeNet BACE records and a development subset of 100 ChEMBL BACE1 activity records involving 93 ChEMBL compounds, 12 assays and 8 documents. The target is CHEMBL4822, human beta-secretase 1. ChEMBL release metadata identifies ChEMBL_37. The subset is the first API page, not a representative or complete sample of the 27,804 target records reported during retrieval.

## Cleaning and transformation

1. Verify SHA-256 checksums against `Dataset/download_manifest.json` before building. Raw CSV/JSON bytes are preserved.
2. Read BACE with Python CSV parsing. Check unique `CID` record identifiers; preserve the original CSV row number (header is row 1). Retain molecular SMILES as a string; whitespace is trimmed. No chemical canonicalization or stereochemical identity reconciliation is claimed.
3. Parse numeric values through finite Decimal values. Omit null/blank values rather than substituting zero. Invalid nonblank decimals are written to `Results/cleaning_issues.csv`; zero such conversion errors were encountered in this snapshot. Nulls in raw data remain distinguishable from asserted numeric zeros.
4. For BACE, map `CID`, `Class`, `mol`, `pIC50`, `MW`, `AlogP`, `HBA`, `HBD`, and `PSA`. The original 595-column CSV is retained; most descriptors are intentionally not converted. Each compound has a separate measurement and molecular property profile. `Class=1` gives the source-defined `BACEActiveLabelCompound` class. It does not assert clinical efficacy or a drug approval status.
5. For ChEMBL, preserve molecule, activity, assay, target and document IDs. Join activity to molecule and assay using the source IDs; join assay to target and publication using the assay JSON. Archive the target and release metadata. All linked IDs in the selected activity page have their supporting records.
6. Molecular descriptors are source-specific. BACE `MW` and ChEMBL `full_mwt` become `molecularWeight`; `AlogP` / `alogp`, HBA, HBD and PSA are retained. Different descriptor definitions and salts may affect comparability. Profiles are never merged across sources.
7. Preserve standard endpoint, value, relation and units separately. Preserve activity/validity comments and potential duplicate flags when supplied. Set `ic50nM` only when the endpoint is IC50, units are nM, relation is exactly `=`, and value is positive. This is an eligible comparison field copied from the standard source value; no Ki, EC50, percent inhibition, censored IC50, or missing observation is silently converted to exact IC50. BACE pIC50 is retained as provided and is not converted into a purported source IC50 observation.
8. Do not fabricate per-compound assay/publication links for BACE. Its dataset-level origin is known, but this CSV does not supply those per-row links. Q07 reports absence in this snapshot; under the open-world assumption it does not imply that supporting assays do not exist.
9. Do not assert `owl:sameAs` between BACE and ChEMBL compounds. Their populations may overlap chemically, but source identifiers alone do not establish equivalence.
10. Store schema and instances separately, then compute a local OWL RL closure. Import only `explicit_combined.ttl` into GraphDB, where OWL2 RL produces its own conclusions. Do not import `inferred_only.ttl` as asserted evidence.

## URI design

The project uses `https://w3id.org/neurolead/schema#` for vocabulary terms and `https://w3id.org/neurolead/resource/` for instance identifiers. These are proposed project namespaces; no w3id registration or public dereferencing service is claimed or required for this local submission.

| Entity | URI suffix example | Identifier basis |
|---|---|---|
| BACE compound | compound/bace/BACE_1 | Original CSV CID |
| ChEMBL compound | compound/chembl/CHEMBL39451 | ChEMBL molecule ID |
| Measurement | measurement/chembl/35255 | ChEMBL activity ID |
| BACE measurement | measurement/bace/BACE_1 | One observation per BACE record |
| Property profile | profile/bace/BACE_1 | Source and compound record |
| Assay | assay/CHEMBL653504 | ChEMBL assay ID |
| Publication | publication/CHEMBL1149106 | ChEMBL document ID |
| Target | target/CHEMBL4822 | ChEMBL target ID |
| Organism | organism/9606 | Source taxon ID |
| Dataset | dataset/bace or dataset/chembl | Archived source population |

URIs remain stable across a rebuild of the archived snapshot and distinguish entity types. Ontology restrictions and property-chain lists use blank nodes, so byte-for-byte serialization order and blank-node labels can vary without changing graph meaning.

## Constraints and reasoning

The T-Box defines 17 meaningful classes, 11 object properties and 25 datatype properties. It uses subclass inheritance, subproperty inheritance, domain/range inference, OWL property chains, an existential restriction on measurement targets and disjoint compound/measurement classes. OWL restrictions describe logical knowledge under an open-world interpretation; they do not validate missing source fields. SHACL separately enforces minimum/maximum counts, classes, numeric datatypes and ranges under a validation view.

The A-Box contains 35,719 explicit instance triples; this count excludes the schema and any reasoner-generated axioms. The combined explicit schema and data contain 35,963 triples. Local OWL RL closure and GraphDB OWL2 RL have different incidental axiom/self-identity closures; all 15 application query result multisets nevertheless match after numeric lexical normalization.
