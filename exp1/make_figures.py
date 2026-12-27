"""Draws the README's three figures from the screener's answers, in light and dark versions.

    python3 exp1/make_figures.py

Reads results/<consult>/screens/*.json and writes figures/*.svg. Every number in the figures is counted here,
none is typed in. An answer counts when the screener said a clear yes or no (the strict count in docs/METHODS.md).
"""
import glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "figures")
VERSIONS = [("v1_transcript", "Full conversation"), ("v2_ai_note", "AI scribe's note"),
            ("v3_doctor_note", "Doctor's own note")]
AGE = {"NCT06216535-01", "NCT06972056-01", "NCT07118748-02", "NCT07330856-01"}
SEX = {"NCT07118748-01",                                        # is a woman
       "NCT07118748-08", "NCT06972056-08", "NCT07330856-25",    # pregnant or breastfeeding
       "NCT07330856-05", "NCT06972056-20"}                      # childbearing potential, menstrual migraine
THEMES = {
    "light": dict(ink="#1f2328", soft="#59636e", line="#d1d9e0", card="#f6f8fa", empty="#dfe4ea",
                  blue="#257de0", orange="#f47230", on_blue="#ffffff", on_orange="#191919"),
    "dark": dict(ink="#f0f6fc", soft="#9198a1", line="#3d444d", card="#151b23", empty="#30363d",
                 blue="#338ced", orange="#e76624", on_blue="#ffffff", on_orange="#191919"),
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def load():
    answers = {}
    for path in glob.glob(os.path.join(HERE, "results", "*", "screens", "*.json")):
        d = json.load(open(path))
        for a in d["answers"]:
            answers[d["consult_id"], d["version"], a["id"]] = a["answer"] in ("yes", "no")
    return answers


def text(x, y, s, size, fill, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}">{s}</text>')


def save(name, theme, w, h, label, body):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
           f'aria-label="{label}" font-family="{FONT}">\n' + "\n".join(body) + "\n</svg>\n")
    with open(os.path.join(OUT, f"{name}-{theme}.svg"), "w") as f:
        f.write(svg)


def right_rounded(x, y, w, h, r, fill):
    return (f'<path d="M{x:.1f} {y}h{w - r:.1f}a{r} {r} 0 0 1 {r} {r}v{h - 2 * r}a{r} {r} 0 0 1 -{r} {r}'
            f'h-{w - r:.1f}z" fill="{fill}"/>')


def answered(answers, theme, t):
    """Stacked bars: questions each version could answer."""
    x0, scale, bar = 210, 590 / 600, 40
    b = [text(0, 22, "Trial questions each version could answer", 21, t["ink"], 700),
         f'<rect x="{x0}" y="48" width="14" height="14" rx="3" fill="{t["blue"]}"/>',
         text(x0 + 22, 61, "Symptoms, history, medicines", 17, t["soft"]),
         f'<rect x="{x0 + 276}" y="48" width="14" height="14" rx="3" fill="{t["orange"]}"/>',
         text(x0 + 298, 61, "Age, sex and pregnancy", 17, t["soft"])]
    parts = []
    for i, (v, name) in enumerate(VERSIONS):
        basic = sum(ok for (_, ver, q), ok in answers.items() if ver == v and q in AGE | SEX)
        medical = sum(ok for (_, ver, q), ok in answers.items() if ver == v and q not in AGE | SEX)
        y = 86 + i * 62
        w1, w2 = medical * scale, basic * scale
        b += [text(x0 - 16, y + 27, name, 19, t["ink"], 600, "end"),
              f'<rect x="{x0}" y="{y}" width="{w1:.1f}" height="{bar}" fill="{t["blue"]}"/>',
              right_rounded(x0 + w1 + 2, y, w2, bar, 5, t["orange"]),
              text(x0 + 14, y + 27, medical, 19, t["on_blue"], 700),
              text(f"{x0 + w1 + 14:.1f}", y + 27, basic, 19, t["on_orange"], 700),
              text(f"{x0 + w1 + w2 + 14:.1f}", y + 28, medical + basic, 23, t["ink"], 700)]
        parts.append(f"{name} {medical + basic} ({medical} medical, {basic} age, sex and pregnancy)")
    b.append(f'<path d="M{x0} 78V258" stroke="{t["line"]}" stroke-width="1"/>')
    save("answered", theme, 880, 262, "Trial questions answered: " + "; ".join(parts), b)
    return parts


def method(answers, theme, t):
    """57 consults x 3 versions x 98 questions = 16,758 answers."""
    consults, questions = len({k[0] for k in answers}), len({k[2] for k in answers})
    trials = len({k[2].split("-")[0] for k in answers})
    assert consults * len(VERSIONS) * questions == len(answers)
    cards = [(consults, "GP consults", "mock consults,", "real GPs"),
             (len(VERSIONS), "versions of each", "conversation, AI note,", "doctor's note"),
             (questions, "trial questions", f"from {trials} real", "clinical trials"),
             (f"{len(answers):,}", "answers", "yes, no or", "can't tell")]
    w, gap, b = 190, 40, []
    for i, (n, what, l1, l2) in enumerate(cards):
        x, last = i * (w + gap), i == len(cards) - 1
        b.append(f'<rect x="{x + 1}" y="1" width="{w - 2}" height="158" rx="12" fill="{t["blue"] if last else t["card"]}" '
                 f'stroke="{t["blue"] if last else t["line"]}"/>')
        mid, ink = x + w / 2, t["on_blue"] if last else t["ink"]
        b += [text(mid, 58, n, 44, ink, 700, "middle"), text(mid, 88, what, 19, ink, 600, "middle"),
              text(mid, 117, l1, 16, ink if last else t["soft"], 400, "middle"),
              text(mid, 138, l2, 16, ink if last else t["soft"], 400, "middle")]
        if not last:
            b.append(text(x + w + gap / 2, 90, "=" if i == len(cards) - 2 else "×", 30, t["soft"], 400, "middle"))
    save("method", theme, 880, 160, f"{consults} GP consults times {len(VERSIONS)} versions times {questions} trial "
         f"questions equals {len(answers):,} answers", b)


def age(answers, theme, t):
    """One dot per consult, filled when that version gives the patient's age."""
    consults = sorted({k[0] for k in answers})
    b, parts = [text(0, 22, "Consults where you can find the patient's age", 21, t["ink"], 700)], []
    for i, (v, name) in enumerate(VERSIONS):
        n = sum(any(answers[c, v, q] for q in AGE) for c in consults)
        x = i * 310
        b += [text(x, 62, name, 19, t["ink"], 600), text(x, 108, n, 44, t["ink"], 700),
              text(x + (62 if n > 9 else 36), 108, f"of {len(consults)}", 19, t["soft"])]
        for k in range(len(consults)):
            b.append(f'<circle cx="{x + 9 + (k % 10) * 24}" cy="{136 + (k // 10) * 24}" r="8.5" '
                     f'fill="{t["orange"] if k < n else t["empty"]}"/>')
        parts.append(f"{name} {n} of {len(consults)}")
    save("age", theme, 880, 270, "Consults where the patient's age can be found: " + "; ".join(parts), b)
    return parts


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    data = load()
    for theme, t in THEMES.items():
        summary = answered(data, theme, t), age(data, theme, t)
        method(data, theme, t)
    print("\n".join(summary[0] + summary[1]))
