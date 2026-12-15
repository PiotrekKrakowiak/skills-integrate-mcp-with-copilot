"""JSON-backed teacher authentication for participant management."""

import hashlib
import hmac
import logging
import secrets
import time
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

TEACHERS_FILE = Path(__file__).with_name("teachers.json")
PASSWORD_ITERATIONS = 600_000
SESSION_SECONDS = 8 * 60 * 60
logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Teacher authentication"])
bearer = HTTPBearer(auto_error=False)
sessions: dict[str, tuple[str, float]] = {}


class PasswordRecord(BaseModel):
    salt: str = Field(pattern=r"^[0-9a-f]{32}$")
    password_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=1024)


def hash_password(password: str) -> PasswordRecord:
    salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), PASSWORD_ITERATIONS
    ).hex()
    return PasswordRecord(salt=salt, password_hash=password_hash)


def load_teachers() -> dict[str, PasswordRecord]:
    try:
        return TypeAdapter(dict[str, PasswordRecord]).validate_json(
            TEACHERS_FILE.read_text(encoding="utf-8")
        )
    except FileNotFoundError as error:
        logger.warning("Teacher credentials are not configured: %s", TEACHERS_FILE)
        raise HTTPException(
            status_code=503, detail="Teacher login has not been configured."
        ) from error
    except (OSError, UnicodeError, ValidationError) as error:
        logger.exception("Unable to load teacher credentials")
        raise HTTPException(
            status_code=503, detail="Teacher login is temporarily unavailable."
        ) from error


dummy_password = hash_password(secrets.token_urlsafe(32))


def require_teacher(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer)
    ],
) -> str:
    token = credentials.credentials if credentials else ""
    session = sessions.get(token)
    if session is None or session[1] <= time.time():
        sessions.pop(token, None)
        raise HTTPException(
            status_code=401,
            detail="Please log in as a teacher.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


TeacherToken = Annotated[str, Depends(require_teacher)]


@router.post("/login")
def login(credentials: LoginRequest, response: Response):
    teachers = load_teachers()
    record = teachers.get(credentials.username, dummy_password)
    actual_hash = hashlib.pbkdf2_hmac(
        "sha256",
        credentials.password.encode(),
        bytes.fromhex(record.salt),
        PASSWORD_ITERATIONS,
    ).hex()
    if (
        not hmac.compare_digest(actual_hash, record.password_hash)
        or credentials.username not in teachers
    ):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    now = time.time()
    for token, session in list(sessions.items()):
        if session[1] <= now:
            sessions.pop(token, None)
    token = secrets.token_urlsafe(32)
    sessions[token] = (credentials.username, now + SESSION_SECONDS)
    response.headers["Cache-Control"] = "no-store"
    return {"token": token, "username": credentials.username}


@router.get("/me")
def current_teacher(token: TeacherToken, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"username": sessions[token][0]}


@router.post("/logout")
def logout(token: TeacherToken):
    sessions.pop(token, None)
    return {"message": "Logged out."}
