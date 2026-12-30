"""Score extraction measured on 500 SYNTHETIC lines-with-distractors documents.
The sentence styles are chosen by this project, so results show behaviour per style, not real-world accuracy."""
import json, random, sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.documents import extract

# style: (template, is it a real score for this patient that should be extracted?)
STYLES = {
    "label_colon": ("{d} MMSE: {s}", True),
    "score_equals": ("Seen {d}. MMSE score = {s}/30.", True),
    "prose": ("On {d} the MMSE was {s}.", True),
    "slash_date": ("{dmy} MMSE: {s}", True),
    "date_on_previous_line": ("Visit date {d}\nMMSE: {s}", True),
    "relative_history": ("{d} Mother's MMSE: {s} at her clinic", False),
    "target_not_result": ("{d} Care goal MMSE: {s}", False),
    "not_done": ("{d} MMSE not completed", False),
}

def main(n=500, seed=42):
    rng = random.Random(seed)
    total, hit = Counter(), Counter()
    for _ in range(n):
        style = rng.choice(list(STYLES))
        template, real = STYLES[style]
        day, score = date(2018, 1, 1) + timedelta(rng.randrange(2000)), rng.randrange(10, 31)
        text = "Clinic note.\n" + template.format(d=day.isoformat(), dmy=f"{day:%d/%m/%Y}", s=score) + "\nPlan: review."
        facts, _skipped = extract(text)
        total[style] += 1
        hit[style] += any(f["instrument"] == "MMSE" and f["score"] == score and f["administered"] == day for f in facts)
    tp = sum(hit[k] for k, (_, real) in STYLES.items() if real)
    fp = sum(hit[k] for k, (_, real) in STYLES.items() if not real)
    real_total = sum(total[k] for k, (_, real) in STYLES.items() if real)
    out = {"documents": n, "seed": seed, "precision": round(tp / (tp + fp), 3), "recall": round(tp / real_total, 3),
           "extracted_share_by_style": {k: round(hit[k] / total[k], 3) for k in STYLES}}
    (ROOT / "experiments/extraction_results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out))

if __name__ == "__main__":
    main()
