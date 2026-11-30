"""AGO CODE HARNESS Web app (DESIGN.md §1.6).

- Discord login is required. GitHub is connected per user (connector
  style): the harness only ever acts with the user's own connection.
- Jobs run in worker subprocesses whose environment holds no DeepAI key,
  no GitHub token and no Discord secret. Model calls go through the
  model gateway (per-run token, free-only enforced server-side).
- Shipping (branch push + PR) happens in the gate, server-side, only
  when the user approves from the run page.

Configuration via environment:
  AGO_WEB_DATA            data directory (default ./web-data)
  AGO_WEB_BASE_URL        public base URL for OAuth callbacks
  DISCORD_CLIENT_ID / DISCORD_CLIENT_SECRET
  GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET
  AGO_HARNESS_DEV_LOGIN=1 enable /auth/dev (testing only, never in prod)
  AGO_WEB_MAX_CONCURRENT  global running jobs (default 10)
  AGO_WEB_PER_USER        running jobs per user (default 3)
  AGO_WEB_DAILY_TASKS     jobs per user per day (default 20)
  AGO_HARNESS_FAKE_MODEL=1 scripted fake model (tests)
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, time as dtime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..agent import child_repos
from ..config import HarnessConfig, load_config, save_config
from ..deepai import DeepAIError
from .gateway import ModelGateway
from .pages import app_html
from .store import Store

ROOT = Path(__file__).resolve().parents[2]
SECRET_PATTERNS = [
    re.compile(r"(api[_-]?key|secret|password|access[_-]?token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]", re.I),
    re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
]


def project_repos(project: dict) -> list[str]:
    """All GitHub repos of a project (multi-repo aware, legacy fallback)."""
    raw = project.get("github_repos")
    if raw:
        try:
            repos = json.loads(raw)
            if isinstance(repos, list) and repos:
                return [str(r) for r in repos]
        except (json.JSONDecodeError, TypeError):
            pass
    return [project["github_full_name"]] if project.get("github_full_name") else []


def project_json(project: dict) -> dict:
    out = dict(project)
    out["repos"] = project_repos(project)
    return out


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _http_json(url: str, *, method: str = "GET", token: str | None = None,
               data: dict | None = None, form: dict | None = None,
               accept: str = "application/json") -> tuple[int, dict]:
    headers = {"Accept": accept, "User-Agent": "AGO-CODE-HARNESS"}
    body = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        body = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw or "{}")
        except json.JSONDecodeError:
            return exc.code, {"raw": raw[:500]}


def _git(cwd: Path, *args: str, timeout: int = 300) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(cwd), *args],
                          capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


class WebApp:
    def __init__(self, port: int):
        self.port = port
        self.data = Path(os.environ.get("AGO_WEB_DATA", "./web-data")).resolve()
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / "jobs").mkdir(exist_ok=True)
        (self.data / "projects").mkdir(exist_ok=True)
        self.store = Store(self.data / "app.db")
        self.gateway = ModelGateway()
        self.base_url = os.environ.get("AGO_WEB_BASE_URL", f"http://127.0.0.1:{port}")
        bp = os.environ.get("AGO_WEB_BASE_PATH", "").strip()
        self.base_path = ("/" + bp.strip("/")) if bp.strip("/") else ""
        self.dev_login = bool(os.environ.get("AGO_HARNESS_DEV_LOGIN"))
        self.max_concurrent = _env_int("AGO_WEB_MAX_CONCURRENT", 10)
        self.per_user = _env_int("AGO_WEB_PER_USER", 3)
        self.daily_tasks = _env_int("AGO_WEB_DAILY_TASKS", 20)
        self.config_file = str(self.data / "harness-config.json")
        self._procs: dict[str, subprocess.Popen] = {}
        self._tokens: dict[str, str] = {}
        self._oauth_states: dict[str, float] = {}
        self._lock = threading.Lock()
        self._stop = False

    def public_url(self, path: str) -> str:
        return f"{self.base_url}{self.base_path}{path}"

    # -- harness config ---------------------------------------------------------
    def harness_config(self) -> HarnessConfig:
        cfg, _ = load_config(self.config_file)
        return cfg

    # -- repositories -----------------------------------------------------------
    def repo_units(self, project: dict) -> list[dict]:
        """Git working units of a project: the workspace itself for the
        single-repo layout, or one unit per repo subdirectory for the
        multi-repo layout. Each unit: {"dir": Path, "full": str | None}."""
        ws = Path(project["workspace"])
        if (ws / ".git").exists():
            return [{"dir": ws, "full": project.get("github_full_name")}]
        by_name: dict[str, str] = {}
        for full in project_repos(project):
            by_name.setdefault(full.split("/")[-1], full)
        units = []
        for sub in child_repos(ws):
            full = by_name.get(sub.name)
            if full is None:
                for cand, f in by_name.items():
                    if sub.name.startswith(cand + "-"):
                        full = f
                        break
            units.append({"dir": sub, "full": full})
        return units

    # -- job lifecycle ------------------------------------------------------------
    def submit_job(self, user: dict, project: dict, task: str, profile: str, mode: str) -> dict:
        since = int(datetime.combine(datetime.now().date(), dtime.min).timestamp())
        if self.store.count_user_jobs_since(user["id"], since) >= self.daily_tasks:
            raise ValueError(f"daily task limit reached ({self.daily_tasks}/day; provisional quota)")
        return self.store.create_job(user["id"], project["id"], task, profile, mode)

    def _start_job(self, job: dict) -> None:
        project = self.store.project(job["project_id"])
        workspace = Path(project["workspace"])
        job_dir = self.data / "jobs" / job["id"]
        job_dir.mkdir(parents=True, exist_ok=True)
        branch = f"harness/{job['id']}"
        units = self.repo_units(project) or [{"dir": workspace, "full": project.get("github_full_name")}]
        git_units = [u for u in units if (u["dir"] / ".git").exists()]
        run_workspace = workspace
        if git_units:
            # Grok Bot shape: many Bots work the same machine in parallel.
            # A git-backed project gives every job its own worktree on its
            # own branch; the base workspace is never touched by a run.
            wt_root = job_dir / "wt"
            for unit in git_units:
                d = unit["dir"]
                target = wt_root if len(git_units) == 1 else wt_root / d.name
                _, st = _git(d, "status", "--porcelain")
                if not [ln for ln in st.splitlines()
                        if ln.strip() and ".ago-harness" not in ln]:
                    for cand in ("main", "master"):
                        code, _ = _git(d, "checkout", "-q", cand)
                        if code == 0:
                            break
                if target.exists():
                    _git(d, "worktree", "remove", "--force", str(target))
                    shutil.rmtree(target, ignore_errors=True)
                target.parent.mkdir(parents=True, exist_ok=True)
                code, out = _git(d, "worktree", "add", "-B", branch,
                                 str(target), "HEAD")
                if code != 0:
                    self.store.update_job(
                        job["id"], status="failed",
                        error=f"worktree creation failed in {d.name}: {out[:300]}")
                    return
            run_workspace = wt_root
        else:
            # no git: the shared workspace itself is the work area, so
            # keep the unshipped-changes guard and the branch checkout
            for unit in units:
                d = unit["dir"]
                code, status_out = _git(d, "status", "--porcelain")
                dirty = [ln for ln in status_out.splitlines()
                         if ln.strip() and ".ago-harness" not in ln]
                if code == 0 and dirty:
                    self.store.update_job(
                        job["id"], status="failed",
                        error=f"workspace has unshipped changes in {d.name}; "
                              "ship or discard the previous run first")
                    return
                code, out = _git(d, "checkout", "-q", "-B", branch)
                if code != 0:
                    self.store.update_job(
                        job["id"], status="failed",
                        error=f"branch creation failed in {d.name}: {out[:300]}")
                    return
        token = self.gateway.register(job["id"])
        self._tokens[job["id"]] = token
        spec = {
            "task": job["task"], "profile_name": job["profile"], "mode": job["mode"],
            "session_id": f"web-{project['id']}-{job['profile']}", "resume": True,
            "workspace": str(run_workspace),
            "state_dir": str(workspace / ".ago-harness"),
            "config": self.harness_config().to_dict(),
            "gateway_url": f"http://127.0.0.1:{self.port}{self.base_path}",
            "gateway_token": token,
            "log_path": str(job_dir / "log.txt"),
            "result_path": str(job_dir / "result.json"),
        }
        spec_path = job_dir / "spec.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "HOME": str(self.data),
               "LANG": "C.UTF-8"}
        out_fh = (job_dir / "worker.out").open("ab")
        proc = subprocess.Popen(
            [sys.executable, "-m", "harness.web.worker", str(spec_path)],
            cwd=ROOT, env=env, stdout=out_fh, stderr=subprocess.STDOUT)
        self._procs[job["id"]] = proc
        self.store.update_job(job["id"], status="running", branch=branch)

    def _poll_jobs(self) -> None:
        for jid, proc in list(self._procs.items()):
            if proc.poll() is None:
                continue
            del self._procs[jid]
            token = self._tokens.pop(jid, None)
            if token:
                self.gateway.revoke(token)
            result_path = self.data / "jobs" / jid / "result.json"
            result = {}
            if result_path.exists():
                try:
                    result = json.loads(result_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    result = {}
            if result.get("status") == "completed":
                self.store.update_job(jid, status="done", run_dir=result.get("run_dir"),
                                      diff_stat=result.get("diff_stat"),
                                      final_text=result.get("final_text"))
            elif result:
                note = result.get("error") or f"runner status: {result.get('status')}"
                self.store.update_job(jid, status="done" if result.get("final_text") else "failed",
                                      run_dir=result.get("run_dir"),
                                      diff_stat=result.get("diff_stat"),
                                      final_text=result.get("final_text"), error=note)
            else:
                self.store.update_job(jid, status="failed",
                                      error="worker exited without a result (see worker.out)")

    def dispatcher(self) -> None:
        while not self._stop:
            try:
                self._poll_jobs()
                active = self.store.active_jobs()
                if len(active) < self.max_concurrent:
                    user_counts: dict[int, int] = {}
                    busy_projects: set[str] = set()
                    par_cache: dict[str, bool] = {}

                    def parallel_ok(pid: str) -> bool:
                        if pid not in par_cache:
                            par_cache[pid] = self._project_parallel_ok(pid)
                        return par_cache[pid]

                    for j in active:
                        user_counts[j["user_id"]] = user_counts.get(j["user_id"], 0) + 1
                        if not parallel_ok(j["project_id"]):
                            busy_projects.add(j["project_id"])
                    for job in self.store.queued_jobs():
                        if len(active) >= self.max_concurrent:
                            break
                        if user_counts.get(job["user_id"], 0) >= self.per_user:
                            continue
                        if job["project_id"] in busy_projects:
                            continue
                        self._start_job(job)
                        active.append(job)
                        user_counts[job["user_id"]] = user_counts.get(job["user_id"], 0) + 1
                        if not parallel_ok(job["project_id"]):
                            busy_projects.add(job["project_id"])
            except Exception:
                pass  # dispatcher must never die; job states remain consistent
            time.sleep(1)

    def _project_parallel_ok(self, project_id: str) -> bool:
        """Git-backed projects run jobs in parallel (per-job worktrees);
        anything else stays exclusive to its shared workspace."""
        project = self.store.project(project_id)
        if not project:
            return False
        return any((u["dir"] / ".git").exists()
                   for u in self.repo_units(project))

    def _job_units(self, job: dict, project: dict) -> list[dict]:
        """Repo units a job's changes live in: its worktree when one was
        created, else the project workspace (pre-worktree jobs)."""
        wt = self.data / "jobs" / job["id"] / "wt"
        if wt.exists():
            view = dict(project)
            view["workspace"] = str(wt)
            return self.repo_units(view)
        return self.repo_units(project)

    # -- git publishing ---------------------------------------------------------------
    # Two callers share these helpers: the manual shipping gate (the user's
    # button) and the agent's own push_changes / create_pull_request tools
    # (the agent holds PR authority — user decision 2026-11-30). Either way
    # the user's GitHub token stays on this server; the guardrails below
    # (secret scan, .github/workflows refusal — the OAuth token has no
    # workflow scope) apply to both paths.
    def _unit_changes(self, d: Path) -> list[str]:
        _, status_out = _git(d, "status", "--porcelain")
        return [ln[3:].strip() for ln in status_out.splitlines()
                if ln.strip() and ".ago-harness" not in ln]

    def _guard_push(self, d: Path, changed: list[str]) -> None:
        for path in changed:
            if path.startswith(".github/workflows/"):
                raise ValueError(f"refused: {path} is under .github/workflows/ (gate rule)")
        _, default = _git(d, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        base = default.strip().removeprefix("origin/")
        diffs = [_git(d, "diff", "HEAD")[1]]
        if base:
            diffs.append(_git(d, "diff", f"origin/{base}...HEAD")[1])
        for diff in diffs:
            for ln in diff.splitlines():
                if ln.startswith("+") and not ln.startswith("+++"):
                    for pat in SECRET_PATTERNS:
                        if pat.search(ln):
                            raise ValueError(
                                "refused: the diff looks like it contains a secret (gate rule)")

    def _push_unit(self, token: str, unit: dict, branch: str,
                   commit_message: str) -> bool:
        """Commit pending changes (if any) and push HEAD to the job branch.
        Returns True when the unit had pending changes to commit."""
        d, full = unit["dir"], unit["full"]
        changed = self._unit_changes(d)
        self._guard_push(d, changed)
        if changed:
            _git(d, "add", "-A", "--", ".", ":(exclude).ago-harness")
            code, out = _git(d, "-c", "user.email=harness@agobot.app",
                             "-c", "user.name=AGO CODE HARNESS",
                             "commit", "-q", "-m", commit_message)
            if code != 0:
                raise ValueError(f"commit failed in {full}: {out[:300]}")
        authed = f"https://x-access-token:{token}@github.com/{full}.git"
        code, out = _git(d, "push", authed, f"HEAD:refs/heads/{branch}")
        if code != 0:
            raise ValueError(f"push failed for {full} (see server log)")
        return bool(changed)

    def _create_pr(self, token: str, conn: dict, unit: dict, branch: str,
                   title: str, body: str) -> str:
        full = unit["full"]
        _, repo_info = _http_json(f"https://api.github.com/repos/{full}", token=token)
        base = repo_info.get("default_branch", "main")
        code, pr = _http_json(f"https://api.github.com/repos/{full}/pulls", method="POST",
                              token=token,
                              data={"title": title[:70], "head": branch, "base": base,
                                    "body": body[:3000] + "\n\n— AGO CODE HARNESS"})
        if code == 422:  # PR may already exist for this branch
            _, prs = _http_json(
                f"https://api.github.com/repos/{full}/pulls?head={urllib.parse.quote(conn['github_login'] + ':' + branch)}",
                token=token)
            if isinstance(prs, list) and prs:
                pr = prs[0]
                code = 200
        if code not in (200, 201) or not pr.get("html_url"):
            raise ValueError(f"PR creation failed for {full}: HTTP {code}")
        return pr["html_url"]

    def ship(self, user: dict, job: dict) -> dict:
        project = self.store.project(job["project_id"])
        if not project or project["user_id"] != user["id"]:
            raise ValueError("project not found")
        if project["source"] != "github":
            raise ValueError("only GitHub projects can ship a PR")
        conn = self.store.github(user["id"])
        if not conn:
            raise ValueError("GitHub is not connected")
        token = conn["access_token"]
        branch = job["branch"] or f"harness/{job['id']}"
        units = [u for u in self._job_units(job, project) if u["full"]]
        if not units:
            raise ValueError("no GitHub repository in this project")
        pr_urls: list[str] = []
        for unit in units:
            if not self._unit_changes(unit["dir"]):
                continue
            self._push_unit(token, unit, branch,
                            f"AGO CODE HARNESS: {job['task'][:60]}")
            pr_urls.append(self._create_pr(token, conn, unit, branch,
                                           job["task"],
                                           job.get("final_text") or ""))
        if not pr_urls:
            raise ValueError("no changes to ship")
        self.store.update_job(job["id"], pr_url=pr_urls[0],
                              pr_urls=json.dumps(pr_urls))
        return {"pr_url": pr_urls[0], "pr_urls": pr_urls}

    def agent_git(self, run_token: str | None, payload: dict,
                  make_pr: bool) -> tuple[int, dict]:
        """Backs the agent's push_changes / create_pull_request tools.
        Authenticated by the per-run gateway token; acts on that job's
        project with the project owner's GitHub connection."""
        job_id = self.gateway.job_id_for(run_token)
        if not job_id:
            return 401, {"error": "invalid run token"}
        job = self.store.job(job_id)
        project = self.store.project(job["project_id"]) if job else None
        if not project:
            return 404, {"error": "job or project not found"}
        if project["source"] != "github":
            return 400, {"error": "only GitHub projects can publish"}
        conn = self.store.github(project["user_id"])
        if not conn:
            return 400, {"error": "GitHub is not connected"}
        token = conn["access_token"]
        branch = job["branch"] or f"harness/{job['id']}"
        units = [u for u in self._job_units(job, project) if u["full"]]
        want = payload.get("repo")
        if want:
            # models pass the GitHub repo name as often as the directory
            # name; accept either
            units = [u for u in units
                     if u["dir"].name == want
                     or (u["full"] or "").split("/")[-1] == want]
            if not units:
                return 400, {"error": f"repository not in this project: {want}"}
        try:
            pushed: list[str] = []
            pr_urls: list[str] = []
            for unit in units:
                had = self._push_unit(token, unit, branch,
                                      str(payload.get("message")
                                          or f"AGO CODE HARNESS: {job['task'][:60]}"))
                if had:
                    pushed.append(unit["full"])
                if make_pr:
                    pr_urls.append(self._create_pr(
                        token, conn, unit, branch,
                        str(payload.get("title") or job["task"]),
                        str(payload.get("body") or job.get("final_text") or "")))
            if make_pr and pr_urls:
                self.store.update_job(job["id"], pr_url=pr_urls[0],
                                      pr_urls=json.dumps(pr_urls))
            return 200, {"ok": True, "branch": branch, "pushed": pushed,
                         "pr_urls": pr_urls}
        except ValueError as exc:
            return 400, {"error": str(exc)}


def make_handler(app: WebApp):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        # -- plumbing ---------------------------------------------------------
        def _send(self, code, body: bytes, ctype="text/html; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(),
                       "application/json")

        def _redirect(self, location, extra=None):
            self._send(302, b"", extra={"Location": location, **(extra or {})})

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

        def _user(self):
            cookie = self.headers.get("Cookie") or ""
            token = None
            for part in cookie.split(";"):
                part = part.strip()
                if part.startswith("ago_session="):
                    token = part.split("=", 1)[1]
            return app.store.user_for_session(token), token

        def _create_project(self, user, body):
            try:
                project = _create_project_impl(app, user, body)
            except ValueError as exc:
                return self._json(400, {"error": str(exc)})
            return self._json(200, {"project": project_json(project)})

        def _require_user(self):
            user, _ = self._user()
            if not user:
                self._json(401, {"error": "login required"})
                return None
            return user

        def _set_session(self, user_id: int):
            token = app.store.create_session(user_id)
            return {"Set-Cookie": f"ago_session={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000"}

        # -- OAuth ---------------------------------------------------------------
        def _oauth_start(self, kind: str):
            if kind == "discord":
                cid = os.environ.get("DISCORD_CLIENT_ID")
                if not cid:
                    self._json(500, {"error": "DISCORD_CLIENT_ID is not configured on the server"})
                    return
                state = secrets.token_urlsafe(16)
                app._oauth_states[state] = time.time()
                q = urllib.parse.urlencode({
                    "client_id": cid, "redirect_uri": app.public_url("/auth/discord/callback"),
                    "response_type": "code", "scope": "identify", "state": state})
                self._redirect(f"https://discord.com/api/oauth2/authorize?{q}")
            else:
                cid = os.environ.get("GITHUB_CLIENT_ID")
                if not cid:
                    self._json(500, {"error": "GITHUB_CLIENT_ID is not configured on the server"})
                    return
                user = self._require_user()
                if not user:
                    return
                state = secrets.token_urlsafe(16)
                app._oauth_states[state] = time.time()
                q = urllib.parse.urlencode({
                    "client_id": cid, "redirect_uri": app.public_url("/auth/github/callback"),
                    "scope": "repo", "state": state})
                self._redirect(f"https://github.com/login/oauth/authorize?{q}")

        def _oauth_callback(self, kind: str, query: dict):
            state = (query.get("state") or [""])[0]
            if state not in app._oauth_states or time.time() - app._oauth_states.pop(state, 0) > 600:
                self._json(400, {"error": "invalid OAuth state"})
                return
            code = (query.get("code") or [""])[0]
            if kind == "discord":
                _, tok = _http_json("https://discord.com/api/oauth2/token", method="POST", form={
                    "client_id": os.environ.get("DISCORD_CLIENT_ID", ""),
                    "client_secret": os.environ.get("DISCORD_CLIENT_SECRET", ""),
                    "grant_type": "authorization_code", "code": code,
                    "redirect_uri": app.public_url("/auth/discord/callback")})
                access = tok.get("access_token")
                if not access:
                    self._json(502, {"error": "Discord token exchange failed"})
                    return
                _, me = _http_json("https://discord.com/api/users/@me", token=access)
                if not me.get("id"):
                    self._json(502, {"error": "Discord user fetch failed"})
                    return
                user = app.store.upsert_user(str(me["id"]), me.get("username", "user"),
                                             me.get("avatar"))
                self._redirect(app.base_path + "/", extra=self._set_session(user["id"]))
            else:
                user, _ = self._user()
                if not user:
                    self._redirect(app.base_path + "/")
                    return
                _, tok = _http_json("https://github.com/login/oauth/access_token", method="POST", form={
                    "client_id": os.environ.get("GITHUB_CLIENT_ID", ""),
                    "client_secret": os.environ.get("GITHUB_CLIENT_SECRET", ""),
                    "code": code, "redirect_uri": app.public_url("/auth/github/callback")})
                access = tok.get("access_token")
                if not access:
                    self._json(502, {"error": "GitHub token exchange failed"})
                    return
                _, gh_user = _http_json("https://api.github.com/user", token=access)
                app.store.set_github(user["id"], access, gh_user.get("login", ""))
                self._redirect(app.base_path + "/")

        # -- routing ---------------------------------------------------------------
        def _strip(self, path: str) -> str | None:
            bp = app.base_path
            if not bp:
                return path
            if path == bp:
                return "/"
            if path.startswith(bp + "/"):
                return path[len(bp):]
            return None

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            path, query = parsed.path, urllib.parse.parse_qs(parsed.query)
            path = self._strip(path)
            if path is None:
                return self._json(404, {"error": "not found"})
            try:
                self._get(path, query)
            except Exception as exc:
                self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

        def _get(self, path, query):
            if path == "/auth/discord":
                return self._oauth_start("discord")
            if path == "/auth/github":
                return self._oauth_start("github")
            if path == "/auth/discord/callback":
                return self._oauth_callback("discord", query)
            if path == "/auth/github/callback":
                return self._oauth_callback("github", query)
            if path == "/auth/dev":
                if not app.dev_login:
                    return self._json(404, {"error": "dev login is disabled"})
                user = app.store.upsert_user("dev-user", "dev", None)
                return self._redirect(app.base_path + "/", extra=self._set_session(user["id"]))
            if path == "/auth/logout":
                _, token = self._user()
                if token:
                    app.store.drop_session(token)
                return self._redirect(app.base_path + "/", extra={"Set-Cookie": "ago_session=; Path=/; Max-Age=0"})
            if path == "/internal/model/models":
                token = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
                code, body = app.gateway.handle_models(token)
                return self._json(code, body)
            if path == "/logo.png":
                logo = ROOT / "assets" / "logo.png"
                if logo.exists():
                    return self._send(200, logo.read_bytes(), "image/png")
                return self._send(404, b"not found", "text/plain")
            if path in ("/", "/dashboard") or path.startswith("/project/") or path.startswith("/run/"):
                return self._send(200, app_html(app.base_path).encode())
            if path == "/settings":
                user, _ = self._user()
                if not user:
                    return self._redirect(app.base_path + "/")
                return self._send(200, app_html(app.base_path).encode())
            if path == "/api/me":
                user, _ = self._user()
                gh = app.store.github(user["id"]) if user else None
                return self._json(200, {
                    "user": {"id": user["id"], "username": user["username"]} if user else None,
                    "github": gh["github_login"] if gh else None,
                    "dev_login": app.dev_login})
            if path.startswith("/api/"):
                user = self._require_user()
                if not user:
                    return
                return self._api_get(user, path)
            return self._json(404, {"error": "not found"})

        def _api_get(self, user, path):
            if path == "/api/config":
                cfg, _ = load_config(app.config_file)
                return self._json(200, {"path": app.config_file, "config": cfg.to_dict()})
            if path == "/api/models":
                try:
                    models = [{"id": m.get("id"), "name": m.get("name")}
                              for m in app.gateway.client.free_models()]
                    return self._json(200, {"models": models})
                except DeepAIError as exc:
                    return self._json(502, {"error": str(exc)})
            if path == "/api/github/repos":
                conn = app.store.github(user["id"])
                if not conn:
                    return self._json(400, {"error": "GitHub is not connected"})
                code, repos = _http_json(
                    "https://api.github.com/user/repos?per_page=100&sort=updated",
                    token=conn["access_token"])
                if code != 200 or not isinstance(repos, list):
                    return self._json(502, {"error": "GitHub repo list failed"})
                return self._json(200, {"repos": [
                    {"full_name": r["full_name"], "private": r["private"]} for r in repos]})
            if path == "/api/projects":
                return self._json(200, {"projects": [project_json(p)
                                                     for p in app.store.projects_of(user["id"])]})
            if path.startswith("/api/projects/"):
                pid = path.split("/")[3]
                project = app.store.project(pid)
                if not project or project["user_id"] != user["id"]:
                    return self._json(404, {"error": "project not found"})
                return self._json(200, {"project": project_json(project),
                                        "runs": app.store.jobs_of_project(pid)})
            if path.startswith("/api/runs/"):
                jid = path.split("/")[3]
                job = app.store.job(jid)
                if not job or job["user_id"] != user["id"]:
                    return self._json(404, {"error": "run not found"})
                log_file = app.data / "jobs" / jid / "log.txt"
                log = log_file.read_text(encoding="utf-8", errors="replace")[-20000:] \
                    if log_file.exists() else ""
                diff = ""
                if job.get("run_dir"):
                    patch = Path(job["run_dir"]) / "diff.patch"
                    if patch.exists():
                        diff = patch.read_text(encoding="utf-8", errors="replace")[:100000]
                return self._json(200, {"job": job, "log": log, "diff": diff})
            return self._json(404, {"error": "not found"})

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            path = self._strip(parsed.path)
            if path is None:
                return self._json(404, {"error": "not found"})
            try:
                self._post(path)
            except Exception as exc:
                self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

        def _post(self, path):
            if path == "/internal/git/push":
                bearer = self.headers.get("Authorization", "")[7:]
                code, body = app.agent_git(bearer, self._body(), False)
                return self._json(code, body)
            if path == "/internal/git/pull-request":
                bearer = self.headers.get("Authorization", "")[7:]
                code, body = app.agent_git(bearer, self._body(), True)
                return self._json(code, body)
            if path == "/internal/model/chat":
                token = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
                code, body = app.gateway.handle_chat(token, self._body())
                return self._json(code, body)
            if path == "/internal/model/check":
                token = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
                code, body = app.gateway.handle_check(token, self._body())
                return self._json(code, body)
            user = self._require_user()
            if not user:
                return
            body = self._body()
            if path == "/api/config":
                try:
                    cfg = HarnessConfig.from_dict(body.get("config", body))
                except (TypeError, ValueError) as exc:
                    return self._json(400, {"error": f"invalid config: {exc}"})
                save_config(cfg, app.config_file)
                return self._json(200, {"ok": True, "path": app.config_file})
            if path == "/api/projects":
                return self._create_project(user, body)
            if path.startswith("/api/projects/") and path.endswith("/runs"):
                pid = path.split("/")[3]
                project = app.store.project(pid)
                if not project or project["user_id"] != user["id"]:
                    return self._json(404, {"error": "project not found"})
                task = str(body.get("task", "")).strip()
                if not task:
                    return self._json(400, {"error": "task is empty"})
                try:
                    job = app.submit_job(user, project, task,
                                         str(body.get("profile", "main")),
                                         str(body.get("mode", "accept-edits")))
                except ValueError as exc:
                    return self._json(429, {"error": str(exc)})
                return self._json(200, {"job": job})
            if path.startswith("/api/runs/") and path.endswith("/ship"):
                jid = path.split("/")[3]
                job = app.store.job(jid)
                if not job or job["user_id"] != user["id"]:
                    return self._json(404, {"error": "run not found"})
                if job["status"] != "done":
                    return self._json(400, {"error": "run is not finished"})
                try:
                    result = app.ship(user, job)
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                return self._json(200, result)
            return self._json(404, {"error": "not found"})

    return Handler


def serve(port: int) -> None:
    app = WebApp(port)
    threading.Thread(target=app.dispatcher, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    print(f"AGO CODE HARNESS Web: http://127.0.0.1:{port}{app.base_path}/  (data: {app.data})")
    print(f"Discord login: {'configured' if os.environ.get('DISCORD_CLIENT_ID') else 'NOT configured'}"
          f" / GitHub: {'configured' if os.environ.get('GITHUB_CLIENT_ID') else 'NOT configured'}"
          f" / dev login: {'ON' if app.dev_login else 'off'}"
          f" / fake model: {'ON' if os.environ.get('AGO_HARNESS_FAKE_MODEL') else 'off'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        app._stop = True


def _create_project_impl(app: WebApp, user: dict, body: dict) -> dict:
    name = str(body.get("name", "project")).strip() or "project"
    source = str(body.get("source", "blank"))
    workspace_root = app.data / "projects" / str(user["id"])
    workspace_root.mkdir(parents=True, exist_ok=True)
    tmp_ws = workspace_root / f"tmp-{secrets.token_hex(4)}"
    if source == "github":
        conn = app.store.github(user["id"])
        if not conn:
            raise ValueError("GitHub is not connected")
        repos_in = body.get("github_full_names") or [body.get("github_full_name", "")]
        repos: list[str] = []
        for item in repos_in:
            full = str(item or "")
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", full):
                raise ValueError(f"invalid repository name: {full}")
            if full not in repos:
                repos.append(full)
        if not repos:
            raise ValueError("no repository selected")
        if len(repos) > 5:
            raise ValueError("at most 5 repositories per project (provisional limit)")

        def _clone(full: str, dest: Path) -> None:
            authed = f"https://x-access-token:{conn['access_token']}@github.com/{full}.git"
            proc = subprocess.run(["git", "clone", "-q", authed, str(dest)],
                                  capture_output=True, text=True, timeout=600)
            if proc.returncode != 0:
                raise ValueError(f"git clone failed: {full}")
            _git(dest, "remote", "set-url", "origin", f"https://github.com/{full}.git")

        if len(repos) == 1:
            _clone(repos[0], tmp_ws)
        else:
            # Multi-repo layout: container dir, one subdirectory per repo.
            tmp_ws.mkdir(parents=True, exist_ok=True)
            used: set[str] = set()
            for full in repos:
                sub = full.split("/")[-1]
                base_name, n = sub, 2
                while sub in used:
                    sub = f"{base_name}-{n}"
                    n += 1
                used.add(sub)
                _clone(full, tmp_ws / sub)
            listing = "\n".join(f"- {r}" for r in repos)
            (tmp_ws / "README.md").write_text(
                f"# {name}\n\nMulti-repo project:\n{listing}\n", encoding="utf-8")
        project = app.store.create_project(user["id"], name, "github", repos[0],
                                           str(tmp_ws), github_repos=repos)
    else:
        tmp_ws.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(tmp_ws)], check=True, timeout=60)
        (tmp_ws / "README.md").write_text(f"# {name}\n", encoding="utf-8")
        _git(tmp_ws, "add", "-A")
        _git(tmp_ws, "-c", "user.email=harness@agobot.app", "-c", "user.name=AGO CODE HARNESS",
             "commit", "-q", "-m", "Initial commit")
        project = app.store.create_project(user["id"], name, "blank", None, str(tmp_ws))
    final_ws = workspace_root / project["id"]
    tmp_ws.rename(final_ws)
    app.store._exec("UPDATE projects SET workspace=? WHERE id=?", (str(final_ws), project["id"]))
    project["workspace"] = str(final_ws)
    return project
