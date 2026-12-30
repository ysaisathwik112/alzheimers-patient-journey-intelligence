"""Sign-up and password reset by emailed code, and Sign in with Google."""
import hashlib, hmac, os, re, secrets, smtplib, time
from email.message import EmailMessage
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from . import ratelimit
from .models import Account, Assessment, AuditLog, AuthCode, Clinician, Patient, Permission, User
from .security import DISABLED, hash_password, make_token, secret
from .seed import generate

GMAIL = re.compile(r"[a-z0-9.+_-]+@(gmail|googlemail)\.com")
EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[a-z]{2,}")
google_keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs")

def digest(name: str, code: str) -> str:
    return hmac.new(secret().encode(), f"{name}:{code}".encode(), hashlib.sha256).hexdigest()

def deliver(address: str, code: str) -> None:
    user, password = os.getenv("SMTP_USER"), (os.getenv("SMTP_PASSWORD") or "").replace(" ", "")
    if not (user and password):  # local use: only whoever runs the server can read it
        print(f"\n*** Verification code for {address}: {code} (valid 15 minutes) ***\n", flush=True)
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = user, address, "Your verification code"
    msg.set_content(f"Your code is {code}. It expires in 15 minutes.")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(user, password)
        server.send_message(msg)

from .refresh_dates import refresh_synthetic_dates

def create_user(s, name: str, password_hash: str, via: str) -> User:
    """Each new account gets its own synthetic patients, so nothing is shared between accounts."""
    user = User(username=name, password_hash=password_hash)
    s.add(user); s.flush()
    s.add_all([Account(user_id=user.id, via=via), Clinician(user_id=user.id)])
    for code, birth, rows in generate(8, seed=1000 + user.id):
        p = Patient(code=f"U{user.id}-{code[-4:]}", birth_date=birth)
        s.add(p); s.flush()
        s.add(Permission(user_id=user.id, patient_id=p.id))
        s.add_all(Assessment(patient_id=p.id, **r) for r in rows)
    s.flush()
    refresh_synthetic_dates(s)
    return user

class Email(BaseModel):
    email: str = Field(max_length=100)

class Verified(Email):
    code: str = Field(pattern=r"^\d{6}$")
    password: str = Field(min_length=12, max_length=200)

class Google(BaseModel):
    credential: str = Field(max_length=4000)

def build_auth_router(db) -> APIRouter:
    router = APIRouter(prefix="/api/v1/auth")

    @router.get("/config")
    def config():
        return {"google_client_id": os.getenv("GOOGLE_CLIENT_ID"), "email_delivery": bool(os.getenv("SMTP_PASSWORD"))}

    @router.post("/code", status_code=204)
    def send_code(body: Email, request: Request, s=Depends(db)):
        name = body.email.strip().lower()
        if ratelimit.attempt("code:" + (request.client.host if request.client else "?"), name):
            raise HTTPException(429, "Too many requests. Try again later")
        exists = s.scalar(select(User).where(func.lower(User.username) == name))
        # Any email address, plus existing usernames such as APJI (the owner's account)
        if not EMAIL.fullmatch(name) and not exists:
            print(f"Code request refused: {name!r} is not an email address or a known username", flush=True)
            raise HTTPException(422, "Enter a full email address, such as name@gmail.com")
        code = f"{secrets.randbelow(10**6):06d}"
        s.merge(AuthCode(username=name, digest=digest(name, code), expires=time.time() + 900, tries=0))
        s.commit()
        try:
            owner = os.getenv("SMTP_USER")  # a username with no address: mail the owner, who runs the server
            deliver(owner if owner and os.getenv("SMTP_PASSWORD") and not EMAIL.fullmatch(name) else name, code)
        except (OSError, smtplib.SMTPException) as error:
            print(f"Email could not be sent: {error}", flush=True)
            raise HTTPException(502, "Could not send the email. Check the SMTP settings")

    def verify(s, name: str, code: str):
        row = s.get(AuthCode, name)
        if not row or row.expires < time.time() or row.tries >= 5:
            raise HTTPException(400, "Code is invalid or expired. Request a new one")
        row.tries += 1
        s.commit()
        if not hmac.compare_digest(row.digest, digest(name, code)):
            raise HTTPException(400, "Code is invalid or expired. Request a new one")
        s.delete(row)

    @router.post("/register", status_code=201)
    def register(body: Verified, s=Depends(db)):
        name = body.email.strip().lower()
        verify(s, name, body.code)
        if not EMAIL.fullmatch(name) or s.scalar(select(User).where(User.username == name)):
            s.commit()
            raise HTTPException(409, "This account already exists. Sign in or reset the password")
        user = create_user(s, name, hash_password(body.password), "email")
        s.commit()
        return {"access_token": make_token(user.id), "username": name}

    @router.post("/reset", status_code=204)
    def reset(body: Verified, s=Depends(db)):
        name = body.email.strip().lower()
        verify(s, name, body.code)
        user = s.scalar(select(User).where(func.lower(User.username) == name))
        if not user or user.password_hash == DISABLED:
            s.commit()
            raise HTTPException(404, "No active account for this address")
        user.password_hash = hash_password(body.password)
        s.add(AuditLog(user_id=user.id, action="password_reset", patient_id=None, allowed=True))
        s.commit()
        ratelimit.reset()

    @router.post("/google")
    def google(body: Google, s=Depends(db)):
        client = os.getenv("GOOGLE_CLIENT_ID")
        if not client:
            raise HTTPException(503, "Google sign-in is not configured")
        try:
            key = google_keys.get_signing_key_from_jwt(body.credential).key
            claims = jwt.decode(body.credential, key, algorithms=["RS256"], audience=client,
                                issuer=["https://accounts.google.com", "accounts.google.com"])
        except jwt.PyJWTError:
            raise HTTPException(401, "Google sign-in failed")
        name = str(claims.get("email", "")).lower()
        if not claims.get("email_verified") or not GMAIL.fullmatch(name):
            raise HTTPException(401, "Use a verified Gmail account")
        user = s.scalar(select(User).where(User.username == name)) or create_user(s, name, DISABLED + "g", "google")
        if user.password_hash == DISABLED:
            raise HTTPException(401, "Account is disabled")
        s.commit()
        return {"access_token": make_token(user.id), "username": name}

    return router
