# Local acceptance checklist

This is a browser checklist for the Hindi interface and its FastAPI integration. Unchecked items are not complete acceptance claims. Use fictional information only; this prototype does not connect to government systems or make legal decisions. See [the API contract](api-contract.md) for the current backend behavior and [the README](../README.md) for limitations.

## Setup

- [ ] Start the app using the local setup in the README, with an isolated `APP_DB_PATH` and temporary demo credentials. Use a fresh database so the example cases and history are predictable; do not overwrite an existing database or record credentials in results.
- [ ] For an offline failure check, set both `MUTATION_OPENAI_API_KEY` and `MUTATION_OLLAMA_MODEL` to empty strings in the app process. For genuine AI checks, separately use an already configured model with fictional data; record the model and outcome without recording secrets. Real API calls may incur charges.
- [ ] Record the date, browser, viewport, outcome and any issue for each check. A backend or mocked test alone does not count as a browser pass.

## Worker journey

- [ ] An unauthenticated visitor is asked to sign in; correct temporary credentials open the Hindi queue, and logout prevents further access until a new login.
- [ ] The queue distinguishes pending and decided cases and displays the actual recorded objection and/or unclear चकबंदी concern. Its priority is described as a demo heuristic, not a deadline or automatic discrepancy detector. A newly added fictional sample is clearly labelled as a copy of the fixed example.
- [ ] Open a fictional intake case and request AI assistance. The case and its history do not change; the displayed draft is editable or usable only under human review. The fictional plot mismatch can be checked against the source excerpts, without assuming the model will always find it.
- [ ] Advance to inquiry, change a check and enter a fictional note, then save without advancing. Reopen the case and confirm the saved values and history. Explain that AI sees saved case fields, not unsaved edits or event history; ask for inquiry assistance after saving and check the draft against the recorded facts.
- [ ] Advance to review and request review assistance. The human chooses any decision; AI output does not approve, reject or change the case. Confirm that the single notice-status check is not presented as proof of issuance, publication, service, hearing or legal compliance.
- [ ] On separate fictional cases, test **approve** and **reject** with reasons after satisfying the demo's recorded-check guards. Missing reasons, unresolved or unknown required checks, and invalid stage actions produce understandable errors and do not change history. These guards are prototype rules, not a statement of legal sufficiency.
- [ ] From review, return one case internally to inquiry with a reason. Separately return a case for correction with a reason, then record a fictional resubmission with a note and confirm it returns to inquiry. The interface states that no applicant is notified and no document is received or replaced; retained checks need reconsideration. Save any fictional correction details in inquiry notes before requesting AI.
- [ ] Inspect each case's chronological history for actor, actions and reasons. Restart the local server against the same isolated database, sign in again, and confirm the latest case state and history persist; the previous in-memory session should no longer work.

## Errors and accessibility

- [ ] With the model disabled or unavailable, each active stage shows an honest unavailable state; manual workflow actions still work. No deterministic text is presented as an AI response.
- [ ] With two views of the same case, save in one and submit the stale version in the other. The stale action fails with a clear reload instruction, does not overwrite the newer record, and preserves unsaved input for review. A delayed AI result or case response must not replace a different selected case or a logged-out view.
- [ ] At a narrow mobile viewport and on desktop, use only the keyboard to sign in, open a case, navigate controls, save and review history. Selected case details become reachable and visible, focus is visible, controls have labels, and feedback appears near the relevant action.
- [ ] Display recorded and AI-generated text as text rather than executable markup. Check Hindi wording, unknown values, long notes, loading states and readable timestamps.

## Delivery status

- [ ] Record local results and remaining defects in the PRP after the interface is implemented. Hosting and ngrok setup are deferred at Neeraj's request; no public link, deployed validation or reviewer credentials are claimed by this checklist. Resume that separate delivery work when requested.
