"""Risk and spread ratings, built from symptoms only.

Private history is deliberately not used: these numbers appear at the front desk.
DEMO SCORES: a clinician must review them before any real patient use.
"""
# How likely this is to be dangerous soon: 10 = may die now, 1 = trivial.
RISK = {
    "heart_attack": 10, "stroke_signs": 10, "self_harm": 10,
    "unconscious": 8, "heavy_bleeding": 9, "vision_loss": 8, "chest_pain": 7,
    "blood_sputum": 7, "swallowing": 6, "breathless": 6, "face_swelling": 5,
    "palpitations": 5, "numbness": 4, "mouth_ulcer": 4, "weight_loss": 4,
    "fever": 3, "stomach": 3, "dizziness": 3, "cough": 3, "urinary": 3,
    "thirst": 3, "eye_problem": 3, "headache": 2, "rash": 2, "joint_bone": 2,
    "ear_throat": 2, "tooth": 2, "gum": 2, "genital": 3, "red_eye": 2,
    "itching": 1, "nail_injury": 1,
}
UNRECOGNISED_RISK = 3


def risk(present, severity=None, age=0, emergency=False):
    score = max((RISK.get(code, 1) for code in present), default=UNRECOGNISED_RISK)
    if emergency:
        return max(score, 10 if present & {"chest_pain", "heart_attack", "stroke_signs", "self_harm"} else 9)
    # A trivial complaint stays trivial however old the patient is.
    if score >= 3:
        score += ((severity or 0) >= 7) + (age >= 65)
    if {"face_swelling", "fever"} <= present:
        score = max(score, 7)
    return min(score, 8)  # 9 and 10 are reserved for emergencies


def spread(present, flags):
    """How easily others in the waiting room could catch it: 0 = not at all."""
    names = " ".join(flag["name"] for flag in flags)
    scores = [0]
    if "rash illness" in names:
        scores.append(10)  # could be measles
    if "TB" in names:
        scores.append(8)
    if {"cough", "fever"} <= present:
        scores.append(6)
    if "red_eye" in present:
        scores.append(5)
    if {"stomach", "fever"} <= present:
        scores.append(4)
    if {"rash", "itching"} <= present:
        scores.append(3)  # could be scabies
    if "cough" in present:
        scores.append(3)
    if "fever" in present:
        scores.append(2)
    return max(scores)
