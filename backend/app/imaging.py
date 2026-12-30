"""Picture-quality checks on stored previews. No anatomy or disease is measured."""
import base64, io, json, re
import numpy as np
from PIL import Image
from sqlalchemy import select
from . import vault
from .models import Scan, Session
from .mri import previews, store

def measure(png_b64: str) -> tuple[dict, list[str]]:
    a = np.asarray(Image.open(io.BytesIO(base64.b64decode(png_b64))).convert("L"), np.float32)
    lap = np.abs(4 * a[1:-1, 1:-1] - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]) if min(a.shape) > 2 else np.zeros(1)
    m = {"width": int(a.shape[1]), "height": int(a.shape[0]), "contrast": round(float(a.std()), 1), "edge_detail": round(float(lap.mean()), 1)}
    flags = [text for bad, text in ((min(a.shape) < 200, "low resolution"), (m["contrast"] < 20, "very low contrast"),
                                    (m["edge_detail"] < 2, "little edge detail: possibly blurred or blank")) if bad]
    return m, flags

TERMS = {"Hippocampal or medial temporal atrophy": r"(hippocamp|medial temporal)[^.;]*(atrophy|volume loss)|(atrophy|volume loss)[^.;]*(hippocamp|medial temporal)",
         "Enlarged ventricles": r"ventriculomegaly|(enlarge|dilat|prominen)[^.;]*ventric|ventric[^.;]*(enlarge|dilat|prominen)",
         "Cortical atrophy": r"(cortical|cerebral|generali[sz]ed|parietal|frontal)[^.;]*(atrophy|volume loss)",
         "White matter changes": r"white matter[^.;]*(hyperintens|change|disease)|leukoaraiosis",
         "Infarct": r"infarct", "Haemorrhage": r"ha?emorrhage|microbleed"}

def report_findings(text: str) -> list[dict]:
    """What a written radiology report states. Simple negation handling."""
    found = []
    for sentence in re.split(r"(?<=[.;])\s+|\n", text):
        for name, pattern in TERMS.items():
            m = re.search(pattern, sentence, re.I)
            if m:
                negated = re.search(r"\b(no|not|without|absent|negative for)\b", sentence[:m.end()], re.I)
                found.append({"finding": name, "stated": "absent" if negated else "present", "quote": sentence.strip()[:200]})
    return found

def picture_measures(png_b64: str) -> dict:
    """Shares of the picture from brightness alone. No anatomy is segmented."""
    a = np.asarray(Image.open(io.BytesIO(base64.b64decode(png_b64))).convert("L"), np.float32)
    mask = a > max(20.0, float(a.mean()) * 0.5)
    if mask.sum() < 100:
        return {}
    rows, cols = np.where(mask.any(1))[0], np.where(mask.any(0))[0]
    box = (slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1))
    a, mask = a[box], mask[box]
    h, w = a.shape
    inner = a[h // 4:3 * h // 4, w // 4:3 * w // 4]
    return {"dark_central_area_percent": round(float((inner < 0.5 * np.median(a[mask])).mean() * 100), 1),
            "left_right_similarity_percent": round(100 - float(np.abs(a - a[:, ::-1]).mean()) / 2.55, 1)}

def outcome(findings: list[dict], measures: dict, flags: list[str]) -> str:
    if findings:
        yes = sorted({f["finding"] for f in findings if f["stated"] == "present"})
        no = sorted({f["finding"] for f in findings if f["stated"] == "absent"})
        return f"Report states present: {', '.join(yes) or 'none'}. Report states absent: {', '.join(no) or 'none'}."
    quality = f"Poor picture quality ({', '.join(flags)})" if flags else "Picture quality acceptable"
    detail = (f"; dark central area {measures['dark_central_area_percent']}%, left-right similarity "
              f"{measures['left_right_similarity_percent']}%") if measures else ""
    return quality + detail + "."

def read_scanned(pictures: dict) -> str:
    """OCR for photographed or scanned reports. Empty if Tesseract is missing."""
    try:
        from .documents import ocr
        return "\n".join(ocr(Image.open(io.BytesIO(base64.b64decode(p)))).replace("[OCR] ", "") for p in list(pictures.values())[:4])
    except Exception:
        return ""

def analyze_scans(patient_id: int) -> list[dict]:
    out = []
    with Session() as s:
        for scan in s.scalars(select(Scan).where(Scan.patient_id == patient_id).order_by(Scan.scan_date)):
            try:
                data = vault.load(store() / scan.sha256)
                pictures = json.loads(data) if scan.qc.get("kind") == "image" else previews(data)
                text = pictures.pop("_text", "") or (read_scanned(pictures) if scan.qc.get("kind") == "image" else "")
                findings = report_findings(text)
                measures = {} if findings else picture_measures(next(iter(pictures.values())))
                checks = [measure(p) for p in pictures.values()]
                metrics, flags = checks[0][0], sorted({f for _, fl in checks for f in fl})
            except (OSError, ValueError):
                pictures, metrics, flags, findings, measures = {}, {}, ["stored file could not be read"], [], {}
            out.append({"scan_id": scan.id, "scan_date": scan.scan_date.isoformat(), "images": len(pictures), "metrics": {**metrics, **measures}, "flags": flags,
                        "findings": findings, "outcome": outcome(findings, measures, flags)})
    return out
