# References and acknowledgements

## Data sources

1. DeepChem / MoleculeNet, BACE dataset. Documentation: https://deepchem.readthedocs.io/en/latest/api_reference/moleculenet.html#bace-dataset . Original CSV: https://deepchemdata.s3.us-west-1.amazonaws.com/datasets/bace.csv . Downloaded 9 November 2026; 1,513 source records. The original CSV is preserved in Dataset/raw.
2. Subramanian, Govindan, et al. (2016). Computational modeling of beta-secretase 1 (BACE-1) inhibitors using ligand based approaches. Journal of Chemical Information and Modeling, 56(10), 1936-1949. This is the BACE source reference identified by DeepChem. Per-row assay/publication attribution beyond the CSV is not inferred.
3. ChEMBL, EMBL-EBI. ChEMBL data is from https://www.ebi.ac.uk/chembl/ ; release ChEMBL_37, release date 1 May 2026 according to the archived API status response. Target CHEMBL4822, human Beta-secretase 1. First 100 activity records and all their referenced molecule, assay and document metadata downloaded 9 November 2026. Full request URLs, retrieval times and hashes appear in Dataset/download_manifest.json.
4. ChEMBL Data Web Services documentation: https://chembl.gitbook.io/chembl-interface-documentation/web-services/chembl-data-web-services . ChEMBL licensing acknowledgement: https://chembl.github.io/chembl-licensing/ . ChEMBL data is distributed under Creative Commons Attribution-ShareAlike 3.0 Unported: https://creativecommons.org/licenses/by-sa/3.0/ . ChEMBL source archives and the ChEMBL-derived data in this package retain that attribution and license. Changes made here are selection, RDF representation, numeric parsing, explicit eligibility fields, and schema-based inference. Underlying publications are identified in the archived document records; their full articles are not reproduced.
5. DeepChem code license: https://github.com/deepchem/deepchem/blob/master/LICENSE (MIT). This code license is not asserted to independently relicense the underlying BACE experimental data or publications. The BACE archive retains its original source attribution and is included for reproducibility of this academic submission.

## Representation and tools

6. W3C RDF 1.1 Concepts: https://www.w3.org/TR/rdf11-concepts/ . RDFS: https://www.w3.org/TR/rdf-schema/ . OWL 2 Profiles: https://www.w3.org/TR/owl2-profiles/ . SPARQL 1.1 Query: https://www.w3.org/TR/sparql11-query/ . SHACL: https://www.w3.org/TR/shacl/ .
7. ProtÃ©gÃ© Desktop 5.6.9: https://protege.stanford.edu/software/ . Used to inspect the authored ontology.
8. GraphDB Desktop 11.5.2, Ontotext: https://graphdb.ontotext.com/documentation/11.5/ . OWL2 RL ruleset and repository API used for independent execution and inference verification.
9. RDFLib 7.6.0: https://rdflib.readthedocs.io/ . OWL RL 7.6.2: https://owl-rl.readthedocs.io/ . pySHACL 0.40.2: https://github.com/RDFLib/pySHACL . Matplotlib: https://matplotlib.org/ . NetworkX: https://networkx.org/ . Requests: https://requests.readthedocs.io/ . ReportLab: https://www.reportlab.com/ . Exact graph dependency requirements are supplied in requirements.txt.
