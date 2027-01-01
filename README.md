# Can an AI scribe's note help find patients for clinical trials?

**Partly. It answered almost as many trial questions as the full conversation, but lost the patient's age half the time. It can rule patients out, but not in.**

The whole project in two minutes, with sound:



https://github.com/user-attachments/assets/eb7ec038-15a2-407a-81d7-c3483b2c9558



I took 57 mock GP (family doctor) consults and asked the same 98 clinical trial questions of three versions of each one: the full conversation, an AI scribe's note, and the note the doctor wrote.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/answered-dark.svg">
  <img alt="Trial questions each version could answer. Full conversation 587, AI scribe's note 564, doctor's own note 332." src="figures/answered-light.svg" width="100%">
</picture>

<sub>"Answered" means a clear yes or no.</sub>

*By Arjun Srikanth, GP registrar (family medicine trainee) and mathematician. Built with Claude Code.*

## Why I did this

Clinical trials struggle to find patients. Much of what decides whether someone fits a trial comes up in an ordinary GP visit: their age, whether they smoke, what they take, what they've had before.

But whoever is looking for patients usually sees only what got written down. I wanted to know what goes missing on the way, and whether AI scribes change that.

## How it worked

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/method-dark.svg">
  <img alt="57 GP consults, times 3 versions of each, times 98 trial questions, equals 16,758 answers." src="figures/method-light.svg" width="100%">
</picture>

1. **An AI scribe wrote a note** from each conversation. It was told to record only what was said, and it was never told about trials.
2. **An AI screener read each version** and answered every question, such as "Aged 18 to 75?" or "Currently uses tobacco?". Every yes or no needed a quote to back it up.
3. **I counted the clear answers.** Most questions can't be settled in any GP visit, because they need things like blood tests or signed consent. Even the full conversation answered only about 1 in 10.

The questions come from five real trials: [asthma](https://clinicaltrials.gov/study/NCT06216535), [eczema](https://clinicaltrials.gov/study/NCT06453512), [migraine](https://clinicaltrials.gov/study/NCT06972056), [urine infection](https://clinicaltrials.gov/study/NCT07118748) and [cough or cold](https://clinicaltrials.gov/study/NCT07330856).

## What I found

### 1. The AI note answered as many medical questions as the conversation

Leave out age, sex and pregnancy, and the AI note answered 330 questions against the conversation's 326. The doctor's note answered 270.

**Most of what the doctor's note was missing was the basics.** Age, sex and pregnancy explain 199 of the 255 questions between it and the conversation.

### 2. Age was the biggest loss, and the easiest to fix

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/age-dark.svg">
  <img alt="Consults where the patient's age can be found. Full conversation 50 of 57, AI scribe's note 25 of 57, doctor's own note 0 of 57." src="figures/age-light.svg" width="100%">
</picture>

<sub>Each dot is one consult.</sub>

Four of the five trials have an age limit. In 24 of the 25 consults where the AI note lost the age, it said the patient's ID was confirmed but didn't write down the age or date of birth.

### 3. The AI wrote down the patient's sex when nobody had said it

In 22 consults, the AI note gave the patient's sex, usually as "he" or "she", although nobody said it in words. It was probably going by the name or other clues. It never contradicted the other versions, but it was still a guess written as a fact.

### 4. These notes can rule patients out, but not in

No version of any consult confirmed a full match, because every trial has rules a GP visit can't settle. Out of 285 patient and trial pairs, the conversation ruled out 97, the AI note 101 and the doctor's note 84.

## One patient, three versions

A patient with a swollen elbow ([conversation](exp1/results/day2_consultation02/v1_transcript.txt), [AI note](exp1/results/day2_consultation02/v2_ai_note.txt), [doctor's note](exp1/results/day2_consultation02/v3_doctor_note.txt)):

| | Said in the consult | AI scribe's note | Doctor's own note |
|---|---|---|---|
| **Medicines** | "Are you on any medication on a regular basis?" "Uh, no." | ✅ "Nil regular" | ✅ "not on any medication" |
| **Eczema** | "Do you suffer from eczema at all?" "No." | ✅ "no hx of eczema" | ❌ Only "PMHx: nil of note" |
| **Age** | "I'm uh, fifty three." | ❌ "ID confirmed (name and DOB)" | ❌ Not mentioned |

## What I'd take from this if I were building an AI scribe

- **Write the value, not just the check.** "ID confirmed" helps nobody later. "Age 53" does.
- **Take age and sex from the patient record.** The record already has them, so the note doesn't need to guess.
- **Keep the specific "no".** "No headaches" can answer a trial question. "Past history: nil" often can't.
- **Test notes on what they'll be used for.** A note can read well and still miss what the next person needs.

## How far you can trust it

**I checked the AI screener against my own judgement.** I answered all 294 questions for one consult before seeing its answers. Comparing clear yeses and nos, we agreed on 92% to 95%, depending on the version. I then went back over the disagreements and corrected 16 of my own answers, such as missing a "Good morning sir". That took agreement to 97% to 99%.

**What to keep in mind:**
- These are mock consults in one country's style, with staff playing the patients.
- I checked one consult by hand, not all 57. It's also the one I used to tune the screener.
- The same AI model wrote the notes and screened them.
- Each consult was run once, so small gaps like 330 against 326 could be chance.

## Look closer

- [Full method and results](docs/METHODS.md), including how to run it yourself
- [Every result in one table](exp1/results/all_consults.csv)
- [My answers against the AI's, question by question](exp1/results/day1_consultation01/scoring.csv)
- [Problems I found along the way, and what I did about them](exp1/issues.csv)

<sub>Consults: [PriMock57](https://github.com/babylonhealth/primock57), Babylon Health, CC BY 4.0. AI model: Claude Opus 5.5.</sub>
