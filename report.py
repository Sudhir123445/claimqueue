"""A self-contained review screen. All input is rendered as text."""
import json


def render(queue):
    payload = json.dumps(queue, ensure_ascii=True).replace("<", r"\u003c")
    return PAGE.replace("__QUEUE__", payload)


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ClaimQueue | Review</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:3vw;max-width:1080px;background:#f5f6f2;
color:#132e36;font:16px/1.55 system-ui}header,nav{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
header strong{font:700 28px Georgia;color:#006454}header span{flex:1}
button{border:1px solid #b3c8c5;border-radius:7px;padding:9px 14px;font:inherit;background:white;cursor:pointer}
button:hover,button[aria-pressed=true],#save{background:#075948;color:white}
section{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px}
article{background:white;padding:22px;border-radius:12px;overflow-wrap:anywhere;min-width:0}
h3{color:#07675c;font-size:13px;text-transform:uppercase;letter-spacing:.07em;margin:0}
p{white-space:pre-line}summary{cursor:pointer;color:#07675c}#signal{padding:12px;background:#fff3db}
@media(max-width:740px){section{grid-template-columns:1fr}}
</style><header><strong>ClaimQueue</strong><span id="step"></span>
<button id="save">Export decisions</button></header><main><h2 id="question"></h2>
<section><article><h3>Answer</h3><p id="answer"></p><h3>Weakest sentence by overlap</h3>
<p id="sentence"></p><p id="signal"></p></article>
<article><h3>Closest passage</h3><p id="passage"></p><details id="all"><summary>All passages</summary>
<p id="evidence"></p></details></article></section></main>
<nav><button id="back">Previous</button><button data-v="supported">Supported</button>
<button data-v="unsupported">Unsupported</button><button data-v="unsure">Unsure</button>
<button id="next">Next</button></nav>
<small>Decisions stay in this tab. Export before reloading. Overlap is a clue, not a verdict.</small>
<script>
const data=__QUEUE__, decisions=new Map(), el=id=>document.getElementById(id);
let i=0;
function show(){
 const r=data[i], h=r.hint;
 el('step').textContent=(i+1)+' / '+data.length+'  ·  Risk score '+r.risk.toFixed(2)+'  ·  '+decisions.size+' reviewed';
 for(const id of ['question','answer']) el(id).textContent=r[id];
 for(const id of ['sentence','passage']) el(id).textContent=h[id];
 el('signal').textContent='Terms missing from all passages: '+(h.missing.join(', ')||'none');
 el('all').open=false; el('evidence').textContent=r.passages.join('\\n\\n');
 el('back').disabled=i===0;el('next').disabled=i===data.length-1;
 for(const b of document.querySelectorAll('[data-v]'))
   b.setAttribute('aria-pressed',String(decisions.get(r.id)===b.dataset.v));
}
el('back').onclick=()=>{i--;show()}; el('next').onclick=()=>{i++;show()};
for(const b of document.querySelectorAll('[data-v]')) b.onclick=()=>{
 decisions.set(data[i].id,b.dataset.v); if(i+1<data.length)i++;show();
};
el('save').onclick=()=>{
 const out=Array.from(decisions,([id,decision])=>({id,decision}));
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:'application/json'}));
 a.download='decisions.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};show();
</script></html>"""
