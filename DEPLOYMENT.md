# Deployment (Hugging Face Docker Space)

**Cost:** Hugging Face's docs say creating a Docker Space needs a paid plan (PRO, Team or Enterprise), even on CPU Basic hardware. Check https://huggingface.co/pricing before subscribing. No GPU is needed.

1. Create a Space at https://huggingface.co/new-space with SDK **Docker**.
2. In the Space's Settings, under Variables and secrets, add these **secrets**:
   - `SECRET_KEY`: output of `python -c "import secrets;print(secrets.token_hex(32))"`
   - `DEMO_PASSWORD`: 12 or more characters
   For AI answers (optional, may cost money) add the secret `GEMINI_API_KEY` and the variable `GEMINI_MODEL` (a current model ID from https://ai.google.dev/gemini-api/docs/models).
3. Optional variable `DEMO_CLINICIAN=1` lets `demo` review records. Anyone with the password can then change review state.
4. Delete any local `frontend/node_modules`, then from the project folder:

       git init && git add . && git commit -m "Demo"
       git remote add space https://huggingface.co/spaces/USERNAME/SPACENAME
       git push --force space HEAD:main

   `--force` replaces the starter files in the new Space. Sign in to git with a Hugging Face write token; do not store it in the project.

**Data:** the default SQLite database is lost on restart and reseeded. For managed PostgreSQL, set the secret `DATABASE_URL=postgresql+psycopg://...` (untested).

**Before sharing publicly:** use synthetic data only. The sign-in limit is basic; see SECURITY.md.

**Run locally with Docker:**

    docker build -t apji .
    docker run -p 7860:7860 -e SECRET_KEY -e DEMO_PASSWORD -e GEMINI_API_KEY -e GEMINI_MODEL apji

**README images:** Hugging Face may reject PNG files pushed without Git LFS or Xet. Before pushing to a Space, run `git rm -r --cached docs/images` and commit, or track them with LFS. The images will then be missing from the Space page or need LFS.

**Licence:** check the FreeSurfer and MNI ICBM152 terms for the brain images and model before publishing them.

**3D brain:** the Docker build now generates the brain models. Check the FreeSurfer and template licence terms before making a Space public. Add a `STORAGE_KEY` secret to encrypt stored scans.

**Accounts:** on a hosted deployment set `SMTP_USER` and `SMTP_PASSWORD` as secrets, or codes only appear in the server log. A password reset does not end sessions already open (they expire within one hour).

## Streamlit Community Cloud
The Streamlit version (`streamlit_app.py`) is a simpler interface over the same backend: sign-in, patient records, agent runs, report, 3D brain and MRI upload. It has no account creation, password reset or AR launch.

1. Push this folder to a GitHub repository.
2. At https://share.streamlit.io choose **Create app**, the repository, and `streamlit_app.py`. Pick Python 3.12 under advanced settings.
3. Add secrets:

       DEMO_PASSWORD = "12 or more characters"
       SECRET_KEY = "a long random value of 32 or more characters"

Stored data is lost when the app restarts.

## Before pushing to Hugging Face
Hugging Face needs Git LFS for binary files. In the new repository, before the first commit:

    git lfs install
    git lfs track "*.glb" "*.png" "*.jpg" "*.mp4" "*.webm"
