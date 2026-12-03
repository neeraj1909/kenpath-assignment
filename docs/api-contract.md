# Demo API contract

This describes the current FastAPI implementation for the fictional registered-sale mutation demo. It is not a government integration or a legal workflow specification. All cases share one demo database and one configured demo identity; use synthetic data only.

## Requests and sessions

All `POST` requests require a non-empty body containing a JSON object (which may be `{}`), `Content-Type: application/json`, and a `Content-Length` between 1 and 98,304 bytes. When an `Origin` header is supplied, it must match the request origin or configured `APP_ALLOWED_ORIGIN`. Errors normally have shape `{"error": "हिंदी संदेश"}`. Case IDs are integers from 1 through 9223372036854775807.

| Method and route | Authentication | Request | Success |
| --- | --- | --- | --- |
| `POST /api/login` | No | `{"username":"...","password":"..."}` | `200 {"ok":true}` and an HttpOnly, SameSite=Strict `namantaran_session` cookie. It is Secure when `APP_COOKIE_SECURE=1`. |
| `POST /api/logout` | Yes | `{}` | `200 {"ok":true}` and cookie deletion. |
| `GET /api/cases` | Yes | — | `200 {"cases":[case, ...]}`, ordered by `priority_rank` and ID. Both pending and decided cases are included. |
| `GET /api/cases/{id}` | Yes | — | `200 {"case":case,"events":[event, ...]}`. |
| `POST /api/demo/cases` | Yes | `{}` only | `201` with the same detail shape; creates a copy of the fixed fictional intake sample, up to 50 total cases. |
| `POST /api/cases/{id}/transition` | Yes | See below. | `200` with the updated detail shape. |
| `POST /api/cases/{id}/assist` | Yes | `{"stage":"intake"}`, `{"stage":"inquiry"}`, or `{"stage":"review"}` matching the current case status. | `200 {"available":true,"text":"...","message":"..."}` or `200 {"available":false,"text":"","message":"..."}` if the model is unavailable. |

The session lasts eight hours and is held in process memory; server restart invalidates it. Login attempts and assistance calls have process-local limits. A deployed environment needs its own appropriate access, HTTPS and persistence controls.

## Case and event fields

A case object includes integer `id`, `version`, `priority_rank`; strings `reference`, `applicant`, `village`, `plot`, `status`, `priority`, `notice_status`, `objection`, `consolidation`, `field_notes`; and `documents`, an array of objects with `label` and `text`. `priority` and `priority_rank` are computed demo heuristics, not legal deadlines. Event objects contain `created_at` (UTC timestamp), `actor`, `action` and human-readable `detail`, ordered by insertion.

`notice_status` is `unknown` or `verified`; `objection` is `unknown`, `none`, `present` or `resolved`; `consolidation` is `unknown`, `clear` or `unclear`. Unknown means information is not recorded, not that a check passed.

## Transitions

Send the current integer `version` with `action`. Successful changes increment `version` and commit the case and history event atomically. For example, an intake case at version 0 can be advanced with `{"version":0,"action":"advance"}`. Reload the returned detail before the next action.

| Current status | Action | Next status | Required additional input |
| --- | --- | --- | --- |
| `intake` | `advance` | `inquiry` | — |
| `inquiry` | `save` | `inquiry` | — |
| `inquiry` | `advance` | `review` | — |
| `review` | `approve` or `reject` | `approved` or `rejected` | Nonblank `reason`; the demo requires notice `verified`, objection `none` or `resolved`, and consolidation `clear`. |
| `review` | `return` | `inquiry` | Nonblank `reason`; this is an internal return. |
| `review` | `return_for_correction` | `returned_correction` | Nonblank `reason`; records a return for correction. |
| `returned_correction` | `record_resubmission` | `inquiry` | Nonblank `reason` describing the staff-recorded response. |

In `inquiry`, `save` and `advance` may include the check fields and `field_notes` (maximum 5,000 characters). Other stages accept those fields only if unchanged. `reason` is a string of at most 2,000 characters and may also accompany other actions. A previously recorded `present` or `resolved` objection cannot be changed to `none` or `unknown`; recording `resolved` from another value requires a reason or changed non-empty inquiry note. These are demo safeguards, not statements of legal sufficiency.

The correction path does not notify anyone, upload documents, or change the fixed document excerpts. Existing checks remain recorded and should be reconsidered after resubmission. Staff can record relevant fictional correction details in inquiry notes before saving and requesting AI help.

## AI and failures

Assistance reads selected labeled fields from the saved case, including saved inquiry notes and the fixed document excerpts. It does **not** receive internal IDs, versions, computed queue priority, unsaved form state or event history; it cannot change the case or make a decision. A result is an untrusted draft that requires human verification. If the case changes during model inference, the API returns `409` instead of the stale draft.

Common statuses include `400` for invalid input or a mismatched AI stage, `401` for missing/expired authentication or failed login, `403` for a rejected origin, `404` for a missing case, `409` for stale versions or disallowed workflow actions, `422` for invalid case IDs, `429` for demo, login or AI limits, and `503` for a SQLite operational failure. Handle a `409` by reloading the case and preserving any unsaved client-side input for review.
