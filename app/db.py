"""SQLite persistence for synthetic demonstration cases."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .comparison import compare_plot
from .labels import CHECK_LABELS, STATUS_LABELS

DEMO_CASE_LIMIT = 50
SCHEMA_VERSION = 1
CASE_SOURCE_FIELDS = (
    "seller",
    "buyer",
    "registration_reference",
    "registration_date",
    "deed_plot",
    "record_plot",
)

HISTORY_LABELS = {
    "status": STATUS_LABELS,
    **CHECK_LABELS,
}

SEEDS = [
    (
        "प्रकरण 001",
        "सीमा देवी",
        "रामपुर",
        "142",
        "intake",
        "सामान्य",
        "unknown",
        "unknown",
        "unknown",
        [
            {
                "label": "आवेदन",
                "text": "खसरा 142, ग्राम रामपुर; विक्रय के आधार पर नामांतरण का अनुरोध।",
            },
            {"label": "पंजीकृत विलेख", "text": "खसरा 143, ग्राम रामपुर।"},
        ],
    ),
    (
        "प्रकरण 002",
        "अनिल कुमार",
        "शिवपुर",
        "278",
        "inquiry",
        "जाँच आवश्यक",
        "unknown",
        "present",
        "unknown",
        [
            {"label": "आवेदन", "text": "खसरा 278 का उल्लेख; एक आपत्ति दर्ज है।"},
            {"label": "विलेख", "text": "खसरा 278 का उल्लेख।"},
        ],
    ),
    (
        "प्रकरण 003",
        "कविता सिंह",
        "सोनपुर",
        "315",
        "review",
        "रिकॉर्ड मिलाएँ",
        "verified",
        "none",
        "unclear",
        [
            {"label": "आवेदन", "text": "खसरा 315; चकबंदी की स्थिति की जाँच लंबित है।"},
            {"label": "विलेख", "text": "खसरा 315।"},
        ],
    ),
]


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def history_label(field, value):
    return HISTORY_LABELS[field].get(value, value)


def initial_event_detail(seed):
    notice = history_label("notice_status", seed[6])
    objection = history_label("objection", seed[7])
    consolidation = history_label("consolidation", seed[8])
    return f"काल्पनिक मामला जोड़ा गया; नोटिस: {notice}; आपत्ति: {objection}; चकबंदी: {consolidation}"


def initialize(path):
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db, db:
        # Serialize first-time schema creation and seeding across processes.
        db.execute("BEGIN IMMEDIATE")
        new_database = (
            db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='cases'"
            ).fetchone()
            is None
        )
        db.execute("""CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY, reference TEXT NOT NULL, applicant TEXT NOT NULL,
                village TEXT NOT NULL, plot TEXT NOT NULL, status TEXT NOT NULL,
                priority TEXT NOT NULL, notice_status TEXT NOT NULL, objection TEXT NOT NULL,
                consolidation TEXT NOT NULL, documents TEXT NOT NULL, field_notes TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 0
            )""")
        db.execute("""CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL
            )""")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError("Database schema is newer than this application")
        if version < 1:
            # Existing cases have only a single plot, so the two source values
            # must remain unknown until a worker supplies them explicitly.
            for name in CASE_SOURCE_FIELDS:
                db.execute(f"ALTER TABLE cases ADD COLUMN {name} TEXT")
            db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        # Seed only a new database; deleting or changing cases must not recreate them.
        if new_database:
            for row in SEEDS:
                db.execute(
                    """INSERT INTO cases (reference,applicant,village,plot,status,priority,
                    notice_status,objection,consolidation,documents) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (*row[:-1], json.dumps(row[-1], ensure_ascii=False)),
                )
                db.execute(
                    "INSERT INTO events(case_id,actor,action,detail) VALUES (?,?,?,?)",
                    (
                        db.execute("SELECT last_insert_rowid()").fetchone()[0],
                        "डेमो",
                        "created",
                        initial_event_detail(row),
                    ),
                )


def case_dict(row):
    result = dict(row)
    result["documents"] = json.loads(result["documents"])
    result["plot_comparison"] = compare_plot(
        result.get("deed_plot"), result.get("record_plot")
    )
    # Queue priority is a transparent demo heuristic, never a legal deadline.
    issues = []
    if result["plot_comparison"] == "different":
        issues.append("गाटा संख्या में अंतर की जाँच आवश्यक")
    if result["objection"] == "present":
        issues.append("आपत्ति दर्ज है")
    if result["consolidation"] == "unclear":
        issues.append("चकबंदी की स्थिति की पुष्टि आवश्यक")
    if result["status"] in ("approved", "rejected"):
        result["priority"] = "निर्णय दर्ज"
        result["priority_rank"] = 3
    elif result["status"] == "returned_correction":
        result["priority"] = "सुधार का जवाब प्रतीक्षित"
        if issues:
            result["priority"] += "; " + "; ".join(issues)
        result["priority_rank"] = 2
    elif issues:
        result["priority"] = "; ".join(issues)
        result["priority_rank"] = 0
    elif result["status"] == "review" and any(
        result[key] == "unknown"
        for key in ("notice_status", "objection", "consolidation")
    ):
        result["priority"] = "समीक्षा में जानकारी अधूरी"
        result["priority_rank"] = 1
    else:
        result["priority"] = "अगला चरण पूरा करें"
        result["priority_rank"] = 2
    return result


def detail(db, case_id):
    # Respect an enclosing write transaction; otherwise pin both reads to one
    # SQLite snapshot and release it before returning the connection.
    owns_transaction = not db.in_transaction
    if owns_transaction:
        db.execute("BEGIN")
    try:
        row = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        if row is None:
            return None
        events = db.execute(
            "SELECT created_at,actor,action,detail FROM events WHERE case_id=? ORDER BY id",
            (case_id,),
        ).fetchall()
        return {"case": case_dict(row), "events": [dict(event) for event in events]}
    finally:
        if owns_transaction:
            db.rollback()


def create_demo_case(db, actor):
    """Append a shared fictional intake case and event atomically, within a cap."""
    db.execute("BEGIN IMMEDIATE")
    try:
        if db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] >= DEMO_CASE_LIMIT:
            db.rollback()
            return None
        case_id = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM cases").fetchone()[0]
        seed = SEEDS[0]
        db.execute(
            """INSERT INTO cases (id,reference,applicant,village,plot,status,priority,
                   notice_status,objection,consolidation,documents) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                case_id,
                f"प्रकरण डेमो {case_id:03d}",
                *seed[1:-1],
                json.dumps(seed[-1], ensure_ascii=False),
            ),
        )
        db.execute(
            "INSERT INTO events(case_id,actor,action,detail) VALUES (?,?,?,?)",
            (case_id, actor, "created", initial_event_detail(seed)),
        )
        result = detail(db, case_id)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def create_case(db, actor, data):
    """Append a validated fictional case and its initial event atomically.

    The HTTP boundary validates the supplied fields and fictional-data notice.
    Source-specific fields are retained separately; missing values stay unknown.
    """
    db.execute("BEGIN IMMEDIATE")
    try:
        if db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] >= DEMO_CASE_LIMIT:
            db.rollback()
            return None
        case_id = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM cases").fetchone()[0]
        values = [data.get(name) or None for name in CASE_SOURCE_FIELDS]
        db.execute(
            """INSERT INTO cases (id,reference,applicant,village,plot,status,priority,
                   notice_status,objection,consolidation,documents,seller,buyer,
                   registration_reference,registration_date,deed_plot,record_plot)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                case_id,
                f"प्रकरण डेमो {case_id:03d}",
                data["applicant"],
                data["village"],
                data.get("record_plot") or data.get("deed_plot") or "",
                "intake",
                "सामान्य",
                "unknown",
                "unknown",
                "unknown",
                "[]",
                *values,
            ),
        )
        db.execute(
            "INSERT INTO events(case_id,actor,action,detail) VALUES (?,?,?,?)",
            (
                case_id,
                actor,
                "created",
                "काल्पनिक मामला जोड़ा गया; नोटिस, आपत्ति और चकबंदी की स्थिति अज्ञात है।",
            ),
        )
        result = detail(db, case_id)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
