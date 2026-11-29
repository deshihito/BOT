"""HTML pages for the Web app (single-page shell + settings page)."""

STYLE = """
:root{--bg:#f6f6f3;--card:#ffffff;--line:#e7e4de;--tx:#1b1b1f;--mut:#76736c;
--acc:#e0531f;--ink:#17171c;--soft:#f1f0ec;--shadow:0 1px 2px rgba(27,27,31,.05),0 4px 16px rgba(27,27,31,.05)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);
font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif;
-webkit-font-smoothing:antialiased}
header{position:sticky;top:0;z-index:10;background:rgba(255,255,255,.86);
backdrop-filter:blur(10px);padding:10px 20px;border-bottom:1px solid var(--line);
display:flex;gap:10px;align-items:center}
header .logo{width:30px;height:30px;border-radius:9px;display:block}
header h1{font-size:15px;font-weight:650;margin:0;letter-spacing:.02em}
header a{color:var(--tx);text-decoration:none;font-size:13px;background:var(--soft);
border:1px solid var(--line);border-radius:999px;padding:5px 12px}
header a:hover{background:#e9e7e1}
header .sp{flex:1}header span{color:var(--mut);font-size:12px}
main{max-width:920px;margin:0 auto;padding:20px 16px 40px;display:grid;gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;
padding:18px 20px;box-shadow:var(--shadow)}
.card h2{margin:0 0 12px;font-size:15px;font-weight:650}
.card h3{font-size:13px;margin:16px 0 8px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
label{display:block;font-size:12px;color:var(--mut);margin-bottom:5px}
input,select,textarea{width:100%;background:#fff;color:var(--tx);border:1px solid var(--line);
border-radius:12px;padding:9px 12px;font-size:13px;outline:none}
input:focus,select:focus,textarea:focus{border-color:#c9c4b8;box-shadow:0 0 0 3px rgba(224,83,31,.14)}
textarea{min-height:72px;resize:vertical}
button,.btn{background:var(--ink);color:#fff;border:1px solid var(--ink);border-radius:999px;
padding:9px 18px;font-weight:600;cursor:pointer;font-size:13px;text-decoration:none;display:inline-block}
button:hover,.btn:hover{opacity:.88}
button.sub,.btn.sub{background:#fff;color:var(--tx);border:1px solid var(--line)}
button.danger{background:#fdf0ef;color:#b3261e;border:1px solid #f3d4d1}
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
a{color:var(--acc)}
"""

APP_HTML = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AGO CODE HARNESS</title><link rel="icon" href="__BASE__/logo.png"><style>__STYLE__</style></head><body>
<header><img class="logo" src="__BASE__/logo.png" alt=""><h1>AGO CODE HARNESS</h1><span>free モデルだけで回すコーディングエージェント</span>
<div class="sp"></div><span id="who"></span><a href="__BASE__/settings">設定</a><a href="__BASE__/auth/logout" id="logout" style="display:none">ログアウト</a></header>
<main id="app">読み込み中…</main>
<script>
const BASE="__BASE__";
const $=s=>document.querySelector(s);
async function api(path, opts={}){
  const r=await fetch(BASE+path,{headers:{"Content-Type":"application/json"},...opts});
  const j=await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(j.error||("HTTP "+r.status));
  return j;
}
let ME=null, CFG=null;
async function boot(){
  ME=await api("/api/me");
  if(!ME.user){
    $("#app").innerHTML=`<section class="card"><h2>ログイン</h2>
    <p class="mut">利用には Discord ログインが必要です。</p>
    <a class="btn" href="__BASE__/auth/discord">Discord でログイン</a>
    ${ME.dev_login?'<p style="margin-top:12px"><a class="btn sub" href="__BASE__/auth/dev">開発用ログイン（テスト環境）</a></p>':""}
    </section>`;
    return;
  }
  $("#who").textContent=ME.user.username+(ME.github?(" / GitHub: "+ME.github):"");
  $("#logout").style.display="";
  CFG=(await api("/api/config")).config;
  route();
}
function route(){
  const p=location.pathname.slice(BASE.length)||"/";
  if(p.startsWith("/project/")) return viewProject(p.split("/")[2]);
  if(p.startsWith("/run/")) return viewRun(p.split("/")[2]);
  return viewDashboard();
}
async function viewDashboard(){
  const projects=(await api("/api/projects")).projects;
  const repos=ME.github?(await api("/api/github/repos").catch(()=>({repos:[]}))).repos:[];
  $("#app").innerHTML=`
  <section class="card"><h2>GitHub 連携</h2>
  ${ME.github?`<p class="mut">接続中: <strong style="color:var(--tx)">${ME.github}</strong> — リポジトリをプロジェクトとして開けます。</p>`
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
    ${ME.github?`<div><label>リポジトリ</label><select id="np-repo">${repos.map(r=>`<option value="${r.full_name}">${r.full_name}${r.private?" (private)":""}</option>`).join("")}</select></div>`:""}
  </div>
  <div class="row" style="margin-top:10px"><button id="np-btn">作成</button><span class="mut" id="np-msg"></span></div>
  </section>
  <section class="card"><h2>プロジェクト</h2>
  ${projects.length?projects.map(p=>`<div class="item"><a href="__BASE__/project/${p.id}">${p.name}</a>
    <span class="badge">${p.source==="github"?p.github_full_name:"blank"}</span></div>`).join(""):'<p class="mut">まだありません。</p>'}
  </section>`;
  $("#np-btn").onclick=async()=>{
    const body={name:$("#np-name").value||"project",source:$("#np-source").value};
    if(body.source==="github") body.github_full_name=$("#np-repo").value;
    $("#np-msg").textContent="作成中…";
    try{const j=await api("/api/projects",{method:"POST",body:JSON.stringify(body)});
      location.href=BASE+"/project/"+j.project.id;
    }catch(e){$("#np-msg").textContent="エラー: "+e.message}
  };
}
async function viewProject(id){
  const j=await api("/api/projects/"+id);
  const p=j.project, runs=j.runs;
  const profiles=["main",...CFG.subagents.filter(s=>s.enabled).map(s=>s.name)];
  $("#app").innerHTML=`
  <section class="card"><h2>${p.name}</h2>
  <p class="mut">${p.source==="github"?("GitHub: "+p.github_full_name):"空のプロジェクト（git 初期化済み）"}</p>
  <div><label>タスク</label><textarea id="task" placeholder="例: calc.py の add のバグを直してテストを通して"></textarea></div>
  <div class="grid" style="margin-top:8px">
    <div><label>プロファイル</label><select id="profile">${profiles.map(n=>`<option>${n}</option>`).join("")}</select></div>
    <div><label>モード</label><select id="mode">
      <option value="plan">plan（計画のみ）</option>
      <option value="accept-edits" selected>accept-edits</option>
      <option value="auto">auto</option></select></div>
  </div>
  <div class="row" style="margin-top:10px"><button id="run-btn">実行する</button><span class="mut" id="run-msg"></span></div>
  </section>
  <section class="card"><h2>実行履歴</h2><div id="runs">
  ${runs.length?runs.map(r=>`<div class="item"><a href="__BASE__/run/${r.id}">${String(r.task).slice(0,80)}</a>
    <span class="badge">${r.status}</span> <span class="badge">${r.profile}/${r.mode}</span>
    ${r.pr_url?`<a href="${r.pr_url}" style="color:var(--acc)">PR</a>`:""}</div>`).join(""):'<p class="mut">まだありません。</p>'}
  </div></section>`;
  $("#run-btn").onclick=async()=>{
    const task=$("#task").value.trim(); if(!task) return;
    $("#run-msg").textContent="投入中…";
    try{const r=await api("/api/projects/"+id+"/runs",{method:"POST",
      body:JSON.stringify({task,profile:$("#profile").value,mode:$("#mode").value})});
      location.href=BASE+"/run/"+r.job.id;
    }catch(e){$("#run-msg").textContent="エラー: "+e.message}
  };
  if(runs.some(r=>r.status==="queued"||r.status==="running")) setTimeout(()=>viewProject(id),4000);
}
async function viewRun(id){
  const j=await api("/api/runs/"+id);
  const r=j.job;
  $("#app").innerHTML=`
  <section class="card"><h2>実行: ${String(r.task).slice(0,100)}</h2>
  <p class="mut">状態: <strong style="color:var(--tx)">${r.status}</strong> / ${r.profile} / ${r.mode}
  ${r.branch?(" / branch: "+r.branch):""}</p>
  ${r.final_text?`<h3>結果</h3><pre>${escapeHtml(r.final_text)}</pre>`:""}
  ${r.error?`<h3>エラー</h3><pre>${escapeHtml(r.error)}</pre>`:""}
  <h3>ログ</h3><pre id="log">${escapeHtml(j.log||"")}</pre>
  ${j.diff?`<h3>diff</h3><pre>${escapeHtml(j.diff)}</pre>`:""}
  <div class="row">
  ${r.pr_url?`<a class="btn" href="${r.pr_url}">PR を開く</a>`
    :(r.status==="done"&&j.diff?`<button id="ship">この内容で PR を作る</button><span class="mut" id="ship-msg"></span>`:"")}
  <a class="btn sub" href="__BASE__/project/${r.project_id}">プロジェクトへ戻る</a></div>
  </section>`;
  const ship=$("#ship");
  if(ship) ship.onclick=async()=>{
    $("#ship-msg").textContent="出荷ゲート実行中…";
    try{const s=await api("/api/runs/"+id+"/ship",{method:"POST",body:"{}"});
      location.href=s.pr_url;
    }catch(e){$("#ship-msg").textContent="エラー: "+e.message}
  };
  if(r.status==="queued"||r.status==="running") setTimeout(()=>viewRun(id),2500);
}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
boot().catch(e=>{$("#app").textContent="読み込みエラー: "+e.message});
</script></body></html>
"""

SETTINGS_HTML = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AGO CODE HARNESS — 設定</title><link rel="icon" href="__BASE__/logo.png"><style>__STYLE__</style></head><body>
<header><img class="logo" src="__BASE__/logo.png" alt=""><h1>AGO CODE HARNESS — 設定</h1><div class="sp"></div><a href="__BASE__/">ダッシュボードへ</a></header>
<main>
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
</main>
<datalist id="models"></datalist>
<script>
const ALL_TOOLS=["list_files","read_file","write_file","edit_file","search_code","run_command","web_search","web_fetch"];
let CFG=null, MODELS=[];
const BASE="__BASE__";
const $=id=>document.getElementById(id);
function profileForm(p, prefix){
  const tools=ALL_TOOLS.map(t=>`<label><input type="checkbox" data-p="${prefix}" data-k="tool:${t}" ${p.tools.includes(t)?"checked":""}>${t}</label>`).join("");
  return `<div class="grid">
  <div><label>名前</label><input data-p="${prefix}" data-k="name" value="${p.name||""}"></div>
  <div><label>役割</label><input data-p="${prefix}" data-k="role" value="${p.role||""}"></div>
  <div><label>モデル（free のみ）</label><input data-p="${prefix}" data-k="model" list="models" value="${p.model||""}"></div>
  <div><label>最大ステップ</label><input type="number" data-p="${prefix}" data-k="max_steps" value="${p.max_steps||40}"></div>
  <div><label>max_tokens</label><input type="number" data-p="${prefix}" data-k="max_tokens" value="${p.max_tokens||4096}"></div>
  <div><label class="chk"><input type="checkbox" data-p="${prefix}" data-k="enabled" ${p.enabled?"checked":""}> 有効</label></div>
  <div style="grid-column:1/-1"><label>使用ツール</label><div class="tools">${tools}</div></div>
  <div style="grid-column:1/-1"><label>追加 system prompt</label><textarea data-p="${prefix}" data-k="system_prompt_extra">${p.system_prompt_extra||""}</textarea></div>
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
function render(){
  $("main-form").innerHTML=profileForm(CFG.main,"main");
  $("subs").innerHTML=CFG.subagents.map((s,i)=>`<div class="card" style="margin-bottom:10px">
    <div class="subhead"><strong>${s.name||("sub"+i)}</strong>
    <button class="danger" onclick="delSub(${i})">削除</button></div>${profileForm(s,"sub"+i)}</div>`).join("");
  $("set-parallelism").value=CFG.settings.parallelism;
  $("set-sameerr").value=CFG.settings.same_error_limit;
  $("set-timeout").value=CFG.settings.command_timeout;
  $("set-web").checked=CFG.settings.web_search_enabled;
}
function delSub(i){collect();CFG.subagents.splice(i,1);render()}
function collect(){
  CFG.main=readProfile("main");
  CFG.subagents=CFG.subagents.map((s,i)=>readProfile("sub"+i));
  CFG.settings.parallelism=+$("set-parallelism").value||3;
  CFG.settings.same_error_limit=+$("set-sameerr").value||3;
  CFG.settings.command_timeout=+$("set-timeout").value||120;
  CFG.settings.web_search_enabled=$("set-web").checked;
}
$("add-sub").onclick=()=>{collect();CFG.subagents.push({name:"sub"+(CFG.subagents.length+1),role:"",model:MODELS[0]||"glm-5.3-flash",enabled:true,max_steps:20,max_tokens:4096,tools:[...ALL_TOOLS],system_prompt_extra:""});render()};
$("save").onclick=async()=>{collect();
  const r=await fetch(BASE+"/api/config",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({config:CFG})});
  const j=await r.json();$("save-msg").textContent=r.ok?"保存しました":("エラー: "+j.error)};
(async()=>{
  const r=await fetch(BASE+"/api/config");const j=await r.json();CFG=j.config;render();
  try{const mr=await fetch(BASE+"/api/models");const mj=await mr.json();
    MODELS=(mj.models||[]).map(m=>m.id);
    $("models").innerHTML=MODELS.map(id=>`<option value="${id}">`).join("");
  }catch(e){}
})();
</script></body></html>
"""


def app_html(base: str = "") -> str:
    return APP_HTML.replace("__STYLE__", STYLE).replace("__BASE__", base)


def settings_html(base: str = "") -> str:
    return SETTINGS_HTML.replace("__STYLE__", STYLE).replace("__BASE__", base)
