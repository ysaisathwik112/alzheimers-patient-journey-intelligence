"""Streamlit interface over the same backend (called in-process, so the same permissions apply)."""
import base64, os, secrets, sys
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
st.set_page_config(page_title="Alzheimer’s Patient Journey Intelligence", page_icon="🧠", layout="wide")

def dmy(text: str) -> str:
    return "-".join(reversed(text.split("-")))

@st.cache_resource(show_spinner="Preparing data...")
def client():
    try:
        for key, value in st.secrets.items():
            os.environ.setdefault(key, str(value))
    except FileNotFoundError:
        pass
    os.environ.setdefault("SECRET_KEY", secrets.token_hex(32))
    os.environ.setdefault("DATABASE_URL", f"sqlite:///{(ROOT / 'streamlit.db').as_posix()}")
    os.environ.setdefault("MRI_STORAGE_DIR", str(ROOT / "streamlit_scans"))
    if len(os.getenv("DEMO_PASSWORD", "")) < 12:
        st.error("Set DEMO_PASSWORD (12 or more characters) in Secrets or the environment."); st.stop()
    from start import prepare
    prepare()
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)

api = client()
st.title("🧠 Alzheimer’s Patient Journey Intelligence")
if "token" not in st.session_state:
    with st.form("login"):
        name, password = st.text_input("Username", "APJI"), st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            r = api.post("/api/v1/auth/token", json={"username": name, "password": password})
            if r.status_code == 200:
                st.session_state.token = r.json()["access_token"]; st.rerun()
            st.error(r.json().get("detail", "Sign-in failed"))
    st.stop()

headers = {"Authorization": f"Bearer {st.session_state.token}"}
def call(method: str, path: str, **kw):
    r = api.request(method, f"/api/v1{path}", headers=headers, **kw)
    if r.status_code == 401:
        del st.session_state.token; st.rerun()
    if r.status_code >= 400:
        st.error(str(r.json().get("detail", r.status_code))); return None
    return r.json()

code = st.sidebar.text_input("Find patient", "")
patients = call("GET", "/patients", params={"q": code, "size": 100})["items"]
if st.sidebar.button("Sign out"):
    del st.session_state.token; st.rerun()
if not patients:
    st.info("No matching patients."); st.stop()
choice = st.sidebar.selectbox("Patient", patients, format_func=lambda p: p["code"])
pid = choice["id"]
journey_tab, brain_tab, scan_tab = st.tabs(["Patient journey", "3D brain", "MRI"])

with journey_tab:
    data = call("GET", f"/patients/{pid}/journey")
    for column, change in zip(st.columns(max(1, len(data["changes"]))), data["changes"]):
        column.metric(f"{change['instrument']} {change['version']}", change["direction"], f"{change['delta']:+g}", delta_color="off")
    for warning in data["warnings"]:
        st.warning(f"Record {warning['record_id']}: {warning['type'].replace('_', ' ')}")
    st.dataframe([{"Date": dmy(e["date"]), "Instrument": f"{e['instrument']} {e['version']}", "Score": e["score"],
                   "Status": e["status"]} for e in data["events"]], hide_index=True)
    if st.button("Run agents"):
        run = call("POST", f"/patients/{pid}/agent-runs", json={"operation": "summary"})
        if run:
            st.write("Result:", run["status"].replace("_", " "))
            st.dataframe([{k: e[k] for k in ("agent", "tool", "status", "duration_ms")} for e in run["events"]], hide_index=True)
    report = call("GET", f"/patients/{pid}/report")
    st.download_button("Download report", report["markdown"], report["filename"])

with brain_tab:
    model = base64.b64encode((ROOT / "frontend/public/brain_ar.glb").read_bytes()).decode()
    st.components.v1.html(f"""<script type="module" src="https://cdn.jsdelivr.net/npm/@google/model-viewer@4.1.0/dist/model-viewer.min.js"></script>
<model-viewer src="data:model/gltf-binary;base64,{model}" camera-controls auto-rotate alt="Reference brain"
 style="width:100%;height:560px;background:#0b0d1a"></model-viewer>""", height=580)
    st.caption("Reference brain")

with scan_tab:
    day = st.date_input("Scan date", format="DD-MM-YYYY")
    upload = st.file_uploader("MRI image, PDF or NIfTI", type=["jpg", "jpeg", "png", "pdf", "nii", "gz"])
    if upload and st.button("Upload and analyse"):
        if call("POST", f"/patients/{pid}/scans", files={"file": (upload.name, upload.getvalue())}, data={"scan_date": day.isoformat()}):
            st.success("Scan added.")
    if call("GET", f"/patients/{pid}/scans"):
        run = call("POST", f"/patients/{pid}/agent-runs", json={"operation": "imaging"})
        for scan in (run or {}).get("result", {}).get("scans", []):
            st.write(f"**{dmy(scan['scan_date'])}**: {scan.get('outcome', '')}")
