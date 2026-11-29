"""HTML for the Web app: one shell (sidebar + views) in a Muse-style UI.

Views are client-side: dashboard, project (chat-style run thread with a
composer), and settings — all inside the same shell with a collapsible
sidebar / hamburger navigation.
"""

STYLE = """
:root{--bg:#f6f6f3;--card:#ffffff;--line:#e7e4de;--tx:#1b1b1f;--mut:#76736c;
--acc:#e0531f;--ink:#17171c;--soft:#f1f0ec;--shadow:0 1px 2px rgba(27,27,31,.05),0 4px 16px rgba(27,27,31,.05)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);
font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif;
-webkit-font-smoothing:antialiased}
a{color:var(--acc)}
.layout{display:flex;min-height:100vh}
aside{width:264px;flex-shrink:0;background:#fff;border-right:1px solid var(--line);
position:sticky;top:0;height:100vh;display:flex;flex-direction:column;
padding:14px 12px;gap:4px;transition:margin-left .2s ease;z-index:40}
body.sb-collapsed aside{margin-left:-264px}
.side-head{display:flex;gap:10px;align-items:center;padding:4px 8px 12px}
.side-head img{width:34px;height:34px;border-radius:10px}
.side-head strong{font-size:13.5px;letter-spacing:.02em;display:block}
.side-head span{font-size:11px;color:var(--mut)}
nav{display:grid;gap:2px;overflow-y:auto}
.nav-item{display:flex;gap:8px;align-items:center;padding:8px 10px;border-radius:10px;
color:var(--tx);text-decoration:none;font-size:13.5px;cursor:pointer;border:0;background:none;text-align:left;width:100%}
.nav-item:hover{background:var(--soft)}
.nav-item.active{background:var(--soft);font-weight:650}
.nav-item .nm{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.side-label{font-size:11px;color:var(--mut);padding:12px 10px 4px}
.side-foot{margin-top:auto;border-top:1px solid var(--line);padding:10px 8px 2px;
display:flex;gap:8px;align-items:center;font-size:12px;color:var(--mut)}
.side-foot a{color:var(--mut)}
.scrim{display:none}
.main-wrap{flex:1;min-width:0;display:flex;flex-direction:column}
.topbar{position:sticky;top:0;z-index:20;background:rgba(246,246,243,.86);
backdrop-filter:blur(10px);display:flex;align-items:center;gap:10px;
padding:10px 16px;border-bottom:1px solid var(--line)}
.topbar .ttl{font-size:14.5px;font-weight:650}
.topbar .sp{flex:1}
.topbar span{color:var(--mut);font-size:12px}
.burger{background:#fff;border:1px solid var(--line);width:36px;height:36px;
border-radius:10px;display:grid;place-items:center;cursor:pointer;color:var(--tx);padding:0;flex-shrink:0}
.burger:hover{background:var(--soft)}
main{max-width:880px;width:100%;margin:0 auto;padding:20px 16px 32px;display:grid;gap:14px;align-content:start}
body.logged-out aside,body.logged-out .topbar{display:none}
body.logged-out main{max-width:420px;margin-top:10vh}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;
padding:18px 20px;box-shadow:var(--shadow)}
.card h2{margin:0 0 12px;font-size:15px;font-weight:650}
.card h3{font-size:13px;margin:16px 0 8px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
label{display:block;font-size:12px;color:var(--mut);margin-bottom:5px}
input,select,textarea{width:100%;background:#fff;color:var(--tx);border:1px solid var(--line);
border-radius:12px;padding:9px 12px;font-size:13px;outline:none;font-family:inherit}
input:focus,select:focus,textarea:focus{border-color:#c9c4b8;box-shadow:0 0 0 3px rgba(224,83,31,.14)}
textarea{min-height:56px;resize:vertical}
button,.btn{background:var(--ink);color:#fff;border:1px solid var(--ink);border-radius:999px;
padding:9px 18px;font-weight:600;cursor:pointer;font-size:13px;text-decoration:none;display:inline-block}
button:hover,.btn:hover{opacity:.88}
button.sub,.btn.sub{background:#fff;color:var(--tx);border:1px solid var(--line)}
button.danger{background:#fdf0ef;color:#b3261e;border:1px solid #f3d4d1}
button.small,.btn.small{padding:5px 12px;font-size:12px}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mut{color:var(--mut);font-size:12px}
pre{background:var(--soft);border:1px solid var(--line);border-radius:12px;padding:12px;
max-height:420px;overflow:auto;font-size:12px;white-space:pre-wrap;line-height:1.55}
.item{border:1px solid var(--line);border-radius:14px;padding:11px 14px;margin-bottom:8px;background:#fff}
.item:hover{border-color:#d8d4cb}
.item a{color:var(--tx);text-decoration:none;font-weight:600}
.badge{font-size:11px;background:var(--soft);border-radius:99px;padding:2px 9px;color:var(--mut)}
.tools{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:12px}
.tools label{display:flex;gap:4px;align-items:center;color:var(--tx);margin:0}
.tools input{width:auto}
.subhead{display:flex;justify-content:space-between;align-items:center}
.chk{display:flex;gap:6px;align-items:center;font-size:13px;color:var(--tx)}
.chk input{width:auto}
.repo-list{max-height:230px;overflow-y:auto;border:1px solid var(--line);border-radius:12px;padding:6px;display:grid;gap:2px}
.repo-item{display:flex;gap:8px;align-items:center;padding:6px 8px;border-radius:8px;font-size:13px;cursor:pointer;margin:0;color:var(--tx)}
.repo-item:hover{background:var(--soft)}
.repo-item input{width:auto}
.thread{display:grid;gap:20px}
.exch{display:grid;gap:8px}
.msg-meta{font-size:11px;color:var(--mut)}
.msg-user{justify-self:end;background:var(--ink);color:#fff;border-radius:18px 18px 4px 18px;
padding:10px 14px;max-width:80%;white-space:pre-wrap;font-size:14px;line-height:1.5;word-break:break-word}
.exch .u-wrap{display:grid;justify-items:end;gap:4px}
.msg-ai{justify-self:start;width:min(100%,780px);background:#fff;border:1px solid var(--line);
border-radius:18px 18px 18px 4px;padding:14px 16px;box-shadow:var(--shadow);display:grid;gap:10px}
.msg-ai .body{white-space:pre-wrap;font-size:13.5px;line-height:1.65;word-break:break-word}
.dot{width:8px;height:8px;border-radius:99px;display:inline-block;flex-shrink:0}
.dot.queued{background:#b8b2a7}.dot.running{background:#e8a13a;animation:pulse 1.2s infinite}
.dot.done{background:#3d9d63}.dot.failed{background:#c0392b}
@keyframes pulse{50%{opacity:.35}}
.status-line{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--mut);flex-wrap:wrap}
.err{color:#b3261e;font-size:12.5px;white-space:pre-wrap}
.composer{background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:var(--shadow);
padding:10px;display:grid;gap:8px;position:sticky;bottom:12px;z-index:5}
.composer textarea{border:0;box-shadow:none;resize:none;min-height:44px;padding:4px 6px}
.composer textarea:focus{box-shadow:none}
.composer .ctl{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.composer select{width:auto;padding:6px 10px;border-radius:999px;font-size:12.5px}
.composer .send{margin-left:auto}
.login-card{text-align:center;display:grid;gap:12px;justify-items:center;padding:32px 24px}
.login-card img{width:72px;height:72px;border-radius:20px}
.hidden{display:none!important}
@media (max-width:860px){
  aside{position:fixed;left:0;top:0;transform:translateX(-105%);transition:transform .2s ease;box-shadow:var(--shadow)}
  body.sb-open aside{transform:none}
  body.sb-collapsed aside{margin-left:0}
  body.sb-open .scrim{display:block;position:fixed;inset:0;background:rgba(20,20,25,.35);z-index:30}
  .msg-user{max-width:92%}
}
"""

APP_HTML = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AGO CODE HARNESS</title><link rel="icon" href="__BASE__/logo.png"><style>__STYLE__</style></head><body>
<div class="layout">
<aside id="sidebar">
  <div class="side-head"><img src="__BASE__/logo.png" alt=""><div>
  <strong>AGO CODE HARNESS</strong><span>free モデルだけで回す</span></div></div>
  <nav>
    <button class="nav-item" data-nav="/">ダッシュボード</button>
    <div class="side-label">プロジェクト</div>
    <div id="side-projects"></div>
    <button class="nav-item" data-nav="/settings">設定</button>
  </nav>
  <div class="side-foot"><span id="who"></span><span style="flex:1"></span>
  <a href="__BASE__/auth/logout" id="logout" class="hidden">ログアウト</a></div>
</aside>
<div class="scrim" id="scrim"></div>
<div class="main-wrap">
  <div class="topbar"><button class="burger" id="burger" aria-label="メニュー">
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
  </button><span class="ttl" id="view-title">AGO CODE HARNESS</span><div class="sp"></div><span id="top-who"></span></div>
  <main id="app">読み込み中…</main>
</div>
</div>
<datalist id="models"></datalist>
<script>
const BASE="__BASE__";
const $=s=>document.querySelector(s);
async function api(path, opts={}){
  const r=await fetch(BASE+path,{headers:{"Content-Type":"application/json"},...opts});
  const j=await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(j.error||("HTTP "+r.status));
  return j;
}
function escapeHtml(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function fmtTime(ts){if(!ts) return "";const d=new Date(ts*1000);
  return (d.getMonth()+1)+"/"+d.getDate()+" "+String(d.getHours()).padStart(2,"0")+":"+String(d.getMinutes()).padStart(2,"0")}
function prLinks(r){try{const u=JSON.parse(r.pr_urls||"[]");if(u.length) return u}catch(e){}
  return r.pr_url?[r.pr_url]:[]}
let ME=null, CFG=null, PROJECTS=[], REPOS=[], pollTimer=null, curProject=null, focusRun=null;

async function boot(){
  ME=await api("/api/me");
  if(!ME.user){
    document.body.classList.add("logged-out");
    $("#app").innerHTML=`<section class="card login-card">
    <img src="__BASE__/logo.png" alt="">
    <h2 style="margin:0">AGO CODE HARNESS</h2>
    <p class="mut" style="margin:0">free モデルだけで回すコーディングエージェント。<br>利用には Discord ログインが必要です。</p>
    <a class="btn" href="__BASE__/auth/discord">Discord でログイン</a>
    ${ME.dev_login?'<a class="btn sub" href="__BASE__/auth/dev">開発用ログイン（テスト環境）</a>':""}
    </section>`;
    return;
  }
  $("#who").textContent=ME.user.username;
  $("#top-who").textContent=ME.user.username+(ME.github?(" / GitHub: "+ME.github):"");
  $("#logout").classList.remove("hidden");
  CFG=(await api("/api/config")).config;
  PROJECTS=(await api("/api/projects")).projects;
  renderSidebar();
  route();
}
function renderSidebar(){
  $("#side-projects").innerHTML=PROJECTS.map(p=>
    `<button class="nav-item" data-nav="/project/${p.id}"><span class="nm">${escapeHtml(p.name)}</span>
     <span class="badge">${(p.repos||[]).length>1?("×"+p.repos.length):(p.source==="github"?"repo":"blank")}</span></button>`).join("")
     ||'<div class="mut" style="padding:2px 10px">まだありません</div>';
  const p=location.pathname.slice(BASE.length)||"/";
  document.querySelectorAll(".nav-item").forEach(el=>{
    el.classList.toggle("active", el.dataset.nav===p);
    el.onclick=()=>navigate(el.dataset.nav);
  });
}
function navigate(path){
  history.pushState(null,"",BASE+path);
  document.body.classList.remove("sb-open");
  route();
}
window.onpopstate=()=>route();
function route(){
  clearTimeout(pollTimer); curProject=null;
  const p=location.pathname.slice(BASE.length)||"/";
  document.querySelectorAll(".nav-item").forEach(el=>el.classList.toggle("active", el.dataset.nav===p));
  if(p.startsWith("/project/")) return viewProject(p.split("/")[2]);
  if(p.startsWith("/run/")) return viewRun(p.split("/")[2]);
  if(p==="/settings") return viewSettings();
  return viewDashboard();
}
$("#burger").onclick=()=>{
  if(window.innerWidth<=860) document.body.classList.toggle("sb-open");
  else document.body.classList.toggle("sb-collapsed");
};
$("#scrim").onclick=()=>document.body.classList.remove("sb-open");

/* ---------- dashboard ---------- */
async function viewDashboard(){
  $("#view-title").textContent="ダッシュボード";
  if(ME.github&&!REPOS.length){
    REPOS=(await api("/api/github/repos").catch(()=>({repos:[]}))).repos;
  }
  $("#app").innerHTML=`
  <section class="card"><h2>GitHub 連携</h2>
  ${ME.github?`<p class="mut">接続中: <strong style="color:var(--tx)">${escapeHtml(ME.github)}</strong> — リポジトリをプロジェクトとして開けます（複数選択可）。</p>`
  :`<p class="mut">GitHub を接続すると、自分のリポジトリでタスクを実行して PR まで作れます。</p>
    <a class="btn" href="__BASE__/auth/github">GitHub を接続</a>`}
  </section>
  <section class="card"><h2>プロジェクトを作る</h2>
  <div class="grid">
    <div><label>名前</label><input id="np-name" placeholder="my-project"></div>
    <div><label>種類</label><select id="np-source">
      <option value="blank">空のプロジェクト</option>
      ${ME.github?'<option value="github">GitHub リポジトリ</option>':""}
    </select></div>
  </div>
  ${ME.github?`<div id="np-repos" class="hidden" style="margin-top:10px">
    <label>リポジトリ（複数選択可・最大5つ） <span id="np-count"></span></label>
    <input id="np-filter" placeholder="絞り込み" style="margin-bottom:6px">
    <div class="repo-list" id="np-list"></div></div>`:""}
  <div class="row" style="margin-top:12px"><button id="np-btn">作成</button><span class="mut" id="np-msg"></span></div>
  </section>
  <section class="card"><h2>プロジェクト</h2>
  ${PROJECTS.length?PROJECTS.map(p=>`<div class="item"><a href="__BASE__/project/${p.id}" data-go="/project/${p.id}">${escapeHtml(p.name)}</a>
    ${(p.repos||[]).map(r=>`<span class="badge">${escapeHtml(r)}</span>`).join(" ")||'<span class="badge">blank</span>'}</div>`).join(""):'<p class="mut">まだありません。</p>'}
  </section>`;
  document.querySelectorAll("[data-go]").forEach(a=>a.onclick=e=>{e.preventDefault();navigate(a.dataset.go)});
  const src=$("#np-source"), box=$("#np-repos");
  const drawRepos=()=>{
    const q=($("#np-filter").value||"").toLowerCase();
    $("#np-list").innerHTML=REPOS.filter(r=>r.full_name.toLowerCase().includes(q)).map(r=>
      `<label class="repo-item"><input type="checkbox" class="np-repo" value="${escapeHtml(r.full_name)}">
       <span>${escapeHtml(r.full_name)}${r.private?" (private)":""}</span></label>`).join("");
    document.querySelectorAll(".np-repo").forEach(c=>c.onchange=()=>{
      const n=document.querySelectorAll(".np-repo:checked").length;
      $("#np-count").textContent=n?("— "+n+"件選択中"):"";
    });
  };
  if(src&&box){
    src.onchange=()=>{box.classList.toggle("hidden",src.value!=="github"); if(src.value==="github") drawRepos()};
    $("#np-filter").oninput=()=>{const checked=new Set([...document.querySelectorAll(".np-repo:checked")].map(c=>c.value));
      drawRepos(); document.querySelectorAll(".np-repo").forEach(c=>{if(checked.has(c.value)){c.checked=true}});
      const n=document.querySelectorAll(".np-repo:checked").length;
      $("#np-count").textContent=n?("— "+n+"件選択中"):"";};
  }
  $("#np-btn").onclick=async()=>{
    const body={name:$("#np-name").value||"project",source:src.value};
    if(body.source==="github"){
      body.github_full_names=[...document.querySelectorAll(".np-repo:checked")].map(c=>c.value);
      if(!body.github_full_names.length){$("#np-msg").textContent="リポジトリを選んでください";return}
    }
    $("#np-msg").textContent="作成中…（clone には少し時間がかかります）";
    try{const j=await api("/api/projects",{method:"POST",body:JSON.stringify(body)});
      PROJECTS=(await api("/api/projects")).projects; renderSidebar();
      navigate("/project/"+j.project.id);
    }catch(e){$("#np-msg").textContent="エラー: "+e.message}
  };
}

/* ---------- project (chat) ---------- */
function statusBadge(r){return `<span class="dot ${r.status}"></span>${r.status}`}
function exchangeHtml(r, project){
  const links=prLinks(r);
  const canShip=project.source==="github"&&r.status==="done"&&!links.length;
  return `<div class="exch" id="exch-${r.id}">
  <div class="u-wrap"><div class="msg-user">${escapeHtml(r.task)}</div>
  <div class="msg-meta">${escapeHtml(r.profile)} / ${escapeHtml(r.mode)} ・ ${fmtTime(r.created_at)}</div></div>
  <div class="msg-ai">
    <div class="status-line">${statusBadge(r)}${r.branch?`<span>branch: ${escapeHtml(r.branch)}</span>`:""}
    ${links.map((u,i)=>`<a href="${u}" target="_blank" rel="noopener">PR${links.length>1?" "+(i+1):""} を開く</a>`).join("")}</div>
    ${r.final_text?`<div class="body">${escapeHtml(r.final_text)}</div>`:
      r.status==="queued"?'<div class="mut">キュー待ちです…</div>':
      r.status==="running"?'<div class="mut">実行中…</div>':""}
    ${r.error?`<div class="err">${escapeHtml(r.error)}</div>`:""}
    <div class="row">
      <button class="sub small" data-detail="log" data-run="${r.id}">ログ</button>
      <button class="sub small" data-detail="diff" data-run="${r.id}">diff</button>
      ${canShip?`<button class="small" data-ship="${r.id}">この内容で PR を作る</button><span class="mut" data-shipmsg="${r.id}"></span>`:""}
    </div>
    <div class="hidden" data-detailbox="${r.id}"></div>
  </div></div>`;
}
async function viewProject(id, keepDraft){
  const j=await api("/api/projects/"+id);
  const p=j.project, runs=[...j.runs].sort((a,b)=>a.created_at-b.created_at);
  curProject=p;
  $("#view-title").textContent=p.name;
  const draft=keepDraft?($("#task")?$("#task").value:""):"";
  const nearBottom=(window.innerHeight+window.scrollY)>=(document.body.scrollHeight-240);
  $("#app").innerHTML=`
  <div class="row" style="gap:6px">${(p.repos||[]).map(r=>`<span class="badge">${escapeHtml(r)}</span>`).join("")||'<span class="badge">blank</span>'}
  <span class="mut">${runs.length} 件の実行</span></div>
  <div class="thread" id="thread">
  ${runs.length?runs.map(r=>exchangeHtml(r,p)).join(""):'<p class="mut">まだ実行がありません。下の入力欄からタスクを送ってください。</p>'}
  </div>
  <div class="composer">
    <textarea id="task" placeholder="タスクを入力（例: calc.py の add のバグを直してテストを通して）">${escapeHtml(draft)}</textarea>
    <div class="ctl">
      <select id="profile">${["main",...CFG.subagents.filter(s=>s.enabled).map(s=>s.name)].map(n=>`<option>${escapeHtml(n)}</option>`).join("")}</select>
      <select id="mode"><option value="plan">plan（計画のみ）</option>
      <option value="accept-edits" selected>accept-edits</option><option value="auto">auto</option></select>
      <span class="mut" id="run-msg"></span>
      <button class="send" id="run-btn">実行する</button>
    </div>
  </div>`;
  document.querySelectorAll("[data-detail]").forEach(b=>b.onclick=()=>toggleDetail(b));
  document.querySelectorAll("[data-ship]").forEach(b=>b.onclick=()=>shipRun(b.dataset.ship));
  $("#run-btn").onclick=sendRun;
  $("#task").addEventListener("keydown",e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)) sendRun()});
  if(focusRun){const el=document.getElementById("exch-"+focusRun); if(el) el.scrollIntoView({block:"center"}); focusRun=null}
  else if(nearBottom||!keepDraft) window.scrollTo(0,document.body.scrollHeight);
  if(runs.some(r=>r.status==="queued"||r.status==="running"))
    pollTimer=setTimeout(()=>viewProject(id,true),2500);
  async function sendRun(){
    const task=$("#task").value.trim(); if(!task) return;
    $("#run-msg").textContent="投入中…";
    try{await api("/api/projects/"+id+"/runs",{method:"POST",
      body:JSON.stringify({task,profile:$("#profile").value,mode:$("#mode").value})});
      $("#task").value=""; viewProject(id);
    }catch(e){$("#run-msg").textContent="エラー: "+e.message}
  }
}
async function toggleDetail(btn){
  const id=btn.dataset.run, kind=btn.dataset.detail;
  const box=document.querySelector(`[data-detailbox="${id}"]`);
  if(!box.classList.contains("hidden")&&box.dataset.kind===kind){box.classList.add("hidden");return}
  box.dataset.kind=kind; box.innerHTML='<p class="mut">読み込み中…</p>'; box.classList.remove("hidden");
  try{const j=await api("/api/runs/"+id);
    const text=kind==="log"?(j.log||"(ログなし)"):(j.diff||"(diff なし)");
    box.innerHTML=`<pre>${escapeHtml(text)}</pre>`;
  }catch(e){box.innerHTML=`<p class="err">${escapeHtml(e.message)}</p>`}
}
async function shipRun(id){
  const msg=document.querySelector(`[data-shipmsg="${id}"]`);
  msg.textContent="出荷ゲート実行中…";
  try{const s=await api("/api/runs/"+id+"/ship",{method:"POST",body:"{}"});
    msg.innerHTML=(s.pr_urls||[s.pr_url]).map((u,i)=>`<a href="${u}" target="_blank" rel="noopener">PR${(s.pr_urls||[]).length>1?" "+(i+1):""}</a>`).join(" ");
    const btn=document.querySelector(`[data-ship="${id}"]`); if(btn) btn.remove();
  }catch(e){msg.textContent="エラー: "+e.message}
}
async function viewRun(id){
  const j=await api("/api/runs/"+id).catch(()=>null);
  if(!j){$("#app").innerHTML='<p class="mut">実行が見つかりません。</p>';return}
  focusRun=id;
  history.replaceState(null,"",BASE+"/project/"+j.job.project_id);
  viewProject(j.job.project_id);
}

/* ---------- settings ---------- */
const ALL_TOOLS=["list_files","read_file","write_file","edit_file","search_code","run_command","web_search","web_fetch"];
let MODELS=[];
function profileForm(p, prefix){
  const tools=ALL_TOOLS.map(t=>`<label><input type="checkbox" data-p="${prefix}" data-k="tool:${t}" ${p.tools.includes(t)?"checked":""}>${t}</label>`).join("");
  return `<div class="grid">
  <div><label>名前</label><input data-p="${prefix}" data-k="name" value="${escapeHtml(p.name||"")}"></div>
  <div><label>役割</label><input data-p="${prefix}" data-k="role" value="${escapeHtml(p.role||"")}"></div>
  <div><label>モデル（free のみ）</label><input data-p="${prefix}" data-k="model" list="models" value="${escapeHtml(p.model||"")}"></div>
  <div><label>最大ステップ</label><input type="number" data-p="${prefix}" data-k="max_steps" value="${p.max_steps||40}"></div>
  <div><label>max_tokens</label><input type="number" data-p="${prefix}" data-k="max_tokens" value="${p.max_tokens||4096}"></div>
  <div><label class="chk"><input type="checkbox" data-p="${prefix}" data-k="enabled" ${p.enabled?"checked":""}> 有効</label></div>
  <div style="grid-column:1/-1"><label>使用ツール</label><div class="tools">${tools}</div></div>
  <div style="grid-column:1/-1"><label>追加 system prompt</label><textarea data-p="${prefix}" data-k="system_prompt_extra">${escapeHtml(p.system_prompt_extra||"")}</textarea></div>
  </div>`;
}
function readProfile(prefix){
  const get=k=>document.querySelector(`[data-p="${prefix}"][data-k="${k}"]`);
  const tools=ALL_TOOLS.filter(t=>{const el=document.querySelector(`[data-p="${prefix}"][data-k="tool:${t}"]`);return el&&el.checked});
  return {name:get("name").value, role:get("role").value, model:get("model").value,
    enabled:get("enabled").checked, max_steps:+get("max_steps").value||40,
    max_tokens:+get("max_tokens").value||4096, tools,
    system_prompt_extra:get("system_prompt_extra").value};
}
function viewSettings(){
  $("#view-title").textContent="設定";
  $("#app").innerHTML=`
  <section class="card"><h2>メインエージェント</h2><div id="main-form"></div></section>
  <section class="card"><div class="subhead"><h2>サブエージェント</h2>
  <button class="sub" id="add-sub">＋ 追加</button></div><div id="subs"></div></section>
  <section class="card"><h2>全体設定</h2><div class="grid">
  <div><label>サブエージェント並行数</label><input type="number" id="set-parallelism" min="1" max="8"></div>
  <div><label>同一エラー打ち切り回数</label><input type="number" id="set-sameerr" min="1" max="10"></div>
  <div><label>コマンドタイムアウト（秒）</label><input type="number" id="set-timeout" min="10" max="600"></div>
  <div><label class="chk"><input type="checkbox" id="set-web"> Web検索を有効にする</label></div>
  </div></section>
  <div class="row"><button id="save">設定を保存</button><span class="mut" id="save-msg"></span></div>`;
  const $id=id=>document.getElementById(id);
  const render=()=>{
    $id("main-form").innerHTML=profileForm(CFG.main,"main");
    $id("subs").innerHTML=CFG.subagents.map((s,i)=>`<div class="card" style="margin-bottom:10px;box-shadow:none">
      <div class="subhead"><strong>${escapeHtml(s.name||("sub"+i))}</strong>
      <button class="danger" data-del="${i}">削除</button></div>${profileForm(s,"sub"+i)}</div>`).join("");
    document.querySelectorAll("[data-del]").forEach(b=>b.onclick=()=>{collect();CFG.subagents.splice(+b.dataset.del,1);render()});
    $id("set-parallelism").value=CFG.settings.parallelism;
    $id("set-sameerr").value=CFG.settings.same_error_limit;
    $id("set-timeout").value=CFG.settings.command_timeout;
    $id("set-web").checked=CFG.settings.web_search_enabled;
  };
  const collect=()=>{
    CFG.main=readProfile("main");
    CFG.subagents=CFG.subagents.map((s,i)=>readProfile("sub"+i));
    CFG.settings.parallelism=+$id("set-parallelism").value||3;
    CFG.settings.same_error_limit=+$id("set-sameerr").value||3;
    CFG.settings.command_timeout=+$id("set-timeout").value||120;
    CFG.settings.web_search_enabled=$id("set-web").checked;
  };
  $id("add-sub").onclick=()=>{collect();CFG.subagents.push({name:"sub"+(CFG.subagents.length+1),role:"",model:MODELS[0]||"glm-5.3-flash",enabled:true,max_steps:20,max_tokens:4096,tools:[...ALL_TOOLS],system_prompt_extra:""});render()};
  $id("save").onclick=async()=>{collect();
    const r=await fetch(BASE+"/api/config",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({config:CFG})});
    const j=await r.json();$id("save-msg").textContent=r.ok?"保存しました":("エラー: "+j.error)};
  render();
  if(!MODELS.length) api("/api/models").then(j=>{
    MODELS=(j.models||[]).map(m=>m.id);
    $("#models").innerHTML=MODELS.map(id=>`<option value="${id}">`).join("");
  }).catch(()=>{});
}
boot().catch(e=>{$("#app").textContent="読み込みエラー: "+e.message});
</script></body></html>
"""


def app_html(base: str = "") -> str:
    return APP_HTML.replace("__STYLE__", STYLE).replace("__BASE__", base)
