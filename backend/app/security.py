import hashlib, hmac, os, time
import jwt

DISABLED = "00:00"  # never matches any password

def secret() -> str:
    key = os.getenv("SECRET_KEY", "")
    if len(key) < 32:
        raise RuntimeError("SECRET_KEY must be set (32+ characters)")
    return key

def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    return salt.hex() + ":" + hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()

def verify_password(pw: str, stored: str) -> bool:
    if stored.startswith(DISABLED):
        return False
    salt, digest = stored.split(":")
    got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
    return hmac.compare_digest(got, digest)

def make_token(user_id: int) -> str:
    return jwt.encode({"sub": str(user_id), "exp": int(time.time()) + 3600}, secret(), "HS256")

def read_token(token: str) -> int:
    return int(jwt.decode(token, secret(), algorithms=["HS256"], options={"require": ["exp", "sub"]})["sub"])
