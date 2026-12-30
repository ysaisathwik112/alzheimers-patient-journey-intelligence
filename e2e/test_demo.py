"""Browser test of DEMO.md. Build the frontend first; port 7860 must be free.
pip install pytest playwright && playwright install chromium && python -m pytest -q e2e"""
import os, secrets, subprocess, sys, time, urllib.request
from pathlib import Path
import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL, PASSWORD = "http://localhost:7860", "e2e-only-" + secrets.token_hex(8)

@pytest.fixture(scope="module")
def server(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("e2e")
    env = {**os.environ, "SECRET_KEY": secrets.token_hex(32), "DEMO_PASSWORD": PASSWORD, "DEMO_CLINICIAN": "1",
           "DATABASE_URL": f"sqlite:///{tmp}/e.db", "MRI_STORAGE_DIR": str(tmp / "mri")}
    for name in ("GEMINI_API_KEY", "OASIS_MODEL_PATH"):
        env.pop(name, None)
    proc = subprocess.Popen([sys.executable, "start.py"], cwd=ROOT / "backend", env=env)
    try:
        for _ in range(120):
            assert proc.poll() is None, "server stopped during startup"
            try:
                urllib.request.urlopen(URL + "/health")
                break
            except OSError:
                time.sleep(0.5)
        yield tmp
    finally:
        proc.terminate()
        proc.wait()

def test_demo_flow(server):
    note = server / "note.txt"
    note.write_text("2025-03-05 MMSE: 22\n")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 840})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        click = lambda name: page.get_by_role("button", name=name, exact=True).click()
        sees = lambda text: expect(page.get_by_text(text).first).to_be_visible(timeout=20000)
        page.goto(URL)
        page.get_by_label("Username").fill("APJI")
        page.get_by_label("Password").fill(PASSWORD)
        click("Sign in")
        sees("Review queue"); sees("Recorded Change")
        sees("Baseline")
        page.get_by_role("button", name="MRI Slices").click()
        picture = server / "scan.png"
        picture.write_bytes(page.screenshot(clip={"x": 0, "y": 0, "width": 300, "height": 300}))
        page.get_by_label("Upload MRI").set_input_files(str(picture))
        sees("Scan added.")
        click("Analyze scans")
        sees("Analysis:")
        click("Analyze scans")
        click("View details →")
        sees("Change over time")
        click("📈 Longitudinal Insights")
        sees("Change over time")
        click("👤 Patient Analysis")
        click("🏠 Dashboard")
        sees("Baseline")
        with page.expect_download():
            click("View Full Report →")
        click("Full screen"); click("Exit full screen")
        click("⚙️ Settings")
        page.get_by_label("Current password").fill(PASSWORD)
        page.get_by_label("New password").fill(PASSWORD + "-new")
        click("Change")
        sees("Password changed.")
        click("🏠 Dashboard")
        for name in ("Heatmap", "Comparison", "Key Findings", "Next steps", "Notifications", "Notifications"):
            click(name)
        page.get_by_label("Find patient").fill("syn-0029")
        page.get_by_role("navigation").get_by_role("button", name="SYN-0029", exact=True).click()
        with page.expect_download() as download:
            click("Download report")
        assert "SYN-0029" in Path(download.value.path()).read_text()
        click("Run agents")
        sees("Result: needs review")
        flagged = page.get_by_role("row").filter(has_text="score out of range")
        flagged.get_by_role("button", name="Review").click()
        page.get_by_label("Reason").fill("outside the scale")
        click("Reject")
        expect(page.get_by_role("row").filter(has_text="rejected")).to_have_count(1)
        click("Run agents")
        sees("Result: completed")
        page.get_by_label("Upload document").set_input_files(str(note))
        sees("1 score proposed")
        click("Accept")
        expect(page.get_by_role("row").filter(has_text="05-03-2025").filter(has_text="clinician confirmed")).to_have_count(1)
        page.get_by_label("Search words").fill("MMSE")
        click("Search")
        sees("note.txt, line 1")
        click("Ask AI")
        sees("Answers are not configured")
        page.get_by_label("Visit date").fill("06-03-2025")
        page.get_by_label("Visit note").fill("Follow-up call")
        click("Add visit")
        sees("Follow-up call (clinician entered)")
        page.get_by_label("Consent basis").fill("synthetic demo")
        click("Record consent")
        sees("external ai: granted")
        click("🧊 3D Brain Viewer")
        expect(page.locator("canvas, .stage p").first).to_be_visible(timeout=20000)
        for name in ("Natural", "Heatmap", "Affected regions", "Rotate", "Reset"):
            click(name)
        page.get_by_role("button", name="Top view").click()
        page.get_by_label("right hemisphere").uncheck()
        click("📖 Research Hub")
        page.get_by_label("Title").fill("Test source")
        page.get_by_label("Citation or link").fill("made-up reference")
        page.get_by_label("Permission to use").fill("own text")
        page.get_by_label("Source file").set_input_files(str(note))
        click("Add source")
        sees("Source added.")
        page.get_by_label("Library search words").fill("MMSE")
        click("Search library")
        sees("Test source, lines 1 to 1")
        page.on("dialog", lambda d: d.accept())
        click("Remove source")
        sees("Source removed.")
        click("🏠 Dashboard")
        sees("Baseline")
        with page.expect_download():
            click("View Full Report →")
        page.get_by_role("button", name="3D Brain Viewer", exact=True).first.click()
        for name in ("Full screen", "Exit full screen", "Reset"):
            click(name)
        page.get_by_label("Brain view").select_option("Bottom")
        click("👤 Patient Analysis")
        sees("Change over time")
        click("📈 Longitudinal Insights")
        click("Sign out")
        expect(page.get_by_role("button", name="Sign in")).to_be_visible()
        assert not errors, errors
        browser.close()
