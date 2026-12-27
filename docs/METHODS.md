# Full method and results

The [README](../README.md) is the short version. This page has the rules, the full numbers and how to run it.

**On this page:** [Method](#method) · [Checking the screener](#checking-the-screener) · [Results](#results) · [Limitations](#limitations) · [What's next](#whats-next) · [Look at the results](#look-at-the-results) · [Run it yourself](#run-it-yourself) · [What's in the repo](#whats-in-the-repo) · [Sources](#sources)

## Method

1. **The consults.** [PriMock57](https://github.com/babylonhealth/primock57): 57 mock UK GP consults, with real GPs and Babylon staff playing the patients (Babylon Health, CC BY 4.0). Each comes with its transcript and the GP's own note.
2. **Three versions of each consult.**
   - **Transcript:** everything that was said (median 1,623 words).
   - **AI scribe note:** an AI writes a normal UK GP note from the transcript (median 321 words). It is only told it is a GP scribe, never told about trials, and told to record only what was said.
   - **Doctor's note:** what the GP actually wrote (median 127 words).
3. **Five real trials** from ClinicalTrials.gov, each matching a common GP problem:

   | Trial | Where | Checks |
   |---|---|---|
   | Asthma ([NCT06216535](https://clinicaltrials.gov/study/NCT06216535)) | US | 11 |
   | Eczema ([NCT06453512](https://clinicaltrials.gov/study/NCT06453512)) | UK | 14 |
   | Migraine ([NCT06972056](https://clinicaltrials.gov/study/NCT06972056)) | US | 28 |
   | Urine infection ([NCT07118748](https://clinicaltrials.gov/study/NCT07118748)) | France | 17 |
   | Cough/cold ([NCT07330856](https://clinicaltrials.gov/study/NCT07330856)) | France | 28 |

   Each trial's entry rules are split into yes/no checks, such as "Aged 18 to 75?" or "Currently uses tobacco?". All 98 are kept, including ones a consult can never settle, such as consent or blood tests.
4. **The screener.** The same AI with the same instructions reads each version and answers every check with a word-for-word quote. There are four possible answers:
   - **Yes / No:** the document mentions it, or common sense makes it certain (a man can't be pregnant).
   - **General no:** only a blanket statement covers it, for example "no other medications" for a question about a medicine.
   - **Can't tell:** anything else. That includes something missing from a list: "PMH: asthma" doesn't rule out depression.
5. **Two counts.**
   - **Strict:** only Yes and No count as answered.
   - **Generous:** General no counts too.
6. **Match verdict**, worked out from the answers, not by the AI:
   - **Not a match:** any entry rule is broken.
   - **Match:** every entry rule is met.
   - **Can't tell:** anything in between.

The screener's instructions went through 5 versions on consult 1, and version 4 was kept. Problems found along the way are logged in [`exp1/issues.csv`](../exp1/issues.csv).

The README uses the strict count throughout.

## Checking the screener

I answered all 294 checks for consult 1 myself (98 checks × 3 versions), one version at a time, before seeing the screener's answers. I then reviewed the disagreements and corrected 16 of my own answers. Each correction and its reason is recorded in the [answer key](../exp1/answer_sheets/day1_consultation01_answers.json).

| Screener agrees with me (strict) | Transcript | AI note | Doctor's note |
|---|---|---|---|
| First pass, before I saw its answers | 90 of 98 (92%) | 93 of 98 (95%) | 91 of 98 (93%) |
| After I corrected my own mistakes | 96 of 98 (98%) | 97 of 98 (99%) | 95 of 98 (97%) |

The 6 disagreements left:
- **3 screener mistakes.** For example, it didn't rule out menstrual migraine for a man.
- **3 judgement calls.** Does lower abdominal pain count as a bladder-infection symptom?

Agreement on all four answers exactly is lower (50–64%). I used "General no" more loosely than the screener's rules allow, treating "PMH: asthma" as ruling out other conditions. This only affects the generous count. Details: [`scoring.csv`](../exp1/results/day1_consultation01/scoring.csv).

## Results

### Checks answered

| | Strict | Generous | Per consult (strict) |
|---|---|---|---|
| Transcript | 587 of 5,586 (10.5%) | 1,573 (28.2%) | 10.3 |
| AI scribe note | 564 (10.1%) | 1,447 (25.9%) | 9.9 |
| Doctor's note | 332 (5.9%) | 1,059 (19.0%) | 5.8 |

Most checks can't be answered by any version, because they need tests, severity scores or consent that a GP consult never covers.

### With and without age, sex and pregnancy

One fact can answer several checks. Age decides 4 of the 98. Sex decides up to 6 more: is a woman, pregnant or breastfeeding (3 trials), childbearing potential, and menstrual migraine. This table separates those 10 checks from the other 88 (strict).

| | Transcript | AI note | Doctor's note |
|---|---|---|---|
| Age (4 checks) | 188 | 97 | 0 |
| Sex and pregnancy (6 checks) | 73 | 137 | 62 |
| Everything else (88 checks) | 326 | 330 | 270 |
| **Total** | **587** | **564** | **332** |

### Answers lost and gained

An answer is **lost** when one version settles a check and the next one doesn't. It's **gained** the other way round.

| From → to | Answered in first | Lost | Gained |
|---|---|---|---|
| Transcript → AI note, all checks | 587 | 160 (27%) | 137 |
| Transcript → AI note, without age, sex and pregnancy | 326 | 52 (16%) | 56 |
| Transcript → doctor's note, all checks | 587 | 348 (59%) | 93 |
| Transcript → doctor's note, without age, sex and pregnancy | 326 | 120 (37%) | 64 |

Why the AI note and the transcript differ:
- **Age:** 92 of the 160 lost answers. The note usually says ID was confirmed, without the age or date of birth.
- **Sex:** 83 of the 137 gained answers rest on the patient's sex. In nearly all of them, the scribe wrote "he" or "she" where the transcript never said it.
- **Wording:** "no allergies" in the consult became "NKDA" (no known drug allergies) in the note. The screener counts that as a general no, which the strict count leaves out.
- **The screener itself:** it sometimes judges the same fact differently in two documents.

### Age and sex

| Consults where it is stated (of 57) | Transcript | AI note | Doctor's note |
|---|---|---|---|
| Age (at least one age check answered) | 50 | 25 | **0** |
| Sex ("Is a woman?" answered) | 22 | 41 | 19 |

In a real GP system, both would be in the patient record, not the note.

### Match verdicts

No version of any consult was ever a confirmed **Match**, because every trial has rules a consult can't settle. Of 285 consult–trial pairs (strict), the screener ruled out 97 from the transcript, 101 from the AI note and 84 from the doctor's note.

## Limitations

- The screener was checked against a GP's answers on 1 consult, not all 57. The same consult was used to tune its instructions.
- Each consult was run once. Between two runs of consult 1, 5 of 294 answers (1.7%) changed in ways the instructions didn't explain, so small differences may be chance.
- These are mock consults with staff playing patients, all in one country's GP style (UK).
- The scribe and the screener are the same model (Claude Opus 5.5).
- The 98 checks were split from the trials' published entry rules with AI help.
- 50 of 4,079 quotes (1.2%) didn't match the document word for word.
- One doctor's note in the source data (`day5_consultation09`) has a second patient's note stuck on the end. I left it as it is.
- Notes can also add facts. In consult 1 the doctor wrote "Nil smoking/etOH hx" after only asking "do you smoke at all?".

## What's next

- Tell the scribe to always record the patient's sex, and see what changes.
- Tell the scribe to write blanket statements ("no other medications") when the consult supports them, and count any it invents.
- A second experiment: can AI match patients to the right trial? It will be scored against expert labels from TREC Clinical Trials 2022.

## Look at the results

- [`all_consults.csv`](../exp1/results/all_consults.csv): every consult × trial × version. GitHub shows it as a table.
- `exp1/results/all_consults.html`: the summary page (download it and open it in a browser).
- `exp1/results/<consult>/report.html`: each consult's 3 versions, with every answer, its quote and its reason.
- `exp1/results/day1_consultation01/scoring.html`: screener vs GP, with every disagreement.

## Run it yourself

You need Python 3 and the [Claude Code](https://claude.com/claude-code) CLI, signed in. Every model call runs as `claude -p`.

```bash
python3 exp1/run.py --consult day1_consultation01   # one consult: 1 scribe call + 15 screener calls
```

```bash
python3 exp1/run_all.py                             # all 57 consults, about 30 minutes
```

```bash
python3 exp1/aggregate.py                           # the summary across consults
```

```bash
python3 exp1/answer_tool.py --consult day1_consultation01   # answering page for your own answer key
```

```bash
python3 exp1/score.py --consult day1_consultation01         # screener vs your answers
```

```bash
python3 exp1/make_figures.py                        # the charts in the README
```

The cache of raw model responses isn't in the repo, so a fresh run makes new calls, and a few answers may differ.

## What's in the repo

| Path | What it is |
|---|---|
| `exp1/run.py` | Everything for one consult: scribe note, screener, counts, report. The prompts are here. |
| `exp1/run_all.py` | Runs all 57 consults |
| `exp1/aggregate.py` | Adds up all consults |
| `exp1/checklists.json` | The 5 trials and their 98 checks |
| `exp1/answer_tool.py` | Page for a clinician to write the answer key |
| `exp1/score.py` | Compares the screener with the answer key |
| `exp1/make_figures.py` | Draws the README's charts from the results |
| `exp1/compare_runs.py` | History of the 5 screener instruction versions on consult 1 |
| `exp1/issues.csv` | Problems found, their causes and fixes |
| `exp1/answer_sheets/` | The GP's answer key for consult 1 |
| `exp1/results/` | All outputs, one folder per consult |
| `figures/` | The README's charts |
| `data/primock57/` | The 57 consults |
| `scripts/prepare_primock57.py` | Turns PriMock57's transcripts into readable dialogues |

## Sources

- PriMock57: Papadopoulos Korfiatis et al., 2022. https://github.com/babylonhealth/primock57 (CC BY 4.0)
- Trials: ClinicalTrials.gov (links above)
- TREC Clinical Trials 2022: https://trec.nist.gov/data/trials2022.html, as packaged by TrialGPT (Jin et al., *Nature Communications* 2024): https://github.com/ncbi-nlp/TrialGPT
