---
title: Alzheimers Patient Journey Intelligence
sdk: docker
app_port: 7860
---

# Alzheimer's Patient Journey Intelligence

**Status: partial research prototype.**

> Experimental. Outputs may be incomplete or incorrect and must not be used as a diagnosis or as a replacement for qualified healthcare professionals.

## The Alzheimer’s journey

A common description of how the disease progresses. It is educational: people differ widely, and this platform does not assign a stage.

```mermaid
flowchart TD
  A["Preclinical<br/>brain changes, no noticeable symptoms"] --> B["Mild cognitive impairment<br/>measurable decline, daily life largely independent"]
  B --> C["Mild dementia<br/>memory and planning problems affect daily tasks"]
  C --> D["Moderate dementia<br/>growing need for help with daily activities"]
  D --> E["Severe dementia<br/>full-time care"]
```

Not everyone with mild cognitive impairment goes on to develop dementia, and it has causes other than Alzheimer’s disease. Background: [National Institute on Aging](https://www.nia.nih.gov/health/alzheimers-and-dementia).

## 3D brain

<img src="docs/images/brain-reference.png" alt="Glass brain with a glowing stylised hippocampus" width="480">

| AR model (browser preview) | Viewer with standard views |
|---|---|
| <img src="docs/images/brain-ar.png" alt="AR glass brain model" width="360"> | <img src="docs/images/brain-studio.png" alt="3D brain viewer with six views" width="360"> |

A generic template brain for education. The glowing hippocampus is **stylised to match the project artwork, not anatomically accurate**, and nothing here is a patient’s scan.

## Sign-in, sign-up and password reset

![Login page with neuron video background](docs/images/login.png)

New users register with a Gmail address and a 6-digit code, and get their own 8 synthetic patients. Without email settings, the code is printed in the server window. Optional lines for `.env.local`:

    SMTP_USER=you@gmail.com
    SMTP_PASSWORD=your-gmail-app-password
    GOOGLE_CLIENT_ID=your-id.apps.googleusercontent.com

`SMTP_*` sends codes by email. `GOOGLE_CLIENT_ID` shows the Google sign-in button (create a Web OAuth client in Google Cloud and add `http://localhost:7860` as an authorised JavaScript origin).

## Screenshots (synthetic data)

**Dashboard**

![Dashboard](docs/images/dashboard.png)

**3D brain viewer**

![3D brain viewer with standard views](docs/images/brain-studio.png)

**MRI image upload and quality analysis** (no disease detection)

![Image upload and quality analysis, using a drawn test pattern](docs/images/scan-analysis.png)

**AR model** (shown in the browser preview; not tested on a phone)

![Blue AR brain model with brainstem and cerebellum](docs/images/brain-ar.png)

**Patient journey**

![Assessment trends for a synthetic patient](docs/images/patient-journey.png)

## Works
- **Records:** synthetic patients, assessment timeline, visits, medications, consent, search, dashboard, report download.
- **Review:** clinicians confirm or reject records; originals are kept.
- **Workflow:** LangGraph supervisor with stored step logs; the "auto" request is planned by Gemini when configured, otherwise by keywords.
- **Documents:** TXT, PDF, DOCX score extraction with approval (weak: see EVALUATION.md).
- **Knowledge:** keyword search, research library, optional Gemini answers (never run against the live service).
- **Imaging:** NIfTI, DICOM, JPG, PNG and PDF MRI intake with previews (images and PDFs are pictures only, without measurements); generic glass-brain viewer with illustrative heatmap and AR (AR untested on devices).
- **Models:** experiments, and an optional OASIS research estimate.

## Not done
MRI segmentation and measurements, patient-specific 3D, LLM agents beyond supervisor planning, Qdrant and biomedical embeddings, deep learning, Redis, cloud object storage, admin interface, verified container, PostgreSQL and Space deployment.

## Quick start (CPU only, no GPU)
    python run.py
Needs Python 3.12+ and Node 22+. It installs everything, builds the 3D brain and the interface, asks for a password and starts http://localhost:7860.
To add Gemini later, put `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env.local` and restart. AI answers also need recorded external AI consent.
Version 1.6 scope: the items under "Not done" are not included.

## Settings in .env.local
- `GEMINI_API_KEY`, `GEMINI_MODEL`: AI answers and Gemini planning for "auto" agent runs.
- `SMTP_USER`, `SMTP_PASSWORD` (Gmail address and app password): emails sign-up and reset codes. Without them the codes appear in the server window.
- `GOOGLE_CLIENT_ID`: shows the "Sign in with Google" button. Add http://localhost:7860 as an authorised origin.

Run `python run.py --email` once to send sign-up and reset codes by Gmail (needs a Google App Password). Later starts skip installing and building.

Streamlit: `pip install -r requirements.txt`, set `DEMO_PASSWORD`, then `streamlit run streamlit_app.py`. Deployment steps are in DEPLOYMENT.md.

## Run by hand (Linux or macOS)
    cd frontend && npm ci && npm run build
    cd ../backend
    pip install -r requirements.txt
    export SECRET_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")
    read -s DEMO_PASSWORD && export DEMO_PASSWORD   # 12+ characters
    DEMO_CLINICIAN=1 python start.py                # http://localhost:7860, user: APJI

## Optional
- **Scanned documents:** install Tesseract (`apt-get install tesseract-ocr`). English only; OCR lines are marked for checking.
- **3D model:** `pip install -r scripts/requirements.txt && pip install --no-deps nilearn==0.14.1 && python scripts/build_brain.py`, before building the frontend.
- **AI answers:** set `GEMINI_API_KEY` and `GEMINI_MODEL`; record external AI consent for the patient.
- **OASIS estimate:** `pip install -r requirements-model.txt`, train with `experiments/kaggle.py`, set `OASIS_MODEL_PATH`.
- **Accounts:** `python -m app.users add NAME --role viewer --patients SYN-0001`.

## Test
    cd backend && python -m pytest -q
    cd .. && pip install -r experiments/requirements.txt && python -m pytest -q experiments
    pip install playwright==1.63.0 && playwright install chromium && python -m pytest -q e2e

## Documents
SYSTEM_ARCHITECTURE, AGENT_ARCHITECTURE, DATABASE_SCHEMA, API_DOCUMENTATION, DATASET_CARDS, MODEL_CARDS, EVALUATION, SECURITY, DEPLOYMENT, LIMITATIONS, DEMO (all `.md`).
