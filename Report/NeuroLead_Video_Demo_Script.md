# NeuroLead Three Minute Video Script

Website: https://neurolead-topaz.vercel.app

**Speakers:** Muhammad Ahmed and Muzzammil Yasin

**Target length:** approximately 3 minutes, including clicks and short response waits.

**Speaking allocation:** Ahmed 90 seconds; Muzzammil 90 seconds.

Read only the quoted speech. The screen actions are instructions for the person controlling the browser.

## Before recording

- Open the website and confirm that the model shows **Connected**. Keep the question and answer readable.
- Have the question and the two record IDs below ready to copy and paste.
- For the graph section, use **Trace to publications** to show complete verified paths. The neighbourhood depth dropdown alone is an exploration setting.
- SPARQL is pronounced **“sparkle.”** RAG is retrieval-augmented generation: retrieving graph evidence before the model writes its answer.

**Question for both chat modes:**

```text
Which observations lack assay provenance in the imported graph?
```

**Two-hop starting record:** measurement `35255`

**Three-hop starting record:** compound `CHEMBL39451`

## 0:00–0:35 — Ahmed — Introduction and LLM only

**Screen actions**

1. Show **Research chat** and choose **LLM only**.
2. Paste the question above and press Send.
3. Keep the question, selected mode and completed answer visible.

**Ahmed says**

> Assalamualaikum. We are Muhammad Ahmed and Muzzammil Yasin, and our project is NeuroLead. It connects BACE1 compounds with measurements, assays and publications. First, I’ll choose LLM only and ask: “Which observations lack assay provenance in the imported graph?” In this mode, the model does not receive our dataset. Here, it responds that it does not know.

## 0:35–1:10 — Ahmed — KG plus RAG

**Screen actions**

1. Choose **KG + RAG** and send exactly the same question.
2. Point to **1,513 result rows** and **E1** below the response.
3. Open the evidence inspector. Briefly show **Evidence**, **SPARQL**, and **Context** as you name them.

**Ahmed says**

> Now I’ll ask the same question using KG plus RAG. The system retrieves facts from our graph before asking the same model to explain them. The answer identifies 1,513 observations without an assay link in our imported snapshot. That does not prove no assays exist. The Evidence, SPARQL and Context tabs show the supporting facts, the executed query and the context sent to the model.

## 1:10–1:55 — Muzzammil — Graph explorer and hops

**Screen actions**

1. Open **Graph explorer**. Search for `35255` and select the **measurement** record.
2. Below its details, click **Trace to publications**. Show the **2 hops** label and the measurement → assay → publication path.
3. Search for `CHEMBL39451` and select the **compound** row, not the profile row.
4. Click **Trace to publications** again. Show **3 hops** and the complete compound → measurement → assay → publication path.

**Muzzammil says**

> The graph explorer lets us inspect stored records and their relationships. A hop is one connecting edge. First, this measurement links to an assay, and the assay links to a publication. That is two hops. Now we start from the compound: compound, measurement, assay and publication. That makes three hops. A publication is the research paper associated with the assay. The application verifies each link and keeps intermediate records visible, so we can trace where the evidence comes from.

## 1:55–2:30 — Muzzammil — Query lab and inference

**Screen actions**

1. Open **Query lab** and select **Q09**.
2. Untick **Include inference**, click **Run query**, and point to the count **0**.
3. Tick **Include inference**, run it again, and point to **1,513**.
4. Keep the SPARQL code and result visible together.

**Muzzammil says**

> The project required at least eight SPARQL queries. We implemented fifteen, covering filtering, counting, multi-hop connections and inference. Here is Q09. With inference off, the general Compound count is zero. With inference on, it is 1,513. Our subclass rules allow BACE records to be recognized as general compounds, so this difference comes from logical reasoning rather than new experimental data.

## 2:30–2:50 — Ahmed — Evaluation

**Screen actions**

1. Open **Evaluation** and show the summary cards: **1/10** for LLM only and **10/10** for KG-grounded correctness.
2. Expand **CQ-02** to show the two actual answers and their checks.

**Ahmed says**

> Finally, we evaluated ten original competency questions using the same model and settings. LLM only passed one set of correctness checks, and KG-grounded passed ten. Expanding a row shows both actual answers and the correctness and evidence checks. Most baseline failures were honest abstentions.

## 2:50–3:00 — Muzzammil — Closing

**Screen:** Leave the expanded evaluation comparison visible.

**Muzzammil says**

> These results apply to our recorded experiment. The graph makes answers more traceable, but generated text still needs checking. Thank you.

## If the live response differs

Use what the screen actually shows. LLM-only is not guaranteed to fail every time. If it supplies an answer, Ahmed can replace the last introduction sentence with:

> The model has given an answer, but it has not been supplied with our graph evidence. We’ll now compare it with the grounded result.

If the model is unavailable, restore the connection before recording the chat section. Keep actual model responses and the real selected modes visible. Allow short pauses for results to finish loading; do not rush the spoken explanation to hit an exact timestamp.
