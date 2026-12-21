"""FastAPI server: patient intake chat and staff dashboard.

Records live in memory and are lost on restart.
"""
import os
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from intake import llm, planning, sample
from intake.engine import Session

app = FastAPI(title="Patient intake agent (demo)")
STATIC = Path(__file__).parent / "static"
SESSIONS: dict[str, Session] = {}
llm.warm_up()
# The doctor view always needs a key, even on this computer.
DOCTOR_KEY = os.getenv("DOCTOR_KEY") or secrets.token_hex(4)
if not os.getenv("DOCTOR_KEY"):
    print(f"Doctor key for this run: {DOCTOR_KEY}")


class Start(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    age: int = Field(ge=0, le=120)
    complaint: str = Field(min_length=3, max_length=2000)


class Answer(BaseModel):
    question_id: str
    value: str = Field(max_length=10)


class Private(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)
    talk_in_private: bool = False


class Approval(BaseModel):
    tests: list[str]


def staff_only(request: Request, x_staff_key: str = Header(default="")):
    """With STAFF_KEY set, require it. Without it, allow this computer only."""
    key = os.getenv("STAFF_KEY")
    if key:
        if not secrets.compare_digest(x_staff_key.encode(), key.encode()):
            raise HTTPException(401, "Staff key required")
    elif request.client.host not in ("127.0.0.1", "::1", "testclient"):
        raise HTTPException(403, "Set STAFF_KEY to open the dashboard from another device")


def doctor_only(x_doctor_key: str = Header(default="")):
    if not secrets.compare_digest(x_doctor_key.encode(), DOCTOR_KEY.encode()):
        raise HTTPException(401, "Doctor key required")


def session(session_id: str) -> Session:
    if session_id not in SESSIONS:
        raise HTTPException(404, "Unknown session")
    return SESSIONS[session_id]


def state(s: Session):
    question = s.next_question()
    private = {"questions": s.private_questions()} if s.needs_private() else None
    result = None if question or private else s.patient_result()
    return {"id": s.id, "question": question, "private": private, "result": result}


@app.post("/api/intake")
def start(body: Start):
    s = Session(body.name.strip(), body.age, body.complaint.strip())
    SESSIONS[s.id] = s
    return state(s)


@app.post("/api/intake/{session_id}/answer")
def answer(session_id: str, body: Answer):
    s = session(session_id)
    try:
        s.answer(body.question_id, body.value)
    except ValueError as error:
        raise HTTPException(400, str(error))
    return state(s)


@app.post("/api/intake/{session_id}/private")
def private_answers(session_id: str, body: Private):
    s = session(session_id)
    try:
        s.submit_private(body.answers, body.talk_in_private)
    except ValueError as error:
        raise HTTPException(400, str(error))
    return state(s)


@app.get("/api/staff/patients", dependencies=[Depends(staff_only)])
def front_desk_patients():
    return planning.schedule(s.front_desk_record() for s in SESSIONS.values())


@app.get("/api/doctor/patients", dependencies=[Depends(doctor_only)])
def doctor_patients():
    return planning.schedule(s.doctor_record() for s in SESSIONS.values())


@app.get("/api/management", dependencies=[Depends(staff_only)])
def management(demo: bool = False):
    """Counts per department only: no names and no health details."""
    records = sample.records() if demo else [s.doctor_record() for s in SESSIONS.values()]
    return planning.demand(records)


@app.post("/api/doctor/patients/{session_id}/tests", dependencies=[Depends(doctor_only)])
def approve_tests(session_id: str, body: Approval):
    s = session(session_id)
    suggested = s.doctor_record()["suggested_tests"]
    if any(test not in suggested for test in body.tests):
        raise HTTPException(400, "Only suggested tests can be approved here")
    s.approved_tests = body.tests
    return s.doctor_record()


@app.get("/")
def patient_page():
    return FileResponse(STATIC / "patient.html")


@app.get("/staff")
def staff_page():
    return FileResponse(STATIC / "staff.html")


@app.get("/doctor")
def doctor_page():
    return FileResponse(STATIC / "doctor.html")


@app.get("/management")
def management_page():
    return FileResponse(STATIC / "management.html")
