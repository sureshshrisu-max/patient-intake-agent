"""The intake conversation: decides what to ask next and builds the results."""
import uuid
from datetime import datetime, timezone

from . import llm, private, ratings, rules

# id: (question, kind, applies-when, symptom added on "yes")
# Order matters: emergency questions come first.
QUESTIONS = [
    ("swelling", "Is your face or jaw swollen?", "yesno", {"tooth", "gum"}, "face_swelling"),
    ("swallow", "Is it hard to swallow or open your mouth?", "yesno", {"face_swelling"}, "swallowing"),
    ("breathless", "Are you finding it hard to breathe?", "yesno", {"chest_pain", "cough", "face_swelling"}, "breathless"),
    ("sweating", "Are you sweating heavily or feeling sick along with the chest pain?", "yesno", {"chest_pain"}, "sweating"),
    ("spread", "Does the pain spread to your arm, jaw or back?", "yesno", {"chest_pain"}, "cardiac_spread"),
    ("worst", "Did the headache start suddenly, and is it the worst you have ever had?", "yesno", {"headache"}, "worst_headache"),
    ("severity", "How bad is it, from 0 (nothing) to 10 (worst possible)?", "number", None, None),
    ("days", "How many days have you had this problem?", "number", None, None),
    ("cough_days", "How many days have you had the cough?", "number", {"cough"}, None),
    ("blood", "Have you coughed up any blood?", "yesno", {"cough"}, "blood_sputum"),
    ("fever", "Have you had a fever?", "yesno", {"cough", "rash", "tooth", "face_swelling"}, "fever"),
    ("night", "Have you been sweating a lot at night?", "yesno", {"cough"}, "night_sweats"),
    ("weight", "Have you lost weight without trying?", "yesno", {"cough"}, "weight_loss"),
    ("contact", "Has anyone close to you had TB?", "yesno", {"cough"}, "tb_contact"),
]
LIMITS = {"severity": 10, "days": 36500, "cough_days": 36500}


class Session:
    def __init__(self, name, age, complaint, use_llm=True):
        self.id = uuid.uuid4().hex
        self.created = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.name, self.age, self.complaint = name, age, complaint
        # The language model may add symptoms but can never remove one.
        self.present = rules.detect(complaint) | (llm.extract(complaint) if use_llm else set())
        self.answers = {}
        self.is_sample = False  # made up by the app, so safe to send to a hosted model
        self.approved_tests = []
        self.private = {}
        self.private_submitted = False
        self.talk_in_private = False

    def needs_private(self):
        return self.done and not self.emergencies() and self.age >= private.TEEN_AGE and not self.private_submitted

    def private_questions(self):
        # Under 18s are only offered a private word with the doctor.
        if self.age < private.ADULT_AGE:
            return []
        return [{"id": q, "text": text, "options": options} for q, (text, options) in private.QUESTIONS.items()]

    def submit_private(self, answers, talk_in_private):
        if not self.needs_private():
            raise ValueError("Private questions are not open.")
        if answers and self.age < private.ADULT_AGE:
            raise ValueError("Private questions are for adults only.")
        private.validate(answers)
        self.private, self.talk_in_private, self.private_submitted = dict(answers), talk_in_private, True

    def emergencies(self):
        return rules.emergencies(self.present, self.answers.get("severity"), self.age)

    def next_question(self):
        if self.emergencies():
            return None
        for qid, text, kind, when, symptom in QUESTIONS:
            if qid in self.answers or (when and not when & self.present):
                continue
            if symptom and symptom in self.present:
                continue  # the patient already told us
            return {"id": qid, "text": text, "kind": kind}
        return None

    def answer(self, qid, value):
        question = self.next_question()
        if not question or question["id"] != qid:
            raise ValueError("That is not the current question.")
        if question["kind"] == "number":
            number = int(value)
            if not 0 <= number <= LIMITS[qid]:
                raise ValueError(f"Enter a number from 0 to {LIMITS[qid]}.")
            self.answers[qid] = number
            return
        if value not in ("yes", "no", "unsure"):
            raise ValueError("Answer yes, no or unsure.")
        self.answers[qid] = value
        symptom = next(q[4] for q in QUESTIONS if q[0] == qid)
        # "Not sure" counts as yes: better to over-triage than to miss it.
        if value != "no":
            self.present.add(symptom)

    @property
    def done(self):
        return self.next_question() is None

    def patient_result(self):
        """What the patient sees. No diagnoses and no infection names."""
        if self.emergencies():
            message = "Please do not wait for an appointment. Go to the emergency department now or call your local emergency number."
            if "self_harm" in self.present:
                message += " You are not alone. If you can, stay with someone you trust. In India you can call Tele-MANAS on 14416."
            return {"emergency": True, "department": "Emergency", "message": message}
        department, _ = rules.route(self.present, self.age)
        message = f"We suggest the {department} department. The doctor will receive a summary of what you told us."
        if self.present & {"cough", "blood_sputum"} or {"fever", "rash"} <= self.present:
            message += " Please wear a mask and tell the front desk when you arrive."
        message += " If you have chest pain, trouble breathing, weakness on one side or sudden loss of sight, do not wait: go to emergency."
        return {"emergency": False, "department": department, "message": message}

    def front_desk_record(self):
        """What the front desk sees: where to send people, never why they came."""
        record = self.doctor_record()
        return {
            "name": record["name"], "age": record["age"], "created": record["created"],
            "risk": record["risk"], "spread": record["spread"],
            "department": record["department"], "priority": record["priority"], "complete": record["complete"],
            "precautions": [action for flag in record["flags"] for action in flag["actions"]],
        }

    def doctor_record(self):
        emergency = self.emergencies()
        department, also = rules.route(self.present, self.age)
        flags = rules.infection_flags(self.present, self.answers.get("cough_days"))
        internal = {"cardiac_spread": "Pain spreading to arm, jaw or back", "sweating": "Sweating or nausea with pain",
                    "worst_headache": "Sudden, worst-ever headache", "tb_contact": "Contact with a TB patient"}
        considerations = private.considerations(
            self.present, self.private, self.age, self.answers.get("days"), self.answers.get("cough_days"))
        urgent = {"face_swelling", "fever"} <= self.present
        unsure = [text for qid, text, *_ in QUESTIONS if self.answers.get(qid) == "unsure"]
        return {
            "id": self.id,
            "created": self.created,
            "name": self.name,
            "age": self.age,
            "complaint": self.complaint,
            "department": "Emergency" if emergency else department,
            "also_consider": [] if emergency else also,
            "risk": ratings.risk(self.present, self.answers.get("severity"), self.age, bool(emergency)),
            "spread": ratings.spread(self.present, flags),
            "priority": "emergency" if emergency else "infection" if flags else "urgent" if urgent else "routine",
            "considerations": considerations,
            "private_history": private.history(self.private),
            "talk_in_private": self.talk_in_private,
            "emergency_reasons": emergency,
            "flags": flags,
            "symptoms": sorted(internal.get(c) or rules.label(c) for c in self.present),
            "days": self.answers.get("days"),
            "severity": self.answers.get("severity"),
            "unsure": unsure,
            "suggested_tests": rules.suggested_tests(self.present, flags),
            "approved_tests": self.approved_tests,
            "complete": self.done,
        }
