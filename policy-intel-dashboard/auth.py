"""
auth.py — JWT + bcrypt 认证模块（MVP，本地运行）
- 用户表：users(id, username, password_hash, created_at)
- JWT 存 httpOnly Cookie
- 密码哈希：passlib[bcrypt]
"""
import sqlite3
import os
from datetime import datetime, timedelta, timezone
from typing import Optional
from pathlib import Path

from passlib.context import CryptContext
from jose import JWTError, jwt
from fastapi import Cookie, HTTPException, status

# ── 配置 ──────────────────────────────────────────────────
SECRET_KEY = os.environ.get("POLICY_SECRET_KEY", "local-only-secret-change-me-pls-2024")
ALGORITHM  = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 天

DB_PATH = Path(__file__).parent / "data" / "policy.db"

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── DB 初始化 ─────────────────────────────────────────────
def init_users_table():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            username     TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at   TEXT DEFAULT (datetime('now', 'localtime'))
        )
    """)
    conn.commit()
    conn.close()

def _get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

# ── 密码 ──────────────────────────────────────────────────
def hash_password(plain: str) -> str:
    return pwd_ctx.hash(plain)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_ctx.verify(plain, hashed)

# ── 用户 CRUD ─────────────────────────────────────────────
def create_user(username: str, password: str) -> dict:
    """创建用户，返回用户 dict；若用户名已存在抛 ValueError"""
    if len(username) < 2:
        raise ValueError("用户名至少 2 个字符")
    if len(password) < 6:
        raise ValueError("密码至少 6 位")
    hashed = hash_password(password)
    conn = _get_conn()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?,?)",
            (username.strip(), hashed)
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, username, created_at FROM users WHERE username=?",
            (username.strip(),)
        ).fetchone()
        return dict(row)
    except sqlite3.IntegrityError:
        raise ValueError(f"用户名「{username}」已存在")
    finally:
        conn.close()

def get_user(username: str) -> Optional[dict]:
    conn = _get_conn()
    try:
        row = conn.execute(
            "SELECT id, username, password_hash, created_at FROM users WHERE username=?",
            (username.strip(),)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def authenticate_user(username: str, password: str) -> Optional[dict]:
    user = get_user(username)
    if not user:
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return user

# ── JWT ───────────────────────────────────────────────────
def create_access_token(user_id: int, username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub":      str(user_id),
        "username": username,
        "exp":      expire,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

# ── FastAPI 依赖 ───────────────────────────────────────────
def get_current_user(access_token: Optional[str] = Cookie(default=None)) -> dict:
    """FastAPI Depends 用：从 cookie 解析当前用户，未登录抛 401"""
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_token(access_token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token 无效或已过期，请重新登录",
        )
    return {"id": int(payload["sub"]), "username": payload["username"]}

def get_optional_user(access_token: Optional[str] = Cookie(default=None)) -> Optional[dict]:
    """可选鉴权（未登录返回 None，不抛异常）"""
    if not access_token:
        return None
    payload = decode_token(access_token)
    if not payload:
        return None
    return {"id": int(payload["sub"]), "username": payload["username"]}
