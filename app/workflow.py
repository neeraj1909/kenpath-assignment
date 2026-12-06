"""Explicit demo transitions; these are not legal determinations."""

from .comparison import compare_plot
from .db import detail, history_label


class WorkflowError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def transition(db, case_id, data, actor):
    if not isinstance(data, dict):
        raise WorkflowError("अनुरोध सही नहीं है।")
    version, action = data.get("version"), data.get("action")
    if type(version) is not int or action not in (
        "advance",
        "save",
        "approve",
        "reject",
        "return",
        "return_for_correction",
        "record_resubmission",
        "record_comparison",
    ):
        raise WorkflowError("कार्य या संस्करण सही नहीं है।")
    reason = data.get("reason", "")
    if not isinstance(reason, str) or len(reason) > 2000:
        raise WorkflowError("कारण सही नहीं है।")
    reason = reason.strip()
    if not reason:
        if action == "record_resubmission":
            raise WorkflowError("प्राप्त जवाब का विवरण लिखें।")
        if action == "record_comparison":
            raise WorkflowError("मिलान पर अपनी टिप्पणी लिखें।")
        if action in ("approve", "reject", "return", "return_for_correction"):
            raise WorkflowError("निर्णय या वापसी का कारण लिखें।")
    limits = {
        "notice_status": ("unknown", "verified"),
        "objection": ("unknown", "none", "present", "resolved"),
        "consolidation": ("unknown", "clear", "unclear"),
    }
    db.execute("BEGIN IMMEDIATE")
    try:
        current = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        if current is None:
            raise WorkflowError("प्रकरण नहीं मिला।", 404)
        if current["version"] != version:
            raise WorkflowError("प्रकरण बदल गया है। फिर से खोलें।", 409)
        status = current["status"]
        if action == "record_comparison":
            if status not in ("intake", "inquiry", "review"):
                raise WorkflowError("इस चरण में यह कार्य उपलब्ध नहीं है।", 409)
            if set(data) - {"version", "action", "reason"}:
                raise WorkflowError("मिलान टिप्पणी के साथ अन्य जानकारी न बदलें।")
            deed, record = current["deed_plot"], current["record_plot"]
            comparison = {
                "match": "दर्ज विवरण समान",
                "different": "अलग विवरण",
                "unknown": "जानकारी अधूरी",
            }[compare_plot(deed, record)]
            summary = (
                f"दर्ज विवरण का मिलान: {comparison}; विलेख गाटा: {deed or 'अज्ञात'}; "
                f"अभिलेख गाटा: {record or 'अज्ञात'}; अधिकारी की टिप्पणी: {reason}"
            )
            db.execute("UPDATE cases SET version=version+1 WHERE id=?", (case_id,))
            db.execute(
                "INSERT INTO events(case_id,actor,action,detail) VALUES (?,?,?,?)",
                (case_id, actor, action, summary),
            )
            result = detail(db, case_id)
            db.commit()
            return result
        transitions = {
            ("intake", "advance"): "inquiry",
            ("inquiry", "advance"): "review",
            ("inquiry", "save"): "inquiry",
            ("review", "approve"): "approved",
            ("review", "reject"): "rejected",
            ("review", "return"): "inquiry",
            ("review", "return_for_correction"): "returned_correction",
            ("returned_correction", "record_resubmission"): "inquiry",
        }
        target = transitions.get((status, action))
        if not target:
            raise WorkflowError("इस चरण में यह कार्य उपलब्ध नहीं है।", 409)
        values = {}
        for field, allowed in limits.items():
            value = data.get(field, current[field])
            if value not in allowed:
                raise WorkflowError("जाँच की स्थिति सही नहीं है।")
            values[field] = value
        notes = data.get("field_notes", current["field_notes"])
        if not isinstance(notes, str) or len(notes) > 5000:
            raise WorkflowError("जाँच टिप्पणी सही नहीं है।")
        # The UI sends these values with every action. Outside inquiry, allow
        # unchanged values for compatibility, but never silently change checks.
        if status != "inquiry" and (
            any(values[field] != current[field] for field in limits)
            or notes != current["field_notes"]
        ):
            raise WorkflowError("जाँच की जानकारी केवल जाँच चरण में बदलें।", 409)
        # A recorded objection cannot be recast as never present or unknown.
        # Reopening it remains possible, and recording resolution needs context.
        if current["objection"] in ("present", "resolved") and values["objection"] in (
            "none",
            "unknown",
        ):
            raise WorkflowError("दर्ज आपत्ति को अनुपस्थित या अज्ञात नहीं कर सकते।", 409)
        if (
            current["objection"] != "resolved"
            and values["objection"] == "resolved"
            and not reason
            and not (notes.strip() and notes != current["field_notes"])
        ):
            raise WorkflowError("आपत्ति के निस्तारण का कारण या नई जाँच टिप्पणी लिखें।", 409)
        if action in ("approve", "reject") and (
            values["notice_status"] != "verified"
            or values["objection"] not in ("none", "resolved")
            or values["consolidation"] != "clear"
        ):
            raise WorkflowError(
                "डेमो में निर्णय के लिए नोटिस की जाँच दर्ज, आपत्ति नहीं या निस्तारित, "
                "और चकबंदी की स्थिति स्पष्ट होनी चाहिए। जाँच चरण में वापस जाएँ।",
                409,
            )
        db.execute(
            """UPDATE cases SET status=?, notice_status=?, objection=?, consolidation=?,
                   field_notes=?, version=version+1 WHERE id=?""",
            (
                target,
                values["notice_status"],
                values["objection"],
                values["consolidation"],
                notes,
                case_id,
            ),
        )
        # The history records the officer's submitted checks, not merely the new stage.
        summary = (
            f"{history_label('status', status)} → {history_label('status', target)}"
        )
        for field, label in (
            ("notice_status", "नोटिस"),
            ("objection", "आपत्ति"),
            ("consolidation", "चकबंदी"),
        ):
            prior, updated = current[field], values[field]
            updated_label = history_label(field, updated)
            if prior != updated:
                summary += f"; {label}: {history_label(field, prior)} → {updated_label}"
            else:
                summary += f"; {label}: {updated_label}"
        if reason:
            summary += f"; कारण: {reason}"
        if notes != current["field_notes"]:
            summary += f"; जाँच टिप्पणी: {notes}"
        db.execute(
            "INSERT INTO events(case_id,actor,action,detail) VALUES (?,?,?,?)",
            (case_id, actor, action, summary),
        )
        result = detail(db, case_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result
