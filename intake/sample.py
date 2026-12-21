"""A made-up day of arrivals, so the management page has something to show."""
import random

from .engine import Session

# (complaint, how often relative to the others, age range)
MIX = [
    ("Itchy rash on my arm", 30, (16, 60)), ("Small cut and nail injury", 12, (16, 60)),
    ("Fever and headache", 40, (16, 70)), ("Stomach ache", 18, (16, 70)),
    ("Knee pain", 25, (30, 80)), ("Toothache", 20, (16, 60)), ("Sore throat", 14, (16, 50)),
    ("Red eyes", 10, (16, 60)), ("Blurry vision", 8, (40, 80)),
    ("Dry cough", 16, (16, 70)), ("Coughing up blood", 3, (25, 70)),
    ("Heart is racing", 8, (30, 75)), ("Chest pain", 14, (45, 80)),
    ("Heart attack feeling", 3, (50, 80)), ("Numbness in my hand", 6, (35, 75)),
    ("Earache", 12, (2, 13)), ("Fever with red spots", 3, (16, 30)),
]


def records(count=300, seed=1):
    rng = random.Random(seed)
    made = []
    for complaint, _, ages in rng.choices(MIX, weights=[m[1] for m in MIX], k=count):
        session = Session("Sample", rng.randint(*ages), complaint, use_llm=False)
        while question := session.next_question():
            session.answer(question["id"], "no" if question["kind"] == "yesno" else "3")
        made.append(session.doctor_record())
    return made
