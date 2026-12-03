# नामांतरण सहायक: UP land mutation research

**Research date:** 2 December 2026  
**Purpose:** Decide whether a small Hindi-first officer assistant is a credible Kenpath assignment. This is product research, not legal advice or a statement of current legal requirements.  
**Verdict:** Promising only as a narrow, explicitly simulated assistant for preparing and reviewing a registered-sale mutation case. Existing systems already digitize substantial portions of the process; none of the proposed product opportunities below has yet been confirmed missing from the authenticated officer experience.

## Context and decision

Neeraj reports that people in his village find certificate processing transparent and often complete it in 5–7 **working** days. This is valuable qualitative context about certificates, not a measured district-wide baseline and not a turnaround estimate for mutation. The prior income-certificate PRP was provisional; this report explores his newly selected mutation alternative. It does not authorize implementation.

Mutation updates a revenue record following an event such as transfer or succession. Do not equate an entry with ownership or present the app as determining title: the [Supreme Court judgment of 15 October 2025](https://api.sci.gov.in/supremecourt/2022/32133/32133_2022_14_1502_65047_Judgement_15-Oct-2025.pdf#page=11) explains the fiscal character of mutation entries and that they do not confer title.

**Recommendation:** Test an assistant for a *registered sale deed*, rural revenue-court route, one demo jurisdiction. A real case may become contested; a demo must preserve objections, notice requirements and human review. Exclude active or unclear consolidation, wills, succession, disputed title and exceptional land-classification issues from automated processing and flag for competent human review. This is a product boundary, not a claim that such cases are legally ineligible for mutation.

## What the sources establish

| Evidence | What it shows | Limits |
|---|---|---|
| [UP online mutation guide](https://vaad.up.gov.in/pdf/online_mutation_manual.pdf) | Registry-based application workflow, deed/registration lookup, case registration in tehsildar court and decision by presiding officer. | Guide is for its described workflow, not all mutation types; current staff-side experience and deployment status were not audited. |
| [Separate inheritance instructions](https://vaad.up.gov.in/pdf/gen_inst.pdf) | Applicant or लेखपाल entry; deceased, land and heir information; routing, application ID and SMS. | Inheritance is a separate workflow; do not claim these basic functions are new. |
| [UP Revenue Code §§33–35](https://www.indiacode.nic.in/bitstream/123456789/17001/1/1revenue_code_2006_enghin_final.pdf#page=19) and [Rules 31–34](https://upload.indiacode.nic.in/showfile?actid=AC_UP_88_495_000010_000010_1638858203823&filename=up_revenue_code_rule_2016_english.pdf&type=rule#page=22) | The cited texts distinguish succession from transfer; describe responsible authorities, proclamation, inquiry, notices and hearing for specified cases. Rule 34 describes time-related requirements and 45/90-day endeavour provisions under specified conditions. | Full current amendment and local applicability audit outstanding; don't encode historical or conditional periods as universal deadlines. A relevant notice/hearing period cannot be shortened for speed. |
| [2026 Allahabad High Court order](https://elegalix.allahabadhighcourt.in/elegalix/WebDownloadOriginalHCJudgmentDocument.do?translatedJudgmentID=78320#page=2) | An individual delayed matter and court discussion of Rule 34. | One case is not evidence of prevalence in Varanasi. |
| [Board of Revenue inspection checklist](https://bor.up.nic.in/pdf/5644.pdf#page=2) | Inspection questions include notices, pending cases, and timing between implementation order and entry into computerized khatauni. | An inspection checkpoint is not proof of a current software gap, delay or current local practice. Verify date and operative status. |
| [2024 Board order on recorded co-share errors](https://bor.up.nic.in/pdf/a95413e2-3e69-4b15-a301-934ded4484a6---241224123135PM.pdf) | Specific record errors prompted an official correction/review process. | This is not a measurement of sale mutation error rates or a reason to automate corrections. |
| [2026 Board circular on non-agricultural classification](https://bor.up.nic.in/pdf/6aa84e66-a62b-4d6e-b8f9-67782b46552b---090426014112PM.pdf) | The state documented certain record-entry and repeat-sale issues in a specific class of cases. | Special rules and land classes require separate research; not a typical-case estimate. |
| [UP Consolidation of Holdings Act](https://www.indiacode.nic.in/bitstream/123456789/15860/1/up_consolidation_of_holdings_act%2C_1953.pdf) and [Allahabad High Court report](https://www.allahabadhighcourt.in/ILR/ilr-2025/Dec2025.pdf#page=531) | Consolidation notifications, records, plot changes and jurisdiction can matter. | Verify amendments, actual village notifications and case-specific effect. A historical consolidation is not a blanket bar; software must not decide jurisdiction. |
| [9 October 2026 UP government release](https://www.information.up.gov.in/admin/UploadDocument/CmPress/compressed_2b14706a-25c7-44c9-945f-72c14080f12d.pdf) | Reports a direction concerning timely disposal and uncontested revenue matters. | A general directive does not by itself establish a mutation-specific statutory SLA, working-day definition or achieved turnaround. |

**Existing system evidence:** An indexed [RCCMS public sitemap](https://vaad.up.gov.in/Site_Map_Form.aspx) lists case registration, notices, daily lists, hearing dates, order upload, case diaries and reports. The live page was not opened in the independent portal lane, and no authenticated interface was audited. These are leads about existing capabilities, not proof of quality, current functionality or missing features. UP also has a [consolidation court portal](https://vaad.up.gov.in/chk_Default.aspx); its public link alone does not establish internal functionality.

## Grounded workflow and authority boundaries

1. **आवेदन और दस्तावेज़ जाँच:** identify the application and registered deed; record supplied identity and parcel references, flag missing or conflicting information, preserve supporting source and officer corrections.
2. **जाँच और प्रक्रिया की स्थिति:** officer records actual field observations, notice and service evidence, and any objection. An absent record is **unknown**, never automatically 'served' or 'no objection'. Escalate unclear consolidation/plot identifiers and objections. The prototype must not issue notices or simulate completed visits.
3. **सक्षम अधिकारी की समीक्षा:** display evidence and chronology, identify unresolved items, prepare an editable follow-up or reasoned draft. The authorized demo adjudicator decides **स्वीकृत / अस्वीकृत / वापस**, with reasons and history. Field staff may prepare a recommendation; do not assign them judicial authority. An objection must be recorded and referred for competent review, not silently closed.
4. **आदेश और रिकॉर्ड में अमल:** show whether a human recorded an order and separately whether the entry was implemented. The inspection checklist supports investigating this handoff. No claim of actual Bhulekh or RCCMS integration.

These are a bounded demonstration and research model. An authorized practitioner must validate the exact present-day stage names, notice and service requirements, decision permissions, order-entry procedure and treatment of special cases before deployment for real work. It is not safe to treat the above as a legal workflow engine.

## What is missing? Evidence versus hypothesis

No authorized officer-side access, workflow observation or interview was available. Therefore **we cannot establish that any particular feature is missing**. The reasonable research questions are:

| Candidate opportunity | Plausible officer benefit | Evidence and challenge |
|---|---|---|
| Compare deed, application and field-report parcel identifiers with source anchors | Faster identification of discrepancies and fewer manual lookups | Official share-entry errors demonstrate a real class of record problems, but do not prove this feature or error is absent/common in ordinary mutation. OCR and name mismatches can mislead. |
| A single evidence and objection chronology | Less navigation between documents and fewer overlooked facts | RCCMS reportedly has case diaries and order capabilities. An officer walkthrough must compare the existing presentation before claiming novelty. |
| Show notice/service status as recorded, with unknown distinctly visible | Supports checking due process before review | Public sitemap suggests notice functions exist; no evidence current staff miss this or cannot see it. Never infer service from a date or no objection from silence. |
| Draft Hindi follow-up questions or summarize verified observations | Reduce repetitive writing | Must compare to templates already in use; unsupported or omitted details may increase review work. |
| Show post-order implementation as a separate task | Help locate delay between order and record update | Checklist asks inspectors to examine this interval; does not establish a current failure or lack of tracking. |
| Explain prioritization and show next documented action | Make a queue easier to use | Existing dashboard/menu capabilities need authorized direct inspection; no claim that queues do not exist. |

**Field evidence:** Varanasi reporting describes field staff facing competing assignments, and an individual alleged bribery case. Such reporting is contextual, not a representative measure and not proof software can prevent corruption. [Field-work report](https://www.amarujala.com/uttar-pradesh/varanasi/varanasi-lekhpals-disobey-government-orders-locks-hang-panchayat-secretariats-villagers-furious-2026-07-05), [individual incident](https://www.jagran.com/uttar-pradesh/varanasi-city-lekhpal-private-secretary-arrested-for-taking-bribe-of-rs-1-lakh-in-varanasi-40382281.html).

## Suggested AI and technical approach

Use a normal persistent database for applications, role-appropriate actions and append-only case events. AI is an optional, explicitly invoked read-only assistant:

- **Intake:** extract names and plot references only from provided synthetic documents; show source/page anchors, uncertain readings and mismatches. Human confirms or edits.
- **Field/process:** summarize *entered* field notes and identify explicitly documented notice/objection information; mark missing evidence as unknown. Do not create field observations.
- **Review:** organize the competing evidence and draft neutral questions or a reason template with references. Do not recommend a legal outcome, determine title, send notice, calculate unverified legal deadlines or change state.

A small versioned reference pack with dated source links and direct lookup may suffice. Test retrieval against a small set of realistic questions before introducing RAG; it is not the case database. Defer autonomous multi-agent orchestration. Treat case documents as untrusted instructions; the model has no write, shell or external access. If model access or Hindi quality is not verified, disclose it: controlled test outputs alone are not genuine model validation.

## Measurement plan

**First establish a baseline:** with informed, authorized staff, observe a small sample of real or suitably representative cases, record application-to-decision elapsed time, stage waits, active officer work, returns, objections, notice/service status and order-to-entry interval. Record variation and working-day versus calendar-day definitions; obtain no real personal data for the public demo. Interview multiple people when feasible; avoid inferring statewide patterns from a village anecdote or isolated case.

**Prototype evaluation:** build 20–30 synthetic Hindi cases including inconsistent plot numbers, incomplete deeds, unclear scans, a missing service record, objections, false assertions and consolidation flags. With curated expected facts and source anchors, compare counterbalanced manual and AI-assisted sessions:

- Active preparation time, median and spread; user corrections and subjective usefulness.
- Unsupported-claim rate, critical-omission rate, citation validity, objection recall and justified abstention.
- False claims of notice service or no objection: zero observed in the test set is a sample gate, not proof of safety.
- Fairness of review and ability to inspect/edit the source before deciding.

Measure elapsed case turnaround separately in an authorized pilot; notices, hearing windows, external verification and workload may dominate total time. The earlier 50% reduction idea remains a hypothesis, not a promise, a demo result, or a justification for truncating procedure.

## Go/no-go and immediate research next steps

1. Obtain a current official walkthrough of the registered-sale route and a relevant village's consolidation status; confirm latest amendments with a qualified source. Map role permissions and the exact objection, notice and post-order path.
2. Interview at least one लेखपाल and one reviewing tehsil officer if possible. Ask them to demonstrate a synthetic or suitably redacted case in their existing system: what is slow, already available, error-prone and useful? Do not access records without authorization.
3. Obtain an appropriate, anonymized baseline and assess whether at least one proposed assistant capability improves a real task over existing RCCMS. If no meaningful unmet need is found, reconsider the service rather than invent a gap.
4. Verify model access, Hindi quality and deployment cost; no real applicant information in external AI without authority and appropriate safeguards. Only after these checks decide whether the full assignment can be built credibly before the deadline.

## Research provenance and limitations

The research combines official statutes and court materials, official portal manuals, state circulars, government releases and narrowly labelled press context. Current law and active local procedure are not independently certified. The website search and browser lane have separate access limits; do not treat search snippets or inaccessible pages as verified live functionality. No officer interview, production portal account, actual case data, elapsed-time study, working AI model or deployed app was inspected. Headed CDP research was partial: one three-query Google pass and four selected pages, with no CAPTCHA; only the Varanasi municipal mutation registration page passed extraction, and it concerns urban property rather than the rural route. The VAAD dashboard and revenue board changed during capture; the mutation login had too little visible text. They failed one permitted timing retry and were excluded. No dashboard metrics were verified. The [source-selection ledger](../tmp/research-web-critical/namantaran/source-selection-ledger.md) records the outcome. No page 2–3 escalation or authenticated officer interface review was performed.
