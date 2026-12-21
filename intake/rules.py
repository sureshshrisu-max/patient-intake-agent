"""Written triage rules: symptom detection, emergencies, infection risk, routing.

DEMO RULES. A clinician must review them before any real patient use.
"""
import re

# code: (label, regex patterns)
SYMPTOMS = {
    "chest_pain": ("Chest pain", [r"chest (pain|pressure|tightness|discomfort)", r"pain in (my |the )?chest", r"chest (is )?(hurts|hurting|feels tight)", r"(pressure|tightness|heaviness) (in|on) (my |the )?chest", r"(seene|sine|chhaati|chhati|chati) (mein|me) (\w+ )?(dard|jakdan)(?!( \w+){0,2} (nahi|nahin|nhi)\b)"]),
    "heart_attack": ("Patient thinks it may be a heart attack", [r"(having|feels? like|think it is|think it'?s)( a| an)? heart attack", r"heart attack feeling"]),
    "palpitations": ("Palpitations", [r"palpitations?", r"heart (is )?(racing|pounding|fluttering|skipping)"]),
    "breathless": ("Breathlessness", [r"breathless(ness)?", r"short(ness)? of breath", r"(difficulty|trouble|hard to|unable to|can'?t|cannot|not able to) breath(e|ing)?", r"(saans|sans) (lene )?(mein|me) (\w+ )?(dikkat|takleef|taklif|pareshani)(?!( \w+){0,2} (nahi|nahin|nhi)\b)"]),
    "cough": ("Cough", [r"cough(ing|s)?"]),
    "blood_sputum": ("Coughing up blood", [r"cough(ing|ed)?( up)? blood", r"blood (in|with) (my |the )?(cough|sputum|phlegm)"]),
    "fever": ("Fever", [r"fever(ish)?", r"high temperature"]),
    "night_sweats": ("Night sweats", [r"night sweats?", r"sweat(ing)? (a lot )?(at|during) (the )?night"]),
    "weight_loss": ("Unexplained weight loss", [r"(losing|lost) (a lot of )?weight", r"weight loss"]),
    "rash": ("Skin rash", [r"rash(es)?", r"red spots", r"blisters?"]),
    "itching": ("Itching", [r"itch(y|ing)?"]),
    "eye_problem": ("Eye problem", [r"(eye|eyes) (pain|hurts?|hurting|red|itchy|watering)", r"(pain|redness) in (my |the )?eyes?", r"red eyes?", r"blurr?(y|ed) (vision|sight)", r"vision"]),
    "vision_loss": ("Sudden vision loss", [r"sudden(ly)? (lost|loss of) (my )?(vision|sight)", r"sudden vision loss", r"(suddenly )?(can'?t|cannot) see", r"(sight|vision) (went|has gone) (black|dark)", r"(dikhna|dikhai dena) band ho ga(ya|yi)", r"achanak (\w+ ){0,2}(nahi|nahin) dikh\w*"]),
    "ear_throat": ("Ear, nose or throat problem", [r"ear ?ache", r"ear pain", r"hearing", r"sore throat", r"throat pain", r"blocked nose", r"sinus"]),
    "stomach": ("Stomach or bowel problem", [r"stomach ?(ache|pain)", r"abdominal pain", r"vomit(ing|ed)?", r"throwing up", r"tummy (ache|pain|hurts)", r"diarrh?o?ea", r"constipat(ed|ion)", r"acidity", r"heartburn"]),
    "joint_bone": ("Joint, bone or muscle problem", [r"(knee|back|joint|shoulder|neck|hip|ankle|wrist) ?(pain|ache)", r"pain in (my |the )?(knee|back|joints?|shoulder|neck|hip|ankle|wrist|leg)", r"fracture", r"sprain", r"swollen (knee|ankle|joint)"]),
    "headache": ("Headache", [r"head ?aches?", r"migraine"]),
    "dizziness": ("Dizziness", [r"dizz(y|iness)", r"light ?headed"]),
    "numbness": ("Numbness or tingling", [r"numb(ness)?", r"tingling"]),
    "stroke_signs": ("Possible stroke signs", [r"face (is )?droop(ing|ed|s)?", r"slurr(ed|ing) (speech|words)", r"(weakness|can'?t move|cannot move).{0,20}(one side|arm|leg)", r"one side.{0,20}(weak|numb|paraly)"]),
    "unconscious": ("Fainting or unconsciousness", [r"faint(ed|ing)?", r"passed out", r"unconscious", r"seizures?", r"convulsions?"]),
    "heavy_bleeding": ("Heavy bleeding", [r"(heavy|severe|uncontrolled) bleeding", r"bleeding (heavily|a lot|won'?t stop)"]),
    "self_harm": ("Thoughts of self-harm", [r"suicid(e|al)", r"kill(ing)? myself", r"(end|take) my (own )?life", r"(harm|hurt)(ing)? myself", r"want to die"]),
    "tooth": ("Toothache or tooth problem", [r"tooth ?aches?", r"(tooth|teeth) (pain|hurts?|hurting|is sensitive|broke|broken)", r"(pain|cavity|hole) in (my |a |the )?(tooth|teeth)", r"broken tooth", r"cavit(y|ies)", r"wisdom (tooth|teeth)", r"jaw (pain|ache)"]),
    "gum": ("Gum problem", [r"(bleeding|swollen|painful|sore) gums?", r"gums? (are |is )?(bleed(ing|s)?|swollen|hurts?|hurting)", r"bad breath"]),
    "mouth_ulcer": ("Mouth ulcer or patch", [r"mouth (ulcers?|sores?)", r"(ulcer|sore|white patch|red patch) (in|inside) (my |the )?mouth"]),
    "face_swelling": ("Swollen face or jaw", [r"swollen (face|jaw|cheek)", r"(face|jaw|cheek) (is )?(swollen|swelling)", r"swelling (of|in|on) (my |the )?(face|jaw|cheek)"]),
    "swallowing": ("Difficulty swallowing or opening the mouth", [r"(difficulty|trouble|hard to|can'?t|cannot|unable to) (swallow(ing)?|open(ing)? (my )?mouth)"]),
    "urinary": ("Urinary problem", [r"(burning|pain(ful)?)( when| while| during)? (urinat\w*|passing urine|peeing)", r"(frequent|frequently) (urinat\w*|passing urine|peeing)", r"urine (infection|burning)"]),
    "genital": ("Genital or sexual health concern", [r"(genital|penile|vaginal) (sores?|discharge|itch\w*|pain)", r"discharge from (my )?(penis|vagina)", r"sores? on (my )?(penis|genitals|private parts)", r"erectile (problem|dysfunction)"]),
    "thirst": ("Unusual thirst", [r"(very|always|excessive(ly)?) thirst(y)?", r"excessive thirst"]),
    "nail_injury": ("Minor nail or skin injury", [r"nail (injury|broke|broken)", r"(broke|broken|hurt|injured) (my |a )?(finger ?|toe ?)?nail", r"(small|minor) (cut|scratch|bruise)"]),
    "red_eye": ("Red or sticky eyes", [r"red eyes?", r"pink ?eye", r"conjunctivitis"]),
}

# A symptom is ignored only when a negator sits right before it. Anything less
# clear counts as present: over-triage is safer than missing a symptom.
_NEGATED = re.compile(
    r"\b(no|not|without|never|denies|don'?t|do not|haven'?t|have not)"
    r"( (have|had|having|any|a|an|the|been|feel|feeling|got))*\s*$"
)


def label(code):
    return SYMPTOMS[code][0]


def detect(text):
    """Return the set of symptom codes mentioned (and not negated) in text."""
    text = text.lower().replace("’", "'")
    found = set()
    for code, (_, patterns) in SYMPTOMS.items():
        for pattern in patterns:
            for m in re.finditer(rf"\b(?:{pattern})\b", text):
                clause = re.split(r"[.,;!?]|\bbut\b", text[: m.start()])[-1]
                if code == "self_harm" or not _NEGATED.search(clause):
                    found.add(code)
    return found


def emergencies(present, severity=None, age=None):
    """Return reasons this patient must be seen now instead of booking."""
    reasons = []
    if "face_swelling" in present and present & {"breathless", "swallowing"}:
        reasons.append("Face or jaw swelling affecting breathing, swallowing or mouth opening")
    if "chest_pain" in present and present & {"breathless", "cardiac_spread", "sweating", "unconscious"}:
        reasons.append("Chest pain with breathlessness, sweating, spreading pain or fainting")
    if "chest_pain" in present and (severity or 0) >= 7:
        reasons.append("Severe chest pain")
    if "chest_pain" not in present and "breathless" in present and (severity or 0) >= 7:
        reasons.append("Severe difficulty breathing")
    if "heart_attack" in present:
        reasons.append("Possible heart attack")
    if "stroke_signs" in present:
        reasons.append("Possible stroke")
    if "vision_loss" in present:
        reasons.append("Sudden loss of vision")
    if "unconscious" in present and "chest_pain" not in present:
        reasons.append("Fainting, seizure or loss of consciousness")
    if "heavy_bleeding" in present:
        reasons.append("Heavy bleeding")
    if "self_harm" in present:
        reasons.append("Risk of self-harm")
    if "headache" in present and "worst_headache" in present:
        reasons.append("Sudden, severe headache")
    return reasons


def infection_flags(present, cough_days=None):
    """Return staff-only alerts. These are screening prompts, not diagnoses."""
    flags = []
    if "cough" in present or "blood_sputum" in present:
        why = []
        if (cough_days or 0) >= 14:
            why.append(f"cough for {cough_days} days")
        if "blood_sputum" in present:
            why.append("coughing up blood")
        if "tb_contact" in present:
            why.append("contact with a TB patient")
        if {"night_sweats", "weight_loss"} <= present:
            why.append("night sweats with weight loss")
        if why:
            flags.append({
                "name": "Possible TB (airborne)",
                "why": ", ".join(why),
                "actions": ["Give a surgical mask on arrival", "Seat in a separate, well ventilated area", "Give an early slot"],
            })
    if {"fever", "rash"} <= present:
        flags.append({
            "name": "Possible contagious rash illness",
            "why": "fever with rash",
            "actions": ["Keep away from the shared waiting area", "Check for measles or chickenpox before seating"],
        })
    return flags


# department: {symptom: weight}
ROUTES = {
    "Cardiology": {"chest_pain": 3, "palpitations": 3},
    "Pulmonology": {"cough": 2, "blood_sputum": 3, "breathless": 2},
    "Ophthalmology": {"eye_problem": 3, "vision_loss": 3, "red_eye": 3},
    "Dermatology": {"rash": 3, "itching": 2},
    "ENT": {"ear_throat": 3},
    "Gastroenterology": {"stomach": 3},
    "Orthopedics": {"joint_bone": 3},
    "Dentistry": {"tooth": 3, "gum": 3, "mouth_ulcer": 3, "face_swelling": 2},
    "Neurology": {"headache": 2, "numbness": 3, "dizziness": 2, "stroke_signs": 3},
}
GENERAL = "General Medicine"


def route(present, age):
    """Return (department, other departments the doctor may want to consider)."""
    if age < 14:
        return "Pediatrics", []
    scores = {d: sum(w for s, w in weights.items() if s in present) for d, weights in ROUTES.items()}
    ranked = sorted((d for d in scores if scores[d]), key=lambda d: -scores[d])
    if not ranked:
        return GENERAL, []
    # A tie, or a lone fever-type picture, is better sorted out by a generalist.
    if len(ranked) > 1 and scores[ranked[0]] == scores[ranked[1]]:
        return GENERAL, ranked
    if "fever" in present and scores[ranked[0]] < 3 and ranked[0] != "Pulmonology":
        return GENERAL, ranked
    return ranked[0], ranked[1:]


def suggested_tests(present, flags):
    """Tests a doctor can approve before the visit. Never ordered automatically."""
    tests = []
    if any("TB" in f["name"] for f in flags):
        tests += ["Chest X-ray", "Sputum test for TB (NAAT)"]
    if present & {"chest_pain", "palpitations"}:
        tests.append("ECG")
    if "fever" in present:
        tests.append("Complete blood count")
    return tests
