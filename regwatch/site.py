"""Builds docs/index.html: a static, searchable page (no Python needed to view it)."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Indian Regulatory Updates</title>
<style>
:root{--bg:#fff;--fg:#1a1a1a;--mut:#666;--line:#ddd;--card:#f6f7f9;--link:#0b57d0;--hot:#c5221f}
@media (prefers-color-scheme:dark){:root{--bg:#16181c;--fg:#e8e8e8;--mut:#9aa0a6;--line:#333;--card:#20242a;--link:#8ab4f8;--hot:#f28b82}}
body{font-family:system-ui,Segoe UI,Arial,sans-serif;background:var(--bg);color:var(--fg);margin:0;padding:16px;max-width:1200px;margin-inline:auto}
h1{font-size:1.4rem;margin:0 0 4px}.sub{color:var(--mut);font-size:.85rem;margin-bottom:14px}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
input,select{padding:8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg);font-size:.95rem}
input[type=search]{flex:1;min-width:200px}
.warn{background:var(--card);border-left:4px solid var(--hot);padding:8px 12px;margin-bottom:12px;font-size:.9rem}
.item{border-bottom:1px solid var(--line);padding:10px 2px}
.item a{color:var(--link);text-decoration:none;font-weight:600}.item a:hover{text-decoration:underline}
.meta{font-size:.8rem;color:var(--mut);margin-top:3px}.tag{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:1px 8px;margin-right:4px}
.hot{color:var(--hot)}.sum{font-size:.88rem;margin-top:4px}
</style></head><body>
<h1>Indian Regulatory Updates</h1><div class="sub" id="stamp"></div>
<div id="warn"></div>
<div class="bar"><input type="search" id="q" placeholder="Search title or summary">
<select id="reg"><option value="">All regulators</option></select>
<select id="tag"><option value="">All topics</option></select>
<label style="align-self:center;font-size:.9rem"><input type="checkbox" id="newonly" checked> Hide first-load backlog</label></div>
<div id="count" class="sub"></div><div id="list"></div>
<script>
const DATA=__DATA__, WARN=__WARN__, STAMP="__STAMP__";
const $=id=>document.getElementById(id);
$("stamp").textContent="Last updated: "+STAMP;
if(WARN.length)$("warn").innerHTML=WARN.map(w=>'<div class="warn">⚠ '+esc(w)+'</div>').join("");
function esc(s){return String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]))}
const regs=[...new Set(DATA.map(d=>d.regulator))].sort();
const tags=[...new Set(DATA.flatMap(d=>d.tags?d.tags.split(", "):[]))].sort();
regs.forEach(r=>$("reg").add(new Option(r,r)));tags.forEach(t=>$("tag").add(new Option(t,t)));
function draw(){
  const q=$("q").value.toLowerCase(),r=$("reg").value,t=$("tag").value,n=$("newonly").checked;
  const rows=DATA.filter(d=>(!r||d.regulator===r)&&(!t||d.tags.includes(t))&&(!n||!d.baseline)&&
    (!q||(d.title+" "+d.summary).toLowerCase().includes(q)));
  $("count").textContent=rows.length+" items";
  $("list").innerHTML=rows.slice(0,500).map(d=>'<div class="item">'+(d.priority?'<span class="hot">● </span>':'')+
   '<a href="'+esc(d.url)+'" target="_blank" rel="noopener">'+esc(d.title)+'</a>'+
   '<div class="meta">'+esc(d.regulator)+' · published '+(esc(d.published)||'n/a')+' · detected '+esc(d.first_seen.slice(0,10))+' '+
   d.tags.split(", ").filter(Boolean).map(x=>'<span class="tag">'+esc(x)+'</span>').join("")+'</div>'+
   (d.summary?'<div class="sum">'+esc(d.summary)+'</div>':'')+'</div>').join("")||"<p>No items match.</p>";
}
["q","reg","tag","newonly"].forEach(i=>$(i).addEventListener("input",draw));draw();
</script></body></html>"""


def build_site(con, warnings, stamp):
    rows = con.execute("SELECT regulator,title,url,published,first_seen,tags,priority,summary,baseline "
                       "FROM items ORDER BY first_seen DESC, published DESC LIMIT 5000").fetchall()
    data = json.dumps([dict(r) for r in rows], ensure_ascii=False).replace("</", "<\\/")
    html = (PAGE.replace("__DATA__", data).replace("__WARN__", json.dumps(warnings).replace("</", "<\\/"))
            .replace("__STAMP__", stamp))
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    return DOCS / "index.html"
