# Competency questions and knowledge graph mapping

Each CQ has an executable query and saved CSV and SPARQL JSON results. The local default is the OWL RL closure; GraphDB uses its OWL2 RL ruleset. Questions about missing facts refer only to the imported snapshot.

## CQ01

Which biological target and organism are represented?

- Category: Basic
- Model/path: ProteinTarget > Target; inOrganism > Organism
- Rule/schema: None
- Executable query: SPARQL_Queries/Q01.rq

## CQ02

Which BACE compounds have pIC50 >= 6, MW <= 500, ALogP <= 5, HBA <= 10 and HBD <= 5?

- Category: Filtering; KG-specific
- Model/path: BACECompound; hasMeasurement/pIC50; hasPropertyProfile and descriptors
- Rule/schema: BACECompound subclass inference
- Executable query: SPARQL_Queries/Q02.rq

## CQ03

Which ChEMBL compounds have exact IC50 <= 1000 nM and which assays and publications support those observations?

- Category: Multi-hop; Filtering
- Model/path: Compound > hasMeasurement > IC50Measurement > measuredInAssay > Assay > reportedIn > Publication
- Rule/schema: Compound superclass typing
- Executable query: SPARQL_Queries/Q03.rq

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

Which pairs of exact positive IC50 observations for the same compound in the same assay have different values?

- Category: Filtering; Evidence audit
- Model/path: Compound > two measurements; same measuredInAssay; ic50nM
- Rule/schema: None; different values flag evidence for review, not a proven contradiction
- Executable query: SPARQL_Queries/Q12.rq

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

Which ChEMBL observations cannot be used as exact positive IC50 in nM, and what values or comments are available?

- Category: Missing evidence; OPTIONAL; KG-specific
- Model/path: Measurement; endpoint; standardValue; standardRelation; standardUnits; activityComment
- Rule/schema: Measurement superclass typing; scoped absence
- Executable query: SPARQL_Queries/Q15.rq

