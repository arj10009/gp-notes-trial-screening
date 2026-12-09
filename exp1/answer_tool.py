#!/usr/bin/env python3
"""Arjun's answer page for one consult.

One version at a time (transcript, then AI note, then doctor's note): each of the 98 checks
with that version's text beside it and 4 answer buttons. Every click is saved straight away
to exp1/answer_sheets/<consult>_answers.json. The screener's answers are never shown.

    python3 exp1/answer_tool.py --consult day1_consultation01            # then open http://localhost:8765
    python3 exp1/answer_tool.py --consult day1_consultation01 --to-xlsx  # copy answers into the .xlsx
"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
SHEETS = os.path.join(HERE, "answer_sheets")
VERSIONS = [("v1_transcript", "Transcript"), ("v2_ai_note", "AI note"), ("v3_doctor_note", "Doctor's note")]
ANSWERS = ["yes", "no", "general_no", "not_enough_info"]
LABELS = {"yes": "Yes", "no": "No", "general_no": "General no", "not_enough_info": "Can't tell"}
SHORT = {"NCT06216535": "Asthma", "NCT06453512": "Eczema", "NCT06972056": "Migraine",
         "NCT07118748": "UTI", "NCT07330856": "Cough/cold"}
LOCK = threading.Lock()


def load_checks():
    trials = json.load(open(os.path.join(HERE, "checklists.json")))
    out = []
    for t in trials:
        for n, c in enumerate(t["checks"], 1):
            out.append({"id": c["id"], "nct": t["nct_id"], "trial": SHORT[t["nct_id"]], "n": n,
                        "of": len(t["checks"]), "kind": c["kind"], "check": c["check"]})
    return out


def answers_path(cid):
    return os.path.join(SHEETS, f"{cid}_answers.json")


def load_answers(cid):
    p = answers_path(cid)
    if os.path.exists(p):
        return json.load(open(p))
    return {"consult": cid, "updated": None, "answers": {}, "notes": {}}


def save_answers(cid, data):
    data["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    p = answers_path(cid)
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, p)


def to_xlsx(cid):
    import openpyxl
    checks = load_checks()
    data = load_answers(cid)
    path = os.path.join(SHEETS, f"{cid}.xlsx")
    wb = openpyxl.load_workbook(path)
    ws = wb["Answers"]
    filled = 0
    for row, c in zip(range(2, 2 + len(checks)), checks):
        assert ws.cell(row, 4).value == c["check"], f"row {row} does not match {c['id']}"
        a = data["answers"].get(c["id"], {})
        for col, (v, _) in zip((5, 6, 7), VERSIONS):
            if a.get(v):
                ws.cell(row, col).value = LABELS[a[v]]
                filled += 1
        notes = data["notes"].get(c["id"], {})
        if notes:
            ws.cell(row, 8).value = "; ".join(f"{lab}: {notes[v]}" for v, lab in VERSIONS if notes.get(v))
    wb.save(path)
    print(f"{filled} of {len(checks) * 3} answers copied into {path}")


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Answer sheet: __CID__</title>
<style>
*{box-sizing:border-box}
body{margin:0;height:100vh;display:flex;flex-direction:column;font-family:-apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif;background:#f3f5f8;color:#1d2733}
header{display:flex;align-items:center;gap:16px;padding:10px 20px;background:#fff;border-bottom:1px solid #e3e8ee}
header h1{font-size:16px;margin:0;font-weight:700;white-space:nowrap}
.bar{flex:1;height:8px;background:#e8edf2;border-radius:4px;overflow:hidden;min-width:60px}
.bar>div{height:100%;background:#2f6fde;transition:width .2s}
#count{font-size:13px;color:#4a5866;white-space:nowrap}
#saved{font-size:13px;color:#2e7d32;min-width:64px;white-space:nowrap}
#saved.err{color:#c62828;font-weight:700}
details{font-size:13px;position:relative}
details summary{cursor:pointer;color:#2f6fde;white-space:nowrap}
details .rules{position:absolute;right:0;top:24px;width:460px;background:#fff;border:1px solid #d6dde5;border-radius:10px;padding:12px 16px;box-shadow:0 8px 24px rgba(0,0,0,.12);z-index:5;line-height:1.5}
#tabs{display:flex;gap:8px;padding:10px 20px 0;background:#fff}
.tab{font-size:14px;font-weight:650;padding:9px 16px;border:1px solid #e3e8ee;border-bottom:none;border-radius:10px 10px 0 0;background:#f3f5f8;color:#4a5866;cursor:pointer}
.tab.on{background:#2f6fde;color:#fff;border-color:#2f6fde}
.tab small{font-weight:500;opacity:.85;margin-left:6px}
#nav{display:flex;gap:14px;padding:8px 20px;background:#fff;border-top:3px solid #2f6fde;border-bottom:1px solid #e3e8ee;flex-wrap:wrap}
.grp{display:flex;align-items:center;gap:5px}
.grp b{font-size:12px;color:#4a5866;margin-right:2px;white-space:nowrap}
.dot{width:11px;height:11px;border-radius:50%;border:1.5px solid #b8c3cf;cursor:pointer;background:#fff;padding:0}
.dot.full{background:#2f6fde;border-color:#2f6fde}
.dot.cur{outline:2.5px solid #f0a500;outline-offset:1.5px}
main{flex:1;min-height:0;display:grid;grid-template-columns:minmax(300px,400px) minmax(0,1fr);gap:16px;padding:14px 20px 16px}
.panel{background:#fff;border:1px solid #e3e8ee;border-radius:12px;padding:16px;display:flex;flex-direction:column;gap:12px;overflow:auto}
.meta{font-size:13px;color:#4a5866;line-height:1.6}
.badge{display:inline-block;font-size:12px;font-weight:700;padding:3px 9px;border-radius:999px}
.badge.inc{background:#dff3ea;color:#17694a}
.badge.exc{background:#f6e3ea;color:#8c2346}
#qtext{font-size:22px;font-weight:650;line-height:1.3}
.opts{display:flex;flex-direction:column;gap:8px}
.opt{display:flex;align-items:center;gap:10px;font-size:16px;font-weight:650;padding:12px 14px;border-radius:10px;border:1.5px solid #cfd6de;background:#fff;cursor:pointer;color:#33414e;text-align:left}
.opt kbd{font:600 12px -apple-system,sans-serif;color:#7a8794;border:1px solid #cfd6de;border-radius:4px;padding:1px 6px}
.opt:hover{border-color:#8aa0b6}
.opt.sel kbd{color:#fff;border-color:rgba(255,255,255,.6)}
.opt.sel.yes{background:#2e7d32;border-color:#2e7d32;color:#fff}
.opt.sel.no{background:#c62828;border-color:#c62828;color:#fff}
.opt.sel.general_no{background:#b26b00;border-color:#b26b00;color:#fff}
.opt.sel.not_enough_info{background:#5b6b7b;border-color:#5b6b7b;color:#fff}
.row{display:flex;gap:8px;flex-wrap:wrap}
button.nav{font-size:14px;padding:8px 14px;border-radius:8px;border:1.5px solid #cfd6de;background:#fff;cursor:pointer;font-weight:600;color:#1d2733}
button.nav:hover{border-color:#2f6fde}
button.go{background:#2f6fde;border-color:#2f6fde;color:#fff}
#note{width:100%;font:14px -apple-system,sans-serif;padding:8px 10px;border:1.5px solid #cfd6de;border-radius:8px;resize:vertical;min-height:54px}
.hint{font-size:12px;color:#7a8794;line-height:1.5}
#vdone{display:none;background:#e6f4ea;border:1px solid #9fd3ae;border-radius:10px;padding:12px;font-size:14px;line-height:1.5}
.docwrap{background:#fff;border:1px solid #e3e8ee;border-radius:12px;display:flex;flex-direction:column;min-height:0;overflow:hidden}
.dochead{display:flex;align-items:center;gap:12px;padding:10px 16px;border-bottom:1px solid #eef1f5}
.dochead h2{font-size:16px;margin:0;flex:1}
#find{font-size:14px;padding:7px 10px;border:1.5px solid #cfd6de;border-radius:8px;width:220px}
#findcount{font-size:12px;color:#7a8794;min-width:70px}
.doc{flex:1;overflow:auto;padding:14px 22px;font-size:15px;line-height:1.6}
.doc .inner{max-width:820px}
.doc .ln{min-height:.8em;margin-bottom:4px}
.doc .spk{font-weight:700;margin-right:4px}
.doc .spk.d{color:#2f6fde}.doc .spk.p{color:#8c2346}
mark{background:#ffe066;padding:0 1px;border-radius:2px}
#done{display:none;background:#2e7d32;color:#fff;text-align:center;padding:8px;font-weight:600}
</style></head><body>
<div id="done">All 294 answers are in. Tell Claude in chat and it will do the scoring.</div>
<header>
 <h1>Consult 1: your answers</h1>
 <div class="bar"><div id="fill"></div></div>
 <div id="count"></div>
 <div id="saved"></div>
 <details><summary>How to answer</summary><div class="rules">
  <b>Judge this version on its own</b>, as if it were the only thing you had.<br><br>
  <b>Yes / No:</b> the version mentions the thing, or common sense makes the answer certain (e.g. a man can't be pregnant).<br>
  <b>General no:</b> a blanket statement about the same category covers it, e.g. "no other medications" for a medicine question. "Fit and well" / "everything else is fine" does NOT count.<br>
  <b>Can't tell:</b> anything else, including something missing from a list ("PMH: Asthma" doesn't rule out depression) and anything only likely (an inhaler might not be a steroid).<br><br>
  Every click is saved straight away. You can close this and come back later.
 </div></details>
</header>
<div id="tabs"></div>
<div id="nav"></div>
<main>
 <div class="panel">
  <div id="vdone"></div>
  <div class="meta"><span id="where"></span><br><span id="badge" class="badge"></span></div>
  <div id="qtext"></div>
  <div class="opts" id="opts"></div>
  <div class="row">
   <button class="nav" id="back">&larr; Back</button>
   <button class="nav go" id="next">Next &rarr;</button>
   <button class="nav" id="nextun">Next unanswered</button>
  </div>
  <textarea id="note" placeholder="Your notes on this question (optional)"></textarea>
  <div class="hint">Keys: <b>1</b> Yes · <b>2</b> No · <b>3</b> General no · <b>4</b> Can't tell · <b>&larr; &rarr;</b> move.<br>After you answer a new question it moves on by itself. Click the chosen answer again to clear it.</div>
 </div>
 <div class="docwrap">
  <div class="dochead"><h2 id="docname"></h2><input id="find" placeholder="Find a word"><span id="findcount"></span></div>
  <div class="doc" id="doc"><div class="inner" id="docinner"></div></div>
 </div>
</main>
<script>
const D = __DATA__;
const A = D.answers, N = D.notes, C = D.checks, V = D.versions;
const KEYS = ["yes", "no", "general_no", "not_enough_info"];
const LAB = {yes:"Yes", no:"No", general_no:"General no", not_enough_info:"Can't tell"};
const TOTAL = C.length * V.length;
let vi = 0, i = 0, advTimer;
const $ = s => document.querySelector(s);
const esc = s => s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
const vk = () => V[vi].key;
const ans = (id, v) => (A[id] || {})[v];
const doneIn = v => C.filter(c => ans(c.id, v)).length;
const firstOpen = v => C.findIndex(c => !ans(c.id, v));

function fmt(text){
  return text.split("\n").map(line => {
    let h = esc(line).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    h = h.replace(/^(Doctor|Patient):/, (m,w) => `<span class="spk ${w[0].toLowerCase()}">${w}:</span>`);
    return `<div class="ln">${h}</div>`;
  }).join("");
}

function highlight(el, q){
  if (!q) return 0;
  const re = new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  let count = 0;
  for (const n of nodes){
    const t = n.nodeValue; re.lastIndex = 0;
    if (!re.test(t)) continue;
    re.lastIndex = 0;
    const frag = document.createDocumentFragment(); let last = 0, m;
    while ((m = re.exec(t))){
      frag.append(t.slice(last, m.index));
      const mk = document.createElement("mark"); mk.textContent = m[0]; frag.append(mk);
      last = m.index + m[0].length; count++;
    }
    frag.append(t.slice(last)); n.replaceWith(frag);
  }
  return count;
}

function drawDoc(){
  const q = $("#find").value.trim(), el = $("#docinner");
  $("#docname").textContent = V[vi].label;
  el.innerHTML = fmt(V[vi].text);
  const n = highlight(el, q);
  $("#findcount").textContent = q ? `${n} found` : "";
  const m = el.querySelector("mark");
  if (m) $("#doc").scrollTop = m.offsetTop - $("#doc").offsetTop - 60;
}

function drawTabs(){
  $("#tabs").innerHTML = V.map((v,k) =>
    `<button class="tab ${k === vi ? "on" : ""}" data-k="${k}">${k + 1}. ${v.label}<small>${doneIn(v.key)}/${C.length}</small></button>`).join("");
  document.querySelectorAll(".tab").forEach(b => b.onclick = () => setVersion(+b.dataset.k));
}

function drawNav(){
  const groups = {};
  C.forEach((c,k) => (groups[c.trial] = groups[c.trial] || []).push(k));
  $("#nav").innerHTML = Object.entries(groups).map(([t, ks]) => {
    const done = ks.filter(k => ans(C[k].id, vk())).length;
    return `<div class="grp"><b>${t} ${done}/${ks.length}</b>${ks.map(k =>
      `<button class="dot ${ans(C[k].id, vk()) ? "full" : ""} ${k === i ? "cur" : ""}" data-k="${k}" title="${t} Q${C[k].n}"></button>`).join("")}</div>`;
  }).join("");
  document.querySelectorAll(".dot").forEach(b => b.onclick = () => go(+b.dataset.k));
}

function draw(){
  const c = C[i], a = ans(c.id, vk());
  $("#where").textContent = `${c.trial} trial · question ${c.n} of ${c.of} · overall ${i + 1} of ${C.length}`;
  const inc = c.kind === "inclusion";
  $("#badge").textContent = inc ? "Must have" : "Must NOT have";
  $("#badge").className = "badge " + (inc ? "inc" : "exc");
  $("#qtext").textContent = c.check;
  $("#opts").innerHTML = KEYS.map((k,n) =>
    `<button class="opt ${k} ${a === k ? "sel" : ""}" data-a="${k}"><kbd>${n + 1}</kbd>${LAB[k]}</button>`).join("");
  document.querySelectorAll(".opt").forEach(b => b.onclick = () => pick(b.dataset.a));
  $("#note").value = (N[c.id] || {})[vk()] || "";
  const all = V.reduce((s,v) => s + doneIn(v.key), 0);
  $("#count").textContent = `${all} of ${TOTAL} answered (${Math.round(100 * all / TOTAL)}%)`;
  $("#fill").style.width = (100 * all / TOTAL) + "%";
  $("#done").style.display = all === TOTAL ? "block" : "none";
  const vd = $("#vdone");
  if (doneIn(vk()) === C.length && vi < V.length - 1){
    vd.style.display = "block";
    vd.innerHTML = `All ${C.length} done for the <b>${V[vi].label}</b>. <button class="nav go" id="nextv">Start the ${V[vi + 1].label} &rarr;</button>`;
    $("#nextv").onclick = () => setVersion(vi + 1);
  } else vd.style.display = "none";
  drawTabs(); drawNav();
}

async function post(body){
  try {
    const r = await fetch("/api/save", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
    if (!r.ok) throw new Error(await r.text());
    $("#saved").textContent = "Saved ✓"; $("#saved").className = "";
  } catch(e) {
    $("#saved").textContent = "NOT saved: tell Claude"; $("#saved").className = "err";
  }
}

function pick(a){
  clearTimeout(advTimer);
  const id = C[i].id, v = vk(), was = ans(id, v);
  A[id] = A[id] || {};
  if (was === a) { delete A[id][v]; post({id, version:v, answer:""}); draw(); return; }
  A[id][v] = a; post({id, version:v, answer:a}); draw();
  if (!was && i < C.length - 1) advTimer = setTimeout(() => go(i + 1), 250);
}

function go(k){ clearTimeout(advTimer); if (k >= 0 && k < C.length) { i = k; draw(); } }
function setVersion(k){
  vi = k; const f = firstOpen(vk()); i = f < 0 ? 0 : f;
  $("#doc").scrollTop = 0; drawDoc(); draw();
}
$("#back").onclick = () => go(i - 1);
$("#next").onclick = () => go(i + 1);
$("#nextun").onclick = () => {
  for (let s = 1; s <= C.length; s++){ const k = (i + s) % C.length; if (!ans(C[k].id, vk())) return go(k); }
};
let noteTimer;
$("#note").oninput = () => {
  const id = C[i].id, v = vk(), val = $("#note").value;
  N[id] = N[id] || {}; N[id][v] = val; clearTimeout(noteTimer);
  noteTimer = setTimeout(() => post({id, version:v, note:val}), 500);
};
let findTimer;
$("#find").oninput = () => { clearTimeout(findTimer); findTimer = setTimeout(drawDoc, 250); };
document.addEventListener("keydown", e => {
  if (["INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
  if (e.key === "ArrowRight") go(i + 1);
  else if (e.key === "ArrowLeft") go(i - 1);
  else if (["1","2","3","4"].includes(e.key)) pick(KEYS[+e.key - 1]);
});
const startV = V.findIndex(v => doneIn(v.key) < C.length);
setVersion(startV < 0 ? 0 : startV);
</script></body></html>"""


def make_handler(cid, checks, docs):
    ids = {c["id"] for c in checks}
    vkeys = {v for v, _ in VERSIONS}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="text/plain; charset=utf-8"):
            b = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path not in ("/", "/index.html"):
                return self.send(404, "not found")
            with LOCK:
                saved = load_answers(cid)
            data = {"consult": cid, "checks": checks, "answers": saved["answers"], "notes": saved["notes"],
                    "versions": [{"key": v, "label": lab, "text": docs[v]} for v, lab in VERSIONS]}
            blob = json.dumps(data).replace("</", "<\\/")
            self.send(200, PAGE.replace("__DATA__", blob).replace("__CID__", cid), "text/html; charset=utf-8")

        def do_POST(self):
            if self.path != "/api/save":
                return self.send(404, "not found")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                qid, v = body["id"], body["version"]
                if qid not in ids or v not in vkeys:
                    raise ValueError("unknown check id or version")
                with LOCK:
                    data = load_answers(cid)
                    if "note" in body:
                        table, value = data["notes"], str(body["note"])
                    else:
                        table, value = data["answers"], body["answer"]
                        if value not in ANSWERS + [""]:
                            raise ValueError("bad answer")
                    row = table.setdefault(qid, {})
                    if value:
                        row[v] = value
                    else:
                        row.pop(v, None)
                    if not row:
                        table.pop(qid, None)
                    save_answers(cid, data)
                self.send(200, "ok")
            except Exception as e:  # noqa: BLE001
                self.send(400, f"error: {e}")

    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--consult", default="day1_consultation01")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--to-xlsx", action="store_true")
    args = ap.parse_args()
    if args.to_xlsx:
        return to_xlsx(args.consult)
    checks = load_checks()
    res = os.path.join(HERE, "results", args.consult)
    docs = {v: open(os.path.join(res, f"{v}.txt")).read().strip() for v, _ in VERSIONS}
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(args.consult, checks, docs))
    print(f"Answer page for {args.consult}: http://localhost:{args.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
