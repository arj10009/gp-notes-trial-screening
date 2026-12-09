# Can a clinical-trial screener find what it needs in a GP's records?

Clinical trials struggle to find patients. Much of what decides whether someone qualifies is said out loud in a GP (family doctor) consult: age, smoking, medications, past illnesses. But whoever screens patients for a trial, whether a research nurse or an AI, usually only sees what was written down.

This project measures how much of that survives, from **the conversation**, to **an AI scribe's note**, to **the doctor's own note**.

**Headline result.** Across 57 mock GP consults and 5 real trials:
- The AI scribe note kept almost as many trial-relevant facts as the full transcript: **564 vs 587**.
- The doctors' own notes kept about half: **332**.
- The biggest single loss was the patient's **age**. It was said in 49 of 57 consults, kept in 25 AI notes, and kept in 0 doctor's notes.

*By Arjun Srikanth, GP registrar. Built with Claude Code; all model calls use Claude Opus 5.5.*

---

## How it works

```
57 GP consults ──► 3 versions of each ──► AI screener ──► 98 yes/no checks from 5 real trials
                   1. transcript                          × 3 versions × 57 consults
                   2. AI scribe note                      = 16,758 answers
                   3. doctor's own note
```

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

The screener's instructions went through 5 versions on consult 1, and version 4 was kept. Problems found along the way are logged in [`exp1/issues.csv`](exp1/issues.csv).

## Can the screener be trusted?

A GP (the author) answered all 294 checks for consult 1 himself, one version at a time, without seeing the screener's answers.

| | Transcript | AI note | Doctor's note |
|---|---|---|---|
| Screener agrees with the GP (strict) | 96 of 98 (98%) | 97 of 98 (99%) | 95 of 98 (97%) |

There were 6 disagreements out of 294:
- **3 screener mistakes.** For example, it didn't rule out menstrual migraine for a man.
- **3 judgement calls.** Does lower abdominal pain count as a bladder-infection symptom?

Agreement on all four answers exactly is lower (50–64%). That's because the GP used "General no" more loosely than the screener's rules allow, treating "PMH: asthma" as ruling out other conditions. This only affects the generous count. Details: [`scoring.csv`](exp1/results/day1_consultation01/scoring.csv).

## Results: 57 consults

### 1. Checks answered

| | Strict | Generous | Per consult (strict) |
|---|---|---|---|
| Transcript | 587 of 5,586 (10.5%) | 1,573 (28.2%) | 10.3 |
| AI scribe note | 564 (10.1%) | 1,447 (25.9%) | 9.9 |
| Doctor's note | 332 (5.9%) | 1,059 (19.0%) | 5.8 |

Most checks can't be answered by any version, because they need tests, severity scores or consent that a GP consult never covers.

### 2. Facts lost and gained

A fact is **lost** when one version answers a check and the next one doesn't. It's **gained** the other way round.

| From → to | Answered in first | Lost | Gained |
|---|---|---|---|
| Transcript → AI note | 587 | 160 (27%) | 137 |
| Transcript → doctor's note | 587 | 348 (59%) | 93 |
| AI note → doctor's note | 564 | 305 (54%) | 73 |

### 3. Age and sex

| Consults where it is stated (of 57) | Transcript | AI note | Doctor's note |
|---|---|---|---|
| Age | 49 | 25 | **0** |
| Sex | 22 | 41 | 19 |

- **Age** is said in most consults ("I'm 31") but rarely written down, and 4 of the 5 trials have an age limit.
- **Sex** is stated *more* often in the AI note than in the transcript. The scribe writes "He reports…" even when nobody said he or she out loud; it seems to go by the patient's name. It never contradicted another version.

### 4. Match verdicts

No version of any consult was ever a confirmed **Match**, because every trial has rules that a consult can't settle. The useful signal is ruling patients **out**. Of 285 consult–trial pairs (strict), the screener ruled out:
- 97 from the transcript
- 101 from the AI note
- 84 from the doctor's note

## What it means

- **An AI scribe note is almost as good a source for trial screening as the full transcript,** and much better than the doctor's own note (564 vs 332 facts).
- **Doctors' notes are short.** They keep the clinical story and leave out background that trials need, most of all age.
- **Notes can also add facts.** In consult 1 the doctor wrote "nil smoking history" after only asking "do you smoke at all?".
- **Age and sex matter less in practice.** In a real GP system they sit in the patient record, not the note.

## Limitations

- The screener was checked against a GP's answers on 1 consult (294 answers), not all 57.
- Each consult was run once. Repeating consult 1 changed 1.7% of answers.
- The consults are mock consults with staff playing patients, all in one country's GP style (UK).
- The scribe and the screener are the same model (Claude Opus 5.5).
- The 98 checks were split from the trials' published entry rules with AI help.
- 50 of 4,079 quotes (1.2%) didn't match the document word for word.

## What's next

- **Stage 2:** tell the scribe to always record the patient's sex, and see what changes.
- **Stage 3:** tell the scribe to write blanket statements ("no other medications") when the consult supports them, and count any it invents.
- **Experiment 2:** can AI match patients to the right trial? It will be scored against expert labels from TREC Clinical Trials 2022.

## Look at the results yourself

- [`exp1/results/all_consults.csv`](exp1/results/all_consults.csv): every consult × trial × version. GitHub shows it as a table.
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
| `exp1/compare_runs.py` | History of the 5 screener instruction versions on consult 1 |
| `exp1/issues.csv` | Problems found, their causes and fixes |
| `exp1/answer_sheets/` | The GP's answer key for consult 1 |
| `exp1/results/` | All outputs, one folder per consult |
| `data/primock57/` | The 57 consults |
| `scripts/prepare_primock57.py` | Turns PriMock57's transcripts into readable dialogues |

## Sources

- PriMock57: Papadopoulos Korfiatis et al., 2022. https://github.com/babylonhealth/primock57 (CC BY 4.0)
- Trials: ClinicalTrials.gov (links above)
- TREC Clinical Trials 2022: https://trec.nist.gov/data/trials2022.html, as packaged by TrialGPT (Jin et al., *Nature Communications* 2024): https://github.com/ncbi-nlp/TrialGPT
