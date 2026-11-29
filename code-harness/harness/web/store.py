"""SQLite store for the Web app: users, sessions, GitHub connections,
projects and jobs. Standard library only.

Note: GitHub access tokens are stored in this file. The file is created
with 0600 permissions and must be treated as a secret by the operator.
"""
from __future__ import annotations

import os
import secrets
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    discord_id TEXT UNIQUE NOT NULL,
    username TEXT NOT NULL,
    avatar TEXT,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS github_connections (
    user_id INTEGER PRIMARY KEY,
    access_token TEXT NOT NULL,
    github_login TEXT,
    connected_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    github_full_name TEXT,
    workspace TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    project_id TEXT NOT NULL,
    task TEXT NOT NULL,
    profile TEXT NOT NULL,
    mode TEXT NOT NULL,
    status TEXT NOT NULL,
    branch TEXT,
    run_dir TEXT,
    diff_stat TEXT,
    final_text TEXT,
    pr_url TEXT,
    error TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);
"""


class Store:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = __import__("threading").Lock()
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        # Migrations for databases created before multi-repo support.
        proj_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(projects)")}
        if "github_repos" not in proj_cols:
            self.conn.execute("ALTER TABLE projects ADD COLUMN github_repos TEXT")
        job_cols = {r[1] for r in self.conn.execute("PRAGMA table_info(jobs)")}
        if "pr_urls" not in job_cols:
            self.conn.execute("ALTER TABLE jobs ADD COLUMN pr_urls TEXT")
        self.conn.commit()
        try:
            os.chmod(self.db_path, 0o600)
        except OSError:
            pass

    def _exec(self, sql: str, params: tuple = ()):
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def _one(self, sql: str, params: tuple = ()):
        with self._lock:
            row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    def _all(self, sql: str, params: tuple = ()):
        with self._lock:
            rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    # users / sessions ---------------------------------------------------------
    def upsert_user(self, discord_id: str, username: str, avatar: str | None) -> dict:
        self._exec(
            "INSERT INTO users(discord_id, username, avatar, created_at) VALUES(?,?,?,?) "
            "ON CONFLICT(discord_id) DO UPDATE SET username=excluded.username, avatar=excluded.avatar",
            (discord_id, username, avatar, int(time.time())))
        return self._one("SELECT * FROM users WHERE discord_id=?", (discord_id,))

    def create_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        self._exec("INSERT INTO sessions(token, user_id, expires_at) VALUES(?,?,?)",
                   (token, user_id, int(time.time()) + 30 * 24 * 3600))
        return token

    def user_for_session(self, token: str | None) -> dict | None:
        if not token:
            return None
        row = self._one("SELECT user_id, expires_at FROM sessions WHERE token=?", (token,))
        if not row or row["expires_at"] < int(time.time()):
            return None
        return self._one("SELECT * FROM users WHERE id=?", (row["user_id"],))

    def drop_session(self, token: str) -> None:
        self._exec("DELETE FROM sessions WHERE token=?", (token,))

    # github -------------------------------------------------------------------
    def set_github(self, user_id: int, token: str, login: str) -> None:
        self._exec(
            "INSERT INTO github_connections(user_id, access_token, github_login, connected_at) "
            "VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET access_token=excluded.access_token, "
            "github_login=excluded.github_login, connected_at=excluded.connected_at",
            (user_id, token, login, int(time.time())))

    def github(self, user_id: int) -> dict | None:
        return self._one("SELECT * FROM github_connections WHERE user_id=?", (user_id,))

    def drop_github(self, user_id: int) -> None:
        self._exec("DELETE FROM github_connections WHERE user_id=?", (user_id,))

    # projects -------------------------------------------------------------------
    def create_project(self, user_id: int, name: str, source: str,
                       github_full_name: str | None, workspace: str,
                       github_repos: list[str] | None = None) -> dict:
        pid = secrets.token_hex(6)
        repos = github_repos or ([github_full_name] if github_full_name else [])
        self._exec("INSERT INTO projects(id, user_id, name, source, github_full_name, github_repos, workspace, created_at) "
                   "VALUES(?,?,?,?,?,?,?,?)",
                   (pid, user_id, name, source, github_full_name,
                    __import__("json").dumps(repos), workspace, int(time.time())))
        return self._one("SELECT * FROM projects WHERE id=?", (pid,))

    def projects_of(self, user_id: int) -> list[dict]:
        return self._all("SELECT * FROM projects WHERE user_id=? ORDER BY created_at DESC", (user_id,))

    def project(self, pid: str) -> dict | None:
        return self._one("SELECT * FROM projects WHERE id=?", (pid,))

    # jobs -----------------------------------------------------------------------
    def create_job(self, user_id: int, project_id: str, task: str,
                   profile: str, mode: str) -> dict:
        jid = secrets.token_hex(6)
        now = int(time.time())
        self._exec("INSERT INTO jobs(id, user_id, project_id, task, profile, mode, status, created_at, updated_at) "
                   "VALUES(?,?,?,?,?,?, 'queued', ?, ?)",
                   (jid, user_id, project_id, task, profile, mode, now, now))
        return self._one("SELECT * FROM jobs WHERE id=?", (jid,))

    def job(self, jid: str) -> dict | None:
        return self._one("SELECT * FROM jobs WHERE id=?", (jid,))

    def jobs_of_project(self, project_id: str, limit: int = 30) -> list[dict]:
        return self._all("SELECT * FROM jobs WHERE project_id=? ORDER BY created_at DESC LIMIT ?",
                         (project_id, limit))

    def queued_jobs(self) -> list[dict]:
        return self._all("SELECT * FROM jobs WHERE status='queued' ORDER BY created_at ASC")

    def active_jobs(self) -> list[dict]:
        return self._all("SELECT * FROM jobs WHERE status='running'")

    def count_user_jobs_since(self, user_id: int, since_ts: int) -> int:
        row = self._one("SELECT COUNT(*) AS c FROM jobs WHERE user_id=? AND created_at>=?",
                        (user_id, since_ts))
        return int(row["c"]) if row else 0

    def update_job(self, jid: str, **fields) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE jobs SET {cols}, updated_at=? WHERE id=?",
                   (*fields.values(), int(time.time()), jid))
