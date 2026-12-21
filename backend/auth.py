import hmac
import os
import secrets
import time
from pathlib import Path

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from database import get_db
from models import User



def _load_jwt_secret() -> str:
    """Use JWT_SECRET if it is set, otherwise create a random one for this
    machine and keep it in a git-ignored file. There is no built-in default:
    a secret that is published in the source lets anyone forge a login."""
    secret = os.environ.get("JWT_SECRET", "").strip()
    if secret:
        return secret
    path = Path(__file__).parent / ".jwt_secret"
    if path.exists():
        return path.read_text().strip()
    secret = secrets.token_urlsafe(48)
    path.write_text(secret)
    path.chmod(0o600)
    return secret


JWT_SECRET = _load_jwt_secret()

# People who know this code can sign up as an admin. It is only ever checked
# here on the server. Leave it empty to turn admin sign-up off.
ADMIN_SIGNUP_CODE = os.environ.get("ADMIN_SIGNUP_CODE", "").strip()
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_SECONDS = 60 * 60 * 24 * 30  # 30 days

_bearer = HTTPBearer(auto_error=False)


def is_valid_admin_code(code: str) -> bool:
    return bool(ADMIN_SIGNUP_CODE) and hmac.compare_digest(code.encode(), ADMIN_SIGNUP_CODE.encode())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_token(uid: str) -> str:
    payload = {"uid": uid, "exp": int(time.time()) + JWT_EXPIRY_SECONDS}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> str:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload["uid"]
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    uid = decode_token(creds.credentials)
    user = db.query(User).filter(User.uid == uid).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def decode_token_for_ws(token: str, db: Session) -> User | None:
    """Non-raising variant used by the WebSocket endpoint."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        uid = payload["uid"]
    except jwt.PyJWTError:
        return None
    return db.query(User).filter(User.uid == uid).first()
