# NeuroLead: KRR Project

NeuroLead is a research application for exploring BACE1 compound evidence. It combines an ontology, an RDF knowledge graph, SPARQL queries, multi-hop reasoning, and an LLM that explains retrieved evidence.

Team: **krr-42-neurolead**, Section **AI-C**

| Member | Roll number | GitHub |
| --- | --- | --- |
| Muhammad Ahmed | 24i-2536 | IamAhmed17 |
| Muzzammil Yasin | 24i-0115 | muzzammilyasin |

Repository: https://github.com/IamAhmed17/krr-project

Hosted application: https://neurolead-topaz.vercel.app

Final report: [Consolidated project report](Report/NeuroLead_Consolidated_Project_Report.pdf)

Demonstration video (2:35): [Watch on Google Drive](https://drive.google.com/file/d/1lgbq8xX-hQlMTyV4potsFrsW7wsll4GG/view?usp=sharing)

Implementation snapshot: [`b08c806`](https://github.com/IamAhmed17/krr-project/commit/b08c806), including the five broader competency questions. The report and saved comparison results were updated on 29 November 2026.

## 1. What the project does

The project helps researchers filter compound records by experimental activity and molecular properties, trace supporting assays and publications, and identify missing or differing evidence. Its scope is BACE1 research data. It does not establish that a compound is safe, effective, or suitable for treating a patient.

The two data sources are:

- **MoleculeNet BACE:** 1,513 compound records, including molecular properties and activity information.
- **ChEMBL:** an archived subset containing 100 observations, 93 compounds, 12 assays, and 8 publications associated with human BACE1. This is not the full ChEMBL database.

The two sources keep separate compound identities. The implementation does not assume that similarly named records from different sources represent the same molecule.

## 2. Run the application on Windows

Use **Python 3.13**, which is the version used for the tested implementation and Vercel configuration. In PowerShell, choose the parent directory where you want the project, then run:

```powershell
git clone https://github.com/IamAhmed17/krr-project.git
cd krr-project
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-iteration2.txt
```

### Chat using your own OpenRouter key

```powershell
.\Source\configure_openrouter.ps1
.\Source\start_iteration2.ps1 -ExternalModel
```

The configuration script asks for your key with hidden input. It creates a local `config.toml` and stores the key using Windows user-bound encryption under `.runtime/credentials`. These files are excluded from Git. Each person must configure their own key on their own computer.

Open **http://127.0.0.1:8000** and leave the application terminal running. Stop it with **Ctrl+C** when finished.

The setup script defaults to `nvidia/nemotron-3.5-super-vl:free`. Model availability and free-tier quotas can change. To select a different available model, supply its OpenRouter identifier:

```powershell
.\Source\configure_openrouter.ps1 -Model "provider/model-id"
```

For models whose identifiers end in `:free`, the application enforces zero-price routing. Provider errors are shown rather than replaced with fabricated model answers.

### Explore the graph without an LLM

After installing the dependencies, run:

```powershell
.\.venv\Scripts\python.exe -B -m uvicorn App.main:app --host 127.0.0.1 --port 8000
```

The ontology browser, graph explorer, query lab, reasoning paths, and saved evaluation results work without a model. Generated chat explanations require a configured and available LLM.

### Optional local model

Model weights and the inference runtime are not stored in the repository. To download the local Qwen model and verified Windows runtime, run:

```powershell
.\.venv\Scripts\python.exe -B Source/setup_local_llm.py
.\Source\start_iteration2.ps1 -LocalModel
```

This needs an initial internet download and several gigabytes of storage. The launcher runs the model locally on port 8091 and the application on port 8000. Subsequent local generation does not require an API key. The `--small` setup option selects the smaller supported model.

## 3. Understand the ontology and knowledge graph

The ontology defines the vocabulary and logical relationships. It contains **17 classes, 11 object properties, and 25 datatype properties**. Classes describe things such as compounds, measurements, assays, targets, organisms, datasets, publications, and molecular-property profiles.

Object properties connect resources. Datatype properties hold values such as molecular weight, assay type, endpoint, measurement value, units, publication year, and source identifiers.

An RDF triple is a **subject–predicate–object** statement. For example, a compound can have a measurement, that measurement can belong to an assay, and the assay can be reported in a publication. The transformation code creates resource identifiers, converts source fields into typed values, and writes these relationships to Turtle files.

| File | Purpose |
| --- | --- |
| `Ontology/neurolead.owl` | Ontology for inspection in Protégé. |
| `Ontology/neurolead.ttl` | The ontology in Turtle syntax, also used by the application. |
| `Ontology/shapes.ttl` | SHACL shapes for validating the data structure. |
| `RDF_Knowledge_Graph/instances.ttl` | Statements about the imported records. |
| `RDF_Knowledge_Graph/explicit_combined.ttl` | The ontology and explicit instance statements: 35,963 triples. |
| `RDF_Knowledge_Graph/inferred_only.ttl` | Additional statements produced by the local OWL RL closure. |
| `RDF_Knowledge_Graph/reasoned_combined.ttl` | Explicit statements together with the precomputed reasoning closure. |

The application reads the supplied RDF files using RDFLib. GraphDB is optional for running the application. Inference includes class membership through subclass relationships, broader relationships through subproperties, and supported property-chain conclusions. These are logical consequences of the supplied ontology and evidence, not new experimental findings.

Open **Ontology** in the website to browse the same schema inspected in Protégé. Select a class to see its parents, applicable properties, and explicit or inferred membership counts. The object and data property tabs show domains, ranges, characteristics, and real data examples. **Rules & constraints** explains the declared inference chains, subproperty relationship, and class constraints. The page is read only; the Turtle and OWL download links provide the original schema files.

Property characteristics and consistency checks are documented in `Report/property_characteristics.md`. The files in `Ontology/Reasoner_Tests` are isolated synthetic examples, including deliberately inconsistent cases. Their saved HermiT outputs are in `Results/Reasoner`. They must remain separate from the scientific graph.

## 4. What was completed in each iteration

**Iteration 1:** archived and checked the source data; designed the ontology; transformed records into RDF; added SHACL validation and OWL reasoning; implemented 15 competency queries; checked query results locally and in GraphDB; and prepared diagrams, reasoner examples, and the Iteration 1 report.

**Iteration 2 implementation:** added a FastAPI application with a browser interface, live retrieval, controlled question planning, multi-hop path tracing, LLM explanations with evidence citations, and a paired evaluation comparing answers with and without graph context. This repository includes the implementation and recorded results. The [consolidated report](Report/NeuroLead_Consolidated_Project_Report.pdf) covers both iterations and is the final submission report.

## 5. How a question is answered

1. The user asks a BACE1 research question.
2. The planner recognizes a supported operation, record identifier, follow-up, or numerical filter. It selects a query template or entity lookup; it does not execute SPARQL invented by the LLM.
3. The application runs the query against the graph at question time. Saved evaluation answers are not used as chat responses.
4. For supported evidence paths, relation-constrained breadth-first traversal follows explicit graph edges and retains intermediate resources. Schema-based inference proofs are shown separately.
5. Retrieved facts, relevant paths, and evidence identifiers are supplied to the LLM.
6. The interface displays the generated explanation alongside the query, results, and evidence. Citation checks flag invalid references, but they are not a complete guarantee of factual accuracy.

For example, this is a three-hop publication path:

```text
Compound -> Measurement -> Assay -> Publication
```

There are three relationship edges, so it is called three-hop reasoning. In the app, trace `CHEMBL39451` to inspect a verified example. A missing link means that the archived graph does not supply that evidence; it does not prove that the evidence does not exist elsewhere.

## 6. What to demonstrate to someone else

| Application view | What to show |
| --- | --- |
| Research chat | Choose LLM only or KG + RAG, ask a supported question, then inspect the answer and any retrieved evidence. |
| Graph explorer | Search for `CHEMBL39451`, inspect its properties, and follow its publication path. |
| Ontology | Browse the class hierarchy, object properties, data properties, and declared rules from the Protégé schema. |
| Query lab | Run one of Q01–Q15. Compare Q09 with inference disabled and enabled to demonstrate inferred compound membership. |
| Evaluation | Expand a recorded question to compare the actual LLM-only and graph-grounded answers and their rubric checks. |
| How to use | Follow the mode explanations, prepared comparison question, evidence workflow, and three-hop demonstration. |
| Project & sources | Explain the method, dataset scope, and research references. |

Both chat modes use the same configured model. LLM only receives no graph context; KG + RAG receives retrieved graph facts and paths. Ask the same question in both modes to compare them. The evidence inspector provides Evidence, SPARQL, and Context tabs, including on compact screens.

Useful chat examples:

- `Find compounds with pIC50 above 7 and MW under 400`
- `Trace publication evidence for CHEMBL39451`
- `Which observations lack assay provenance in the imported graph?`
- `Which pairs of exact positive IC50 observations for the same compound in the same assay have different values?`

The first question returns **101 matching records** for the supplied graph and supported default property constraints. The planner supports a defined set of domain operations; it is not an unrestricted question-answering system. Clinical questions and unknown identifiers are treated as evidence limitations.

CQ01, CQ02, CQ03, CQ12 and CQ15 now ask broader conceptual questions. Both modes can give a general explanation; KG + RAG additionally supplies an actual graph illustration. The existing SPARQL operations and default example thresholds are unchanged. General-concept checks are the same in both modes, while graph-example checks are reported separately. The saved 29 November experiment uses the revised wording: both modes passed the general-concept checks for those five questions. Under the published automatic rubric, LLM only passed 5/10 questions and KG + RAG passed 10/10, with graph evidence available for 0/10 and 10/10 answers respectively. These are rubric scores, not a guarantee that every sentence is scientifically correct. CQ15 did not pass the separate graph-illustration check; its response also calls the 60 excluded observations a cutoff, although 60 is a result count. The report retains these limitations and the original screenshot wording.

## 7. Tests, evaluation, and saved evidence

Run the tests from the project folder:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s Tests -v
```

The verified implementation has **30 passing tests**. They cover the original query results, changed thresholds, entity lookup, evidence paths, inference, negative controls, API validation, model-response checks, answer-mode context isolation, hosted evaluation restrictions, and ontology metadata and downloads. These tests do not require a live LLM.

With a working LLM configuration, run a new paired experiment using:

```powershell
.\.venv\Scripts\python.exe -B Source/evaluate_iteration2.py
```

This makes real model requests and writes new results under `Results/Iteration2`. It compares the same ten questions using the same model and generation settings, once without graph context and once with retrieved graph context.

| Result file | What it contains |
| --- | --- |
| `Results/Iteration2/evaluation.csv` | A compact comparison of the ten questions. |
| `Results/Iteration2/evaluation.json` | Actual answers, prompts, expected facts, scoring checks, model settings, and graph fingerprint. |
| `Results/Iteration2/explainability_examples.json` | Three recorded generated answers with retrieved evidence and paths. |
| `Results/Iteration2/reasoning_validation.json` | Independent path checks against Q03, Q04, Q05, and Q14, including a removed-edge negative control. |

In the included hosted-model experiment, the disclosed automatic fact-summary rubric scored **1/10 LLM-only** and **10/10 graph-grounded**. Most baseline failures were abstentions. These scores apply to that recorded model and snapshot; they are not a general accuracy claim or exhaustive human grading.

The Vercel version displays the recorded evaluation and allows downloads. New comparison runs are disabled there because the current runner uses local files and an in-process background thread. Run new comparisons on your own local installation.

## 8. Folder guide

| Folder | Contents |
| --- | --- |
| `App` | FastAPI routes, configuration, graph access, question planning, LLM calls, evaluation logic, and browser interface. |
| `Source` | Data download and transformation scripts, verification tools, model setup, and launchers. |
| `Dataset` | Archived source records and a checksum manifest. |
| `Ontology` | Schema, validation shapes, and isolated reasoner tests. |
| `RDF_Knowledge_Graph` | Explicit and reasoned RDF files. |
| `SPARQL_Queries` | Fifteen executable competency queries. |
| `GraphDB` | Repository configuration using OWL2-RL. |
| `Results` | Saved query outputs, data checks, inference checks, consistency-test evidence, and Iteration 2 evaluation results. |
| `Tests` | Automated implementation tests. |
| `Visualization` | Project diagrams, original screenshots, and [Iteration 2 screenshots](Visualization/screenshots/iteration2). |
| `Report` | Final consolidated report, competency mapping, transformation explanations, inference examples and references. The application requires `competency_questions.csv`. |

Within `App`, start with `main.py` for the API, `graph.py` for graph access and path tracing, `ontology.py` for the read-only schema catalogue, `retrieval.py` for question planning and retrieval, `llm.py` for generation and response checks, and `evaluation.py` for the paired experiment. The interface is in `App/static` and needs no separate Node build.

## 9. Optional Iteration 1 tools

To rebuild the graph and validation outputs from the archived data:

```powershell
.\.venv\Scripts\python.exe -B Source/build_iteration1.py
```

This regenerates the derived files; it is not needed just to run the app. The archived data is sufficient after Python dependencies are installed.

For GraphDB, create the repository from `GraphDB/neurolead-config.ttl`, select `neurolead-iteration1-owlrl`, and import **only `RDF_Knowledge_Graph/explicit_combined.ttl`** as Turtle into the default graph. Enable inferred results when running the supplied queries. Do not import the precomputed closure or synthetic negative-test ontologies into that repository.

To inspect the schema, open `Ontology/neurolead.owl` in Protégé. To reproduce the saved HermiT checks, use the installed Protégé/HermiT and Java paths with `Source/audit_properties.py`; its `--help` option lists the arguments. Protégé, GraphDB, and Java are separate local prerequisites for these optional checks.

## 10. Hosting and local configuration

Vercel uses `pyproject.toml` to find `App.main:app` and install the runtime dependencies. `.python-version` pins Python 3.13; `vercel.json` sets the function duration. The deployment uses the bundled RDF graph, so the original laptop and GraphDB do not need to stay running.

Hosted generation needs a server-side OpenRouter key. Set `NEUROLEAD_LLM_URL`, `NEUROLEAD_MODEL`, and the secret `NEUROLEAD_LLM_API_KEY` in Vercel. The key is never a browser setting and must not be added to source files.

API keys, local configuration, virtual environments, downloaded model weights, caches, temporary files and submission ZIPs are excluded from version control. Preserve the folder structure: the application resolves datasets, queries and evidence files relative to the project root. The shared repository retains the project commit history.
