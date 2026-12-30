"""Deterministic longitudinal analysis. Scores are compared only within one instrument+version."""
from collections import defaultdict
from datetime import date

# (instrument, version): (min, max, higher_is_better)
SCALES = {
    ("MMSE", "standard"): (0, 30, True),
    ("MoCA", "8.1"): (0, 30, True),
    ("ADAS-Cog", "11"): (0, 70, False),
    ("ADAS-Cog", "13"): (0, 85, False),
    ("CDR", "global"): (0, 3, False),
    ("ADL", "Katz"): (0, 6, True),
    ("IADL", "Lawton"): (0, 8, True),
}

def analyze(rows, birth_date: date, today: date | None = None, reviews: dict | None = None) -> dict:
    today = today or date.today()
    reviews = reviews or {}
    events, warnings, series, seen = [], [], defaultdict(list), {}
    for r in sorted(rows, key=lambda r: (r.administered, r.id)):
        key = (r.instrument, r.version)
        ref = {"record_id": r.id, "source": r.source}
        decision = reviews.get(r.id)
        status = {"confirm": "clinician_confirmed", "reject": "rejected"}.get(decision, r.status)
        events.append({**ref, "date": r.administered.isoformat(), "instrument": r.instrument,
                       "version": r.version, "score": r.score, "status": status})
        if decision == "reject":
            continue
        problem = None
        if key not in SCALES:
            problem = "unknown_scale"
        elif not SCALES[key][0] <= r.score <= SCALES[key][1]:
            problem = "score_out_of_range"
        elif not birth_date <= r.administered <= today:
            problem = "impossible_date"
        elif (*key, r.administered) in seen:
            prev = seen[(*key, r.administered)]
            problem = "duplicate" if prev == r.score else "conflicting_scores"
        if problem:
            warnings.append({**ref, "type": problem})
        if problem in (None, "conflicting_scores"):
            seen.setdefault((*key, r.administered), r.score)
            series[key].append(r)
    changes = []
    for key, items in series.items():
        conflicted = {i.administered for i in items if i.score != seen[(*key, i.administered)]}
        clean = [i for i in items if i.administered not in conflicted]
        if len(clean) < 2:
            continue
        first, last = clean[0], clean[-1]
        delta = last.score - first.score
        direction = "stable" if delta == 0 else "improved" if (delta > 0) == SCALES[key][2] else "worsened"
        changes.append({"instrument": key[0], "version": key[1], "delta": delta, "direction": direction,
                        "days": (last.administered - first.administered).days,
                        "evidence": [first.id, last.id]})
    return {"events": events, "changes": changes, "warnings": warnings}
