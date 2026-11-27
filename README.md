# NeuroLead

A BACE1 research workspace with graph retrieval, multi-hop evidence paths, and a local LLM chat. Iteration 1 files remain in their original folders; the Iteration 2 app is in `App`.

## OpenRouter setup (primary option)

The configured application uses `nvidia/nemotron-3.5-super-vl:free` through OpenRouter. Model availability and upstream free-tier limits can change. Free-model requests enforce a zero-price routing limit; if no suitable provider is available the app reports the provider error and retains its graph evidence.

On Windows, configure or rotate your own key without displaying it:

```powershell
.\Source\configure_openrouter.ps1
.\Source\start_iteration2.ps1
```

The setup prompt hides input and stores the key using Windows user-bound encryption under `.runtime/credentials`. The actual configuration and credential file are ignored by Git. On other platforms, set the `OPENROUTER_API_KEY` environment variable and use the fields from `config.example.toml` with OpenRouter's base URL `https://openrouter.ai/api/v1`. API keys are not included in browser responses, prompts or evaluation outputs.

The already downloaded local Qwen model remains available as an explicit offline option:

```powershell
.\Source\start_iteration2.ps1 -LocalModel
```

Each evaluation run uses one fixed provider/model configuration. Switching model providers requires starting a new run. The recorded outputs identify the requested and served models, provider, generation settings and graph snapshot.

Team GitHub accounts: [IamAhmed17](https://github.com/IamAhmed17) and [muzzammilyasin](https://github.com/muzzammilyasin). Each member must contribute genuine work using their own account, as required by the Iteration 2 brief.

## Local model setup (offline option)

Prerequisites: Python 3.11+, an 8 GB or larger Windows laptop, and about 3 GB free storage for the local model and inference runtime. Internet is needed for dependency/model setup; local chat needs no API key afterward.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-iteration2.txt
.\.venv\Scripts\python.exe Source/setup_local_llm.py
.\Source\start_iteration2.ps1
```

Open **http://127.0.0.1:8000**. The launcher starts a hidden CPU model server on port 8091 and serves the FastAPI application on port 8000. Leave the application terminal running. The model download is verified against its pinned upstream checksum. For a smaller model, run setup with `--small` before launching.

The app provides:

- Research chat with live graph retrieval, generated explanations, citations and inspectable context.
- A graph explorer with record search, entity details and complete publication/target paths.
- All 15 original competency queries, including an inference on/off comparison.
- A paired 10-question evaluation with actual model outputs and a disclosed automatic scoring rubric.
- Method descriptions, implementation references and data-scope limitations.

Local retrieval uses the supplied Turtle files and does not require GraphDB to be running. To query GraphDB instead, copy `config.example.toml` to `config.toml` and set `graphdb_url` to your Workbench URL; import the matching explicit graph first. Entity details and proof verification still use the supplied graph, so both stores must contain the same snapshot.

For an existing OpenAI-compatible API or Ollama model, configure its URL, model and provider in `config.toml`, set any required key in the environment variable named by `api_key_env`, and launch with `-ExternalModel`. Never commit `config.toml` or API credentials. Ollama uses its server root URL, for example `http://127.0.0.1:11434`, with provider `ollama`; compatible chat APIs use the base URL ending in `/v1`.

```powershell
.\Source\start_iteration2.ps1 -ExternalModel
```

The planner supports the original CQs, recognized compound IDs, entity follow-ups, activity/property thresholds and publication-year filters. It uses a controlled domain vocabulary, not unrestricted text-to-SPARQL. Ask a question such as `Find compounds with pIC50 above 7 and MW under 400` or `Trace publication evidence for CHEMBL39451`. Unknown entities and unsupported clinical questions return an evidence limitation rather than invented graph facts.

## Tests and evaluation

With the local model running:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s Tests -v
.\.venv\Scripts\python.exe -B Source/evaluate_iteration2.py
```

The evaluation executes the same 10 original questions with and without graph context using the same model, temperature, seed and output budget. It saves both actual answers, prompts, expected graph facts, rubric checks, citations and settings under `Results/Iteration2`. CSV columns follow the Iteration 2 brief. Inspect the raw answers: automatic fact-summary checks are not exhaustive semantic grading or a guarantee against hallucinations.

Multi-hop validation compares independent relation-constrained traversal against the original Q03, Q04, Q05 and Q14 results and tests removal of a supporting edge. The explainability output includes at least three real generated answers with retrieved evidence. Research references and how they informed the implementation are in `App/references.json` and the application's Project & sources view. This implementation uses controlled relation planning; it does not claim to reproduce a trained RoG model.

The Iteration 2 report, team GitHub contribution/access requirements, and externally hosted recorded demonstration are separate submission tasks described in `KRR_Iteration_2_29_November.docx`. No report or submission archive is generated by the application.

---

# NeuroLead — Iteration 1

Knowledge-grounded reasoning for neurological drug discovery, using BACE1 compound evidence.

Team: krr-42-neurolead | Section: AI-C  
Muhammad Ahmed (24i-2536) and Muzzammil Yasin (24i-0115)

## Files

- `Dataset`: original BACE CSV, ChEMBL JSON records and source checksum manifest.
- `Ontology`: OWL and Turtle schema, SHACL shapes and separate synthetic reasoner tests.
- `RDF_Knowledge_Graph`: instances, combined explicit graph and local reasoning outputs.
- `SPARQL_Queries`: 15 executable queries, Q01–Q15.
- `Results`: query outputs, inference checks, SHACL validation and HermiT results.
- `Visualization`: knowledge graph diagrams and original project screenshots.
- `GraphDB`: OWL2-RL repository configuration.
- `Source`: data transformation, querying, validation and reasoner code.
- `Report`: final PDF, competency-question mapping, data transformation, inference examples and references.

The ontology has 17 classes, 11 object properties and 25 datatype properties. The combined explicit graph contains 35,963 triples, including 35,719 instance triples.

## Python setup and offline rebuild

Use Python 3.11 or newer. From the extracted submission folder on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Source/build_iteration1.py
```

On macOS or Linux, use `.venv/bin/python` in place of `.\venv\Scripts\python.exe`.

The build verifies source checksums, creates the ontology and RDF, computes OWL RL inference, validates SHACL, runs all 15 queries and generates graph visualizations. The archived data is sufficient for an offline rebuild after dependencies are installed. The final PDF is supplied separately and is not regenerated by the build.

## GraphDB import and queries

Install GraphDB and start its Workbench. Use the URL shown by your installation; the examples below use `http://localhost:7200`.

1. Create the repository by importing `GraphDB/neurolead-config.ttl` under Setup > Repositories. Its ID is `neurolead-iteration1-owlrl` and its ruleset is `owl2-rl`.
2. Select that repository and import **only** `RDF_Knowledge_Graph/explicit_combined.ttl` as Turtle into the default graph.
3. Open a query from `SPARQL_Queries` in the SPARQL editor and run it with inferred statements enabled. Saved results are under `Results/GraphDB`.

Alternatively, the verification script creates and imports into a fresh repository, then runs all queries:

```powershell
.\.venv\Scripts\python.exe Source/verify_graphdb.py --url http://localhost:7200
```

For an already imported repository, use:

```powershell
.\.venv\Scripts\python.exe Source/verify_graphdb.py --url http://localhost:7200 --verify-only
.\.venv\Scripts\python.exe Source/validate_submission.py
```

The script refuses to import into a nonempty repository. Do not import `inferred_only.ttl`, `reasoned_combined.ttl` or the synthetic `Reasoner_Tests` into the demonstration repository. Inference checks compare the same conclusion with inference disabled and enabled.

`Source/start_graphdb.ps1` is an optional Windows launcher for an installed GraphDB Desktop runtime. It defaults to port 7201 and stores local repository data under `.runtime/graphdb_property_audit`. When using it, pass `--url http://localhost:7201` to the verification script. Runtime database files and software installations are not part of the submission.

## Ontology and HermiT checks

Open `Ontology/neurolead.owl` in Protégé to inspect the classes, relationships and constraints. For isolated consistency tests, open one file from `Ontology/Reasoner_Tests` and run HermiT. The inconsistent test ontologies are deliberate negative cases; the production graph is consistent.

To reproduce all seven saved checks, use Protégé 5.6.9 with HermiT 1.4.3.456 and a Java 17 or newer runtime. Supply your installation paths:

```powershell
.\.venv\Scripts\python.exe Source/audit_properties.py --protege "path/to/Protege-5.6.9" --java "path/to/java.exe"
```

The helper extracts bundled reasoner dependencies into `.runtime/hermit_libs` and writes results under `Results/Reasoner`. It does not update the scientific GraphDB repository.

## Evidence and interpretation

`Report/competency_questions.csv` maps each question to graph entities, paths and rules. `Report/inference_examples.md` shows four explicit-facts → schema → inferred-fact proofs. The report explains the workflow, results and equal member contributions.

Activity thresholds are research filters. They do not establish clinical efficacy, safety or drug approval. BACE and ChEMBL identities remain separate, and missing links describe only this archived snapshot. Dataset attribution and licensing are in `Report/references.md`.
