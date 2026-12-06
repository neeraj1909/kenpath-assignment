# नामांतरण सहायक

A Hindi-first **demonstration** of an officer's review of a registered-sale land mutation application in rural Uttar Pradesh. The cases are fictional. This is a learning project: it is not connected to RCCMS, Bhulekh or a government office; it cannot file an application, issue an official order, update खतौनी or establish land ownership. Do not enter real applicant or land records.

The reviewer demo is available at [mutation.neeraj1909.dev](https://mutation.neeraj1909.dev/). Reviewer credentials are provided separately. The demo runs on an Ubuntu VM, so availability depends on the VM and its network connection.

## Try the demo

1. Log in using the supplied username and password or Google sign-in. All reviewers use the same shared workspace, so changes are visible to others. Use fictional information only.
2. Select a case from **कार्य सूची** to see its priority and details. To start a fresh example, use **काल्पनिक नमूना जोड़ें** or **नया काल्पनिक मामला**.
3. In **आवेदन जाँच**, use **इस चरण में AI सहायता लें** or ask a follow-up under **AI से सवाल पूछें**; check the response against the case. Choose **जाँच के लिए आगे भेजें** to move to inquiry.
4. In **जाँच और नोटिस**, record the fictional inquiry, notice, objection and चकबंदी details, then choose **समीक्षा के लिए आगे भेजें**. AI assistance and follow-up questions are available here and in the review stage as well.
5. In **अधिकारी समीक्षा**, enter a reason and choose an action. Approval or rejection requires the demo's notice check to be recorded, objection to be absent or resolved, and चकबंदी status to be clear. You can also return the case. Read **कार्यवाही का इतिहास** to see recorded actions and reasons.

## Why this problem

The existing UP process already has digital features. Its [online mutation guide](https://vaad.up.gov.in/pdf/online_mutation_manual.pdf) describes registered-deed lookup and registration of a case in the tehsildar's court. The proposed opportunity is to help an officer compare recorded evidence, notice and objection information and the next action in one place. **This is a hypothesis:** we have not inspected the authenticated officer interface or interviewed an officer, and cannot claim these capabilities are missing or that the prototype improves on the existing system. See the [research report](research/namantaran-sahayak-report.md) for sources and their limitations.

The intended users are revenue staff who examine registered-sale mutation cases, including field workers gathering information and the competent officer reviewing it. Applicants seeking an updated land record depend on that process; any effect on their waiting time remains unmeasured.

The scope is a registered-sale case. Inheritance follows a different route, and unclear or active चकबंदी may require specialist attention. A mutation record does not itself confer ownership. The [current-source check](research/current-rules-check.md) records an India Code compilation listing amendments through UP Act 10 of 2026; the compilation's completeness and the current text of Rules 34–35 remain unverified. Current local procedures and legal rules need confirmation before any real-world use.

## Workflow

The demo presents an explainable queue and a case history. The queue's priority is a **demo heuristic**, based on recorded issues and missing information, not a legal deadline or an assessment of case age. A human progresses a case through:

1. **आवेदन जाँच:** examine the case and the supplied document details.
2. **जाँच और नोटिस:** record inquiry notes, the notice and objection status, and चकबंदी status. An unrecorded fact remains unknown; silence is not proof of service or lack of objection.
3. **अधिकारी समीक्षा:** review the case and choose approve, reject or return with a reason. The demo requires a human action; it does not make an official decision.

The interface distinguishes returning a case internally to inquiry from recording a return for applicant correction. In the latter path, staff can record that a response was received and return the case to inquiry. The demo does not notify applicants, receive submissions or transfer documents. Documents do not change automatically after a response is recorded; staff must reconsider the checks and can record fictional correction details in inquiry notes.

The demo uses safeguards for unknown or exceptional cases and keeps the reasoned transitions in the case history. Password and Google sign-ins access one shared workspace; the demo does not distinguish field-worker and decision-maker roles. In an actual case, the competent officer, not necessarily the field worker, makes the decision. For this demonstration, unresolved notice, objection or चकबंदी checks prevent approval or rejection; this conservative guard is **not** a statement that all contested cases must be handled that way under law. The backend can record an objection as resolved with a reason or a new inquiry note, without erasing its earlier presence. Escalation and jurisdiction require human review. The workflow is not a legal procedure guide, and existing notice and hearing requirements must not be bypassed to save time.

The single notice-status field is a coarse demo check: it does not separately establish issuance, publication, service or hearing, and is not proof of legal compliance. The correction-and-resubmission path is a prototype interaction, not a verified description of the official portal's procedure.

The interface supports saving inquiry information without leaving that stage and recording an objection as resolved with a reason or a new inquiry note. Reviewers can add a fixed fictional sample or enter a distinct fictional case, including separately labelled deed and land-record plot numbers. The app compares those entered numbers and labels a match, difference or missing information; an officer can record a comparison comment in the history. These are user-entered values, not verified government records. There is no document upload. Cases are appended rather than resetting other reviewers' work, with a shared 50-case demo limit.

## AI assistance

Assistance is read-only and triggered by the user at each stage: it helps identify questions about the submitted evidence, summarizes saved inquiry information, and drafts neutral review text. A worker can also ask follow-up questions; the last three question-and-answer pairs stay temporarily in the current browser tab and are sent with the next question. The conversation is not saved to case history and resets when the stage or saved case version changes. Use fictional information only. The model receives selected labeled fields from the saved case; internal IDs, versions, computed queue priority and unsaved selections or notes are excluded. Suggestions require an officer's verification and cannot take case actions. A missing or unreachable model is shown as unavailable; deterministic checks are not labelled as AI.

For follow-up questions, the model is instructed to stay within the case and mutation workflow and redirect unrelated questions. This is a prompt-based boundary, not a guaranteed filter; evaluate it with varied and adversarial questions before relying on it.

The OpenAI Responses API connection was initially exercised with **one synthetic example per stage**, followed by the additional checks below. Initial responses took approximately 3.9 seconds for intake, 2.4 seconds for inquiry, and 6.4 seconds for review. These are individual observations, not a latency benchmark or a Hindi-quality evaluation. The examples surfaced a plot-number mismatch and preserved unresolved inquiry and चकबंदी information, but they do not establish reliability on real cases.

A [six-case synthetic follow-up](research/ai-followup-evaluation.md) exposed a serious failure: one draft claimed that a party had been asked for documents when no such action was recorded. After a targeted prompt change, one observed synthetic retest described requesting documents as a proposed next step, rather than a completed action; its raw output was not retained, so this is not reproducible proof. Neither small sample was reviewed by a practising revenue officer, and the retest cannot guarantee that the model will not invent actions. Officers must verify every factual and procedural statement in an AI draft against the case record.

In [ten later synthetic checks](research/ai-postfix-regression.md), no invented completed action was observed, but one Hindi response included a Gujarati word. After another prompt revision, one observed retest used Hindi prose while preserving a recorded non-Devanagari name. These small samples do not establish reliability or language quality; the earlier fabrication remains an important reason for officer review.

For OpenAI, create a private `.env` file in the project root, for example with `nano .env`, and set the following values. Replace the placeholder locally; never place an actual key in the repository or a message.

```dotenv
MUTATION_OPENAI_API_KEY=YOUR_OPENAI_API_KEY_HERE
MUTATION_OPENAI_MODEL=gpt-6-luna
```

The selected model must be available to your API account. `.env` is ignored by Git, and existing environment variables take precedence. The adapter sends synthetic case data to the OpenAI Responses API with `store: false`, which disables storing the response for later API retrieval; this does not guarantee zero retention. OpenAI's [data controls](https://developers.openai.com/api/docs/guides/your-data/) describe separate abuse-monitoring logs and applicable retention controls. API usage may incur charges. Alternatively, configure a local Ollama model using `MUTATION_OLLAMA_MODEL`; the local adapter connects only to `http://127.0.0.1:11434`. Do not send real personal information to either model service.

## Technical decisions

- **One application:** [FastAPI](app/server.py) serves the API and renders the Hindi interface using a Jinja template, with CSS and JavaScript for interactive controls. A single service keeps the small demo straightforward to run.
- **Durable, reviewable state:** [SQLite](app/db.py) stores synthetic cases and their history on the VM. [Workflow rules](app/workflow.py) commit each transition and its history event in one transaction, and a version check rejects stale changes. This prevents a case update from silently losing its corresponding event or overwriting another reviewer's newer change.
- **AI as a draft assistant:** [The model adapter](app/ai.py) sends saved case context to OpenAI without tools or database write access. It returns an unavailable state on failure, treats model text as untrusted, and asks the model to preserve unknowns. The officer must verify the draft; prompts do not guarantee accuracy.
- **A limited demo, not production identity:** Sessions and request limits live in memory in a single application process; a restart requires login again. A shared username and password are available, and optional Google sign-in can be configured separately. Neither represents actual officer roles, and the fictional-data policy is not automatic anonymization.
- **No RAG or autonomous agent:** Fictional cases and their entered facts are held in SQLite. A retrieval index or an agent with tools would add integration and failure modes without demonstrated value for this slice. This does not establish that retrieval would be unsuitable for a larger, verified reference corpus.

## Run locally

Requires Python 3.11 or newer, [uv](https://docs.astral.sh/uv/) and a browser. The backend uses FastAPI, Uvicorn and SQLite; the frontend uses a Jinja HTML template, CSS and JavaScript. Choose your own temporary demo credentials; these are local test values, not production authentication.

```bash
uv sync --locked
export APP_USERNAME='demo'
export APP_PASSWORD='choose-a-local-demo-password'
uv run --locked python -m app.server
```

Open <http://127.0.0.1:8000> and sign in with those values. `APP_PORT` changes the local port. `APP_DB_PATH` changes the database path; the default is `data/cases.sqlite3`. The server binds to loopback by default. The public demo uses HTTPS and persistent storage, but its shared login and in-memory limits are not a substitute for production identity controls or an independent security review.

Google sign-in is optional and is hidden until `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` are configured. The public demo supports Google sign-in and retains the username/password option. Google sign-in was tested with one account, and Neeraj reports successful login with a second Gmail account. See [deployment instructions](deploy/README.md) for the callback and private configuration.

## Tests

```bash
MUTATION_OPENAI_API_KEY='' MUTATION_OLLAMA_MODEL='' uv run --locked python -m unittest discover -s tests -v
```

The empty provider settings prevent the application from using configured models during this test command, even when a project `.env` exists. The tests use isolated synthetic data. Report actual results separately; a successful test suite does not establish a deployed service or verify model quality.

For an optional live model check, `uv run --locked python -m scripts.evaluate_ai --live` runs six fictional scenarios and writes results under `tmp/ai-evaluation/`. Unlike the application, this script gives values in the project `.env` precedence over inherited environment variables. It makes API calls that may incur charges. The script's substring indicators are not correctness verdicts: review each draft against its fixture manually.

## Measuring the idea

The unverified hypothesis is that bringing recorded case sources together and offering an editable draft with prompts about uncertainty may reduce the time an officer spends searching and typing, while the required notice, hearing and review safeguards remain unchanged.

With authorized officers, compare a manual baseline to AI assistance on a set of representative fictional cases with a known answer key, including missing documents, objections and चकबंदी uncertainty. Counterbalance which cases and mode each participant sees first to reduce practice effects; record the number of participants and cases. For each mode, report the median and spread of active preparation time, the proportion of cases with missing or unsupported facts, objection recall and the number of human corrections. Review the drafts and decisions against the answer key rather than treating fluent text as correctness.

Separately measure total elapsed time, including notice and hearing periods and external waits. A smaller preparation time would not automatically imply a comparable reduction in end-to-end turnaround. No percentage improvement has been measured; a proposed 50% reduction is an untested hypothesis, not a result or a commitment to shorten legal safeguards.

## Status and limitations

- Synthetic prototype only; no official integration, issued certificate, ownership determination or legal decision.
- Officer-side RCCMS capabilities, current procedures and local legal applicability remain unverified.
- Synthetic OpenAI calls succeeded at all three stages over the public route. One review-stage request returned unavailable before a later retry succeeded. Earlier checks also exposed a fabricated action and a language issue. Broader Hindi quality, consistency and cost remain unverified.
- All reviewers share demo state. Google sign-in was tested with one account, and Neeraj reports successful login with a second Gmail account; the shared username/password remains the reviewer fallback. The VM must remain online; AI calls may incur charges. Do not commit credentials or enter real case data.
- Real-case use requires appropriate authority, privacy controls, a validated workflow, accurate current rules and an appropriate security assessment.
