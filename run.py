"""One-command setup and start (CPU only):  python run.py
Needs Python 3.12+, Node 22+ and internet on first run. Optional: Tesseract for scanned documents."""
import base64, getpass, hashlib, os, secrets, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

def run(*cmd, cwd=ROOT):
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)

def settings() -> dict:
    path = ROOT / ".env.local"
    found = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                found[key.strip()] = value.strip()
    missing = {}
    if not found.get("SECRET_KEY"):
        missing["SECRET_KEY"] = secrets.token_hex(32)
    if not (found.get("DEMO_PASSWORD") or os.getenv("DEMO_PASSWORD")):
        password = ""
        while len(password) < 12:
            password = getpass.getpass("Choose a password for user 'APJI' (12+ characters): ")
        missing["DEMO_PASSWORD"] = password
    if not found.get("STORAGE_KEY"):  # encrypts stored scans; keep .env.local safe
        missing["STORAGE_KEY"] = base64.urlsafe_b64encode(os.urandom(32)).decode()
    for key in ("GEMINI_API_KEY", "GEMINI_MODEL", "SMTP_USER", "SMTP_PASSWORD", "GOOGLE_CLIENT_ID"):
        if key not in found:
            missing[key] = ""  # blank line in .env.local, ready to fill in
    if missing:
        with path.open("a") as f:
            f.writelines(f"\n{k}={v}" for k, v in missing.items())
        path.chmod(0o600)
    return {**found, **missing}

def digest(*paths) -> str:
    h = hashlib.sha256()
    for base in paths:
        for f in sorted(base.rglob("*") if base.is_dir() else [base]):
            if f.is_file() and f.suffix != ".glb":
                h.update(f.relative_to(ROOT).as_posix().encode() + f.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()

def changed(stamp: Path, value: str) -> bool:
    return not stamp.exists() or stamp.read_text() != value

def setup_email():
    import smtplib
    from email.message import EmailMessage
    address = input("Your Gmail address: ").strip()
    password = input("16-letter App Password from myaccount.google.com/apppasswords (shown so you can paste it): ").replace(" ", "")
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = address, address, "APJI email test"
    message.set_content("Email sending works.")
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(address, password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        raise SystemExit(f"Gmail refused or could not be reached, nothing saved: {error}")
    path = ROOT / ".env.local"
    lines = path.read_text().splitlines() if path.exists() else []
    lines = [x for x in lines if not x.startswith(("SMTP_USER=", "SMTP_PASSWORD="))]
    path.write_text("\n".join(lines + [f"SMTP_USER={address}", f"SMTP_PASSWORD={password}"]))
    print("Test mail sent and settings saved.")

def main():
    if "--email" in sys.argv:
        return setup_email()
    found = settings()  # ask for the password first, before any waiting
    if not found.get("SMTP_PASSWORD") and "SMTP_SKIP" not in found and sys.stdin.isatty() and "--check" not in sys.argv:
        print("\nSign-up and reset codes can be emailed to you. This needs a Gmail App Password.")
        if input("Set up email now? (y/N): ").strip().lower() == "y":
            try:
                setup_email()
            except SystemExit as error:
                print(error)
            found = settings()
        else:
            print("Skipped. Codes will print in this window. Run 'python run.py --email' any time.")
            with (ROOT / ".env.local").open("a") as f:
                f.write("\nSMTP_SKIP=1\n")
    if not PY.exists():
        run(sys.executable, "-m", "venv", ".venv")
    files = ["backend/requirements-run.txt"] + (["backend/requirements-model.txt"] if found.get("OASIS_MODEL_PATH") else [])
    stamp, wanted = ROOT / ".venv/.requirements", digest(*[ROOT / f for f in files])
    if changed(stamp, wanted):
        print("Installing Python packages (first run only)...", flush=True)
        run(PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "uv")
        run(PY, "-m", "uv", "pip", "install", "-q", "--python", PY, *[x for f in files for x in ("-r", f)])
        stamp.write_text(wanted)
    if not (ROOT / "frontend/public/brain_ar.glb").exists():
        run(PY, "-m", "pip", "install", "-q", "-r", "scripts/requirements.txt")
        run(PY, "-m", "pip", "install", "-q", "--no-deps", "nilearn==0.14.1")
        run(PY, "scripts/build_brain.py")
    web = ROOT / "frontend"
    stamp, wanted = web / "dist/.stamp", digest(web / "src", web / "public", web / "index.html", web / "package-lock.json")
    if changed(stamp, wanted):
        npm = shutil.which("npm")
        if not npm:
            raise SystemExit("Install Node.js 22 or newer, then run again")
        run(npm, "ci", "--no-audit", "--no-fund", cwd=web)
        run(npm, "run", "build", cwd=web)
        stamp.write_text(wanted)
    for model in (web / "public").glob("*.glb"):
        shutil.copy(model, web / "dist" / model.name)
    env = {"DEMO_CLINICIAN": "1", **os.environ, **{k: v for k, v in found.items() if v}}
    server = subprocess.Popen([str(PY), "start.py"], cwd=ROOT / "backend", env=env)
    try:
        if "--check" in sys.argv:
            for _ in range(180):
                if server.poll() is not None:
                    raise SystemExit("Server stopped during startup")
                try:
                    urllib.request.urlopen("http://localhost:7860/health")
                    print("CHECK OK")
                    return
                except OSError:
                    time.sleep(0.5)
            raise SystemExit("Server did not become healthy")
        print("Open http://localhost:7860  (user: APJI). Stop with Ctrl+C.")
        server.wait()
    finally:
        server.terminate()

if __name__ == "__main__":
    main()
