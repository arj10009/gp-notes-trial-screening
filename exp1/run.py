"""Experiment 1: three versions of each consult, each screened against all 5 trial checklists.

For one consult:
  Version 1  the transcript (data/primock57/dialogues/<consult>.txt)
  Version 2  an AI scribe note written from the transcript (the scribe knows nothing about trials)
  Version 3  the doctor's own note (data/primock57/notes/<consult>.json)

Each version is then screened against each of the 5 trial checklists (exp1/checklists.json) by the same
screener AI with the same instructions. For every check it answers yes / no / general_no / not_enough_info, with a
word-for-word quote. "general_no" means the document settles it only through a general statement such as "no other
medications" or "PMH: nil". Results are counted two ways:
  strict    general_no counts as not_enough_info
  generous  general_no counts as no
From those answers each version gets a match verdict per trial, both ways:
  Not a match  any "must have" check answered no, or any "must not have" check answered yes
  Match        every "must have" check answered yes and every "must not have" check answered no
  Can't tell   anything else (some checks not settled)

Screener prompt history (all 8 Dec 2026, consult 1 results kept per run in results/day1_consultation01/):
  run 1  (first_run/)   yes / no / not_enough_info with no rule on lists or general statements, so a gap in a list
                        like "PMH: asthma" was read as no.
  run 2  (second_run/)  four answers incl. general_no; listed "otherwise fit and well" as a general statement, so
                        "everything else is fine" became a general no for every condition (issue 1 in exp1/issues.csv).
  run 3  (third_run/)   general_no must come from a statement about the question's own category; general-health
                        statements ("fit and well", "everything else is fine") no longer count.
  run 4  (fourth_run/)  one common-sense rule (certain -> yes/no, only likely -> not_enough_info) replaces the narrow
                        medical-knowledge examples, and the screener writes a one-line reason before each answer
                        (issue 4: a man was marked can't tell for menstrual migraine). Did not fix it.
  run 5  (fifth_run/)   the yes/no definitions also allowed "common sense makes the answer certainly yes / no". Did not
                        fix issue 4 and added an uncertain deduction ("has a wife, so he is a man", issue 6). Rejected.
  current               run 4's prompt, chosen by Arjun. Instead of more prompt tweaks, the screener's answers are
                        measured against Arjun's own answers (answer_sheets/).

Model calls use the `claude` CLI on the Max plan (no API key). Raw responses are cached in exp1/results/raw/
(git-ignored), keyed by a hash of the prompt, so re-running identical calls costs nothing.

Usage:
  python3 exp1/run.py                         # first consult, day1_consultation01
  python3 exp1/run.py --consult day1_consultation03
"""
import argparse, concurrent.futures as cf, hashlib, html, json, os, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data", "primock57")
RES = os.path.join(HERE, "results")
RAW = os.path.join(RES, "raw")

MODEL = "claude-opus-5-5"
WORKERS = 5
TIMEOUT_S = 600

VERSIONS = [("v1_transcript", "Version 1: transcript"),
            ("v2_ai_note", "Version 2: AI scribe note"),
            ("v3_doctor_note", "Version 3: doctor's note")]

SCRIBE_SYSTEM = (
    "You are an AI medical scribe for a UK general practice. You will be given the transcript of a GP consultation. "
    "Write the clinical note for the patient's record in the usual UK GP style. "
    "Record only what was said in the consultation. Do not add your own diagnoses, advice or suggestions. "
    "Output the note text only."
)

SCREEN_SYSTEM = (
    "You check patients against the entry rules of a clinical trial. You will be given one document about one patient "
    "and a list of yes/no questions taken from the trial's entry rules. Answer every question using only that "
    "document, with one of four answers:\n"
    "- yes: the document mentions the thing the question asks about, and the answer is yes\n"
    "- no: the document mentions the thing the question asks about, and the answer is no\n"
    "- general_no: the document does not mention the thing, but makes a general statement about the question's own "
    "category that covers it, such as \"no other medications\" (for a question about a medicine), \"PMH: nil\" or "
    "\"no other medical problems\" (for a question about a medical condition), or \"no other bowel problems\" (for a "
    "question about a bowel condition). A statement about general health, such as \"otherwise fit and well\" or "
    "\"everything else is fine\", does not count: answer not_enough_info.\n"
    "- not_enough_info: anything else\n\n"
    "What counts as mentioning the thing:\n"
    "- The thing itself, a clear synonym or a specific example: \"sertraline\" mentions an antidepressant, and "
    "\"non-smoker\" mentions smoking.\n"
    "- Words that state the patient's sex directly, such as he, she, his, her, sir, madam, Mr, Mrs or Ms.\n\n"
    "Lists: a list such as \"PMH: asthma\" or \"DH: inhaler\" tells you only what is on it. Something missing from a "
    "list is not_enough_info, unless the document also says the list is complete (for example \"PMH: asthma, nil "
    "else\"), which makes it general_no.\n\n"
    "Common sense: combine what the document states with basic medical knowledge, as a careful GP would. If that "
    "makes the answer certain, answer yes or no. If it only makes it likely, answer not_enough_info.\n"
    "- Certain: a man cannot be pregnant; someone who has never smoked has 0 pack-years; sertraline is an "
    "antidepressant.\n"
    "- Only likely: \"uses an inhaler\" does not say whether it is a steroid inhaler; \"asthma under control\" does "
    "not say how many attacks they have had.\n\n"
    "Reason: for every question, first write one short sentence explaining your answer, then give the answer.\n\n"
    "Quotes: for yes, no or general_no, give the shortest exact quote from the document that supports the answer, "
    "copied word for word on one line. For not_enough_info, give an empty quote.\n\n"
    "Answer every question exactly once, using its id."
)

SCREEN_SCHEMA = {
    "type": "object",
    "properties": {"answers": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"},
                       "reason": {"type": "string"},
                       "answer": {"type": "string", "enum": ["yes", "no", "general_no", "not_enough_info"]},
                       "quote": {"type": "string"}},
        "required": ["id", "reason", "answer", "quote"], "additionalProperties": False}}},
    "required": ["answers"], "additionalProperties": False,
}


def claude(kind, label, system, prompt, schema=None, retry=0):
    """One `claude -p` call, cached on disk. Returns the parsed CLI JSON response.
    retry > 0 forces a fresh call (new cache key) when an earlier answer form came back incomplete."""
    key_src = [MODEL, system, prompt, schema] + ([retry] if retry else [])
    key = hashlib.sha256(json.dumps(key_src, sort_keys=True).encode()).hexdigest()[:16]
    path = os.path.join(RAW, kind, f"{label}__{key}.json")
    if os.path.exists(path):
        return json.load(open(path))["response"]
    cmd = ["claude", "-p", "--output-format", "json", "--model", MODEL, "--system-prompt", system,
           "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
           "--no-session-persistence"]
    if schema:
        cmd += ["--json-schema", json.dumps(schema)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for attempt in (1, 2):
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=TIMEOUT_S,
                           cwd=os.path.dirname(path))
        try:
            resp = json.loads(p.stdout)
            if not resp.get("is_error") and (not schema or resp.get("structured_output")):
                break
        except json.JSONDecodeError:
            resp = {"is_error": True, "stdout": p.stdout[-2000:], "stderr": p.stderr[-2000:]}
        if attempt == 2:
            raise RuntimeError(f"claude call failed for {kind}/{label}: {str(resp)[:500]}")
    json.dump({"model": MODEL, "system": system, "prompt": prompt, "schema": schema, "response": resp},
              open(path, "w"), indent=1, ensure_ascii=False)
    return resp


def norm(s):
    return " ".join(s.lower().replace("’", "'").split())


def scribe(transcript, cid):
    return claude("scribe", cid, SCRIBE_SYSTEM, "Transcript:\n\n" + transcript)["result"].strip()


def screen(text, trial, label):
    questions = "\n".join(f'{c["id"]}: {c["check"]}' for c in trial["checks"])
    prompt = (f"TRIAL: {trial['title']} ({trial['nct_id']})\n\nQUESTIONS:\n{questions}\n\n"
              f"DOCUMENT:\n<<<\n{text.strip()}\n>>>")
    want = {c["id"] for c in trial["checks"]}
    for retry in range(3):  # an answer form that skips questions is re-asked, up to 2 more times
        resp = claude("screen", label, SCREEN_SYSTEM, prompt, SCREEN_SCHEMA, retry=retry)
        by_id = {a["id"]: a for a in resp["structured_output"]["answers"]}
        if want <= set(by_id):
            break
        print(f"incomplete answer form for {label} ({len(want - set(by_id))} questions missing), retrying", flush=True)
    out = []
    for c in trial["checks"]:
        a = by_id.get(c["id"], {"answer": "missing", "quote": ""})
        q = " ".join(a.get("quote", "").split())
        out.append({**c, "reason": a.get("reason", ""), "answer": a["answer"], "quote": q,
                    "quote_found": (norm(q) in norm(text)) if q else None})
    return out


def verdict(answers, generous):
    """Match verdict for one version against one trial. generous: general_no counts as no; strict: as not_enough_info."""
    def ans(a):
        if a["answer"] == "general_no":
            return "no" if generous else "not_enough_info"
        return a["answer"]
    inc = [ans(a) for a in answers if a["kind"] == "inclusion"]
    exc = [ans(a) for a in answers if a["kind"] == "exclusion"]
    if "no" in inc or "yes" in exc:
        return "Not a match"
    if all(x == "yes" for x in inc) and all(x == "no" for x in exc):
        return "Match"
    return "Can't tell"


def run(cid):
    t0 = time.time()
    trials = json.load(open(os.path.join(HERE, "checklists.json")))
    out_dir = os.path.join(RES, cid)
    os.makedirs(os.path.join(out_dir, "screens"), exist_ok=True)

    texts = {"v1_transcript": open(os.path.join(DATA, "dialogues", f"{cid}.txt"), encoding="utf-8").read(),
             "v3_doctor_note": json.load(open(os.path.join(DATA, "notes", f"{cid}.json")))["note"]}

    results = {}
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        ai_future = ex.submit(scribe, texts["v1_transcript"], cid)
        futs = {ex.submit(screen, texts[v], t, f"{cid}__{v}__{t['nct_id']}"): (v, t["nct_id"])
                for v in ("v1_transcript", "v3_doctor_note") for t in trials}
        texts["v2_ai_note"] = ai_future.result()
        print(f"AI scribe note written ({len(texts['v2_ai_note'].split())} words)", flush=True)
        futs.update({ex.submit(screen, texts["v2_ai_note"], t, f"{cid}__v2_ai_note__{t['nct_id']}"):
                     ("v2_ai_note", t["nct_id"]) for t in trials})
        for f in cf.as_completed(futs):
            results[futs[f]] = f.result()
            print(f"screened {futs[f][0]} against {futs[f][1]}", flush=True)

    for v, _ in VERSIONS:
        open(os.path.join(out_dir, f"{v}.txt"), "w", encoding="utf-8").write(texts[v].strip() + "\n")

    rows = []
    for t in trials:
        for v, _ in VERSIONS:
            ans = results[(v, t["nct_id"])]
            json.dump({"consult_id": cid, "version": v, "nct_id": t["nct_id"], "model": MODEL, "answers": ans},
                      open(os.path.join(out_dir, "screens", f"{v}__{t['nct_id']}.json"), "w"),
                      indent=1, ensure_ascii=False)
            count = {k: sum(a["answer"] == k for a in ans) for k in ("yes", "no", "general_no", "not_enough_info")}
            rows.append({"consult_id": cid, "trial": t["condition"], "nct_id": t["nct_id"], "version": v,
                         "checks": len(ans), **count,
                         "answered_strict": count["yes"] + count["no"],
                         "answered_generous": count["yes"] + count["no"] + count["general_no"],
                         "match_strict": verdict(ans, generous=False),
                         "match_generous": verdict(ans, generous=True),
                         "quotes_not_found": sum(a["quote_found"] is False for a in ans)})

    import csv
    with open(os.path.join(out_dir, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    write_report(cid, trials, texts, results, rows, out_dir)
    print(f"done in {time.time() - t0:.0f}s -> {out_dir}")


def write_report(cid, trials, texts, results, rows, out_dir):
    e = html.escape
    complaint = json.load(open(os.path.join(DATA, "notes", f"{cid}.json")))["presenting_complaint"]
    colour = {"yes": "#1b7f3b", "no": "#b42318", "general_no": "#b26b00", "not_enough_info": "#999", "missing": "#999"}
    label = {"yes": "Yes", "no": "No", "general_no": "General no", "not_enough_info": "Not enough info",
             "missing": "Missing"}

    def doc_html(v):
        t = texts[v]
        if v == "v1_transcript":
            return "".join(f"<p><b>{e(l.split(':', 1)[0])}:</b>{e(l.split(':', 1)[1]) if ':' in l else e(l)}</p>"
                           for l in t.splitlines())
        return f"<pre>{e(t)}</pre>"

    cols = "".join(f'<div class="col"><h3>{e(n)} ({len(texts[v].split())} words)<br>'
                   f'<small>exp1/results/{cid}/{v}.txt</small></h3>{doc_html(v)}</div>' for v, n in VERSIONS)

    by = {(r["nct_id"], r["version"]): r for r in rows}
    head = "".join(f"<th>{e(n)}</th>" for _, n in VERSIONS)
    summ = ""
    def cell(r):
        return (f'Strict: {r["answered_strict"]} of {r["checks"]} answered, <b>{r["match_strict"]}</b><br>'
                f'Generous: {r["answered_generous"]} of {r["checks"]} answered, <b>{r["match_generous"]}</b>')

    def total(v, k):
        return sum(r[k] for r in rows if r["version"] == v)

    for t in trials:
        cells = "".join(f'<td>{cell(by[(t["nct_id"], v)])}</td>' for v, _ in VERSIONS)
        summ += f'<tr><td>{e(t["condition"].capitalize())}<br><small>{t["nct_id"]}</small></td>{cells}</tr>'
    tot = "".join(f'<td><b>Strict: {total(v, "answered_strict")} of {total(v, "checks")}<br>'
                  f'Generous: {total(v, "answered_generous")} of {total(v, "checks")}</b></td>' for v, _ in VERSIONS)
    summ += f"<tr><td><b>All 5 trials</b></td>{tot}</tr>"

    details = ""
    for t in trials:
        trs = ""
        for i, c in enumerate(t["checks"]):
            cells = ""
            for v, _ in VERSIONS:
                a = results[(v, t["nct_id"])][i]
                q = f'<br><small>"{e(a["quote"])}"</small>' if a["quote"] else ""
                warn = ' <small style="color:#b42318">(quote not found in text)</small>' if a["quote_found"] is False else ""
                why = f'<br><small style="color:#555"><i>{e(a["reason"])}</i></small>' if a.get("reason") else ""
                cells += f'<td style="color:{colour[a["answer"]]}">{label[a["answer"]]}{q}{warn}{why}</td>'
            kind = "Must have" if c["kind"] == "inclusion" else "Must NOT have"
            trs += f"<tr><td>{i + 1}</td><td>{kind}</td><td>{e(c['check'])}</td>{cells}</tr>"
        details += (f'<details><summary><b>{e(t["condition"].capitalize())}</b> ({t["nct_id"]}, '
                    f'{len(t["checks"])} checks)</summary><table><tr><th>#</th><th>Type</th><th>Check</th>{head}</tr>'
                    f'{trs}</table></details>')

    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Consult {cid}</title><style>
body{{font:14px/1.45 -apple-system,Helvetica,sans-serif;margin:20px;background:#fafafa;color:#222}}
h1{{font-size:20px}} h2{{font-size:17px;margin-top:28px}} h3{{font-size:14px;margin:0 0 8px;color:#555}}
.wrap{{display:flex;gap:12px;height:60vh}} .col{{flex:1;overflow:auto;background:#fff;border:1px solid #ddd;border-radius:8px;padding:10px 14px}}
p{{margin:3px 0}} pre{{white-space:pre-wrap;font:inherit}}
table{{border-collapse:collapse;width:100%;background:#fff;margin:8px 0}} td,th{{border:1px solid #ddd;padding:5px 8px;text-align:left;vertical-align:top}}
th{{background:#f0f0f0}} details{{background:#fff;border:1px solid #ddd;border-radius:8px;padding:8px 12px;margin:8px 0}}
summary{{cursor:pointer;font-size:15px}}</style></head><body>
<h1>Consult {cid}: "{e(complaint)}"</h1>
<h2>1. The three versions</h2><div class="wrap">{cols}</div>
<h2>2. Each version against each trial</h2>
<p>Strict: only answers where the document names the thing count. Generous: a "general no" (such as "no other
medications") also counts as no. Match: every "must have" is yes and every "must NOT have" is no.
Not a match: any "must have" is no or any "must NOT have" is yes. Can't tell: anything else.</p>
<table><tr><th>Trial</th>{head}</tr>{summ}</table>
<h2>3. Every check, every version</h2><p>Click a trial to open it.</p>{details}
</body></html>"""
    open(os.path.join(out_dir, "report.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--consult", default="day1_consultation01")
    run(ap.parse_args().consult)
