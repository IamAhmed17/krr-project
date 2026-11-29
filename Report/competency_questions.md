# Competency questions and knowledge graph mapping

Each CQ has an executable query and saved CSV and SPARQL JSON results. The local default is the OWL RL closure; GraphDB uses its OWL2 RL ruleset. Questions about missing facts refer only to the imported snapshot. CQ01, CQ02, CQ03, CQ12 and CQ15 now ask for a general concept explanation; the existing queries provide separately assessed graph illustrations. The other ten questions are unchanged.

## CQ01

What is a biological target, and what does it mean that BACE1 is a human protein target?

- Category: Concept explanation; Target and organism
- Model/path: ProteinTarget > Target; inOrganism > Organism
- Rule/schema: None
- Executable query: SPARQL_Queries/Q01.rq
- Graph illustration scope: Q01 illustrates the explanation with the target and organism represented in the archive.

## CQ02

How can potency and molecular properties help researchers shortlist BACE1 compounds for further investigation?

- Category: Concept explanation; Filtering; Graph illustration
- Model/path: BACECompound; hasMeasurement/pIC50; hasPropertyProfile and descriptors
- Rule/schema: BACECompound subclass inference
- Executable query: SPARQL_Queries/Q02.rq
- Graph illustration scope: Q02 is an illustration using project defaults: pIC50 >= 6, MW <= 500, ALogP <= 5, HBA <= 10 and HBD <= 5. The question itself does not prescribe these limits.

## CQ03

Why should a compound's activity measurements be traced to its assay and publication before it is shortlisted?

- Category: Concept explanation; Multi-hop; Provenance
- Model/path: Compound > hasMeasurement > IC50Measurement > measuredInAssay > Assay > reportedIn > Publication
- Rule/schema: Compound superclass typing
- Executable query: SPARQL_Queries/Q03.rq
- Graph illustration scope: Q03 illustrates provenance using exact IC50 <= 1000 nM observations. This is the query default, not a limit specified by the broader question.

## CQ04

Which compounds have an observation for an assay targeting a human protein?

- Category: Multi-hop; Property path
- Model/path: Compound > hasMeasurement > measuredInAssay > hasTarget > inOrganism > Organism
- Rule/schema: None
- Executable query: SPARQL_Queries/Q04.rq

## CQ05

Which publications support each ChEMBL observation through inferred assay provenance?

- Category: Multi-hop; Inference
- Model/path: Measurement > supportedByPublication > Publication
- Rule/schema: OWL chain: measuredInAssay o reportedIn
- Executable query: SPARQL_Queries/Q05.rq

## CQ06

How many observations exist per endpoint and source?

- Category: Aggregation
- Model/path: Measurement; endpoint; fromDataset
- Rule/schema: Measurement superclass typing
- Executable query: SPARQL_Queries/Q06.rq

## CQ07

Which observations lack assay provenance in the imported graph?

- Category: Missing evidence; KG-specific
- Model/path: Measurement; measuredInAssay; fromDataset
- Rule/schema: Measurement superclass typing; scoped absence
- Executable query: SPARQL_Queries/Q07.rq

## CQ08

Which source datasets can be reached from compound BACE_1 through measurements or property profiles?

- Category: Property path
- Model/path: (hasMeasurement|hasPropertyProfile)/fromDataset
- Rule/schema: None
- Executable query: SPARQL_Queries/Q08.rq

## CQ09

How many BACE source records are recognized as general compounds only after reasoning?

- Category: Inference; Aggregation
- Model/path: BACEActiveLabelCompound > BACECompound > Compound
- Rule/schema: rdfs:subClassOf
- Executable query: SPARQL_Queries/Q09.rq

## CQ10

Which targets are associated with measurements through the broader inferred relationship?

- Category: Inference
- Model/path: Measurement > associatedWithTarget > Target
- Rule/schema: measuredTarget rdfs:subPropertyOf associatedWithTarget
- Executable query: SPARQL_Queries/Q10.rq

## CQ11

How many distinct compounds and observations are linked to each assay?

- Category: Aggregation; Multi-hop
- Model/path: Compound > hasMeasurement > measuredInAssay > Assay
- Rule/schema: None
- Executable query: SPARQL_Queries/Q11.rq

## CQ12

How should researchers interpret different IC50 values reported for the same compound in the same assay?

- Category: Concept explanation; Filtering; Evidence audit
- Model/path: Compound > two measurements; same measuredInAssay; ic50nM
- Rule/schema: None; different values flag evidence for review, not a proven contradiction
- Executable query: SPARQL_Queries/Q12.rq
- Graph illustration scope: Q12 supplies actual pairs of different exact positive IC50 observations for the same compound and assay.

## CQ13

How do BACE source class labels distribute above and below an illustrative pIC50 cutoff of 6?

- Category: Aggregation; Filtering
- Model/path: sourceClass; hasMeasurement/pIC50
- Rule/schema: None; cutoff is project-defined
- Executable query: SPARQL_Queries/Q13.rq

## CQ14

Which compounds link to publications dated 2004 or earlier through measurement and assay evidence?

- Category: Multi-hop; Property path
- Model/path: Compound > hasMeasurement > measuredInAssay > reportedIn > Publication > year
- Rule/schema: None
- Executable query: SPARQL_Queries/Q14.rq

## CQ15

Why should IC50, Ki and percentage inhibition results not be treated as interchangeable measurements?

- Category: Concept explanation; Missing evidence; OPTIONAL
- Model/path: Measurement; endpoint; standardValue; standardRelation; standardUnits; activityComment
- Rule/schema: Measurement superclass typing; scoped absence
- Executable query: SPARQL_Queries/Q15.rq
- Graph illustration scope: Q15 illustrates the distinction with archived observations that do not qualify as exact positive IC50 in nM.

