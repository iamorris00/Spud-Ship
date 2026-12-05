# Spud & Ship: From Spud to P&A
### Detailed training program (v0.3 draft, 2 Dec 2026)

> A free, bilingual (ES/EN), visual course for petroleum engineers, geologists and petrophysicists who build oilfield tools with AI coding agents and need to know when the agent is wrong.
> Spirit: Datawhale easy-vibe. That means visual principles, little theory, real products and real user stories.

**What changed from v0.2**

| Change | Why |
|---|---|
| **Three teaching layers** (fundamentals, implementation, advanced); no vendor named in any lesson | The agent ecosystem changes faster than a course can be rewritten |
| **One-agent rule**; a second agent appears only for independent review | Multi-agent work is taught where it has measurable value, not because it is fashionable |
| **Four kinds of correctness** (code, engineering, statistical, AI) structure every checklist and tag every planted mistake | Deeper evaluation; the planted mistakes were skewed to two kinds |
| **Engineering acceptance criteria before model accuracy**, written in the spec of every lab | A model with good metrics can still be operationally unusable |
| **Running project: the Spud & Ship Digital Well Assistant.** Each lab adds one piece; lab 5.3 ships it | One integrated application is a stronger portfolio than 20 separate notebooks, and assembling it lab by lab keeps the scope at 20 labs |
| `volvecast` removed; the Assistant runs on Utah FORGE 16A(78)-32 first, the synthetic well later | FORGE is CC BY and already has logs, drilling data and daily reports; avoids the Volve licence question |
| **Optional discipline challenges** for reservoir, artificial lift, well testing, completions, uncertainty and economics | Thin coverage in v0.2; fixed without adding labs |

---

## 0. How the program is organized

**The map is the well. The spine is the craft.** Each module is one stage of the well's life, and each stage teaches one step of building with agents:

| # | Well stage | Craft step (software twin) | Labs |
|---|---|---|---|
| 0 | Induction (before you go on location) | **Setup**: agent, AGENTS.md, Git, first tool | 2 |
| 1 | Pre-spud: the well plan | **Spec**: what to build, constraints, acceptance test | 2 |
| 2 | Spud | **Tool up**: skills, MCP, first build on real data | 2 |
| 3 | Drilling | **Build**: small steps, a check at every "casing point" | 3 |
| 4 | Completion & formation evaluation | **Test & validate**: is what we built right? | 3 |
| 5 | Production | **Deploy & monitor**: run it for real, watch for drift | 3 |
| 6 | Intervention & integrity | **Debug & critique**: diagnose failures in the agent's logic | 3 |
| 7 | P&A | **Handover & retire**: document, evaluate, decommission a tool | 2 |
| | | **Total** | **20** |

Discipline (geology, drilling, petrophysics, production, integrity, regulatory) is a tag on each lab, not a third axis.

### Three teaching layers

| Layer | What it teaches | Where it lives | How it ages |
|---|---|---|---|
| **Fundamentals** | The agent loop, context, tools, permissions, planning, verification | Module 0 and the body of every lab. Vendor-neutral | Slowly |
| **Implementation** | How to do each fundamental in a specific agent | One setup page per agent in `agents/`, plus `AGENT_OPTIONS.md` (free and cheap options, dated). Lessons link to these and never name a product | Fast; re-checked before each cohort |
| **Advanced** | Hooks, subagents, multi-agent orchestration | 🟣 "Under the hood" only | Fast |

MCP and skills are **not** in the advanced layer. Lab 2.1 depends on them, and both are open, cross-tool standards, so they are taught as fundamentals ("tools").

Agent Logs (step 8) are recorded with one reference agent and labelled as such. The lab must be completable with any agent that reads AGENTS.md.

**The one-agent rule.** Every lab is done with one agent. A second agent is introduced only when parallelism or independent review gives a measurable benefit. In this course that is exactly one pattern: a **reviewer agent that did not see the build**, used in labs 4.3 and 6.3, where learners compare what the reviewer catches against what the builder missed.

### Three learner paths

- 🟢 **Field path:** vibe code a working tool, focus on the spec, the critique and the visuals. No theory is required.
- 🔵 **Engineer path:** also the notebook, metrics and validation. This is the default.
- 🟣 **Data-scientist path:** also the "Under the hood" appendix (math, statistics, MLOps depth, the advanced layer).

### Two languages

Lessons are written in English first and mirrored in Spanish. Visuals carry no baked-in text: all strings live in `i18n/es.json` and `i18n/en.json`, so one visual serves both languages.

---

## 1. Lesson anatomy (every lab, 10 steps)

| # | Step | What it is | 🟢 | 🔵 | 🟣 |
|---|---|---|---|---|---|
| 1 | **Field story** | A 1-minute real problem told by a field person | ✔ | ✔ | ✔ |
| 2 | **Visual intuition card** | 3–5 minutes, interactive, oilfield language, no equations | ✔ | ✔ | ✔ |
| 3 | **Spec it** | Fill in the oilfield spec template. The **engineering acceptance criterion comes first**, then depth reference, units, nulls, by-well split, physical limits | ✔ | ✔ | ✔ |
| 4 | **Build it with your agent** | Tutor mode (agent guides, leaves `TODO(human)`) or copilot mode (agent builds, you steer) | copilot | tutor | tutor |
| 5 | **Oilfield checklist** | "Is this right?" in four rows: code, engineering, statistical, AI (see §2) | ✔ | ✔ | ✔ |
| 6 | **Critique the agent** | A recorded agent session with planted mistakes, each tagged by kind. Find them | ✔ | ✔ | ✔ |
| 7 | **Ship it** | The lab's piece of the Well Assistant, plus one paragraph: "what I built and how I know it works" | ✔ | ✔ | ✔ |
| 8 | **Agent Log** | Spec, prompts, transcript and diffs from how the lab itself was built | read | read | read |
| 9 | **Quiz + reflection** | Post-quiz and a short `REFLECTION.md` | quiz | ✔ | ✔ |
| 10 | **Under the hood** | Math, statistics, alternatives, advanced agent patterns, interview questions | – | optional | ✔ |

---

## 2. Four kinds of correctness

Every checklist (step 5), every planted mistake (step 6) and every review in the course uses the same four questions.

| Tag | Question | Typical failure |
|---|---|---|
| **CODE** | Does the software do what it claims? | Swallowed errors, a join that duplicates rows, tests that test nothing |
| **ENG** | Does the result respect physics and field practice? | Mixed units, wrong depth reference, values outside physical bounds, wrong baseline |
| **STAT** | Is the model really generalizing? | Leakage across wells, tuning on the test set, accuracy on imbalanced classes |
| **AI** | Is the agent grounding its claims in actual evidence? | "Verified" with nothing run, an invented event, a citation that does not say that |

**Engineering acceptance criteria before model accuracy.** The spec of every lab states what the tool must do to be usable in operations, in the user's terms, before any metric is chosen. A kick detector with excellent classification scores is still unusable if it alarms at every connection. Each module below gives one example criterion; learners set the actual numbers and justify them.

---

<!-- MODULES START -->

## Module 0: INDUCTION · Set up your AI crew
**Craft step:** SETUP · **Discipline:** all · **Skills:** Git, Python environment, agent configuration, prompting

**Field story:** "I installed the AI tool and it rewrote my whole notebook. How do I make it work *with* me?"

| Lab | What learners build | Craft focus | Visual card | Planted mistake (step 6) |
|---|---|---|---|---|
| 0.1 First tool in 30 minutes | Set up one agent, then vibe code a LAS viewer web page | The agent loop, context and permissions; the prompting ladder | "Agent loop": read → plan → act → check, over a simulated IDE | **ENG** Null value -999.25 plotted as real data |
| 0.2 Standing orders and the daily log | An AGENTS.md with oilfield conventions (units, depth reference, nulls); commit, branch, revert what the agent broke | Persistent instructions; version control as the undo button | Before/after: same task with and without AGENTS.md | **ENG** Feet and metres mixed across two curves · **AI** The agent reports "units verified" with no check in the transcript |

**Example acceptance criterion:** every curve is shown with its unit and depth reference, and nulls are never drawn.

**Resources:** [AGENTS.md](https://agents.md) (cross-tool standard) · [Learn Git Branching](https://learngitbranching.js.org) (MIT) · `agents/` setup pages · `AGENT_OPTIONS.md`

---

## Module 1: PRE-SPUD · The well plan
**Craft step:** SPEC · **Discipline:** geology / geophysics · **ML skills:** computer vision, segmentation

**Field story:** "I interpret 40 seismic lines a week. Could a model pre-pick the facies so I only correct?"

| Lab | What learners build | Craft focus | Visual card | Planted mistake |
|---|---|---|---|---|
| 1.1 Your well plan is a spec | The spec for the Digital Well Assistant, written from a drilling-program-style brief (goal, inputs, constraints, acceptance criteria) | Writing the spec before the prompt; planning | "Spec vs vibe": the same prompt with and without constraints | **AI** No acceptance test, so the agent invents its own success criterion |
| 1.2 A CNN sees geology | Facies segmentation on 2D seismic tiles, with a browser viewer | Holding the agent to a spec | Kernels sliding over seismic (CNN Explainer fork) | **STAT** Train and test tiles cut from adjacent inlines (spatial leakage) |

**Example acceptance criterion:** an interpreter corrects fewer picks than they would make from scratch on lines from an area the model never saw.

**Under the hood (🟣):** unsupervised attribute clustering (k-means/PCA); probing a seismic foundation model.

| Dataset | Licence | Use |
|---|---|---|
| [Parihaka facies (HF mirror)](https://huggingface.co/datasets/SRaha23/parihaka-taranaki) | CC BY 4.0 (cite the [Mendeley original](https://data.mendeley.com/datasets/gnvyh3msrj)) | Main seismic dataset, 6 facies classes |
| [F3 Netherlands interpretation](https://zenodo.org/record/1471548) | CC BY 4.0 | Small 2D tiles for the CNN |
| [Synthoseis](https://github.com/sede-open/synthoseis) | MIT | Small synthetic volumes on a laptop |

**Tools:** [segyio](https://github.com/equinor/segyio) · [bruges](https://github.com/agilescientific/bruges) (licence to verify) · [SFM Seismic Foundation Model](https://github.com/shenghanlin/SeismicFoundationModel) (MIT, 🟣 only)

---

## Module 2: SPUD · Tool up and make first hole
**Craft step:** TOOL UP · **Discipline:** petrophysics, drilling · **Skills:** skills, MCP, pandas, dashboards

**Field story:** "Every time I ask the agent to read a LAS file it writes a new parser, and each one is wrong in a different way."

| Lab | What learners build | Craft focus | Visual card | Planted mistake |
|---|---|---|---|---|
| 2.1 Skills and tools: the LAS QC kit | Connect a LAS-reading MCP server and write a "LAS QC" skill; the tool flags spikes, nulls and depth shifts | Giving the agent tools instead of re-prompting | Clickable "agent + tools" diagram beside a multi-track log viewer | **CODE** Parse errors swallowed and the file reported clean · **ENG** A depth-shift "fix" that interpolates across gaps |
| 2.2 Read the rig's heartbeat | Load 1-second drilling data; a multi-channel drilling dashboard | First build on real, messy data | Streaming chart: WOB, RPM, torque, ROP moving together | **ENG** ROP averaged while the bit is off bottom |

**Example acceptance criterion:** the QC tool reproduces a hand-checked list of defects on five files and never modifies the data it reads.

**Resources:** [Agent Skills spec](https://agentskills.io) · [petromcp](https://github.com/ameyxd/petromcp) (MIT; LAS/DLIS MCP, local-only) · [petro-mcp](https://pypi.org/project/petro-mcp) (MIT; pin ≥1.0, earlier versions withdrawn for calculation errors) · [lasio](https://pypi.org/project/lasio/) (MIT) · [videx-wellog](https://www.npmjs.com/package/@equinor/videx-wellog) (MIT)

| Dataset | Licence | Use |
|---|---|---|
| [KGS LAS archive](https://www.kgs.ku.edu/PRS/Scans/Log_Summary/) | Free use and redistribution with citation | Large LAS corpus for QC practice |
| [Utah FORGE 16A(78)-32 drilling data](https://catalog.data.gov/dataset/utah-forge-well-16a78-32-drilling-data-868c2) | CC BY 4.0 | 1 s / 10 s CSV, surveys, mud log LAS, daily reports |

---

## Module 3: DRILLING · Build it step by step
**Craft step:** BUILD · **Discipline:** drilling engineering · **ML skills:** regression, feature engineering, time-series anomaly detection, NLP

**Field story:** "ROP dropped and nobody noticed for six hours. Could the data have told us?"

| Lab | What learners build | Craft focus | Visual card | Planted mistake |
|---|---|---|---|---|
| 3.1 Predict ROP | Feature engineering + gradient boosting ROP model, **split by well** | Small steps with a checkpoint after each | "Random split vs by-well split": watch the score collapse | **STAT** Random split across wells |
| 3.2 Kick and stuck-pipe early warning | Threshold → statistical → ML anomaly detector | Growing a tool in layers, not one big prompt | Anomaly band on pit volume / hookload | **ENG** Flowback at connections flagged as kicks · **STAT** Threshold tuned on the test event |
| 3.3 Daily drilling reports talk | Parse DDR PDFs, extract and summarize events (NLP/LLM) | Structured output, checked against the source | "From PDF to structured events" pipeline, clickable | **AI** An event and a depth that are not in the report |

**Example acceptance criterion:** the kick alarm stays under a false-alarm limit per tour that a driller would tolerate, at the detection lead time the well-control procedure needs. Accuracy is reported only after that.

**Under the hood (🟣):** an agent driving the [OpenLab Drilling](https://openlab.app) simulator (free web account; client not redistributable).

| Dataset | Licence | Use |
|---|---|---|
| [Utah FORGE 16A(78)-32 drilling data](https://catalog.data.gov/dataset/utah-forge-well-16a78-32-drilling-data-868c2) | CC BY 4.0 | **Main drilling dataset**, including the daily drilling reports |
| [DataDRILL](https://zenodo.org/records/12759014) | CC BY 4.0 | Kick detection (probably simulated) |
| [Volve ROP benchmark (UiS)](https://hdl.handle.net/11250/2731307) | Volve-derived (Equinor Open Data Licence) | ROP baseline |
| [Time-series stuck pipe (TSPP)](https://github.com/promiseeee/Time-series-stuck-pipe-prediction) | Volve-derived (NC terms) | Reference, link only |

---

## Module 4: COMPLETION & FORMATION EVALUATION · Test and validate
**Craft step:** TEST & VALIDATE · **Discipline:** petrophysics / geology · **ML skills:** classification, ensembles, explainability (SHAP), uncertainty

**Field story:** "The agent built a lithology predictor with 95% accuracy. Should I trust it?"

| Lab | What learners build | Craft focus | Visual card | Planted mistake |
|---|---|---|---|---|
| 4.1 Lithology from logs, and why it said shale | Trees → random forest → gradient boosting on FORCE 2020, with SHAP per depth | Reading a metric with suspicion | Tree splitting on GR as sliders move; SHAP bars beside the log tracks | **STAT** 95% accuracy on a shale-dominated set; depth is the top feature |
| 4.2 Predict a missing log | Regression for sonic/density with honest validation, error bars and an **applicability check** | Validation design: by-well, physical bounds, training domain | Predicted vs actual track overlay with an uncertainty band | **ENG** Sonic values outside physical bounds · **STAT** Validated on the training well |
| 4.3 Test the agent's tool | Tests for physical bounds, by-well splits and units, run in CI; then a **reviewer agent** that did not see the build | Tests as acceptance criteria; independent review | "Tests as acceptance criteria" checklist lighting up | **CODE** Tests that assert the code's own output |

**Example acceptance criterion:** on wells the model never saw, the error is smaller than the difference that would change the petrophysical decision, and no prediction leaves physical bounds.

**Under the hood (🟣):** Bayesian porosity/saturation with P10/P50/P90 (PyMC); CNN on core photos.

| Dataset | Licence | Use |
|---|---|---|
| [FORCE 2020 lithology](https://zenodo.org/records/4351156) | CC BY 4.0 | **Main petrophysics dataset** (118 wells) |
| [Core image lithology (Mendeley)](https://data.mendeley.com/datasets/b6rj29mrss) | CC BY 4.0 | 🟣 core-photo CNN |

**Libraries:** lasio (MIT) · [dlisio](https://pypi.org/project/dlisio/) (LGPL-3.0) · scikit-learn · SHAP · PyMC (🟣)

---

## Module 5: PRODUCTION · Deploy and monitor
**Craft step:** DEPLOY & MONITOR · **Discipline:** reservoir / production engineering · **ML skills:** SQL, time-series forecasting, probabilistic forecasting, anomaly detection, MLOps

**Field story:** "Every quarter we argue about the P50. Could the forecast come with its uncertainty and update itself?"

| Lab | What learners build | Craft focus | Visual card | Planted mistake |
|---|---|---|---|---|
| 5.1 From the production database to P10/P50/P90 | SQL on a public production database in the browser; Arps vs statistical vs ML forecasts, backtested, with intervals | Backtesting before believing | Forecast fan updating as the history slider moves | **CODE** A join that double-counts monthly volumes · **ENG** Arps fitted through shut-in months |
| 5.2 Catch the well event | Multivariate anomaly detection on 3W | Monitoring a model that runs unattended | Sensor traces with events lighting up | **STAT** Features normalized with statistics from the future |
| 5.3 Ship it: the Digital Well Assistant | Assemble the pieces into one application: API + MCP server, Docker, CI, experiment tracking, drift monitoring, deployed on a cloud free tier | Deployment the agent can repeat and you can audit | Pipeline diagram lighting up stage by stage | **CODE** A secret baked into the Docker image; no drift check |

**Example acceptance criterion:** in the backtest, actual production falls inside the P10–P90 band about as often as the band claims, on wells held out of fitting.

**Under the hood (🟣):** Bayesian Arps and conformal intervals; AWS and Azure deployment variants.

| Dataset | Licence | Use |
|---|---|---|
| [Sodir FactPages](https://factpages.sodir.no) | NLOD 2.0 | Production by field/well; SQL + forecasting |
| [BCER data centre (British Columbia)](https://www.bc-er.ca/data-reports/data-centre) | BCER Open Data Licence | SQL and decline analysis at scale |
| [Petrobras 3W](https://github.com/petrobras/3W) | CC BY 4.0 | Well-event anomaly detection |

**Libraries:** [sql.js](https://github.com/sql-js/sql.js) (MIT) · [petbox-dca](https://github.com/petbox-dev/dca) (MIT) · Nixtla statsforecast/mlforecast · FastAPI · MLflow · Evidently

---

## Module 6: INTERVENTION & WELL INTEGRITY · Debug and critique
**Craft step:** DEBUG & CRITIQUE THE AGENT · **Discipline:** production logging, well integrity, diagnostics · **ML skills:** signal processing, deep learning on spectrograms, root-cause analysis

**Field story:** "There's a temperature anomaly at 2,300 m. Is it a leak, crossflow, or a bad tool? The agent says leak. Is it right?"

| Lab | What learners build | Craft focus | Visual card | Planted mistake |
|---|---|---|---|---|
| 6.1 Reading temperature, listening to the well | DTS warmback / flow-zone detection and DAS event detection | Debugging with a physical baseline | Depth × time waterfall (temperature and DAS) | **ENG** Wrong geothermal baseline · **CODE** Depth and time axes swapped in one step |
| 6.2 Leak or no leak? | Acoustic leak classifier on stand-in data, with spectrograms | Asking what the model actually learned | Sound → spectrogram → class | **STAT** The classifier separates recording devices, not leaks |
| 6.3 Critique the agent (core lab) | A full review of an agent-built diagnostic across all four kinds of correctness: find, rank and fix every error, write the review, then compare it with a reviewer agent's | The whole critique method, end to end | Annotated transcript with hidden errors | **CODE + ENG + STAT + AI** together |

**Example acceptance criterion:** every diagnosis states its evidence, its depth interval and the observation that would prove it wrong.

**Under the hood (🟣):** cement bond basics (CBL/VDL bond index); causal uplift of a workover (synthetic control, DoWhy).

| Dataset | Licence | Use |
|---|---|---|
| [Utah FORGE 16B(78)-32 DTS](https://gdr.openei.org/submissions/1617) | CC BY 4.0 | Temperature interpretation |
| [Utah FORGE DAS series](https://data.openei.org/submissions/7503) | CC BY 4.0 (verify per item) | DAS waterfalls and events |
| Water-network leak acoustics ([Mendeley](https://data.mendeley.com/datasets/xw44wv2g88)) | CC BY (verify) | Leak classifier stand-in |

**Libraries:** [DASCore](https://pypi.org/project/dascore/) · [xdas](https://xdas.readthedocs.io) (synthetic DAS)

---

## Module 7: P&A · Handover and retire
**Craft step:** HANDOVER & RETIRE · **Discipline:** decommissioning, regulatory · **ML skills:** RAG, LLM evaluation, documentation

**Field story:** "Three regulators, three languages, one well to abandon. Which barriers do I need?"

| Lab | What learners build | Craft focus | Visual card | Planted mistake |
|---|---|---|---|---|
| 7.1 Ask the regulations, and check the answer | Multilingual RAG over P&A rules (EN/ES/PT/NO) and the well's own reports, with citations, evaluated against a golden Q&A set | Evaluating an LLM tool: groundedness, citation checks | Clickable RAG flow: chunk → embed → retrieve → answer, with a side-by-side "is it grounded?" view | **AI** A cited section that does not say that; a Colombian question answered with the US rule |
| 7.2 Retire your tool | A traceable engineering report generated by the Assistant, plus its model card, handover document and decommission plan | Leaving a tool someone else can run, or safely switch off | "Tool lifecycle" closing animation, from spec to P&A | **AI** A model card claiming validation on wells the model never saw |

**Example acceptance criterion:** every answer cites the clause it rests on, and no question in the golden set is answered from the wrong jurisdiction.

**Under the hood (🟣):** a barrier-documentation agent; orphan-well risk map; P&A cost estimator.

| Corpus | Licence | Use |
|---|---|---|
| [BSEE 30 CFR 250 Subpart Q](https://www.ecfr.gov/current/title-30/chapter-II/subchapter-B/part-250/subpart-Q) | US public domain | English corpus |
| [Havtil regulations (English)](https://www.havtil.no/en/regulations/) | Free to read; reuse terms to verify | Norwegian corpus (instead of paywalled NORSOK) |
| Colombia MinEnergía Res. 40164 de 2026 and Res. 40537/2024 | Public law | **Spanish corpus** |
| Brazil ANP Res. 46/2016 (SGIP) and 817/2020 | Public law | Portuguese corpus |

**Do not use in RAG:** NORSOK D-010, OEUK guidelines (paywalled). Cite only.

<!-- MODULES END -->

---

## 3. The running project: Spud & Ship Digital Well Assistant

One application, built lab by lab and shipped in lab 5.3. The learner finishes the course with one deployed, tested, documented tool in their own GitHub repository, not 20 notebooks.

| # | Capability | Built in |
|---|---|---|
| 0 | The spec and the repo (AGENTS.md, Git history) | 1.1, 0.2 |
| 1 | Ingest LAS, CSV and drilling reports | 0.1, 2.1, 2.2, 3.3 |
| 2 | Engineering QC | 2.1 |
| 3 | Visualize well logs and operational data | 0.1, 2.2 |
| 4 | Identify anomalies | 3.2, 5.2 |
| 5 | ML predictions with uncertainty | 3.1, 4.2, 5.1 |
| 6 | Grounded question answering (RAG) | 7.1 |
| 7 | Traceable engineering report | 7.2 |
| 8 | API and MCP server | 2.1 (MCP), 5.3 (API) |
| 9 | Automated validation tests | 4.3 |
| 10 | Deploy and monitor | 5.3 |

Labs 5.3 → 7.2 follow the well's order, so the Assistant is deployed first and gains RAG and reporting afterwards, as a real tool would after going live.

**Which well.** The Assistant runs first on **Utah FORGE 16A(78)-32** (CC BY 4.0): one well with logs, 1-second drilling data, surveys and daily reports. When the synthetic well generator is ready (open item 1), it becomes the default well and adds production and diagnostic data.

**The applicability check.** FORGE 16A is a geothermal well in granite. Models trained on North Sea sedimentary wells (4.1, 4.2) or on other fields' production (5.1) must not be run on it as if they applied. The Assistant therefore records the training domain of every model and warns or refuses when a well falls outside it. This is a feature learners build in 4.2, and a lesson in its own right.

**Labs that stay outside the Assistant:** 1.2 (seismic) and 6.1–6.2 (diagnostics) are standalone until the synthetic well provides matching data; 6.3 reviews the Assistant itself.

---

## 4. The Critique Gallery

Every lab ships one recorded agent session with planted mistakes (step 6). Collected in `critiques/`, the 20 transcripts are a standalone product: a learner can work through the gallery without doing any lab.

- Each entry has the transcript, the number of mistakes to find, a hint ladder, and the answer with the reason.
- Each mistake is tagged **CODE, ENG, STAT or AI**, and the gallery can be filtered by tag.
- Mistakes are about the domain and the method, not about one product's quirks, so they stay valid when agents change.
- Lab 6.3 teaches the review method; the gallery is the practice set.
- Community contributions welcome: a real agent mistake from the field, anonymized, is the easiest pull request to make.

---

## 5. Optional discipline challenges

One-page challenges that reuse a lab's method on a discipline the 20 labs cover thinly. They are not labs: no visual card, no Agent Log, no translation requirement until one is promoted.

| Challenge | Discipline | Reuses | Data | Status |
|---|---|---|---|---|
| Volumes with uncertainty (Monte Carlo STOIIP) | Subsurface uncertainty | 4.2 | Synthetic inputs | Ready to write |
| What is the forecast worth? (NPV with P10/P50/P90) | Economics | 5.1 | Output of 5.1 | Ready to write |
| Simulated field, competing strategies | Reservoir engineering | 5.1 | [UNISIM benchmarks](https://www.unisim.cepetro.unicamp.br/benchmarks/) (ODbL / DbCL), [OPM opm-data](https://github.com/OPM/opm-data) (ODbL) | Ready to write |
| The ESP whisperer (fault classes from vibration) | Artificial lift | 6.2 | [ESPset](https://data.mendeley.com/datasets/m268jsw339) (CC BY 4.0) | Ready to write |
| Share the lift gas (allocation across wells) | Production optimization | 5.1 | Generated performance curves | Needs a curve generator |
| Read a buildup (pressure transient basics) | Well testing | 6.1 | None identified | **Scout or simulate** |
| Did the frac work? | Completions and stimulation | 5.2 | None identified | **Scout** |

---

## 6. Visual component budget

Twenty visual cards, built from six components. A new component needs a reason.

| Component | Used in |
|---|---|
| **Log track viewer** (multi-track, depth-indexed, overlays) | 0.1, 2.1, 4.1, 4.2 |
| **Streaming / time-series chart** (bands, events, forecast fan) | 2.2, 3.2, 5.1, 5.2 |
| **Waterfall / image viewer** (depth × time, spectrogram, seismic tile) | 1.2, 6.1, 6.2 |
| **Split simulator** (random vs by-well, score updating live) | 3.1, 4.1, 4.3 |
| **Clickable pipeline diagram** (stages light up) | 0.1, 2.1, 3.3, 5.3, 7.1, 7.2 |
| **Side-by-side transcript** (before/after, annotations, hidden errors) | 0.2, 1.1, 6.3, 7.1 and every step 6 |

The log track viewer and the time-series chart are also the Assistant's own front end.

---

## 7. Cross-cutting tracks

| Track | What learners get | Where it shows up |
|---|---|---|
| **Oilfield spec templates** | spec-kit-style templates; engineering acceptance criterion first | Every "Spec it" step; full lab in 1.1 |
| **Four kinds of correctness** | One checklist structure for code, engineering, statistics and AI | Every step 5 and 6; core lab 6.3 |
| **Prompting ladder** (from easy-vibe) | Level 1 describe it → Level 2 structured brief → Level 3 the AI writes the prompt, you review it | Lab 0.1, reused everywhere |
| **Agent kit** | AGENTS.md, skills (LAS QC, units), MCP servers | Started in 0.2 and 2.1, grown lab by lab |
| **Data safety** | No confidential company data in consumer tools; local models; anonymization; agent permissions | Lab 0.2, revisited in 7.2 |
| **Communication** | One paragraph "what I built and how I know it works", a 2-minute demo, a model card | Every "Ship it" step |
| **Vibe Stories** | Real field engineers who built tools (easy-vibe pattern) | Homepage + each module opener |

---

## 8. Skills map

| Skill | Core labs (🔵) | Under the hood (🟣) and challenges |
|---|---|---|
| Agent fundamentals (loop, context, tools, permissions, planning, verification) | 0.1, 0.2, 1.1, 2.1 and every lab | Hooks, subagents, orchestration |
| Python, pandas | 0.1, 2.1, 2.2 and onward | |
| Git, software engineering, testing | 0.2, 4.3, 5.3 | |
| SQL | 5.1 | |
| Supervised learning (classification, regression) | 3.1, 4.1, 4.2 | |
| Feature engineering | 3.1, 4.1 | |
| Trees and ensembles, explainability | 4.1 | |
| Time-series forecasting and anomaly detection | 3.2, 5.1, 5.2 | |
| Deep learning, computer vision | 1.2, 6.2 | Core photos, foundation models, ESP challenge |
| Unsupervised learning | 5.2 | Seismic clustering |
| NLP, generative AI, RAG, LLM evaluation | 3.3, 7.1 | Barrier agent |
| Uncertainty and Bayesian methods | 4.2, 5.1 | Bayesian porosity, Bayesian Arps, volumes challenge |
| MLOps, cloud deployment, API design | 5.3, 7.2 | AWS / Azure variants |
| Optimization, causal analysis, economics | | Lift-gas, NPV and workover challenges |
| Communication | Every "Ship it" step | |

---

## 9. Release plan

All 20 labs are in scope. They ship in three waves so that real learners test the format early.

| Wave | Labs | Goal |
|---|---|---|
| **1. Vertical slice** (6 labs) | 0.1, 0.2, 1.1, 2.1, 4.3, 6.3 | Prove the 10-step anatomy, both languages, three components and the four-way critique with 5–10 real engineers. The Assistant has a spec, ingestion, QC, an MCP server and tests |
| **2. The producing well** (7 labs) | 2.2, 3.1, 3.2, 4.1, 4.2, 5.1, 5.3 | Drilling to production; the Assistant is deployed |
| **3. Both ends of the well** (7 labs) | 1.2, 3.3, 5.2, 6.1, 6.2, 7.1, 7.2 | Seismic, diagnostics and P&A; the Assistant gains RAG and reporting; the course is end to end |

**v2 backlog** (promoted only on learner demand): the 🟣 topics listed in each module and the challenges in §5.

---

## 10. Reuse and licence policy

| Source | Licence | How we use it |
|---|---|---|
| Datawhale easy-vibe | **CC BY-NC-SA 4.0** (code too) | **Inspire only.** Rebuild our own components so our code stays MIT. Credit the pedagogy |
| poloclub CNN Explainer | MIT | Fork/embed with credit |
| MLU-Explain | CC BY-SA 4.0 | Adapted parts stay CC BY-SA |
| sql.js, Learn Git Branching, GitHub spec-kit | MIT | Reuse with credit |
| Volve and Volve-derived sets | Equinor Open Data Licence: commercial use allowed, the data may not be sold | Use and re-host with attribution to Equinor; never sell. Third-party derivatives with their own NC terms (e.g. TSPP) stay link-only |

**Our licences:** code **MIT**, lesson content **CC BY 4.0**, datasets per their own terms (`DATA_LICENSES.md`). Bundle only CC BY / CC0 / NLOD / MIT samples.

---

## 11. Open items

| # | Item | Lab | Plan | Priority |
|---|---|---|---|---|
| 1 | Synthetic well generator (logs, drilling, production, PLT, noise, temperature) | Assistant, 6.1–6.3 | Build it and publish it as an open dataset; it becomes the Assistant's default well | High |
| 2 | Written confirmation that the generator and Module 6 material can be published | 6 | Clear with employer before building | High |
| 3 | Check that every wave-1 lab completes on at least three different agents, including one free option | 0.1–2.1 | Record results in `agents/` and `AGENT_OPTIONS.md` | High |
| 4 | Official text of Colombia Res. 40164 de 2026 | 7.1 | Scout MinEnergía (only the announcement found) | High |
| 5 | Licence checks: Havtil, bruges, FORGE DAS items, leak acoustics set (Volve and ANP confirmed usable by the owner, 2026-12-05) | all | One verification pass before each wave | High |
| 6 | Confirm FORGE 16A has enough open-hole log coverage for the Assistant's log features | Assistant | Inspect the package before wave 1 | High |
| 7 | Tiny seismic model for the in-browser demo | 1.2 | Train a U-Net on Parihaka, export to ONNX, publish on HF | Medium (wave 3) |
| 8 | Labelled DDR events | 3.3 | Community labelling of FORGE daily reports | Medium (wave 3) |
| 9 | Golden Q&A set for P&A regulations | 7.1 | Build with practitioners | Medium (wave 3) |
| 10 | Open data for well testing and stimulation challenges | §5 | Scout; otherwise simulate | Low |
| 11 | Spanish-language setup screenshots/videos | 0.1 | Record during wave 1 | Medium |

---

## 12. Sources scouted (Dec 2026)

Datawhale [easy-vibe](https://github.com/datawhalechina/easy-vibe) · [learn-claude-code](https://github.com/shareAI-lab/learn-claude-code) · [Fazmin/AILearningGuide](https://github.com/Fazmin/AILearningGuide) · [Spatial Thoughts: Agentic Coding for Geospatial](https://spatialthoughts.com/courses/agentic-coding-geospatial/) · [MIT: Building with AI for Scientists and Engineers](https://web.mit.edu/webcast/computing/s26/0926/2.html) · [Harvard: Beyond Vibe Coding](https://pll.harvard.edu/node/26634) · [GitHub spec-kit](https://github.com/github/spec-kit) · [AGENTS.md](https://agents.md) · [Anthropic study on AI assistance and coding skills](https://www.anthropic.com/research/AI-assistance-coding-skills) · plus every dataset and library linked in its module above.
