"""Rule-based extraction. A score is proposed only when one line states the instrument,
any required version, the score and an ISO date. OCR for scans; nothing is guessed."""
import io, re
from functools import lru_cache
from PIL import Image
from datetime import date
from docx import Document as Docx
from pypdf import PdfReader

PATTERNS = [  # (instrument, version, label)
    ("MMSE", "standard", r"MMSE"), ("MoCA", "8.1", r"MoCA\s*8\.1"),
    ("ADAS-Cog", "11", r"ADAS-Cog[\s-]*11"), ("ADAS-Cog", "13", r"ADAS-Cog[\s-]*13"),
    ("CDR", "global", r"CDR\s+global"), ("ADL", "Katz", r"Katz\s+ADL"), ("IADL", "Lawton", r"Lawton\s+IADL"),
]
MENTION = re.compile(r"\b(MMSE|MoCA|ADAS|CDR|ADL|IADL)\b", re.I)

CAUTIONS = [
    ("may describe a relative", r"\b(mother|father|parent|sister|brother|sibling|aunt|uncle|grand\w+|family history)(['’]s)?\b"),
    ("may be a goal or plan", r"\b(goal|target|aim|threshold|cut-?off|if)\b"),
]

def caution(line: str) -> str | None:
    """A warning for the reviewer. It never removes a proposal, and it can miss or over-flag."""
    return next((label for label, pattern in CAUTIONS if re.search(pattern, line, re.I)), None)

MAX_OCR_PAGES, MAX_PIXELS = 8, 30_000_000

def ocr(picture) -> str:
    """Tesseract, English. Each line is marked so that reviewers know to check the original."""
    import pytesseract
    if picture.width * picture.height > MAX_PIXELS:
        raise ValueError("image too large")
    text = pytesseract.image_to_string(picture.convert("L"), timeout=30)
    return "\n".join(f"[OCR] {line.strip()}" for line in text.splitlines() if line.strip())

def read_pdf(data: bytes) -> str:
    pages = [page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages]
    scanned = [i for i, text in enumerate(pages) if not text.strip()]
    if len(scanned) > MAX_OCR_PAGES:
        raise ValueError("too many scanned pages")
    if scanned:
        import pypdfium2
        pdf = pypdfium2.PdfDocument(data)
        for i in scanned:
            w, h = pdf[i].get_size()
            pages[i] = ocr(pdf[i].render(scale=min(3, 2500 / max(w, h))).to_pil())
    return "\n".join(pages)

@lru_cache(maxsize=64)  # OCR is slow and search re-reads stored documents
def read_text(filename: str, data: bytes) -> str:
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext == "txt":
        return data.decode("utf-8")
    if ext == "pdf":
        return read_pdf(data)
    if ext in ("png", "jpg", "jpeg"):
        return ocr(Image.open(io.BytesIO(data)))
    if ext == "docx":  # body paragraphs only, not tables or headers
        return "\n".join(p.text for p in Docx(io.BytesIO(data)).paragraphs)
    raise ValueError("unsupported type")

def extract(text: str):
    """Returns (facts, line numbers that mention an instrument but were not extracted)."""
    facts, skipped = [], []
    for n, line in enumerate(text.splitlines(), 1):
        if not MENTION.search(line):
            continue
        dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", line)
        dates += [f"{y}-{m}-{d}" for d, m, y in re.findall(r"\b(\d{2})-(\d{2})-(\d{4})\b", line)]
        hits = [(i, v, m) for i, v, label in PATTERNS for m in re.finditer(
            rf"\b{label}\s*(?:score)?\s*[:=]\s*(\d+(?:\.\d+)?)(?![\d.])", line, re.I)]
        try:
            day = date.fromisoformat(dates[0]) if len(dates) == 1 else None
        except ValueError:
            day = None
        if not day or not hits:
            skipped.append(n)
            continue
        facts += [dict(instrument=i, version=v, score=float(m[1]), administered=day,
                       line=n, snippet=line.strip()[:200]) for i, v, m in hits]
    return facts, skipped
