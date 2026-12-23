# Patient Intake Agent

[![tests](https://github.com/sureshshrisu-max/patient-intake-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/sureshshrisu-max/patient-intake-agent/actions/workflows/tests.yml)

A patient describes their symptoms **before** arriving. The system picks the
department, spots emergencies, warns staff about infection risk, and gives the
doctor a head start.

> A portfolio prototype, **not a medical device**. Its rules and scores have not
> been reviewed by a clinician. Do not use it with real patients.

![Front desk](docs/front-desk.png)

## The problem

Patients often queue for the wrong department, come back for tests that could
have been done first, and sit in a shared waiting room with something catchable.
Sensitive history often goes unsaid in front of family.

## What it does

| Screen | What it offers |
|---|---|
| Patient | Follow-up questions, a suggested department, private optional history |
| Front desk | Queue order, risk (1-10) and spread (0-10) ratings, precautions. No health details |
| Doctor | Symptoms, private history, conditions to rule out, tests to approve ahead of the visit |
| Management | Demand per department against doctors and nurses available |

![Doctor view](docs/doctor.png)

![Staffing](docs/management.png)

## How it works

```mermaid
flowchart LR
    A[Patient's words] --> B[Written rules]
    A -. optional .-> C[Local model via Ollama]
    B --> D[Symptoms]
    C -. can only add .-> D
    D --> E[Emergency and infection rules]
    E --> F[Department, risk, spread]
    F --> G[Front desk queue]
    F --> H[Doctor view]
    P[Private history] --> H
    F --> M[Staffing demand]
```

## Design decisions

- **Rules decide safety.** Emergencies and infection alerts are written rules. A
  language model may add a symptom but can never remove one.
- **Over-triage on doubt.** "Not sure" counts as yes to a warning question.
- **Private means private.** Lifestyle and sexual health answers reach only the
  doctor view and never change what the front desk sees. Tests check this.
- **No diagnosis to patients.** They are told where to go, not what they might have.
- **Under 18s** are not asked the private questions.
- **Emergency is never "spare staff"**, however quiet the day looks.

## Try it

On Windows, double-click `start.bat` (needs Python). It installs what is missing,
starts the app and opens it with made-up patients. Or run it by hand:

```powershell
pip install -r requirements.txt
```

```powershell
$env:DEMO_MODE = "1"; python -m uvicorn app:app --port 8100
```

Open http://localhost:8100/staff?sample=1 to start with made-up patients. In demo
mode no keys are needed and each browser sees only its own entries, for up to an
hour. Without `DEMO_MODE`, the doctor view needs the key printed at startup (or
`DOCTOR_KEY`), and the staff screens are limited to this computer unless
`STAFF_KEY` is set.

## Guideline brief (retrieval)

In the doctor view, "Guideline brief" searches MedlinePlus and NIDCR text and writes
points that each quote their source. A point whose quote is not in the cited
passage is removed. That proves the quote exists, not that it supports the point.

```powershell
python ingest.py
```

Then choose who writes it: `BRIEF_LLM=ollama`, `BRIEF_LLM=gemini` (with
`GEMINI_API_KEY`), or neither, which lists the matching passages. Search is BM25
keyword ranking; check it with `python evaluate_rag.py`.

Gemini is sent age, symptoms, duration and public passages: never the name, the
patient's own words or private history. In demo mode only the made-up sample
patients reach it. On its free tier Google may use what is sent.

Condition summaries are courtesy of MedlinePlus from the National Library of
Medicine; the dental pages are from NIDCR. Use here does not imply their
endorsement. These are patient-information summaries, not clinical guidelines.

## Hindi and Hinglish, offline

With [Ollama](https://ollama.com), patient text never leaves the computer:

```powershell
$env:INTAKE_LLM = "ollama"
```

Default model: `eriktonon/deepseek-v4.1-flash-1017:9b` (a community upload; set
`OLLAMA_MODEL` to change it).

| Phrases | Rules alone | Rules + model |
|---|---|---|
| 14 phrases not used for tuning | 1 of 15 symptoms | 13 of 15, with 2 phrases given a wrong extra symptom |

Reproduce with `python evaluate_llm.py phrases_holdout.json`. The set is small and
written by the author, so treat it as a smoke test, not a measure of accuracy.
Follow-up questions are still in English. A hosted Claude option also exists
(`INTAKE_LLM=claude`), which sends the text to the Claude API.

## Tests

```powershell
python -m unittest discover -s tests
```

```powershell
python evaluate.py
```

The routing cases in `tests/cases.json` were written alongside the rules, so a
full score shows the rules behave as intended, nothing more.

## Deploy

The repository has a `Dockerfile` and a `render.yaml` blueprint that start it in
demo mode. Triage runs on the written rules. The made-up patients show briefs
written in advance by a local model; with a `GEMINI_API_KEY`, Gemini writes them
live.

## Before real use

Clinician review of every rule and score, individual staff logins, HTTPS,
encrypted storage, an access log, consent wording, and data protection
compliance. Records are currently held in memory, and staffing figures in
`staffing.json` are made up.

## Code

| Path | Purpose |
|---|---|
| `intake/rules.py` | Symptoms, emergencies, infection alerts, routing |
| `intake/engine.py` | Question flow and the three views |
| `intake/private.py` | Private questions, conditions to consider |
| `intake/ratings.py` | Risk and spread scores |
| `intake/planning.py` | Queue order and staffing demand |
| `intake/llm.py` | Optional Ollama or Claude extraction |
| `intake/retrieval.py`, `intake/brief.py` | Passage search and the cited brief |
| `ingest.py`, `make_samples.py` | Rebuild the guideline text and the demo briefs |
| `app.py` | API, access control, demo mode |
