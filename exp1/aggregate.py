"""Exp 1 across all consults: adds up every results/<consult>/ folder that has a summary.csv.

    python3 exp1/aggregate.py

Writes results/all_consults.csv (one row per consult x trial x version, copied from each summary.csv) and
results/all_consults.html (the readable page):
  1. checks answered per version, strict and generous, all trials together
  2. the same per trial
  3. facts lost and gained between versions (a check answered in one version but not the other), and the checks
     lost most often
  4. match verdicts per trial and version
  5. one row per consult, linking to its report.html
"""
import collections
import csv
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
DATA = os.path.join(os.path.dirname(HERE), "data", "primock57")
VERSIONS = [("v1_transcript", "Transcript"), ("v2_ai_note", "AI note"), ("v3_doctor_note", "Doctor's note")]
SHORT = {"NCT06216535": "Asthma", "NCT06453512": "Eczema", "NCT06972056": "Migraine",
         "NCT07118748": "UTI", "NCT07330856": "Cough/cold"}
PAIRS = [("v1_transcript", "v2_ai_note"), ("v1_transcript", "v3_doctor_note"), ("v2_ai_note", "v3_doctor_note")]
VERDICTS = ["Match", "Not a match", "Can't tell"]


def answered(a, generous):
    return a in ("yes", "no") or (generous and a == "general_no")


def load():
    trials = json.load(open(os.path.join(HERE, "checklists.json")))
    consults = sorted(d for d in os.listdir(RES) if os.path.exists(os.path.join(RES, d, "summary.csv")))
    rows, answers = [], {}  # answers[(cid, version, check_id)] = answer
    for cid in consults:
        rows += list(csv.DictReader(open(os.path.join(RES, cid, "summary.csv"))))
        for v, _ in VERSIONS:
            for t in trials:
                for a in json.load(open(os.path.join(RES, cid, "screens", f"{v}__{t['nct_id']}.json")))["answers"]:
                    answers[(cid, v, a["id"])] = a["answer"]
    for r in rows:
        for k in ("checks", "yes", "no", "general_no", "not_enough_info", "answered_strict", "answered_generous"):
            r[k] = int(r[k])
    return trials, consults, rows, answers


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "-"


def main():
    trials, consults, rows, answers = load()
    n = len(consults)
    checks = {c["id"]: (t["nct_id"], c) for t in trials for c in t["checks"]}
    total_checks = sum(len(t["checks"]) for t in trials)
    complaint = {r["consult_id"]: r["presenting_complaint"] for r in csv.DictReader(open(os.path.join(DATA, "index.csv")))}

    with open(os.path.join(RES, "all_consults.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def tot(v, key, nct=None):
        return sum(r[key] for r in rows if r["version"] == v and (nct is None or r["nct_id"] == nct))

    e = html.escape
    head = "".join(f"<th>{lab}</th>" for _, lab in VERSIONS)
    h = [f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Exp 1: all consults</title><style>
body{{font-family:-apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif;max-width:1150px;margin:30px auto;padding:0 20px;color:#1d2733;line-height:1.5}}
h1{{font-size:24px;margin-bottom:4px}} h2{{font-size:19px;margin-top:34px;border-bottom:2px solid #e3e8ee;padding-bottom:4px}}
.sub{{color:#5b6b7b;font-size:14px}} p{{font-size:14px}}
table{{border-collapse:collapse;margin:10px 0;font-size:14px}}
th,td{{border:1px solid #dfe5ec;padding:6px 10px;text-align:left;vertical-align:top}}
th{{background:#f3f5f8}} td.num{{text-align:center}} .small{{font-size:12.5px;color:#4a5866}}
</style></head><body>
<h1>Exp 1: all {n} consults</h1>
<div class="sub">{n} consults × {total_checks} checks = {n * total_checks:,} checks per version · screener = run 4's prompt ·
strict: only yes/no count · generous: general no also counts as no</div>
<h2>1. Checks answered, all 5 trials together</h2>
<table><tr><th></th>{head}</tr>"""]
    for key, lab in (("answered_strict", "Strict"), ("answered_generous", "Generous")):
        h.append(f"<tr><td>{lab}</td>" + "".join(
            f'<td class="num"><b>{tot(v, key):,}</b> of {n * total_checks:,} ({pct(tot(v, key), n * total_checks)})'
            f'<br><span class="small">{tot(v, key) / n:.1f} per consult</span></td>' for v, _ in VERSIONS) + "</tr>")
    h.append("</table>")

    h.append(f"<h2>2. Checks answered per trial (strict / generous)</h2><table><tr><th>Trial</th>{head}</tr>")
    for t in trials:
        k = len(t["checks"]) * n
        h.append(f"<tr><td>{SHORT[t['nct_id']]} <span class='small'>({len(t['checks'])} checks × {n})</span></td>" + "".join(
            f'<td class="num">{tot(v, "answered_strict", t["nct_id"])} / {tot(v, "answered_generous", t["nct_id"])} '
            f'<span class="small">of {k} ({pct(tot(v, "answered_strict", t["nct_id"]), k)} / '
            f'{pct(tot(v, "answered_generous", t["nct_id"]), k)})</span></td>' for v, _ in VERSIONS) + "</tr>")
    h.append("</table>")

    label = dict(VERSIONS)
    h.append("""<h2>3. Facts lost and gained between versions (strict)</h2>
<p>Lost: a check the first version answers (yes or no) but the second doesn't. Gained: the other way round.</p>
<table><tr><th>From → to</th><th>Answered in first</th><th>Lost</th><th>Gained</th><th>Checks lost most often</th><th>Checks gained most often</th></tr>""")
    for a, b in PAIRS:
        lost, gained, first = collections.Counter(), collections.Counter(), 0
        for (cid, v, qid), ans in answers.items():
            if v != a:
                continue
            other = answers[(cid, b, qid)]
            if answered(ans, False):
                first += 1
                if not answered(other, False):
                    lost[qid] += 1
            elif answered(other, False):
                gained[qid] += 1
        def top(cnt):
            return "<br>".join(f"{SHORT[checks[q][0]]}: {e(checks[q][1]['check'])} <b>({k})</b>" for q, k in cnt.most_common(6))
        h.append(f"<tr><td>{label[a]} → {label[b]}</td><td class='num'>{first}</td>"
                 f"<td class='num'><b>{sum(lost.values())}</b> ({pct(sum(lost.values()), first)})</td>"
                 f"<td class='num'>{sum(gained.values())}</td><td class='small'>{top(lost)}</td>"
                 f"<td class='small'>{top(gained)}</td></tr>")
    h.append("</table>")

    h.append(f"<h2>4. Match verdicts (consults out of {n})</h2><table><tr><th>Trial</th><th>Count</th>{head}</tr>")
    for t in trials:
        for mode in ("strict", "generous"):
            cells = []
            for v, _ in VERSIONS:
                c = collections.Counter(r[f"match_{mode}"] for r in rows if r["version"] == v and r["nct_id"] == t["nct_id"])
                cells.append("<td class='small'>" + " · ".join(f"{x}: <b>{c.get(x, 0)}</b>" for x in VERDICTS) + "</td>")
            h.append(f"<tr><td>{SHORT[t['nct_id']]}</td><td>{mode.capitalize()}</td>{''.join(cells)}</tr>")
    h.append("</table>")

    h.append(f"<h2>5. Every consult (checks answered, strict / generous, of {total_checks})</h2>"
             f"<table><tr><th>Consult</th><th>Presenting complaint</th>{head}</tr>")
    for cid in consults:
        cells = "".join(f'<td class="num">{sum(r["answered_strict"] for r in rows if r["consult_id"] == cid and r["version"] == v)} / '
                        f'{sum(r["answered_generous"] for r in rows if r["consult_id"] == cid and r["version"] == v)}</td>'
                        for v, _ in VERSIONS)
        h.append(f'<tr><td><a href="{cid}/report.html">{cid}</a></td><td class="small">{e(complaint.get(cid, ""))}</td>{cells}</tr>')
    h.append("</table></body></html>")
    open(os.path.join(RES, "all_consults.html"), "w").write("\n".join(h))
    for v, lab in VERSIONS:
        print(f"{lab:14} strict {tot(v, 'answered_strict'):5} generous {tot(v, 'answered_generous'):5} of {n * total_checks}")
    print(f"{n} consults -> {os.path.join(RES, 'all_consults.html')}")


if __name__ == "__main__":
    main()
