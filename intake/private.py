"""Private history, and conditions for the doctor to consider.

Nothing here is shown to the patient, the front desk or anyone but the doctor.
DEMO RULES: a clinician must review them before any real patient use.
"""
YES_NO = [("yes", "Yes"), ("no", "No")]
# id: (question, options). Every question can be skipped.
QUESTIONS = {
    "tobacco": ("Do you smoke or chew tobacco?", YES_NO),
    "alcohol": ("How often do you drink alcohol?", [("never", "Never"), ("sometimes", "Sometimes"), ("most_days", "Most days")]),
    "drugs": ("Do you use recreational drugs, or medicines not prescribed to you?", YES_NO),
    "injected": ("Have you ever injected drugs?", YES_NO),
    "sex_risk": ("In the past year, have you had sex without a condom with a new partner or more than one partner?", YES_NO),
    "sex_concern": ("Do you have discharge, sores, or a sexual problem you want help with?", YES_NO),
    "pregnant": ("Could you be pregnant?", [("yes", "Yes"), ("no", "No"), ("unsure", "Not sure"), ("na", "Does not apply")]),
    "diabetes": ("Have you been told you have diabetes?", YES_NO),
    "bp": ("Have you been told you have high blood pressure?", YES_NO),
    "hiv": ("Have you been told you have HIV or weak immunity?", YES_NO),
}
ADULT_AGE = 18
TEEN_AGE = 14


def validate(answers):
    for qid, value in answers.items():
        if qid not in QUESTIONS or value not in dict(QUESTIONS[qid][1]):
            raise ValueError("Unknown private answer.")


def history(answers):
    """The answers in words, for the doctor."""
    return [f"{QUESTIONS[q][0]} {dict(QUESTIONS[q][1])[v]}" for q, v in answers.items()]


def considerations(present, answers, age, days, cough_days):
    """Return conditions worth ruling out, each with the reason. Not diagnoses."""
    tobacco = answers.get("tobacco") == "yes"
    heavy = answers.get("alcohol") == "most_days"
    drugs = answers.get("drugs") == "yes"
    injected = answers.get("injected") == "yes"
    sex_risk = answers.get("sex_risk") == "yes"
    sex_concern = answers.get("sex_concern") == "yes" or "genital" in present
    diabetes = answers.get("diabetes") == "yes"
    hiv = answers.get("hiv") == "yes"
    heart = present & {"chest_pain", "palpitations", "heart_attack"}
    cough = present & {"cough", "blood_sputum"}
    found = []

    def consider(condition, name, why):
        if condition:
            found.append({"name": name, "why": why})

    risks = [word for word, on in (("tobacco", tobacco), ("diabetes", diabetes), ("HIV or weak immunity", hiv)) if on]
    long_cough = (cough_days or 0) >= 14 or "blood_sputum" in present or "tb_contact" in present
    consider(cough and (long_cough or hiv), "Tuberculosis",
             "cough with warning signs" + (f"; higher risk: {', '.join(risks)}" if risks else ""))
    consider(cough and tobacco and age >= 40 and (cough_days or 0) >= 60, "COPD", "long cough, tobacco, age 40 or over")
    consider(tobacco and age >= 40 and cough and present & {"blood_sputum", "weight_loss"}, "Lung cancer",
             "tobacco with blood in sputum or weight loss")
    consider(heart and (tobacco or diabetes or answers.get("bp") == "yes" or age >= 45), "Coronary heart disease",
             "heart symptoms with age or risk factors")
    consider("tooth" in present and age >= 45 and (tobacco or diabetes), "Heart-related jaw pain",
             "jaw or tooth pain with risk factors")
    consider(heart and drugs, "Drug-related heart strain", "heart symptoms with drug use")
    consider(heavy and "stomach" in present, "Liver disease, gastritis or pancreatitis", "stomach symptoms and drinking most days")
    consider(heavy, "Alcohol withdrawal risk", "drinks most days; watch if admitted or fasting")
    consider(injected, "HIV and hepatitis B or C", "history of injecting; offer testing with consent")
    consider(injected and "fever" in present, "Infective endocarditis", "fever with history of injecting")
    consider(sex_risk or sex_concern, "Sexually transmitted infections, including HIV",
             "sexual history or symptoms; discuss alone and offer testing with consent")
    consider("genital" in present and (tobacco or diabetes), "Diabetes or blood vessel disease",
             "sexual health concern with risk factors")
    consider(not diabetes and present & {"urinary", "thirst"} and ("thirst" in present or "weight_loss" in present),
             "Diabetes", "thirst, urinary symptoms or weight loss")
    consider("mouth_ulcer" in present and ((days or 0) >= 14 or tobacco), "Oral cancer (needs examination)",
             "mouth ulcer or patch that is long-lasting or with tobacco")
    consider("gum" in present and (diabetes or tobacco), "Gum disease", "gum symptoms with diabetes or tobacco")
    consider(present >= {"face_swelling", "fever"}, "Spreading dental infection", "swelling with fever; see urgently")
    consider(drugs, "Medicine or anaesthetic interaction", "ask what was used before prescribing or numbing")
    consider(answers.get("pregnant") in ("yes", "unsure"), "Possible pregnancy",
             "confirm before X-ray or prescribing")
    return found
