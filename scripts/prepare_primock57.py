"""Turn PriMock57 TextGrid transcripts (one file per speaker) into plain-text dialogues.

Output: data/primock57/dialogues/<consult_id>.txt  ("Doctor: ..." / "Patient: ..." turns in time order)
        data/primock57/index.csv                   (consult_id, presenting complaint, clinician highlights)
"""
import csv, glob, json, os, re

ROOT = os.path.join(os.path.dirname(__file__), "..", "data", "primock57")
INTERVAL = re.compile(r'xmin = ([\d.]+)\s*\n\s*xmax = ([\d.]+)\s*\n\s*text = "(.*?)"\s*\n', re.S)


def clean(text):
    text = text.replace('""', '"')
    text = re.sub(r"</?UNSURE>", "", text)          # keep the words, drop the uncertainty tags
    text = re.sub(r"<[A-Z_]+/>", "", text)           # drop <UNIN/>, <INAUDIBLE/> and similar markers
    return re.sub(r"\s+", " ", text).strip()


def turns(path, speaker):
    raw = open(path, encoding="utf-8").read()
    for xmin, _xmax, text in INTERVAL.findall(raw):
        text = clean(text)
        if text:
            yield float(xmin), speaker, text


def main():
    out_dir = os.path.join(ROOT, "dialogues")
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for doc_path in sorted(glob.glob(os.path.join(ROOT, "transcripts", "*_doctor.TextGrid"))):
        cid = os.path.basename(doc_path).replace("_doctor.TextGrid", "")
        pat_path = doc_path.replace("_doctor.TextGrid", "_patient.TextGrid")
        merged = sorted(list(turns(doc_path, "Doctor")) + list(turns(pat_path, "Patient")))
        # join consecutive turns by the same speaker
        lines = []
        for _, spk, text in merged:
            if lines and lines[-1][0] == spk:
                lines[-1][1].append(text)
            else:
                lines.append((spk, [text]))
        with open(os.path.join(out_dir, cid + ".txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(f"{spk}: {' '.join(t)}" for spk, t in lines) + "\n")
        note = json.load(open(os.path.join(ROOT, "notes", cid + ".json"), encoding="utf-8"))
        rows.append({"consult_id": cid, "n_turns": len(lines),
                     "presenting_complaint": note.get("presenting_complaint", ""),
                     "highlights": note.get("highlights", "")})
    with open(os.path.join(ROOT, "index.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} dialogues written to {out_dir}")


if __name__ == "__main__":
    main()
