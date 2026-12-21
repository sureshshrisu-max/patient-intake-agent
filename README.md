# Patient intake agent (demo)

A patient describes their symptoms before the visit. The app asks follow-up
questions, suggests a department and gives staff a summary with infection
alerts and tests a doctor can approve ahead of time.

**Not for real patients.** The rules are unreviewed demo rules, records are held
in memory, and there is no user login.

## Run

```powershell
pip install -r requirements.txt
```

```powershell
python -m uvicorn app:app --port 8100
```

- Patient page: http://localhost:8100/
- Front desk: http://localhost:8100/staff (this computer only, unless `STAFF_KEY` is set). Name, department, priority and precautions only.
- Doctor view: http://localhost:8100/doctor. Needs the key printed when the server starts, or set `DOCTOR_KEY`.

- Management: http://localhost:8100/management (same access as the front desk). Department counts only.

## Ratings, scheduling and staffing

- **Risk** 1 to 10 (10 = may die now). **Spread** 0 to 10 (0 = not catchable, as with cancer).
  Both use symptoms only, never private history.
- Patients are ordered by emergency, risk, then spread, and given the doctor free soonest.
- Staffing compares one shift's workload with `staffing.json`. Its staff numbers
  and surgery rates are made up.

## Private history

Adults are asked optional questions on tobacco, alcohol, drugs, sexual health,
pregnancy and long-term conditions. Only the doctor view shows them. Ages 14 to 17
can only ask for a private word. Before real use this needs consent wording,
individual doctor logins, HTTPS, encrypted storage and an access log.

## Check

```powershell
python -m unittest discover -s tests
```

```powershell
python evaluate.py
```

The cases in `tests/cases.json` were written alongside the rules, so a perfect
score only shows the rules do what was intended. It says nothing about accuracy
on real patients.

## Optional: a language model

Without one, only the phrases in `intake/rules.py` are understood. A model also
reads the first description and can add symptoms (never remove them).

Local, free and private, using [Ollama](https://ollama.com):

```powershell
$env:INTAKE_LLM = "ollama"
```

The default model is `eriktonon/deepseek-v4.1-flash-1017:9b`, a community upload; change it with `OLLAMA_MODEL`. Check it
on unseen wording, including Hindi and Hinglish, with `python evaluate_llm.py`.

Hosted: `INTAKE_LLM=claude` with `pip install anthropic` and `ant auth login` or
`ANTHROPIC_API_KEY`. This sends the patient's text to the Claude API.

## Layout

| File | Purpose |
|---|---|
| `intake/rules.py` | Symptoms, emergency and infection rules, routing |
| `intake/private.py` | Private questions, conditions for the doctor to consider |
| `intake/engine.py` | Question flow, patient result, staff summary |
| `intake/llm.py` | Optional symptom extraction with Ollama or Claude |
| `app.py` | API and pages |
