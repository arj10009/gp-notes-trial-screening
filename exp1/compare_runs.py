"""Compare repeated screener runs on one consult (only the screener prompt changes between runs).

Reads results/<consult>/first_run/, second_run/, third_run/ ... and the current files (the latest run), and writes
results/<consult>/compare_runs.html: checks answered (strict / generous), match verdicts, and every answer that
changed between the last two runs, with the screener's reason where it gave one.

Usage: python3 exp1/compare_runs.py --consult day1_consultation01
"""
import argparse, csv, html, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
VERSIONS = [("v1_transcript", "Transcript"), ("v2_ai_note", "AI note"), ("v3_doctor_note", "Doctor's note")]
OLD_RUNS = ["first_run", "second_run", "third_run", "fourth_run", "fifth_run", "sixth_run"]
RUN_NOTES = [
    'yes / no / can\'t tell, no rule on lists. A gap in "PMH: Asthma" was read as no.',
    'Adds "general no". "Otherwise fit and well" counted as a general statement.',
    "A general no must come from a statement about the same category. \"Everything else is fine\" no longer counts.",
    "One common-sense rule (certain -> yes/no, only likely -> can't tell) and a one-line reason before each answer.",
    "The yes/no definitions also allow \"common sense makes the answer certainly yes / no\" (they used to require a mention).",
]
LAB = {"yes": "Yes", "no": "No", "general_no": "General no", "not_enough_info": "Can't tell", "missing": "Missing"}
COL = {"yes": "#1b7f3b", "no": "#b42318", "general_no": "#b26b00", "not_enough_info": "#999", "missing": "#999"}


def main(cid):
    e = html.escape
    base = os.path.join(HERE, "results", cid)
    trials = json.load(open(os.path.join(HERE, "checklists.json")))
    runs = [r for r in OLD_RUNS if os.path.isdir(os.path.join(base, r))] + ["."]
    names = [f"Run {i + 1}" for i in range(len(runs))]
    summ = [{(r["nct_id"], r["version"]): r for r in csv.DictReader(open(os.path.join(base, run, "summary.csv")))}
            for run in runs]

    def cols(row):  # run 1 has a single count; later runs have strict and generous
        if "answered" in row:
            return [row["answered"]]
        return [row["answered_strict"], row["answered_generous"]]

    def vcols(row):
        if "match" in row:
            return [row["match"]]
        return [row["match_strict"], row["match_generous"]]

    head = "<tr><th>Version</th>" + "".join(
        f"<th>{n}</th>" if "answered" in s[next(iter(s))] else f"<th>{n} strict</th><th>{n} generous</th>"
        for n, s in zip(names, summ)) + "</tr>"

    def table(trial_ids, fn):
        body = ""
        for v, vn in VERSIONS:
            cells = []
            for s in summ:
                per = [fn(s[(t, v)]) for t in trial_ids]
                cells += [str(sum(int(p[i]) for p in per)) if fn is cols else per[0][i] for i in range(len(per[0]))]
            body += f"<tr><td>{vn}</td>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
        return f"<table>{head}{body}</table>"

    ids = [t["nct_id"] for t in trials]
    per_trial = "".join(f'<h3>{e(t["condition"].capitalize())} ({t["nct_id"]}), out of {len(t["checks"])}</h3>'
                        f'{table([t["nct_id"]], cols)}' for t in trials)
    verdicts = "".join(f'<h3>{e(t["condition"].capitalize())}</h3>{table([t["nct_id"]], vcols)}' for t in trials)

    prev, last = runs[-2], runs[-1]
    rows, n = "", 0
    for t in trials:
        for v, vn in VERSIONS:
            a = json.load(open(os.path.join(base, prev, "screens", f"{v}__{t['nct_id']}.json")))["answers"]
            b = json.load(open(os.path.join(base, last, "screens", f"{v}__{t['nct_id']}.json")))["answers"]
            for x, y in zip(a, b):
                if x["answer"] != y["answer"]:
                    n += 1
                    qx = f'<br><small>"{e(x["quote"])}"</small>' if x["quote"] else ""
                    qy = f'<br><small>"{e(y["quote"])}"</small>' if y["quote"] else ""
                    why = f'<br><small><i>{e(y.get("reason", ""))}</i></small>' if y.get("reason") else ""
                    rows += (f'<tr><td>{e(t["condition"].capitalize())}</td><td>{vn}</td><td>{e(y["check"])}</td>'
                             f'<td style="color:{COL[x["answer"]]}">{LAB[x["answer"]]}{qx}</td>'
                             f'<td style="color:{COL[y["answer"]]}">{LAB[y["answer"]]}{qy}{why}</td></tr>')

    notes = "".join(f"<li><b>{names[i]}:</b> {e(RUN_NOTES[i])}</li>" for i in range(min(len(names), len(RUN_NOTES))))
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Consult {cid}: all runs</title><style>
body{{font:14px/1.45 -apple-system,Helvetica,sans-serif;max-width:1200px;margin:20px auto;padding:0 16px;background:#fafafa;color:#222}}
table{{border-collapse:collapse;width:100%;background:#fff;margin:6px 0 16px}} td,th{{border:1px solid #ddd;padding:5px 8px;text-align:left;vertical-align:top}}
th{{background:#f0f0f0}} h2{{font-size:17px;margin-top:28px}} h3{{font-size:15px;margin:14px 0 4px}}</style></head><body>
<h1>Consult {cid}: all screener runs</h1>
<p>The 3 versions are identical in every run (the AI note is word for word the same). Only the screener's instructions changed.</p>
<ul>{notes}</ul>
<p>Strict: general no counts as can't tell. Generous: general no counts as no.</p>
<h2>1. Checks answered, out of 98</h2>{table(ids, cols)}
<h2>2. Checks answered, per trial</h2>{per_trial}
<h2>3. Match verdict, per trial</h2>{verdicts}
<h2>4. Every answer that changed from {names[-2]} to {names[-1]} ({n})</h2>
<table><tr><th>Trial</th><th>Version</th><th>Check</th><th>{names[-2]}</th><th>{names[-1]} (with its reason)</th></tr>{rows}</table>
</body></html>"""
    open(os.path.join(base, "compare_runs.html"), "w", encoding="utf-8").write(page)
    print(f"wrote {os.path.join(base, 'compare_runs.html')} ({n} changed answers)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--consult", default="day1_consultation01")
    main(ap.parse_args().consult)
