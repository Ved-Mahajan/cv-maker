"""Atomic local workspace store for career-ops artifacts (tracker, inbox, story bank, portals, reports, backups)."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from datetime import date
from pathlib import Path

import yaml

from .models import (
    CANONICAL_STATES,
    STATUS_LABELS,
    ApplicationRecord,
    EvaluationReport,
    InboxItem,
    PortalSource,
    StarStory,
)
from .paths import data_dir

DEFAULT_PORTALS: list[dict] = [
    {"company": "Anthropic", "ats": "greenhouse", "board_token": "anthropic", "enabled": True},
    {"company": "LangChain", "ats": "ashby", "board_token": "langchain", "enabled": True},
    {"company": "Mistral AI", "ats": "lever", "board_token": "mistral", "enabled": True},
    {"company": "Vercel", "ats": "greenhouse", "board_token": "vercel", "enabled": True},
    {"company": "n8n", "ats": "ashby", "board_token": "n8n", "enabled": True},
    {"company": "Linear", "ats": "ashby", "board_token": "linear", "enabled": True},
    {"company": "Temporal", "ats": "greenhouse", "board_token": "temporaltechnologies", "enabled": True},
    {"company": "Weights & Biases", "ats": "greenhouse", "board_token": "wandb", "enabled": True},
]


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s[:48] or "company"


def _atomic_write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    return path


def _load_json_list(path: Path, model) -> list:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        return [model.model_validate(item) for item in raw]
    except Exception:
        return []


def _save_json_list(path: Path, items: list) -> Path:
    payload = json.dumps([it.model_dump(mode="json") for it in items], ensure_ascii=False, indent=2)
    return _atomic_write_text(path, payload)


# ------------------------------------------------------------- applications


def applications_path() -> Path:
    return data_dir() / "applications.json"


def load_applications() -> list[ApplicationRecord]:
    return _load_json_list(applications_path(), ApplicationRecord)


def save_applications(records: list[ApplicationRecord]) -> Path:
    return _save_json_list(applications_path(), records)


def next_record_number(records: list[ApplicationRecord]) -> int:
    return max((r.number for r in records), default=0) + 1


def upsert_application(record: ApplicationRecord) -> tuple[ApplicationRecord, bool]:
    """Insert or merge by (company, role) or existing id. Returns (record, created)."""
    records = load_applications()
    key = (record.company.strip().lower(), record.role.strip().lower())
    for i, existing in enumerate(records):
        ex_key = (existing.company.strip().lower(), existing.role.strip().lower())
        if existing.id == record.id or (key[0] and key[1] and ex_key == key):
            base = existing.model_dump()
            for k, v in record.model_dump().items():
                if v not in ("", None, [], {}) or k in ("score", "pdf_generated"):
                    base[k] = v
            merged = ApplicationRecord.model_validate(base)
            # Preserve existing number and lifecycle progression unless explicitly overridden
            merged.number = existing.number
            if existing.status in CANONICAL_STATES and record.status == "evaluated" and existing.status != "evaluated":
                merged.status = existing.status
            records[i] = merged
            save_applications(records)
            return merged, False
    if record.number <= 0:
        record.number = next_record_number(records)
    if not record.date:
        record.date = date.today().isoformat()
    records.append(record)
    save_applications(records)
    return record, True


def update_application_status(record_id: str, new_status: str, note: str = "") -> ApplicationRecord | None:
    records = load_applications()
    for i, rec in enumerate(records):
        if rec.id == record_id:
            rec.status = new_status  # type: ignore[assignment]
            if new_status == "applied" and not rec.applied_date:
                rec.applied_date = date.today().isoformat()
            if note:
                rec.notes = f"{rec.notes}; {note}".strip("; ") if rec.notes else note
            records[i] = rec
            save_applications(records)
            return rec
    return None


def delete_application(record_id: str) -> bool:
    records = load_applications()
    filtered = [r for r in records if r.id != record_id]
    if len(filtered) == len(records):
        return False
    save_applications(filtered)
    return True


def export_applications_csv(records: list[ApplicationRecord] | None = None) -> str:
    rows = records if records is not None else load_applications()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["#", "Date", "Company", "Via", "Role", "Score", "Decision", "Status", "PDF", "URL", "Notes"])
    for r in rows:
        writer.writerow([
            r.number, r.date, r.company, r.via_agency, r.role, f"{r.score:.1f}",
            r.decision, STATUS_LABELS.get(r.status, r.status), "Yes" if r.pdf_generated else "No",
            r.url, r.notes,
        ])
    return buf.getvalue()


def export_applications_markdown(records: list[ApplicationRecord] | None = None) -> str:
    rows = records if records is not None else load_applications()
    lines = [
        "| # | Date | Company | Via | Role | Score | Status | PDF | Notes |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        pdf_mark = "✓" if r.pdf_generated else "✗"
        status_lbl = STATUS_LABELS.get(r.status, r.status)
        lines.append(
            f"| {r.number} | {r.date} | {r.company} | {r.via_agency or '—'} | "
            f"{r.role} | {r.score:.1f}/5 | {status_lbl} | {pdf_mark} | {r.notes} |"
        )
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ inbox


def inbox_path() -> Path:
    return data_dir() / "inbox.json"


def load_inbox() -> list[InboxItem]:
    return _load_json_list(inbox_path(), InboxItem)


def save_inbox(items: list[InboxItem]) -> Path:
    return _save_json_list(inbox_path(), items)


def add_inbox_items(new_items: list[InboxItem]) -> int:
    """Add items deduplicating by normalized URL or (company, role). Returns added count."""
    existing = load_inbox()
    seen_urls = {it.url.strip().rstrip("/").lower() for it in existing if it.url.strip()}
    seen_pairs = {(it.company.strip().lower(), it.role.strip().lower()) for it in existing if it.company and it.role}
    added = 0
    for item in new_items:
        u = item.url.strip().rstrip("/").lower()
        pair = (item.company.strip().lower(), item.role.strip().lower())
        if u and u in seen_urls:
            continue
        if pair[0] and pair[1] and pair in seen_pairs:
            continue
        if not item.added_at:
            item.added_at = date.today().isoformat()
        existing.append(item)
        if u:
            seen_urls.add(u)
        if pair[0] and pair[1]:
            seen_pairs.add(pair)
        added += 1
    if added:
        save_inbox(existing)
    return added


# --------------------------------------------------------------- story bank


def story_bank_path() -> Path:
    return data_dir() / "story_bank.json"


def load_story_bank() -> list[StarStory]:
    return _load_json_list(story_bank_path(), StarStory)


def save_story_bank(stories: list[StarStory]) -> Path:
    return _save_json_list(story_bank_path(), stories)


def append_stories(new_stories: list[StarStory]) -> int:
    existing = load_story_bank()
    seen = {s.title.strip().lower() for s in existing if s.title.strip()}
    added = 0
    for st in new_stories:
        t = st.title.strip().lower()
        if not t or t in seen:
            continue
        existing.append(st)
        seen.add(t)
        added += 1
    if added:
        save_story_bank(existing)
    return added


# ------------------------------------------------------------------ portals


def portals_path() -> Path:
    return data_dir() / "portals.yaml"


def load_portals() -> list[PortalSource]:
    p = portals_path()
    if not p.exists():
        seeded = [PortalSource.model_validate(d) for d in DEFAULT_PORTALS]
        save_portals(seeded)
        return seeded
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or []
        return [PortalSource.model_validate(item) for item in raw if isinstance(item, dict)]
    except Exception:
        return []


def save_portals(portals: list[PortalSource]) -> Path:
    text = yaml.safe_dump([p.model_dump(mode="json") for p in portals], allow_unicode=True, sort_keys=False)
    return _atomic_write_text(portals_path(), text)


# ------------------------------------------------------- reports & archives


def reports_dir() -> Path:
    d = data_dir() / "reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def jds_dir() -> Path:
    d = data_dir() / "jds"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_evaluation_artifacts(report: EvaluationReport, markdown_text: str) -> tuple[Path, Path | None]:
    num = report.report_num or 1
    slug = _slug(report.company)
    dt = report.date or date.today().isoformat()
    rep_path = reports_dir() / f"{num:03d}-{slug}-{dt}.md"
    _atomic_write_text(rep_path, markdown_text)
    jd_path = None
    if report.archived_jd.strip():
        jd_path = jds_dir() / f"{num:03d}-{slug}-{dt}.txt"
        _atomic_write_text(jd_path, report.archived_jd)
    return rep_path, jd_path


# ----------------------------------------------------------- backup / restore


def export_backup_zip(dest: Path) -> Path:
    """Bundle all local data_dir() user files (profile, tracker, inbox, stories, reports, jds) into a zip."""
    root = data_dir()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.name.endswith(".tmp"):
                zf.write(path, arcname=path.relative_to(root).as_posix())
    return dest


def import_backup_zip(src: Path) -> list[str]:
    """Restore user files safely from a backup zip (path-traversal guarded). Returns restored relative paths."""
    root = data_dir().resolve()
    restored: list[str] = []
    with zipfile.ZipFile(src, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            target = (root / member.filename).resolve()
            if not str(target).startswith(str(root) + "/") and target != root:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as src_fh:
                tmp = target.with_suffix(target.suffix + ".tmp")
                tmp.write_bytes(src_fh.read())
                tmp.replace(target)
            restored.append(member.filename)
    return restored
