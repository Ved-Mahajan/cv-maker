"""Zero-LLM Role Change Radar: compares a new JD capture against the preserved baseline."""

from __future__ import annotations

import difflib
import hashlib
import re
from datetime import datetime

from .models import JdDiffItem, JdSnapshotDiff

_COMP_RE = re.compile(r"(?:\$|€|£|salary|compensation|base|equity|bonus|ote|gehalt|vergütung)", re.I)
_LOC_RE = re.compile(r"(?:remote|hybrid|on-site|onsite|in-office|relocat|days per week|homeoffice|vor ort)", re.I)
_REQ_RE = re.compile(r"(?:require|must have|qualif|years of|experience with|proficien|kennn?tnisse|voraussetzung)", re.I)
_RESP_RE = re.compile(r"(?:responsib|you will|what you'll do|your role|aufgaben|tätigkeiten)", re.I)


def jd_content_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", (text or "").strip())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def _categorize(line: str) -> str:
    if _COMP_RE.search(line):
        return "compensation"
    if _LOC_RE.search(line):
        return "location_remote"
    if _REQ_RE.search(line):
        return "requirements"
    if _RESP_RE.search(line):
        return "responsibilities"
    return "other"


def diff_job_descriptions(
    baseline_text: str,
    current_text: str,
    source_url: str = "",
    existing_history: list[JdSnapshotDiff] | None = None,
) -> JdSnapshotDiff | None:
    """Compute a categorized, zero-LLM diff. Returns None if exact hash already captured."""
    b_lines = [ln.strip() for ln in (baseline_text or "").splitlines() if ln.strip()]
    c_lines = [ln.strip() for ln in (current_text or "").splitlines() if ln.strip()]
    h = jd_content_hash(current_text)

    if existing_history and any(snap.content_hash == h for snap in existing_history):
        return None

    sm = difflib.SequenceMatcher(a=b_lines, b=c_lines)
    changes: list[JdDiffItem] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        before = "\n".join(b_lines[i1:i2])
        after = "\n".join(c_lines[j1:j2])
        cat = _categorize(after or before)
        changes.append(JdDiffItem(category=cat, before=before, after=after))

    return JdSnapshotDiff(
        checked_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        source_url=source_url,
        content_hash=h,
        reviewed=False,
        changes=changes,
        captured_text=current_text,
    )
