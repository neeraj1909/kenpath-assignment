# Engineering principles pass: नामांतरण सहायक backend

## Verdict

Keep the current small service and its explicit boundaries. Its main complexity is the case workflow and its audit invariants, not a need for more architectural layers. The next material proof is local frontend integration and an officer-reviewed assessment of AI drafts; neither a successful test suite nor this review establishes legal correctness, production security, or field impact.

## Research run and version surface

- Inspected `app/server.py`, `app/workflow.py`, `app/db.py`, `app/ai.py`, `app/labels.py` and the relevant tests with `rg`; used the `docsearch` help, discovery, `search-all` and fetched documentation pages below. Broader practitioner and GitHub research were outside this targeted code pass.
- **Version/source-surface:** the TechDocs `fastapi` tenant indexes [fastapi.tiangolo.com](https://fastapi.tiangolo.com/), `sqlite` indexes [sqlite.org](https://www.sqlite.org/), and `cosmicpython` indexes [cosmicpython.com](https://www.cosmicpython.com/). The project lock specifies FastAPI 0.165.0, Starlette 1.10.0, Jinja 3.1.6 and Uvicorn 0.55.0; the local Python SQLite library reports 3.50.4. The index's exact FastAPI version and freshness are unknown, so framework-specific integration must be checked against the installed versions. The fetched SQLite transaction page is dated 2026-02-18; deployed SQLite versions may differ.

## Patterns to keep

| Principle and source | Local signal and decision | Evidence to retain |
|---|---|---|
| **Atomic operation and stable snapshot.** [SQLite transaction control](https://www.sqlite.org/lang_transaction.html) explains read snapshots and the single-writer rule; [Cosmic Python's unit of work](https://www.cosmicpython.com/book/chapter_06_uow.html) describes atomic updates and consistent snapshots. | `workflow.transition` validates the version, updates the case and inserts its event in one explicit transaction. `db.detail` keeps the case and history reads in one snapshot. Keep the concrete transaction boundary; an additional repository or unit-of-work class is not justified by this small single-store service. | `tests/test_snapshot_consistency.py`, `tests/test_workflow_invariants.py`, `tests/test_workflow_http.py`; verify rollback, one winner for stale concurrent updates, and persistence after restart. |
| **Separate the fallible external effect from decisions.** A stable boundary keeps replaceable provider and I/O details away from workflow policy. | `ai.assist` returns a draft or an unavailable result and has no case write operation; `server.assistance` checks freshness after generation. `workflow.transition` remains an explicit human action. Preserve this distinction and treat model text as untrusted. | `tests/test_api_ai_boundary.py`, `tests/test_ai_staleness.py`, `tests/test_ai_openai.py`; the synthetic evaluation records a fabricated completed action despite prompt instructions, so these checks do not prove model accuracy. |
| **One vocabulary for shared presentation decisions.** `app/labels.py` contains the check labels used by new history and AI input, limiting drift while leaving machine values explicit. | Keep one shared mapping for the recorded check states; do not rewrite officer-authored reasons or old history with global string replacement. | `tests/test_label_consistency.py`, `tests/test_history_hindi.py` and `tests/test_objection_resolution.py`. |
| **Treat runtime assumptions as an operational contract.** [FastAPI deployment concepts](https://fastapi.tiangolo.com/deployment/concepts/) identifies HTTPS, restart and replication as distinct deployment considerations. | `server.py` stores sessions and throttling in process memory, and `main()` starts one worker. Keep the single-worker assumption for this demo; sessions expire on restart and do not provide shared reviewer identity or distributed rate limiting. | `tests/test_server_safety.py`, `tests/test_session_bounds.py`; future deployed HTTPS, secure cookies, persistence and restart behavior require real-environment checks. Hosting has been deferred by the user. |

## Anti-patterns and risks

| Risk | Local signal | Smallest useful action |
|---|---|---|
| Hiding a material race behind green unit tests | A previous detail read could combine case and history from different snapshots; a response could contain a later writer's state. | Keep the snapshot and rollback tests above and rerun them whenever transaction boundaries change. The bounded stress run is evidence, not proof of every interleaving. |
| Treating a prompt as a factual or legal safeguard | `research/ai-followup-evaluation.md` records an invented completed action in a synthetic draft. | Keep the draft editable and clearly marked for officer review; do not present one successful retest as a guarantee. A notice check and resolved-objection flag are demo records, not proof that all legal steps occurred. |
| Adding abstractions without a current problem | The present service has one SQLite store and a small set of explicit transitions. | Avoid generic repositories, distributed queues, RAG or autonomous agents until a measured requirement justifies their integration and operational cost. This is a local design judgment, not a prohibition on those patterns elsewhere. |
| Treating process-local controls as a public-service security design | `SESSIONS`, login throttling and AI quotas are in process memory; all demo reviewers share one account and queue. | Preserve explicit limits and document the constraints. Before any later live deployment, verify TLS, origin/cookies, resource and provider spending limits, and the behavior of the chosen proxy; do not call the demo production-ready on the basis of local tests. |

## Next actions

1. In the scheduled frontend phase, expose the existing inquiry-save and fictional-case actions, handle stale responses, use correct Hindi status labels, and exercise the real browser journey without changing the backend's human-decision boundary.
2. Maintain `uv run python -m unittest discover -s tests -q` and `ruff check app tests scripts --output-format concise` as local regression checks. Capture actual results after integration rather than copying a past test count.
3. Keep deployment and hosted testing deferred until the user resumes them. Domain law, current local process, model reliability and officer usability remain unverified.
