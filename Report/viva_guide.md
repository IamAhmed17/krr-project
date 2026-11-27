# NeuroLead viva and demonstration guide

Team krr-42-neurolead | AI-C | AI-3001

## Equal responsibility allocation

| Member | Roll number | Share | Topics to own and explain |
|---|---|---|---|
| Muhammad Ahmed | 24i-2536 | 50% | BACE/ChEMBL source selection within the approved scope, cleaning and transformation, stable URIs, T-Box/A-Box, class hierarchy, object/datatype properties, constraints and ProtÃ©gÃ© walkthrough |
| Muzzammil Yasin | 24i-0115 | 50% | Competency-question execution, SPARQL features and results, OWL RL inference proofs, GraphDB import and validation, evidence visualization and result interpretation |

Responsibilities are divided equally. Each member should be able to run and explain the assigned components during the viva.

## Five to eight minute demonstration

1. Ahmed: state the problem. Researchers need a shortlist with traceable activity and property evidence. Explain that the scope is BACE1 compound evidence, not proven treatment efficacy.
2. Ahmed: open `Ontology/neurolead.owl` in ProtÃ©gÃ©. Expand ChemicalEntity > Compound > BACECompound > BACEActiveLabelCompound and Compound > ChEMBLCompound. Expand Measurement to IC50Measurement and KiMeasurement. Explain the 17 classes and why the subclasses are meaningful.
3. Ahmed: show object properties and their domain/range. Select supportedByPublication to show the chain `(measuredInAssay reportedIn)`. Select Measurement to explain the existential target restriction. Show `Ontology/shapes.ttl` and distinguish OWL reasoning from SHACL validation.
4. Muzzammil: start GraphDB using `Source/start_graphdb.ps1`, or your GraphDB Desktop installation. Open http://localhost:7201 and select `neurolead-iteration1-owlrl`. When running a fresh installation, run the import script first (README instructions). Show the explicit triple count and OWL2 RL ruleset.
5. Muzzammil: run Q02. State the project-defined filters and the result of 484 BACE records. Show one result's raw source row and URI. This is a research shortlist under chosen filters.
6. Muzzammil: run Q03 or Q14. Trace compound > observation > assay > publication. Q03 returns 29 supporting observation rows, not necessarily 29 unique compounds.
7. Muzzammil: run Q05 with inference off then on. Expected 0 versus 100 rows. Run Q09: aggregate count changes from 0 to 1,513. Run Q10: no rows versus one target group counting 1,613 observations. Explain that each count query still returns one aggregate row even when the count is zero.
8. Together: present the four Explicit Facts > Schema Knowledge > Inferred Fact examples in `Report/inference_examples.md`. These facts were not loaded explicitly.
9. Muzzammil: run Q12. Its lecture-aligned FILTER compares two positive exact IC50 values in the same assay using `?high > ?low`; it does not apply a tenfold threshold. CHEMBL332260 has values of 50 and 670 nM in this snapshot, an observed 13.4-fold difference. Explain that differing measurements do not prove a source error or scientific contradiction; source conditions need review.
10. Ahmed: explain limitations. The ChEMBL first-page subset is small and nonrandom, BACE per-row assay links are absent, and cross-source compound identity has not been reconciled. LLM integration and modern KG reasoning are later milestones.

## Questions you should be able to answer

- What is the T-Box? The ontology's class/property hierarchy and logical axioms. What is the A-Box? Individual compound, observation, assay, publication, target, organism and dataset assertions.
- Why a KG? It makes typed evidence paths and provenance explicit and reusable, supports semantic inference, and lets queries distinguish missing evidence from supporting paths. A relational database could implement joins; the project's added value is a semantic model and executable reasoning, not an assertion that SQL cannot join tables.
- What is multi-hop? A query crosses several distinct relationships, such as a compound's measurement to its assay to the publication that reports it.
- What does pIC50 mean? A negative logarithmic activity measure. Larger pIC50 values indicate smaller IC50 values under the source's definition. It is not a probability or clinical outcome.
- Why separate endpoint, units and relation? `IC50 = 100 nM`, `IC50 > 100 nM`, Ki, EC50 and percent inhibition are different evidence and cannot be treated interchangeably.
- Why is OPTIONAL useful? It keeps an evidence row when optional metadata, such as DOI or comment, is absent.
- Why use a property path? It expresses connected traversal compactly; it does not automatically imply that a new direct triple is inferred.
- Why can GraphDB and local total closure counts differ? Reasoners expose different incidental axioms and self-identity triples. The relevant checks are the same explicit input, matching application answers and verified inference conclusions.
- Is missing evidence false? No. Q07/Q15 identify an absent field/path in the imported snapshot, not universal nonexistence.
- What prevents fake inference? Only explicit_combined.ttl is imported, then ASK checks confirm each conclusion is false with inference disabled and true with inference enabled.

## Personal preparation

Ahmed should rehearse the source-to-RDF transformation using BACE_1 and explain every URI component. Muzzammil should rehearse Q02, Q03, Q05, Q09, Q10 and Q12 and change one filter in a copy to show understanding. Both should read the report and the AI assistance acknowledgement before submission.

## Property-characteristic demonstration

Open the revised neurolead.owl and inspect Functional on measuredInAssay, measuredTarget and hasPropertyProfile. Inspect Inverse functional, Asymmetric and Irreflexive on hasMeasurement. It remains non-functional because compounds can have several observations. pIC50, standardValue and ic50nM are functional datatype properties.

The full graph passes HermiT consistency. To demonstrate a negative case manually, open Ontology/Reasoner_Tests/wrong_two_distinct_assays.owl, select HermiT and start the reasoner. The two assay values are explicitly different, making functional measuredInAssay inconsistent. In functional_equality.owl they are not stated different, so HermiT infers they are the same. The pIC50 test uses unequal decimal values. These are synthetic tests, not errors claimed in the research data. Full logs are already saved under Results/Reasoner. No new GUI screenshots were captured because the desktop helper failed to initialize.

Use http://localhost:7201 for the audited graph. The older port-7200 repository was retained after its disk-space guard rejected the update.
