#!/usr/bin/env python3
"""Score the screener (current run) against Arjun's answer key for one consult.

    python3 exp1/score.py --consult day1_consultation01

Reads  answer_sheets/<consult>_answers.json  (Arjun's answers, from answer_tool.py)
and    results/<consult>/screens/*.json      (the screener's answers)
Writes results/<consult>/scoring.csv   (one row per check per version, 294 for 98 checks)
and    results/<consult>/scoring.html  (the readable page).

Agreement is counted three ways:
  exact:    all 4 answers must match
  strict:   general no counts as can't tell (for both Arjun and the screener)
  generous: general no counts as no (for both)
"""
import argparse
import collections
import csv
import html
import json
import os

from run import verdict

HERE = os.path.dirname(os.path.abspath(__file__))
VERSIONS = [("v1_transcript", "Transcript"), ("v2_ai_note", "AI note"), ("v3_doctor_note", "Doctor's note")]
LABELS = {"yes": "Yes", "no": "No", "general_no": "General no", "not_enough_info": "Can't tell"}
COLOURS = {"yes": "#2e7d32", "no": "#c62828", "general_no": "#b26b00", "not_enough_info": "#5b6b7b"}
SHORT = {"NCT06216535": "Asthma", "NCT06453512": "Eczema", "NCT06972056": "Migraine",
         "NCT07118748": "UTI", "NCT07330856": "Cough/cold"}
MODES = ["exact", "strict", "generous"]


def collapse(a, mode):
    if mode == "exact" or a != "general_no":
        return a
    return "not_enough_info" if mode == "strict" else "no"


def answered(a, mode):
    return collapse(a, mode) in ("yes", "no")


def load(cid):
    key = json.load(open(os.path.join(HERE, "answer_sheets", f"{cid}_answers.json")))
    trials = json.load(open(os.path.join(HERE, "checklists.json")))
    rows = []
    for t in trials:
        for v, vlab in VERSIONS:
            scr = json.load(open(os.path.join(HERE, "results", cid, "screens", f"{v}__{t['nct_id']}.json")))
            by_id = {a["id"]: a for a in scr["answers"]}
            for n, c in enumerate(t["checks"], 1):
                me = key["answers"].get(c["id"], {}).get(v)
                if not me:
                    raise SystemExit(f"Arjun's answer missing: {c['id']} {v}")
                s = by_id[c["id"]]
                rows.append({
                    "trial": SHORT[t["nct_id"]], "nct_id": t["nct_id"], "n": n, "id": c["id"], "kind": c["kind"],
                    "check": c["check"], "version": v, "version_label": vlab,
                    "arjun": me, "screener": s["answer"],
                    **{f"agree_{m}": collapse(me, m) == collapse(s["answer"], m) for m in MODES},
                    "screener_reason": s.get("reason", ""), "screener_quote": s.get("quote", ""),
                    "arjun_note": key["notes"].get(c["id"], {}).get(v, ""),
                })
    return trials, rows


def summarise(trials, rows):
    out = {}
    for v, _ in VERSIONS:
        vr = [r for r in rows if r["version"] == v]
        s = {"n": len(vr)}
        for m in MODES:
            s[m] = sum(r[f"agree_{m}"] for r in vr)
        for who in ("arjun", "screener"):
            for m in ("strict", "generous"):
                s[f"{who}_{m}"] = sum(answered(r[who], m) for r in vr)
        s["pairs"] = collections.Counter((r["arjun"], r["screener"]) for r in vr if not r["agree_exact"])
        s["verdicts"] = {}
        for t in trials:
            tr = [r for r in vr if r["nct_id"] == t["nct_id"]]
            s["verdicts"][t["nct_id"]] = {
                who: {m: verdict([{"kind": r["kind"], "answer": r[who]} for r in tr], m == "generous")
                      for m in ("strict", "generous")} for who in ("arjun", "screener")}
        out[v] = s
    return out


def pct(a, b):
    return f"{a}/{b} ({round(100 * a / b)}%)"


def chip(a):
    return f'<span class="chip" style="background:{COLOURS[a]}">{LABELS[a]}</span>'


def write_html(cid, trials, rows, S, path):
    e = html.escape
    h = [f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Scoring: {cid}</title><style>
body{{font-family:-apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif;max-width:1100px;margin:30px auto;padding:0 20px;color:#1d2733;line-height:1.5}}
h1{{font-size:24px;margin-bottom:4px}} h2{{font-size:19px;margin-top:34px;border-bottom:2px solid #e3e8ee;padding-bottom:4px}}
h3{{font-size:16px;margin:22px 0 6px}}
.sub{{color:#5b6b7b;font-size:14px}}
table{{border-collapse:collapse;margin:10px 0;font-size:14px}}
th,td{{border:1px solid #dfe5ec;padding:6px 10px;text-align:left;vertical-align:top}}
th{{background:#f3f5f8}} td.num{{text-align:center}}
.chip{{display:inline-block;color:#fff;font-size:12px;font-weight:700;padding:1px 8px;border-radius:999px;white-space:nowrap}}
.badge{{font-size:11px;font-weight:700;padding:1px 7px;border-radius:999px;white-space:nowrap}}
.inc{{background:#dff3ea;color:#17694a}} .exc{{background:#f6e3ea;color:#8c2346}}
.q{{color:#7a8794;font-size:13px}} .note{{background:#fff8e1;padding:4px 6px;border-radius:6px;font-size:13px}}
.small{{font-size:13px;color:#4a5866}}
</style></head><body>
<h1>Screener vs your answers: consult 1</h1>
<div class="sub">{cid} · 98 checks × 3 versions = {len(rows)} answers · screener = current run (run 4's prompt)</div>
<h2>1. How often the screener agrees with you</h2>
<table><tr><th></th>{"".join(f"<th>{lab}</th>" for _, lab in VERSIONS)}</tr>"""]
    names = {"exact": "Exact (all 4 answers must match)", "strict": "Strict (general no = can't tell)",
             "generous": "Generous (general no = no)"}
    for m in MODES:
        h.append(f"<tr><td>{names[m]}</td>" + "".join(f'<td class="num">{pct(S[v][m], S[v]["n"])}</td>' for v, _ in VERSIONS) + "</tr>")
    h.append("</table>")

    h.append(f"""<h2>2. Questions answered (yes or no), out of 98</h2>
<table><tr><th></th>{"".join(f"<th>{lab}</th>" for _, lab in VERSIONS)}</tr>""")
    for who, wl in (("arjun", "You"), ("screener", "Screener")):
        for m in ("strict", "generous"):
            h.append(f"<tr><td>{wl}, {m}</td>" + "".join(f'<td class="num">{S[v][f"{who}_{m}"]}</td>' for v, _ in VERSIONS) + "</tr>")
    h.append("</table>")

    h.append(f"""<h2>3. Match verdicts (worked out from the answers)</h2>
<table><tr><th>Trial</th>{"".join(f"<th>{lab}</th>" for _, lab in VERSIONS)}</tr>""")
    for t in trials:
        cells = []
        for v, _ in VERSIONS:
            d = S[v]["verdicts"][t["nct_id"]]
            cells.append("<td class='small'>" + "<br>".join(
                f"{m.capitalize()}: you <b>{d['arjun'][m]}</b>, screener <b>{d['screener'][m]}</b>" for m in ("strict", "generous")) + "</td>")
        h.append(f"<tr><td>{SHORT[t['nct_id']]}</td>{''.join(cells)}</tr>")
    h.append("</table>")

    h.append(f"""<h2>4. Kinds of disagreement</h2>
<table><tr><th>You said</th><th>Screener said</th>{"".join(f"<th>{lab}</th>" for _, lab in VERSIONS)}</tr>""")
    allpairs = collections.Counter()
    for v, _ in VERSIONS:
        allpairs.update(S[v]["pairs"])
    for (a, b), _ in allpairs.most_common():
        h.append(f"<tr><td>{chip(a)}</td><td>{chip(b)}</td>" + "".join(f'<td class="num">{S[v]["pairs"].get((a, b), 0)}</td>' for v, _ in VERSIONS) + "</tr>")
    h.append("</table>")

    h.append("<h2>5. Every disagreement</h2>")
    for v, vlab in VERSIONS:
        dis = [r for r in rows if r["version"] == v and not r["agree_exact"]]
        h.append(f"<h3>{vlab}: {len(dis)} of 98</h3><table><tr><th>Trial · Q</th><th>Check</th><th>You</th><th>Screener</th><th>Screener's reason and quote</th></tr>")
        for r in dis:
            kind = '<span class="badge inc">Must have</span>' if r["kind"] == "inclusion" else '<span class="badge exc">Must NOT have</span>'
            note = f'<div class="note">Your note: {e(r["arjun_note"])}</div>' if r["arjun_note"] else ""
            quote = f'<div class="q">"{e(r["screener_quote"])}"</div>' if r["screener_quote"] else ""
            h.append(f"<tr><td>{r['trial']} · {r['n']}</td><td>{e(r['check'])}<br>{kind}{note}</td>"
                     f"<td>{chip(r['arjun'])}</td><td>{chip(r['screener'])}</td><td class='small'>{e(r['screener_reason'])}{quote}</td></tr>")
        h.append("</table>")
    h.append("</body></html>")
    open(path, "w").write("\n".join(h))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--consult", default="day1_consultation01")
    args = ap.parse_args()
    cid = args.consult
    trials, rows = load(cid)
    S = summarise(trials, rows)
    out = os.path.join(HERE, "results", cid)
    with open(os.path.join(out, "scoring.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    write_html(cid, trials, rows, S, os.path.join(out, "scoring.html"))
    for v, lab in VERSIONS:
        s = S[v]
        print(f"{lab:14} exact {pct(s['exact'], s['n']):12} strict {pct(s['strict'], s['n']):12} generous {pct(s['generous'], s['n']):12}"
              f" | answered you s/g {s['arjun_strict']}/{s['arjun_generous']}, screener s/g {s['screener_strict']}/{s['screener_generous']}")
        for (a, b), k in s["pairs"].most_common():
            print(f"    you {LABELS[a]:10} -> screener {LABELS[b]:10} {k}")
    print("wrote", os.path.join(out, "scoring.html"))


if __name__ == "__main__":
    main()
