"""Appointment order for doctors, and staffing demand for management."""
import json
import math
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent.parent / "staffing.json").read_text(encoding="utf-8"))


def visit_minutes(risk):
    return 30 if risk >= 8 else 20 if risk >= 5 else 15


def order_key(record):
    """Emergencies, then highest risk, then most infectious (to clear the room)."""
    return (record["priority"] != "emergency", -record["risk"], -record["spread"], record["created"])


def schedule(records, config=CONFIG):
    """Give each patient the doctor in their department who is free soonest."""
    free = {name: [0] * d["doctors"] for name, d in config["departments"].items()}
    slots = []
    for record in sorted(records, key=order_key):
        department = record["department"]
        doctors = free[department]
        index = doctors.index(min(doctors))
        minutes = visit_minutes(record["risk"])
        slots.append({**record, "doctor": f"{department} doctor {index + 1}",
                      "wait_minutes": doctors[index], "visit_minutes": minutes})
        doctors[index] += minutes
    return slots


def demand(records, config=CONFIG):
    """Staff needed per department, treating the records as one shift's arrivals."""
    rows = []
    for name, dept in config["departments"].items():
        mine = [r for r in records if r["department"] == name]
        surgeries = len(mine) * dept["surgery_share"]
        workload = sum(visit_minutes(r["risk"]) for r in mine) + surgeries * config["surgery_minutes"]
        doctors = max(1, math.ceil(workload / config["shift_minutes"]))
        nurses = max(1, math.ceil(doctors * dept["nurses_per_doctor"]))
        gaps = (doctors - dept["doctors"], nurses - dept["nurses"])
        verdict = "Needs more" if max(gaps) > 0 else "Can spare" if min(gaps) < 0 else "Enough"
        # Standby departments are staffed for the next arrival, not the average.
        if verdict == "Can spare" and dept.get("standby"):
            verdict = "Keep on standby"
        rows.append({
            "department": name,
            "patients": len(mine),
            "serious": sum(r["risk"] >= 8 for r in mine),
            "average_risk": round(sum(r["risk"] for r in mine) / len(mine), 1) if mine else 0,
            "surgeries": round(surgeries, 1),
            "doctors": dept["doctors"], "doctors_needed": doctors,
            "nurses": dept["nurses"], "nurses_needed": nurses,
            "verdict": verdict,
        })
    order = {"Needs more": 0, "Enough": 1, "Keep on standby": 2, "Can spare": 3}
    return sorted(rows, key=lambda row: (order[row["verdict"]], -row["patients"]))
