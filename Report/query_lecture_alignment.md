# Query alignment with the supplied SPARQL lecture

Reference: `SPARQL_KRR_Lecture (2) (2).pptx`, supplied by the team. Slide references below are physical positions in this 39-slide deck. The source deck has not been modified. Its checksum is recorded in Results/query_lecture_alignment.json.

All 15 submitted SELECT queries use query-language constructs covered by the lecture. Prefix names and biomedical classes/properties belong to NeuroLead's ontology; the lecture explicitly distinguishes query syntax from dataset vocabulary. The OWL/RDFS rules producing the queried inferred facts remain part of the separately required ontology/reasoning work. Slide 2 discusses querying inferred knowledge; this does not imply that the SPARQL lecture teaches every ontology axiom used in the project.

| Query | Features used | Lecture slides |
|---|---|---|
| Q01 | PREFIX, SELECT, WHERE, type shortcut a, shared-variable joins, ORDER BY | 3-5, 12 |
| Q02 | Basic patterns and joins, numeric FILTER, logical AND, ORDER BY DESC | 4-5, 7, 12, 25 |
| Q03 | Multi-hop joins, FILTER, OPTIONAL, ORDER BY | 5, 7, 9, 12, 25 |
| Q04 | DISTINCT, sequence property path /, equality FILTER, ORDER BY | 6-7, 12, 15, 32 |
| Q05 | Basic patterns over inferred data, OPTIONAL, ORDER BY | 2, 4, 9, 12 |
| Q06 | Type pattern, COUNT with AS, GROUP BY, ORDER BY | 4, 12-13, 26 |
| Q07 | Basic patterns, FILTER NOT EXISTS, ORDER BY | 4, 12, 16 |
| Q08 | DISTINCT, grouped alternative path and sequence (A\|B)/C, ORDER BY | 6, 12, 15, 32, 34 |
| Q09 | Type pattern over inferred data, COUNT(DISTINCT ...), AS | 2, 4, 6, 13 |
| Q10 | Inferred property pattern, COUNT(DISTINCT ...), GROUP BY, ORDER BY | 2, 4, 6, 12-13 |
| Q11 | Shared-variable joins, COUNT(DISTINCT ...), GROUP BY, ORDER BY DESC | 5-6, 12-13 |
| Q12 | Repeated basic patterns joined on compound and assay, > comparisons, logical AND, ORDER BY | 5, 7, 12 |
| Q13 | Sequence path, numeric comparison in BIND, COUNT with AS, GROUP BY, ORDER BY | 7, 11-13, 32 |
| Q14 | DISTINCT, sequence path, numeric FILTER, ORDER BY | 6-7, 12, 15, 32 |
| Q15 | Basic patterns, FILTER NOT EXISTS, OPTIONAL, ORDER BY | 4, 9, 12, 16 |

COUNT(DISTINCT ...) combines the DISTINCT behavior taught on slide 6 with COUNT taught on slide 13. BIND of a Boolean comparison uses the expression binding taught on slide 11 with the numeric comparison taught on slide 7. The compound path in Q08 combines the sequence and alternative operators explicitly listed on slide 15 and explained on slides 32 and 34. These are combinations of covered features, not additional operators.

## Execution evidence

Source/lecture_queries.py defines the query bodies and lecture mappings. Source/build_iteration1.py writes the query files and competency-question mapping. All 15 queries were executed locally and in GraphDB; the application results match after numeric normalization. Results/GraphDB/verification.json records the executed query checksums.

Q12 compares two exact positive IC50 observations for the same compound in the same assay. The ordered comparison avoids returning each pair twice. In this snapshot it returns the pair of 50 and 670 nM. The difference is evidence for review and does not by itself prove a source error.
