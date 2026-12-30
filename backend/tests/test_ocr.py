import io, shutil
import pytest
from PIL import Image, ImageDraw, ImageFont
from app.documents import extract, read_text

pytestmark = pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract not installed")

@pytest.mark.parametrize("name,fmt", [("a.png", "PNG"), ("a.jpg", "JPEG"), ("a.pdf", "PDF")])
def test_scanned_score_is_read_and_marked(name, fmt):
    image = Image.new("L", (900, 200), 255)
    ImageDraw.Draw(image).text((40, 70), "2024-03-05 MMSE: 22", fill=0, font=ImageFont.load_default(size=48))
    buf = io.BytesIO(); image.save(buf, fmt)
    facts = extract(read_text(name, buf.getvalue()))[0]
    assert [(f["instrument"], f["score"]) for f in facts] == [("MMSE", 22.0)]
    assert facts[0]["snippet"].startswith("[OCR]")
