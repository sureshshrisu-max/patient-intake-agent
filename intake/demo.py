"""A few made-up patients so a demo visitor can explore the staff screens."""
from .engine import Session

# name, age, complaint, answers, private answers
PATIENTS = [
    ("Asha (made up)", 34, "mild knee pain", {}, {}),
    ("Ravi (made up)", 58, "heart attack feeling", {}, {}),
    ("Meena (made up)", 41, "coughing up blood", {"days": "21", "cough_days": "21", "night": "yes"}, {"tobacco": "yes"}),
    ("Sonu (made up)", 19, "fever with red spots", {}, {}),
    ("Imran (made up)", 47, "toothache and a mouth ulcer", {"days": "20"},
     {"tobacco": "yes", "alcohol": "most_days", "diabetes": "yes"}),
    ("Kiran (made up)", 29, "small cut and nail injury", {}, {}),
]


def patients():
    made = []
    for name, age, complaint, answers, private in PATIENTS:
        session = Session(name, age, complaint, use_llm=False)
        while question := session.next_question():
            default = "no" if question["kind"] == "yesno" else "3"
            session.answer(question["id"], answers.get(question["id"], default))
        if session.needs_private():
            session.submit_private(private, False)
        session.is_sample = True
        made.append(session)
    return made
