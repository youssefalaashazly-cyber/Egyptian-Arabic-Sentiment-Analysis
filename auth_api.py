"""Account endpoints that the web/ pages call. Included by server.py.

POST /api/register        {username, email, password}      -> 200 | 409 {field} | 422
POST /api/login           {identity, password, remember}   -> {token, user} | 401
GET  /api/me              Authorization: Bearer <token>    -> {user} | 401
POST /api/logout          Authorization: Bearer <token>    -> 200
POST /api/forgot          {email}                          -> always 200 (never reveals who is registered)
POST /api/reset-password  {token, password}                -> 200 | 400
POST /api/change-password Bearer + {current, password}     -> {token} | 401 | 403 (wrong current password)
POST /api/reset-direct    {email, password}                -> demo-style reset by email, no verification (set ALLOW_DIRECT_RESET=0 to disable)

Profile / settings / history (all need Authorization: Bearer <token>):
POST   /api/profile        {username}                -> {user} | 409 | 422
POST   /api/avatar         {image: "data:image/..."} -> {user} | 422
DELETE /api/avatar                                   -> {user}
GET    /api/settings                                 -> {save_history}
POST   /api/settings       {save_history}            -> {save_history}
GET    /api/history?limit&offset&label                     -> {items, stats}
DELETE /api/history/{id}                             -> 200 | 404
DELETE /api/history                                  -> 200 (clears everything)
POST   /api/logout-all                               -> {token} (every other device is signed out)
POST   /api/delete-account {password}                -> 200 | 403
"""

import base64
import binascii
import logging
import os
import re
import unicodedata

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, field_validator

import db

log = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/api")


def _username_ok(v: str) -> bool:
    # Any language: letters (L), combining marks (M, e.g. Arabic diacritics), digits (N) and "_".
    # A single space between words is allowed. Emojis, symbols and punctuation are rejected. Same rule as web/auth.js.
    if not 3 <= len(v) <= 20 or "  " in v:
        return False
    return all(c in "_ " or unicodedata.category(c)[0] in "LMN" for c in v)


EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def _password(v: str) -> str:
    # Same rule as web/auth.js: 8+ chars, with a letter and a digit.
    if len(v) < 8 or not any(unicodedata.category(c)[0] == "L" for c in v) or not any(unicodedata.category(c)[0] == "N" for c in v):
        raise ValueError("weak password")
    return v


class RegisterIn(BaseModel):
    username: str
    email: str
    password: str

    @field_validator("username")
    @classmethod
    def _u(cls, v):
        v = v.strip()
        if not _username_ok(v):
            raise ValueError("invalid username")
        return v

    @field_validator("email")
    @classmethod
    def _e(cls, v):
        v = v.strip()
        if not EMAIL_RE.match(v):
            raise ValueError("invalid email")
        return v

    _p = field_validator("password")(classmethod(lambda cls, v: _password(v)))


class LoginIn(BaseModel):
    identity: str
    password: str
    remember: bool = False


class ForgotIn(BaseModel):
    email: str


class ResetIn(BaseModel):
    token: str
    password: str

    _p = field_validator("password")(classmethod(lambda cls, v: _password(v)))


class ChangePasswordIn(BaseModel):
    current: str
    password: str

    _p = field_validator("password")(classmethod(lambda cls, v: _password(v)))


class ResetDirectIn(BaseModel):
    email: str
    password: str

    _p = field_validator("password")(classmethod(lambda cls, v: _password(v)))


class ProfileIn(BaseModel):
    username: str

    @field_validator("username")
    @classmethod
    def _u(cls, v):
        v = v.strip()
        if not _username_ok(v):
            raise ValueError("invalid username")
        return v


MAX_AVATAR_CHARS = 400_000  # the page shrinks photos to ~256px first, so real ones are far smaller
AVATAR_RE = re.compile(r"^data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)$")
AVATAR_MAGIC = {"png": b"\x89PNG", "jpeg": b"\xff\xd8\xff", "webp": b"RIFF"}


class AvatarIn(BaseModel):
    image: str

    @field_validator("image")
    @classmethod
    def _img(cls, v):
        m = AVATAR_RE.match(v) if len(v) <= MAX_AVATAR_CHARS else None
        if not m:
            raise ValueError("invalid image")
        try:
            raw = base64.b64decode(m.group(2), validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("invalid image")
        if not raw.startswith(AVATAR_MAGIC[m.group(1)]):  # the bytes must really be that image type
            raise ValueError("invalid image")
        return v


class SettingsIn(BaseModel):
    save_history: bool


class DeleteAccountIn(BaseModel):
    password: str


def _public(user) -> dict:
    return {
        "id": user["id"],
        "username": user["username"],
        "email": user["email"],
        "avatar": user["avatar"],
        "created_at": user["created_at"],
        "save_history": bool(user["save_history"]),
    }


def current_user(authorization: str | None):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not logged in.")
    user = db.user_for_session(authorization[7:].strip())
    if not user:
        raise HTTPException(status_code=401, detail="Session expired.")
    return user


@router.post("/register")
def register(body: RegisterIn):
    try:
        db.create_user(body.username, body.email, body.password)
    except ValueError as taken:
        raise HTTPException(status_code=409, detail={"field": str(taken)})
    return {"ok": True}


@router.post("/login")
def login(body: LoginIn):
    user = db.find_user(body.identity.strip())
    if not user or not db.verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong username/email or password.")
    return {"token": db.create_session(user["id"], body.remember), "user": _public(user)}


@router.get("/me")
def me(authorization: str | None = Header(default=None)):
    return {"user": _public(current_user(authorization))}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None)):
    if authorization and authorization.lower().startswith("bearer "):
        db.delete_session(authorization[7:].strip())
    return {"ok": True}


@router.post("/change-password")
def change_password(body: ChangePasswordIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if not db.verify_password(body.current, user["password_hash"]):
        raise HTTPException(status_code=403, detail="Current password is wrong.")
    db.set_password(user["id"], body.password)  # this logs out every device...
    return {"token": db.create_session(user["id"])}  # ...so give this one a fresh session


@router.post("/forgot")
def forgot(body: ForgotIn):
    user = db.find_user(body.email.strip())
    if user:
        token = db.create_reset_token(user["id"])
        # No email service yet: the link is printed in the server console.
        log.info("Password reset link: /reset.html?token=%s", token)
    return {"ok": True}


@router.post("/reset-password")
def reset_password(body: ResetIn):
    user_id = db.consume_reset_token(body.token)
    if user_id is None:
        raise HTTPException(status_code=400, detail="Invalid or expired link.")
    db.set_password(user_id, body.password)
    return {"ok": True}


@router.post("/reset-direct")
def reset_direct(body: ResetDirectIn):
    if os.getenv("ALLOW_DIRECT_RESET") == "0":
        raise HTTPException(status_code=403, detail="Disabled.")
    user = db.find_user(body.email.strip())
    if not user:
        raise HTTPException(status_code=404, detail="Email not found.")
    db.set_password(user["id"], body.password)
    return {"ok": True}


# ---------- profile ----------
@router.post("/profile")
def update_profile(body: ProfileIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    try:
        db.set_username(user["id"], body.username)
    except ValueError:
        raise HTTPException(status_code=409, detail={"field": "username"})
    return {"user": _public(db.user_by_id(user["id"]))}


@router.post("/avatar")
def set_avatar(body: AvatarIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    db.set_avatar(user["id"], body.image)
    return {"user": _public(db.user_by_id(user["id"]))}


@router.delete("/avatar")
def remove_avatar(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    db.set_avatar(user["id"], None)
    return {"user": _public(db.user_by_id(user["id"]))}


# ---------- settings ----------
@router.get("/settings")
def get_settings(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    return {"save_history": bool(user["save_history"])}


@router.post("/settings")
def update_settings(body: SettingsIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    db.set_save_history(user["id"], body.save_history)
    return {"save_history": body.save_history}


@router.post("/logout-all")
def logout_all(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    db.delete_all_sessions(user["id"])
    return {"token": db.create_session(user["id"])}  # keep this device signed in


@router.post("/delete-account")
def delete_account(body: DeleteAccountIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if not db.verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=403, detail="Password is wrong.")
    db.delete_user(user["id"])
    return {"ok": True}


# ---------- history ("Recent") ----------
@router.get("/history")
def get_history(limit: int = 50, offset: int = 0, label: str | None = None, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    return {
        "items": db.list_analyses(user["id"], limit, offset, label),
        "stats": db.analysis_stats(user["id"]),
    }


@router.delete("/history/{analysis_id}")
def delete_history_item(analysis_id: int, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if not db.delete_analysis(user["id"], analysis_id):
        raise HTTPException(status_code=404, detail="Not found.")
    return {"ok": True}


@router.delete("/history")
def clear_history(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    db.clear_analyses(user["id"])
    return {"ok": True}


def record_analysis(authorization: str | None, text: str, result: dict) -> None:
    """Called by /api/analyze: keep the result in the signed-in user's history (never breaks the analysis)."""
    try:
        if not authorization or not authorization.lower().startswith("bearer "):
            return
        user = db.user_for_session(authorization[7:].strip())
        if user and user["save_history"]:
            db.add_analysis(user["id"], text, result["label"], result["scores"])
    except Exception:  # noqa: BLE001 - history is a bonus, the answer must still be returned
        log.exception("Could not save analysis history")
