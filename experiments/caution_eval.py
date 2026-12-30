"""Caution flags on wording not used to write the rules (same author, so not independent). SYNTHETIC."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.documents import caution

NOT_THE_PATIENT = [
    "2024-02-01 Her mum had MMSE: 18", "2024-02-01 Husband also tested, MMSE: 27",
    "2024-02-01 Sister's MMSE: 20 per family", "2024-02-01 We hope to keep MMSE: 24",
    "2024-02-01 Trial entry requires MMSE: 20", "2024-02-01 Example for trainees MMSE: 15",
    "2024-02-01 Paternal grandfather MMSE: 11", "2024-02-01 Treatment target MMSE: 26",
]
PATIENT = [
    "2024-02-01 MMSE: 22", "2024-02-01 MMSE: 22, daughter present", "2024-02-01 Seen with brother. MMSE: 19",
    "2024-02-01 Repeat MMSE: 25 as planned", "2024-02-01 MMSE: 21 despite poor sleep",
    "2024-02-01 Lives with mother. MMSE: 23", "2024-02-01 Clinic review MMSE: 28", "2024-02-01 MMSE: 17 today",
]

def main():
    share = lambda lines: f"{sum(caution(x) is not None for x in lines)}/{len(lines)}"
    out = {"non_patient_scores_flagged": share(NOT_THE_PATIENT), "real_scores_flagged_wrongly": share(PATIENT)}
    (ROOT / "experiments/caution_results.json").write_text(json.dumps(out, indent=2))
    print(out)

if __name__ == "__main__":
    main()
