from pathlib import Path
import pytest

def test_streamlit_app_signs_in_and_shows_records(monkeypatch):
    testing = pytest.importorskip("streamlit.testing.v1")
    from test_agents import setup
    setup("stream1")
    monkeypatch.setenv("DEMO_PASSWORD", "streamlit-test-password")
    at = testing.AppTest.from_file(str(Path(__file__).resolve().parents[2] / "streamlit_app.py"), default_timeout=90).run()
    at.text_input[0].set_value("stream1"); at.text_input[1].set_value("pw")
    at.button[0].click().run()
    assert not at.exception and not at.error
    assert [t.label for t in at.tabs] == ["Patient journey", "3D brain", "MRI"]
    next(b for b in at.button if b.label == "Run agents").click().run()
    assert not at.exception and at.dataframe
