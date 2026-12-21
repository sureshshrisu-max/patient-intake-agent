"""Run the made-up cases and report routing accuracy and missed red flags."""
import json
from pathlib import Path

from intake.engine import Session

CASES = json.loads((Path(__file__).parent / "tests" / "cases.json").read_text(encoding="utf-8"))
DEFAULTS = {"yesno": "no", "number": 3}


def run(case):
    session = Session("Test", case["age"], case["complaint"])
    while question := session.next_question():
        value = case.get("answers", {}).get(question["id"], DEFAULTS[question["kind"]])
        session.answer(question["id"], value)
    return session.doctor_record()


def evaluate(cases=CASES):
    wrong, missed, false_alarms = [], [], []
    for case in cases:
        record = run(case)
        flags = " ".join(f["name"] for f in record["flags"])
        if record["department"] != case["department"]:
            wrong.append((case["complaint"], case["department"], record["department"]))
            if case["department"] == "Emergency":
                missed.append(case["complaint"])
        if case.get("flag") and case["flag"] not in flags:
            missed.append(case["complaint"])
        if "flag" in case and case["flag"] is None and flags:
            false_alarms.append(case["complaint"])
    return wrong, missed, false_alarms


if __name__ == "__main__":
    wrong, missed, false_alarms = evaluate()
    print(f"Routing: {len(CASES) - len(wrong)}/{len(CASES)} correct")
    print(f"Missed red flags: {len(missed)}  False infection alarms: {len(false_alarms)}")
    for complaint, expected, got in wrong:
        print(f"  WRONG  {complaint!r}: expected {expected}, got {got}")
    for complaint in missed:
        print(f"  MISSED {complaint!r}")
