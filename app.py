"""FastAPI server: patient intake chat and staff dashboard.

Records live in memory and are lost on restart.
"""
import functools
import os
import secrets
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from intake import brief, demo, llm, planning, sample
from intake.engine import Session

app = FastAPI(title="Patient intake agent (demo)")
STATIC = Path(__file__).parent / "static"
SESSIONS: dict[str, Session] = {}
llm.warm_up()
# Public demo: no keys, and each browser sees only what it entered itself.
DEMO_MODE = os.getenv("DEMO_MODE") == "1"
DEMO_LIMIT, DEMO_SECONDS = 500, 3600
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


def visitor(request: Request) -> str:
    """In demo mode, the browser's private space. Otherwise everyone shares one."""
    return request.state.visitor if DEMO_MODE else ""


@app.middleware("http")
async def give_visitor_cookie(request: Request, call_next):
    known = request.cookies.get("visitor", "")
    request.state.visitor = known or secrets.token_urlsafe(16)
    response = await call_next(request)
    if DEMO_MODE and not known:
        https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
        response.set_cookie("visitor", request.state.visitor, max_age=DEMO_SECONDS,
                            httponly=True, samesite="lax", secure=https)
    return response


def store(s: Session, owner: str):
    s.owner, s.stored = owner, time.monotonic()
    if DEMO_MODE:  # a public server must not grow without limit
        for key, old in list(SESSIONS.items()):
            if s.stored - old.stored > DEMO_SECONDS or len(SESSIONS) >= DEMO_LIMIT:
                del SESSIONS[key]
    SESSIONS[s.id] = s


def mine(owner: str):
    return [s for s in list(SESSIONS.values()) if s.owner == owner]


def staff_only(request: Request, x_staff_key: str = Header(default="")):
    """With STAFF_KEY set, require it. Without it, allow this computer only."""
    if DEMO_MODE:
        return
    key = os.getenv("STAFF_KEY")
    if key:
        if not secrets.compare_digest(x_staff_key.encode(), key.encode()):
            raise HTTPException(401, "Staff key required")
    elif request.client.host not in ("127.0.0.1", "::1", "testclient") or "x-forwarded-for" in request.headers:
        raise HTTPException(403, "Set STAFF_KEY to open the dashboard from another device")


def doctor_only(x_doctor_key: str = Header(default="")):
    if not DEMO_MODE and not secrets.compare_digest(x_doctor_key.encode(), DOCTOR_KEY.encode()):
        raise HTTPException(401, "Doctor key required")


def session(session_id: str, owner: str) -> Session:
    found = SESSIONS.get(session_id)
    if not found or found.owner != owner:
        raise HTTPException(404, "Unknown session")
    return found


def state(s: Session):
    question = s.next_question()
    private = {"questions": s.private_questions()} if s.needs_private() else None
    result = None if question or private else s.patient_result()
    return {"id": s.id, "question": question, "private": private, "result": result}


@app.post("/api/intake")
def start(body: Start, owner: str = Depends(visitor)):
    s = Session(body.name.strip(), body.age, body.complaint.strip())
    store(s, owner)
    return state(s)


@app.post("/api/intake/{session_id}/answer")
def answer(session_id: str, body: Answer, owner: str = Depends(visitor)):
    s = session(session_id, owner)
    try:
        s.answer(body.question_id, body.value)
    except ValueError as error:
        raise HTTPException(400, str(error))
    return state(s)


@app.post("/api/intake/{session_id}/private")
def private_answers(session_id: str, body: Private, owner: str = Depends(visitor)):
    s = session(session_id, owner)
    try:
        s.submit_private(body.answers, body.talk_in_private)
    except ValueError as error:
        raise HTTPException(400, str(error))
    return state(s)


@app.get("/api/staff/patients", dependencies=[Depends(staff_only)])
def front_desk_patients(owner: str = Depends(visitor)):
    return planning.schedule(s.front_desk_record() for s in mine(owner))


@app.get("/api/doctor/patients", dependencies=[Depends(doctor_only)])
def doctor_patients(owner: str = Depends(visitor)):
    return planning.schedule(s.doctor_record() for s in mine(owner))


@functools.lru_cache(maxsize=1)
def sample_demand():
    return planning.demand(sample.records())


@app.get("/api/management", dependencies=[Depends(staff_only)])
def management(made_up: bool = Query(False, alias="demo"), owner: str = Depends(visitor)):
    """Counts per department only: no names and no health details."""
    if made_up:
        return sample_demand()
    return planning.demand([s.doctor_record() for s in mine(owner)])


@app.get("/api/config")
def config():
    return {"demo": DEMO_MODE}


@app.post("/api/demo/patients")
def add_sample_patients(owner: str = Depends(visitor)):
    if not DEMO_MODE:
        raise HTTPException(404, "Only available in the demo")
    if not mine(owner):
        for s in demo.patients():
            store(s, owner)
    return {"patients": len(mine(owner))}


@app.post("/api/doctor/patients/{session_id}/tests", dependencies=[Depends(doctor_only)])
def approve_tests(session_id: str, body: Approval, owner: str = Depends(visitor)):
    s = session(session_id, owner)
    suggested = s.doctor_record()["suggested_tests"]
    if any(test not in suggested for test in body.tests):
        raise HTTPException(400, "Only suggested tests can be approved here")
    s.approved_tests = body.tests
    return s.doctor_record()


@app.post("/api/doctor/patients/{session_id}/brief", dependencies=[Depends(doctor_only)])
def patient_brief(session_id: str, owner: str = Depends(visitor)):
    s = session(session_id, owner)
    # In the public demo, anything a visitor typed stays away from hosted models.
    return brief.make(s, allow_hosted=s.is_sample or not DEMO_MODE)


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


@app.get("/nav.js")
def nav_script():
    return FileResponse(STATIC / "nav.js", media_type="text/javascript")
