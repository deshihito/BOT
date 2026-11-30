"""HTML for the Web app: one shell in a Muse-inspired UI.

Design references (from the user's own Muse app, 2026-11-30): floating
round buttons over the content, flat light-gray message blocks with big
radii, a floating pill composer, a settings modal sheet with grouped
rows, small floating overflow menus, and a sidebar whose footer holds a
search pill between two round icon buttons. Adapted to the harness —
not a 1:1 copy: status dots, per-run menus and the ship action stay.
"""

STYLE = """
:root{--bg:#fbfbfa;--card:#ffffff;--line:#e9e6e0;--tx:#1b1b1f;--mut:#7a776f;
--acc:#e0531f;--ink:#17171c;--soft:#f1f0ec;--bubble:#f0efec;--rose:#dfaeb9;--rosed:#3a272e;
--shadow:0 1px 2px rgba(27,27,31,.05),0 6px 20px rgba(27,27,31,.06);
--btnshadow:0 1px 3px rgba(27,27,31,.10),0 4px 14px rgba(27,27,31,.07)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font-size:15px;
font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif;
-webkit-font-smoothing:antialiased}
a{color:var(--acc)}
.layout{display:flex;min-height:100vh}
aside{width:272px;flex-shrink:0;background:#fff;border-right:1px solid var(--line);
position:sticky;top:0;height:100vh;display:flex;flex-direction:column;
padding:16px 12px 12px;gap:4px;transition:margin-left .2s ease;z-index:40}
body.sb-collapsed aside{margin-left:-272px}
.side-head{display:flex;gap:10px;align-items:center;padding:2px 8px 14px}
.side-head img{width:34px;height:34px;border-radius:10px}
.side-head strong{font-size:14px;letter-spacing:.02em;display:block}
.side-head span{font-size:11px;color:var(--mut)}
nav{display:grid;gap:2px;overflow-y:auto;align-content:start}
.nav-item{display:flex;gap:8px;align-items:center;padding:9px 11px;border-radius:12px;
color:var(--tx);text-decoration:none;font-size:14px;cursor:pointer;border:0;background:none;text-align:left;width:100%}
.nav-item:hover{background:var(--soft)}
.nav-item.active{background:var(--soft);font-weight:650}
.nav-item .nm{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.side-label{font-size:11.5px;color:var(--mut);padding:14px 11px 5px}
.side-tools{margin-top:auto;border-top:1px solid var(--line);padding-top:12px;display:grid;gap:10px}
.side-tools .rowb{display:flex;gap:8px;align-items:center}
.search-pill{flex:1;display:flex;align-items:center;background:var(--soft);border-radius:999px;padding:0 14px;height:40px}
.search-pill input{border:0;background:none;box-shadow:none;padding:0;font-size:13.5px}
.search-pill input:focus{box-shadow:none}
.who-line{font-size:12px;color:var(--mut);padding:0 6px;display:flex;gap:8px;align-items:center}
.who-line a{color:var(--mut)}
.scrim{display:none}
.main-wrap{flex:1;min-width:0;display:flex;flex-direction:column}
.topbar{position:sticky;top:0;z-index:20;display:flex;align-items:flex-start;gap:10px;
padding:12px 16px 4px;background:linear-gradient(var(--bg) 75%,transparent)}
.topbar .sp{flex:1}
.title-stack{display:grid;justify-items:center;gap:2px;min-width:0}
.title-stack img{width:36px;height:36px;border-radius:50%;object-fit:cover;background:#fff;box-shadow:var(--btnshadow)}
.title-stack .ttl{font-size:12.5px;font-weight:650;max-width:300px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.round-btn{width:42px;height:42px;border-radius:50%;background:#fff;border:1px solid rgba(27,27,31,.04);
box-shadow:var(--btnshadow);display:grid;place-items:center;cursor:pointer;color:var(--tx);padding:0;flex-shrink:0}
.round-btn:hover{background:var(--soft);opacity:1}
.round-btn.small{width:32px;height:32px}
main{max-width:860px;width:100%;margin:0 auto;padding:14px 16px 32px;display:grid;gap:14px;align-content:start}
body.logged-out aside,body.logged-out .topbar{display:none}
body.logged-out main{max-width:420px;margin-top:9vh}
.card{background:var(--card);border:1px solid var(--line);border-radius:24px;
padding:20px 22px;box-shadow:var(--shadow)}
.card h2{margin:0 0 12px;font-size:15.5px;font-weight:650}
.card h3{font-size:13px;margin:16px 0 8px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
label{display:block;font-size:12px;color:var(--mut);margin-bottom:5px}
input,select,textarea{width:100%;background:#fff;color:var(--tx);border:1px solid var(--line);
border-radius:14px;padding:9px 12px;font-size:13.5px;outline:none;font-family:inherit}
input:focus,select:focus,textarea:focus{border-color:#c9c4b8;box-shadow:0 0 0 3px rgba(224,83,31,.14)}
textarea{min-height:56px;resize:vertical}
button,.btn{background:var(--ink);color:#fff;border:1px solid var(--ink);border-radius:999px;
padding:9px 18px;font-weight:600;cursor:pointer;font-size:13.5px;text-decoration:none;display:inline-block}
button:hover,.btn:hover{opacity:.88}
button.sub,.btn.sub{background:#fff;color:var(--tx);border:1px solid var(--line)}
button.danger{background:#fdf0ef;color:#b3261e;border:1px solid #f3d4d1}
button.small,.btn.small{padding:5px 12px;font-size:12px}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mut{color:var(--mut);font-size:12.5px}
pre{background:#e9e7e1;border-radius:14px;padding:12px;
max-height:420px;overflow:auto;font-size:12px;white-space:pre-wrap;line-height:1.55}
.card pre{background:var(--soft)}
.disc{border-top:1px solid var(--line)}
.disc-head{display:flex;gap:7px;align-items:center;background:none;border:0;padding:8px 2px 2px;
font-size:13px;font-weight:600;color:var(--mut);cursor:pointer}
.disc-head:hover{color:var(--tx);opacity:1}
.disc-head .chev{display:inline-block;transition:transform .18s}
.disc-head.open .chev{transform:rotate(90deg)}
.disc-body{padding-bottom:6px}
.item{border:1px solid var(--line);border-radius:16px;padding:12px 15px;margin-bottom:8px;background:#fff}
.item:hover{border-color:#d8d4cb}
.item a{color:var(--tx);text-decoration:none;font-weight:600}
.badge{font-size:11px;background:var(--soft);border-radius:99px;padding:2px 9px;color:var(--mut)}
.tools{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:12.5px}
.tools label{display:flex;gap:4px;align-items:center;color:var(--tx);margin:0}
.tools input{width:auto}
.subhead{display:flex;justify-content:space-between;align-items:center}
.chk{display:flex;gap:6px;align-items:center;font-size:13.5px;color:var(--tx)}
.chk input{width:auto}
.repo-list{max-height:230px;overflow-y:auto;border:1px solid var(--line);border-radius:14px;padding:6px;display:grid;gap:2px}
.repo-item{display:flex;gap:8px;align-items:center;padding:6px 8px;border-radius:8px;font-size:13.5px;cursor:pointer;margin:0;color:var(--tx)}
.repo-item:hover{background:var(--soft)}
.repo-item input{width:auto}
.thread{display:grid;gap:22px}
.exch{display:grid;gap:8px}
.msg-meta{font-size:11px;color:var(--mut)}
.msg-user{justify-self:end;background:var(--rose);color:var(--rosed);border-radius:22px 22px 6px 22px;
padding:11px 16px;max-width:80%;white-space:pre-wrap;font-size:15px;line-height:1.55;word-break:break-word}
.exch .u-wrap{display:grid;justify-items:end;gap:4px}
.msg-ai{justify-self:start;width:min(100%,780px);background:var(--bubble);
border-radius:24px;padding:18px 20px;display:grid;gap:10px}
.msg-ai .body{white-space:pre-wrap;font-size:15px;line-height:1.7;word-break:break-word}
.dot{width:8px;height:8px;border-radius:99px;display:inline-block;flex-shrink:0}
.dot.queued{background:#b8b2a7}.dot.running{background:#e8a13a;animation:pulse 1.2s infinite}
.dot.done{background:#3d9d63}.dot.failed{background:#c0392b}
@keyframes pulse{50%{opacity:.35}}
.status-line{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--mut);flex-wrap:wrap}
.status-line .grow{flex:1}
.err{color:#b3261e;font-size:13px;white-space:pre-wrap}
.typing{display:inline-flex;gap:5px;background:var(--bubble);border-radius:999px;padding:10px 14px;justify-self:start}
.typing i{width:7px;height:7px;border-radius:99px;background:#a9a49a;display:block;animation:tp 1.1s infinite}
.typing i:nth-child(2){animation-delay:.15s}.typing i:nth-child(3){animation-delay:.3s}
@keyframes tp{0%,60%,100%{transform:translateY(0);opacity:.5}30%{transform:translateY(-3px);opacity:1}}
.composer{background:#fff;border:1px solid var(--line);border-radius:28px;box-shadow:var(--shadow);
padding:10px 12px;display:grid;gap:6px;position:sticky;bottom:12px;z-index:5}
.composer textarea{border:0;box-shadow:none;resize:none;min-height:40px;padding:4px 6px;font-size:15px}
.composer textarea:focus{box-shadow:none}
.composer .ctl{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.composer select{width:auto;padding:6px 10px;border-radius:999px;font-size:12.5px}
.send-btn{width:38px;height:38px;border-radius:50%;background:var(--ink);color:#fff;border:0;
display:grid;place-items:center;cursor:pointer;margin-left:auto;padding:0}
.send-btn:hover{opacity:.85}
.menu-wrap{position:relative}
.picker-chip{display:flex;gap:7px;align-items:center;background:var(--soft);border:0;border-radius:999px;
padding:8px 13px;font-size:13px;font-weight:600;color:var(--tx);cursor:pointer}
.picker-chip:hover{background:#e8e6e0;opacity:1}
.menu.up{top:auto;bottom:calc(100% + 10px);left:0;right:auto;min-width:290px}
.pk-label{font-size:11px;color:var(--mut);padding:8px 10px 3px}
.pk-item{display:flex;gap:8px;align-items:center;width:100%;text-align:left;background:none;border:0;
padding:8px 10px;border-radius:12px;cursor:pointer;color:var(--tx)}
.pk-item:hover{background:var(--soft);opacity:1}
.pk-item.sel{background:var(--soft)}
.pk-item .nm{font-weight:650;font-size:13.5px}
.pk-item .ds{font-size:11.5px;color:var(--mut)}
.pk-item .ck{margin-left:auto;color:var(--acc);font-weight:700;flex-shrink:0}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{background:var(--soft);border:0;border-radius:999px;padding:8px 14px;font-size:13px;cursor:pointer;color:var(--tx)}
.chip:hover{background:#e8e6e0;opacity:1}
.menu{position:absolute;top:calc(100% + 8px);right:0;background:#fff;border:1px solid var(--line);
border-radius:18px;box-shadow:0 8px 30px rgba(27,27,31,.14);padding:6px;min-width:210px;z-index:80}
.menu.left{left:0;right:auto}
.menu button,.menu a{display:flex;gap:10px;align-items:center;width:100%;padding:9px 12px;border:0;
background:none;color:var(--tx);font-size:13.5px;font-weight:500;border-radius:10px;cursor:pointer;text-decoration:none}
.menu button:hover,.menu a:hover{background:var(--soft);opacity:1}
.menu .danger-i{color:#c0392b}
.modal-overlay{position:fixed;inset:0;background:rgba(32,30,28,.34);backdrop-filter:blur(3px);
z-index:90;display:grid;justify-items:center;align-items:start;padding:4.5vh 12px;overflow-y:auto}
.modal{background:#f6f6f3;border-radius:26px;max-width:780px;width:100%;padding:24px;position:relative;
box-shadow:0 18px 50px rgba(27,27,31,.25);display:grid;gap:14px}
.modal h2{margin:0;font-size:19px;font-weight:700}
.modal .x{position:absolute;top:14px;right:14px}
.login-card{text-align:center;display:grid;gap:12px;justify-items:center;padding:34px 24px}
.login-card img{width:72px;height:72px;border-radius:20px}
.hidden{display:none!important}
@media (max-width:860px){
  aside{position:fixed;left:0;top:0;transform:translateX(-105%);transition:transform .2s ease;box-shadow:var(--shadow)}
  body.sb-open aside{transform:none}
  body.sb-collapsed aside{margin-left:0}
  body.sb-open .scrim{display:block;position:fixed;inset:0;background:rgba(20,20,25,.35);z-index:30}
  .msg-user{max-width:92%}
  .modal{padding:18px}
}
"""

APP_HTML = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AGO CODE HARNESS</title><link rel="icon" href="__BASE__/logo.png"><style>__STYLE__</style></head><body>
<div class="layout">
<aside id="sidebar">
  <div class="side-head"><img src="__BASE__/logo.png" alt=""><div>
  <strong>AGO CODE HARNESS</strong></div></div>
  <nav>
    <button class="nav-item" data-nav="/">ダッシュボード</button>
    <div class="side-label">プロジェクト</div>
    <div id="side-projects"></div>
  </nav>
  <div class="side-tools">
    <div class="rowb">
      <button class="round-btn" id="gear" title="設定" aria-label="設定">
      <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09A1.7 1.7 0 0 0 9 19.4a1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.55V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 1 1.51 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9c.23.6.86 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.51 1z"/></svg>
      </button>
      <div class="search-pill"><input id="side-search" placeholder="検索"></div>
      <button class="round-btn" id="new-proj" title="新しいプロジェクト" aria-label="新しいプロジェクト">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
      </button>
    </div>
    <div class="who-line"><span id="who"></span><span style="flex:1"></span>
    <a href="__BASE__/auth/logout" id="logout" class="hidden">ログアウト</a></div>
  </div>
</aside>
<div class="scrim" id="scrim"></div>
<div class="main-wrap">
  <div class="topbar">
    <button class="round-btn" id="burger" aria-label="メニュー">
    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 8h16M4 16h16"/></svg>
    </button>
    <div class="sp"></div>
    <div class="title-stack"><img src="__BASE__/logo.png" alt=""><span class="ttl" id="view-title">AGO CODE HARNESS</span></div>
    <div class="sp"></div>
    <div class="menu-wrap">
      <button class="round-btn" id="dots" aria-label="その他">
      <svg width="19" height="19" viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>
      </button>
      <div class="menu hidden" id="top-menu">
        <button data-act="settings">設定を開く</button>
        <button data-act="dashboard">ダッシュボード</button>
        <a href="__BASE__/auth/github" id="gh-menu-item">GitHub 連携</a>
        <a href="__BASE__/auth/logout">ログアウト</a>
      </div>
    </div>
  </div>
  <main id="app">読み込み中…</main>
</div>
</div>
<div id="modal-root"></div>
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
let LASTP=null, LASTM="accept-edits";
const OPEN_DISC=new Set();

async function boot(){
  ME=await api("/api/me");
  if(!ME.user){
    document.body.classList.add("logged-out");
    $("#app").innerHTML=`<section class="card login-card">
    <img src="__BASE__/logo.png" alt="">
    <h2 style="margin:0">AGO CODE HARNESS</h2>
    <p class="mut" style="margin:0">利用には Discord ログインが必要です。</p>
    <a class="btn" href="__BASE__/auth/discord">Discord でログイン</a>
    ${ME.dev_login?'<a class="btn sub" href="__BASE__/auth/dev">開発用ログイン（テスト環境）</a>':""}
    </section>`;
    return;
  }
  $("#who").textContent=ME.user.username+(ME.github?(" / GitHub: "+ME.github):"");
  $("#logout").classList.remove("hidden");
  $("#gh-menu-item").textContent=ME.github?("GitHub: "+ME.github+"（再接続）"):"GitHub を接続";
  CFG=(await api("/api/config")).config;
  PROJECTS=(await api("/api/projects")).projects;
  renderSidebar();
  route();
}
function renderSidebar(filter=""){
  const q=filter.toLowerCase();
  const list=PROJECTS.filter(p=>p.name.toLowerCase().includes(q));
  $("#side-projects").innerHTML=list.map(p=>
    `<button class="nav-item" data-nav="/project/${p.id}"><span class="nm">${escapeHtml(p.name)}</span>
     <span class="badge">${(p.repos||[]).length>1?("×"+p.repos.length):(p.source==="github"?"repo":"blank")}</span></button>`).join("")
     ||'<div class="mut" style="padding:2px 11px">まだありません</div>';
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
  clearTimeout(pollTimer); curProject=null; closeModal();
  const p=location.pathname.slice(BASE.length)||"/";
  document.querySelectorAll(".nav-item").forEach(el=>el.classList.toggle("active", el.dataset.nav===p));
  if(p.startsWith("/project/")) return viewProject(p.split("/")[2]);
  if(p.startsWith("/run/")) return viewRun(p.split("/")[2]);
  if(p==="/settings"){ viewDashboard(); openSettings(); return }
  return viewDashboard();
}
$("#burger").onclick=()=>{
  if(window.innerWidth<=860) document.body.classList.toggle("sb-open");
  else document.body.classList.toggle("sb-collapsed");
};
$("#scrim").onclick=()=>document.body.classList.remove("sb-open");
$("#gear").onclick=()=>openSettings();
$("#new-proj").onclick=()=>{navigate("/"); setTimeout(()=>{const n=$("#np-name"); if(n) n.focus()},80)};
$("#side-search").addEventListener("input",e=>renderSidebar(e.target.value));
$("#dots").onclick=e=>{e.stopPropagation(); $("#top-menu").classList.toggle("hidden")};
document.addEventListener("click",e=>{
  if(!e.target.closest(".menu-wrap")) document.querySelectorAll(".menu").forEach(m=>m.classList.add("hidden"));
});
$("#top-menu").addEventListener("click",e=>{
  const act=e.target.dataset&&e.target.dataset.act;
  $("#top-menu").classList.add("hidden");
  if(act==="settings") openSettings();
  if(act==="dashboard") navigate("/");
});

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
  const drawRepos=(keep)=>{
    const q=($("#np-filter").value||"").toLowerCase();
    const checked=keep?new Set([...document.querySelectorAll(".np-repo:checked")].map(c=>c.value)):new Set();
    $("#np-list").innerHTML=REPOS.filter(r=>r.full_name.toLowerCase().includes(q)).map(r=>
      `<label class="repo-item"><input type="checkbox" class="np-repo" value="${escapeHtml(r.full_name)}" ${checked.has(r.full_name)?"checked":""}>
       <span>${escapeHtml(r.full_name)}${r.private?" (private)":""}</span></label>`).join("");
    const upd=()=>{const n=document.querySelectorAll(".np-repo:checked").length;
      $("#np-count").textContent=n?("— "+n+"件選択中"):""};
    document.querySelectorAll(".np-repo").forEach(c=>c.onchange=upd); upd();
  };
  if(src&&box){
    src.onchange=()=>{box.classList.toggle("hidden",src.value!=="github"); if(src.value==="github") drawRepos(false)};
    $("#np-filter").oninput=()=>drawRepos(true);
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
function discHtml(r, kind, label){
  const key=r.id+":"+kind, open=OPEN_DISC.has(key);
  return `<div class="disc">
    <button class="disc-head${open?" open":""}" data-disc="${key}" type="button">
    <span class="chev">›</span>${label}</button>
    <div class="disc-body${open?"":" hidden"}" data-discbody="${key}"></div>
  </div>`;
}
function exchangeHtml(r, project){
  const links=prLinks(r);
  const canShip=project.source==="github"&&r.status==="done"&&!links.length;
  const active=r.status==="queued"||r.status==="running";
  return `<div class="exch" id="exch-${r.id}">
  <div class="u-wrap"><div class="msg-user">${escapeHtml(r.task)}</div>
  <div class="msg-meta">${escapeHtml(r.profile)} / ${escapeHtml(r.mode)} ・ ${fmtTime(r.created_at)}</div></div>
  <div class="msg-ai">
    <div class="status-line"><span class="dot ${r.status}"></span><span>${r.status}</span>
    ${r.branch?`<span>branch: ${escapeHtml(r.branch)}</span>`:""}
    ${links.map((u,i)=>`<a href="${u}" target="_blank" rel="noopener">PR${links.length>1?" "+(i+1):""} を開く</a>`).join("")}
    <span class="grow"></span>
    ${(canShip||links.length)?`<span class="menu-wrap">
      <button class="round-btn small" data-runmenu="${r.id}" aria-label="実行メニュー">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg></button>
      <span class="menu hidden" data-menu="${r.id}">
        ${canShip?`<button data-ship="${r.id}">この内容で PR を作る</button>`:""}
        ${links.map((u,i)=>`<a href="${u}" target="_blank" rel="noopener">PR${links.length>1?" "+(i+1):""} を開く</a>`).join("")}
      </span>
    </span>`:""}</div>
    ${r.final_text?`<div class="body">${escapeHtml(r.final_text)}</div>`:""}
    ${r.error?`<div class="err">${escapeHtml(r.error)}</div>`:""}
    ${discHtml(r,"log","ログ")}
    ${discHtml(r,"diff","diff")}
    <div class="mut hidden" data-shipmsg="${r.id}"></div>
  </div>
  ${active?'<div class="typing"><i></i><i></i><i></i></div>':""}
  </div>`;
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
  ${runs.length?runs.map(r=>exchangeHtml(r,p)).join(""):`<p class="mut">まだ実行がありません。下の入力欄からタスクを送ってください。</p>
  <div class="chips">
    <button class="chip" data-sug="このプロジェクトの構成を説明して">構成を説明して</button>
    <button class="chip" data-sug="README を作って">README を作って</button>
    <button class="chip" data-sug="テストを実行して結果を教えて">テストを実行して</button>
    <button class="chip" data-sug="コードをレビューして問題点を挙げて">レビューして</button>
  </div>`}
  </div>
  <div class="composer">
    <textarea id="task" placeholder="タスクを入力（例: calc.py の add のバグを直してテストを通して）">${escapeHtml(draft)}</textarea>
    <div class="ctl">
      <div class="menu-wrap">
        <button class="picker-chip" id="picker-btn" type="button">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a6 6 0 0 0-4 10.5c.8.7 1 1.5 1 2.5h6c0-1 .2-1.8 1-2.5A6 6 0 0 0 12 3z"/><path d="M9 19h6"/><path d="M10 22h4"/></svg>
        <span id="picker-label"></span>
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>
        </button>
        <div class="menu up hidden" id="picker-menu">
          <div class="pk-label">プロファイル（モデル）</div>
          <div id="pk-profiles"></div>
          <div class="pk-label">モード</div>
          <div id="pk-modes"></div>
        </div>
      </div>
      <span class="mut" id="run-msg"></span>
      <button class="send-btn" id="run-btn" title="実行する" aria-label="実行する">
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>
      </button>
    </div>
  </div>`;
  document.querySelectorAll("[data-runmenu]").forEach(b=>b.onclick=e=>{
    e.stopPropagation();
    const m=document.querySelector(`[data-menu="${b.dataset.runmenu}"]`);
    const was=m.classList.contains("hidden");
    document.querySelectorAll(".menu").forEach(x=>x.classList.add("hidden"));
    if(was) m.classList.remove("hidden");
  });
  document.querySelectorAll("[data-disc]").forEach(b=>b.onclick=()=>toggleDisc(b));
  document.querySelectorAll("[data-ship]").forEach(b=>b.onclick=()=>shipRun(b.dataset.ship));
  document.querySelectorAll("[data-sug]").forEach(b=>b.onclick=()=>{const t=$("#task");t.value=b.dataset.sug;t.focus()});
  const PROFILES=[{name:"main",model:CFG.main.model,role:CFG.main.role},
    ...CFG.subagents.filter(s=>s.enabled).map(s=>({name:s.name,model:s.model,role:s.role}))];
  const MODES=[["plan","計画のみ（ファイルを変更しない）"],["accept-edits","編集を自動で進める"],["auto","確認なしで全部自動"]];
  let selP=(LASTP&&PROFILES.some(pf=>pf.name===LASTP))?LASTP:PROFILES[0].name, selM=LASTM;
  const drawPicker=()=>{
    $("#picker-label").textContent=selP+" · "+selM;
    $("#pk-profiles").innerHTML=PROFILES.map(pf=>`<button class="pk-item${pf.name===selP?" sel":""}" data-pk-p="${escapeHtml(pf.name)}">
      <span><span class="nm">${escapeHtml(pf.name)}</span><br><span class="ds">${escapeHtml(pf.model||"")}${pf.role?" — "+escapeHtml(pf.role):""}</span></span>
      ${pf.name===selP?'<span class="ck">✓</span>':""}</button>`).join("");
    $("#pk-modes").innerHTML=MODES.map(([v,d])=>`<button class="pk-item${v===selM?" sel":""}" data-pk-m="${v}">
      <span><span class="nm">${v}</span><br><span class="ds">${d}</span></span>
      ${v===selM?'<span class="ck">✓</span>':""}</button>`).join("");
    document.querySelectorAll("[data-pk-p]").forEach(b=>b.onclick=()=>{selP=b.dataset.pkP;LASTP=selP;drawPicker()});
    document.querySelectorAll("[data-pk-m]").forEach(b=>b.onclick=()=>{selM=b.dataset.pkM;LASTM=selM;drawPicker()});
  };
  drawPicker();
  $("#picker-btn").onclick=e=>{e.stopPropagation();
    const m=$("#picker-menu"), was=m.classList.contains("hidden");
    document.querySelectorAll(".menu").forEach(x=>x.classList.add("hidden"));
    if(was) m.classList.remove("hidden")};
  $("#run-btn").onclick=sendRun;
  $("#task").addEventListener("keydown",e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)) sendRun()});
  if(focusRun){const el=document.getElementById("exch-"+focusRun); if(el) el.scrollIntoView({block:"center"}); focusRun=null}
  else if(nearBottom||!keepDraft) window.scrollTo(0,document.body.scrollHeight);
  OPEN_DISC.forEach(key=>fillDisc(key));
  if(runs.some(r=>r.status==="queued"||r.status==="running"))
    pollTimer=setTimeout(()=>viewProject(id,true),2500);
  async function sendRun(){
    const task=$("#task").value.trim(); if(!task) return;
    $("#run-msg").textContent="投入中…";
    try{await api("/api/projects/"+id+"/runs",{method:"POST",
      body:JSON.stringify({task,profile:selP,mode:selM})});
      $("#task").value=""; viewProject(id);
    }catch(e){$("#run-msg").textContent="エラー: "+e.message}
  }
}
async function fillDisc(key){
  const body=document.querySelector(`[data-discbody="${key}"]`);
  if(!body) return;
  const cut=key.lastIndexOf(":"), id=key.slice(0,cut), kind=key.slice(cut+1);
  const pre=body.querySelector("pre"), top=pre?pre.scrollTop:0;
  if(!body.innerHTML) body.innerHTML='<p class="mut">読み込み中…</p>';
  try{const j=await api("/api/runs/"+id);
    const text=kind==="log"?(j.log||"(ログなし)"):(j.diff||"(diff なし)");
    body.innerHTML=`<pre>${escapeHtml(text)}</pre>`;
    const np=body.querySelector("pre"); if(np) np.scrollTop=top;
  }catch(e){body.innerHTML=`<p class="err">${escapeHtml(e.message)}</p>`}
}
function toggleDisc(btn){
  const key=btn.dataset.disc;
  const body=document.querySelector(`[data-discbody="${key}"]`);
  if(OPEN_DISC.has(key)){OPEN_DISC.delete(key); btn.classList.remove("open");
    if(body) body.classList.add("hidden"); return}
  OPEN_DISC.add(key); btn.classList.add("open");
  if(body) body.classList.remove("hidden");
  fillDisc(key);
}
async function shipRun(id){
  const msg=document.querySelector(`[data-shipmsg="${id}"]`);
  msg.classList.remove("hidden"); msg.textContent="出荷ゲート実行中…";
  try{const s=await api("/api/runs/"+id+"/ship",{method:"POST",body:"{}"});
    msg.innerHTML=(s.pr_urls||[s.pr_url]).map((u,i)=>`<a href="${u}" target="_blank" rel="noopener">PR${(s.pr_urls||[]).length>1?" "+(i+1):""} を作成しました</a>`).join(" ・ ");
    if(curProject) viewProject(curProject.id,true);
  }catch(e){msg.textContent="エラー: "+e.message}
}
async function viewRun(id){
  const j=await api("/api/runs/"+id).catch(()=>null);
  if(!j){$("#app").innerHTML='<p class="mut">実行が見つかりません。</p>';return}
  focusRun=id;
  history.replaceState(null,"",BASE+"/project/"+j.job.project_id);
  viewProject(j.job.project_id);
}

/* ---------- settings (modal sheet) ---------- */
const ALL_TOOLS=["list_files","read_file","write_file","edit_file","search_code","run_command","web_search","web_fetch","push_changes","create_pull_request"];
let MODELS=[];
function modelOptions(cur){
  const ids=[...MODELS]; if(cur&&!ids.includes(cur)) ids.unshift(cur);
  return ids.map(id=>`<option value="${escapeHtml(id)}" ${id===cur?"selected":""}>${escapeHtml(id)}</option>`).join("");
}
function fillModelSelects(){
  document.querySelectorAll('select[data-k="model"]').forEach(sel=>{sel.innerHTML=modelOptions(sel.value)});
}
function profileForm(p, prefix){
  const tools=ALL_TOOLS.map(t=>`<label><input type="checkbox" data-p="${prefix}" data-k="tool:${t}" ${p.tools.includes(t)?"checked":""}>${t}</label>`).join("");
  return `<div class="grid">
  <div><label>名前</label><input data-p="${prefix}" data-k="name" value="${escapeHtml(p.name||"")}"></div>
  <div><label>役割</label><input data-p="${prefix}" data-k="role" value="${escapeHtml(p.role||"")}"></div>
  <div><label>モデル（free から自動取得）</label><select data-p="${prefix}" data-k="model">${modelOptions(p.model||"")}</select></div>
  <div><label>最大ステップ</label><input type="number" data-p="${prefix}" data-k="max_steps" value="${p.max_steps||40}"></div>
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
    tools,
    system_prompt_extra:get("system_prompt_extra").value};
}
function closeModal(){$("#modal-root").innerHTML=""}
function openSettings(){
  $("#modal-root").innerHTML=`
  <div class="modal-overlay" id="modal-ov">
  <div class="modal">
    <button class="round-btn x" id="modal-x" aria-label="閉じる">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>
    </button>
    <h2>設定</h2>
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
  </div></div>`;
  const $id=id=>document.getElementById(id);
  $id("modal-x").onclick=closeModal;
  $id("modal-ov").onclick=e=>{if(e.target.id==="modal-ov") closeModal()};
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
  $id("add-sub").onclick=()=>{collect();CFG.subagents.push({name:"sub"+(CFG.subagents.length+1),role:"",model:MODELS[0]||"glm-5.3-flash",enabled:true,max_steps:20,tools:[...ALL_TOOLS],system_prompt_extra:""});render()};
  $id("save").onclick=async()=>{collect();
    const r=await fetch(BASE+"/api/config",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({config:CFG})});
    const j=await r.json();$id("save-msg").textContent=r.ok?"保存しました":("エラー: "+j.error)};
  render();
  if(!MODELS.length) api("/api/models").then(j=>{
    MODELS=(j.models||[]).map(m=>m.id);
    fillModelSelects();
  }).catch(()=>{});
}
document.addEventListener("keydown",e=>{if(e.key==="Escape") closeModal()});
boot().catch(e=>{$("#app").textContent="読み込みエラー: "+e.message});
</script></body></html>
"""


def app_html(base: str = "") -> str:
    return APP_HTML.replace("__STYLE__", STYLE).replace("__BASE__", base)
