"""Configuration Web UI for AGO CODE HARNESS.

Local-only (127.0.0.1) stdlib HTTP server. Edits the same JSON config the
CLI uses, lists free models and sessions, and can start runs in the
background with a live log.
"""
from __future__ import annotations

import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .agent import AgentRunner
from .config import HarnessConfig, save_config
from .deepai import DeepAIClient, DeepAIError

_RUNS: dict[str, dict] = {}
_RUNS_LOCK = threading.Lock()


def _start_run(cfg: HarnessConfig, project: Path, task: str, profile_name: str,
               mode: str) -> str:
    run_id = uuid.uuid4().hex[:10]
    state = {"id": run_id, "status": "running", "log": [], "result": None}
    with _RUNS_LOCK:
        _RUNS[run_id] = state

    def _log(line: str) -> None:
        state["log"].append(str(line))

    def _work() -> None:
        try:
            profile = cfg.profile(profile_name) or cfg.main
            runner = AgentRunner(cfg, project, log=_log)
            result = runner.run(task, profile, mode=mode, create_branch=True)
            state["result"] = {k: v for k, v in result.items()}
            state["status"] = "done"
        except Exception as exc:  # surfaced in the UI, not swallowed
            state["status"] = "failed"
            state["result"] = {"error": f"{type(exc).__name__}: {exc}"}

    threading.Thread(target=_work, daemon=True).start()
    return run_id


def serve(cfg: HarnessConfig, cfg_path: Path, project: Path, port: int) -> None:
    state = {"cfg": cfg, "models_cache": None}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the console quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json")

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                self._send(200, HTML.encode(), "text/html; charset=utf-8")
            elif path == "/api/config":
                self._json(200, {"path": str(cfg_path), "config": state["cfg"].to_dict()})
            elif path == "/api/models":
                if state["models_cache"] is None:
                    try:
                        state["models_cache"] = [
                            {"id": m.get("id"), "name": m.get("name")}
                            for m in DeepAIClient().free_models()]
                    except DeepAIError as exc:
                        self._json(502, {"error": str(exc)})
                        return
                self._json(200, {"models": state["models_cache"]})
            elif path == "/api/sessions":
                sdir = project / ".ago-harness" / "sessions"
                sessions = []
                if sdir.exists():
                    for f in sorted(sdir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]:
                        try:
                            d = json.loads(f.read_text(encoding="utf-8"))
                            sessions.append({k: d.get(k) for k in
                                             ("id", "task", "profile", "model", "mode", "status", "updated")})
                        except json.JSONDecodeError:
                            continue
                self._json(200, {"sessions": sessions})
            elif path.startswith("/api/run/"):
                run_id = path.rsplit("/", 1)[-1]
                with _RUNS_LOCK:
                    run = _RUNS.get(run_id)
                if run is None:
                    self._json(404, {"error": "run not found"})
                else:
                    self._json(200, run)
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            path = self.path.split("?")[0]
            try:
                body = self._read_json()
            except json.JSONDecodeError:
                self._json(400, {"error": "invalid JSON"})
                return
            if path == "/api/config":
                try:
                    new_cfg = HarnessConfig.from_dict(body.get("config", body))
                except (TypeError, ValueError) as exc:
                    self._json(400, {"error": f"invalid config: {exc}"})
                    return
                state["cfg"] = new_cfg
                save_config(new_cfg, str(cfg_path))
                self._json(200, {"ok": True, "path": str(cfg_path)})
            elif path == "/api/run":
                task = str(body.get("task", "")).strip()
                if not task:
                    self._json(400, {"error": "task is empty"})
                    return
                run_id = _start_run(state["cfg"], project, task,
                                    str(body.get("profile", "main")),
                                    str(body.get("mode", "accept-edits")))
                self._json(200, {"run_id": run_id})
            else:
                self._json(404, {"error": "not found"})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"AGO CODE HARNESS UI: http://127.0.0.1:{port}/  (project: {project}, config: {cfg_path})")
    print("Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


HTML = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AGO CODE HARNESS — 設定</title>
<style>
:root{--bg:#0f1115;--card:#171a21;--line:#2a2f3a;--tx:#e8eaf0;--mut:#9aa3b2;--acc:#5ea8ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);
font-family:system-ui,-apple-system,"Hiragino Sans",sans-serif}
header{padding:16px 20px;border-bottom:1px solid var(--line);display:flex;gap:12px;align-items:baseline}
header h1{font-size:18px;margin:0}header span{color:var(--mut);font-size:12px}
main{max-width:980px;margin:0 auto;padding:16px;display:grid;gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
.card h2{margin:0 0 12px;font-size:15px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
label{display:block;font-size:12px;color:var(--mut);margin-bottom:4px}
input,select,textarea{width:100%;background:#0c0e12;color:var(--tx);border:1px solid var(--line);
border-radius:6px;padding:8px;font-size:13px}
textarea{min-height:64px;resize:vertical}
.tools{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:12px;color:var(--tx)}
.tools label{display:flex;gap:4px;align-items:center;color:var(--tx);margin:0}
.tools input{width:auto}
button{background:var(--acc);color:#06121f;border:0;border-radius:6px;padding:9px 16px;
font-weight:600;cursor:pointer;font-size:13px}
button.sub{background:#242a36;color:var(--tx)}
button.danger{background:#3a2430;color:#ff9db0}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mut{color:var(--mut);font-size:12px}
pre{background:#0c0e12;border:1px solid var(--line);border-radius:6px;padding:10px;
max-height:300px;overflow:auto;font-size:12px;white-space:pre-wrap}
.subhead{display:flex;justify-content:space-between;align-items:center}
.chk{display:flex;gap:6px;align-items:center;font-size:13px;color:var(--tx)}
.chk input{width:auto}
</style></head><body>
<header><h1>AGO CODE HARNESS</h1><span id="cfgpath"></span><span>free モデルのみ</span></header>
<main>
<section class="card"><h2>タスク実行</h2>
<div class="grid">
<div style="grid-column:1/-1"><label>タスク</label><textarea id="run-task" placeholder="例: utils.py の add 関数のバグを直してテストを通して"></textarea></div>
<div><label>プロファイル</label><select id="run-profile"></select></div>
<div><label>モード</label><select id="run-mode">
<option value="plan">plan（計画のみ）</option>
<option value="accept-edits" selected>accept-edits</option>
<option value="auto">auto</option></select></div>
</div>
<div class="row" style="margin-top:10px"><button id="run-btn">実行する</button>
<span class="mut" id="run-status"></span></div>
<pre id="run-log" style="display:none"></pre>
</section>

<section class="card"><h2>メインエージェント</h2><div id="main-form"></div></section>

<section class="card"><div class="subhead"><h2>サブエージェント</h2>
<button class="sub" id="add-sub">＋ 追加</button></div><div id="subs"></div></section>

<section class="card"><h2>全体設定</h2><div class="grid">
<div><label>サブエージェント並行数</label><input type="number" id="set-parallelism" min="1" max="8"></div>
<div><label>同一エラー打ち切り回数</label><input type="number" id="set-sameerr" min="1" max="10"></div>
<div><label>コマンドタイムアウト（秒）</label><input type="number" id="set-timeout" min="10" max="600"></div>
<div><label class="chk"><input type="checkbox" id="set-web"> Web検索を有効にする</label></div>
</div></section>

<div class="row"><button id="save">設定を保存</button><span class="mut" id="save-msg"></span></div>

<section class="card"><h2>最近のセッション</h2><div id="sessions" class="mut">読み込み中…</div></section>
</main>
<datalist id="models"></datalist>
<script>
const ALL_TOOLS=["list_files","read_file","write_file","edit_file","search_code","run_command","web_search","web_fetch"];
let CFG=null, MODELS=[];
const $=id=>document.getElementById(id);
function modelOptions(cur){
  const ids=[...MODELS]; if(cur&&!ids.includes(cur)) ids.unshift(cur);
  return ids.map(id=>`<option value="${id}" ${id===cur?"selected":""}>${id}</option>`).join("");
}
function fillModelSelects(){
  document.querySelectorAll('select[data-k="model"]').forEach(sel=>{sel.innerHTML=modelOptions(sel.value)});
}
function profileForm(p, prefix){
  const tools=ALL_TOOLS.map(t=>`<label><input type="checkbox" data-p="${prefix}" data-k="tool:${t}" ${p.tools.includes(t)?"checked":""}>${t}</label>`).join("");
  return `<div class="grid">
  <div><label>名前</label><input data-p="${prefix}" data-k="name" value="${p.name||""}"></div>
  <div><label>役割</label><input data-p="${prefix}" data-k="role" value="${p.role||""}"></div>
  <div><label>モデル（free から自動取得）</label><select data-p="${prefix}" data-k="model">${modelOptions(p.model||"")}</select></div>
  <div><label>最大ステップ</label><input type="number" data-p="${prefix}" data-k="max_steps" value="${p.max_steps||40}"></div>
  <div><label class="chk"><input type="checkbox" data-p="${prefix}" data-k="enabled" ${p.enabled?"checked":""}> 有効</label></div>
  <div style="grid-column:1/-1"><label>使用ツール</label><div class="tools">${tools}</div></div>
  <div style="grid-column:1/-1"><label>追加 system prompt</label><textarea data-p="${prefix}" data-k="system_prompt_extra">${p.system_prompt_extra||""}</textarea></div>
  </div>`;
}
function readProfile(prefix, base){
  const q=s=>document.querySelector(`[data-p="${prefix}"]${s}`);
  const get=k=>document.querySelector(`[data-p="${prefix}"][data-k="${k}"]`);
  const tools=ALL_TOOLS.filter(t=>{const el=document.querySelector(`[data-p="${prefix}"][data-k="tool:${t}"]`);return el&&el.checked});
  return {name:get("name").value, role:get("role").value, model:get("model").value,
    enabled:get("enabled").checked, max_steps:+get("max_steps").value||40,
    tools,
    system_prompt_extra:get("system_prompt_extra").value};
}
function render(){
  $("main-form").innerHTML=profileForm(CFG.main,"main");
  $("subs").innerHTML=CFG.subagents.map((s,i)=>`<div class="card" style="margin-bottom:10px">
    <div class="subhead"><strong>${s.name||("sub"+i)}</strong>
    <button class="danger" onclick="delSub(${i})">削除</button></div>${profileForm(s,"sub"+i)}</div>`).join("");
  $("set-parallelism").value=CFG.settings.parallelism;
  $("set-sameerr").value=CFG.settings.same_error_limit;
  $("set-timeout").value=CFG.settings.command_timeout;
  $("set-web").checked=CFG.settings.web_search_enabled;
  const names=["main",...CFG.subagents.map(s=>s.name)];
  $("run-profile").innerHTML=names.map(n=>`<option>${n}</option>`).join("");
}
function delSub(i){collect();CFG.subagents.splice(i,1);render()}
function collect(){
  CFG.main=readProfile("main",CFG.main);
  CFG.subagents=CFG.subagents.map((s,i)=>readProfile("sub"+i,s));
  CFG.settings.parallelism=+$("set-parallelism").value||3;
  CFG.settings.same_error_limit=+$("set-sameerr").value||3;
  CFG.settings.command_timeout=+$("set-timeout").value||120;
  CFG.settings.web_search_enabled=$("set-web").checked;
}
$("add-sub").onclick=()=>{collect();CFG.subagents.push({name:"sub"+(CFG.subagents.length+1),role:"",model:MODELS[0]||"glm-5.3-flash",enabled:true,max_steps:20,tools:[...ALL_TOOLS],system_prompt_extra:""});render()};
$("save").onclick=async()=>{collect();
  const r=await fetch("/api/config",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({config:CFG})});
  const j=await r.json();$("save-msg").textContent=r.ok?("保存しました: "+j.path):("エラー: "+j.error)};
let pollTimer=null;
$("run-btn").onclick=async()=>{
  const task=$("run-task").value.trim();if(!task)return;
  const r=await fetch("/api/run",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({task,profile:$("run-profile").value,mode:$("run-mode").value})});
  const j=await r.json();if(!r.ok){$("run-status").textContent="エラー: "+j.error;return}
  $("run-log").style.display="block";$("run-status").textContent="実行中…";
  clearInterval(pollTimer);
  pollTimer=setInterval(async()=>{
    const rr=await fetch("/api/run/"+j.run_id);const s=await rr.json();
    $("run-log").textContent=(s.log||[]).join("\n")+(s.result?("\n\n"+JSON.stringify(s.result,null,1)):"");
    if(s.status!=="running"){$("run-status").textContent="状態: "+s.status;clearInterval(pollTimer);loadSessions()}
  },1500);
};
async function loadSessions(){
  const r=await fetch("/api/sessions");const j=await r.json();
  $("sessions").innerHTML=j.sessions.length?j.sessions.map(s=>
    `<div>${s.updated||""} [${s.status||""}] ${s.profile||""}/${s.model||""} — ${String(s.task||"").slice(0,80)}</div>`).join(""):"まだありません";
}
(async()=>{
  const r=await fetch("/api/config");const j=await r.json();
  CFG=j.config;$("cfgpath").textContent=j.path;render();loadSessions();
  try{const mr=await fetch("/api/models");const mj=await mr.json();
    MODELS=(mj.models||[]).map(m=>m.id);
    fillModelSelects();
  }catch(e){}
})();
</script></body></html>
"""
