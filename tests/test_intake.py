import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from unittest import mock

from fastapi import HTTPException

import app as server
from evaluate import evaluate
from intake import brief, demo, llm, planning, retrieval, rules, sample
from intake.engine import Session


def fake_client(stop_reason="end_turn", symptoms=()):
    reply = SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="text", text=json.dumps({"symptoms": list(symptoms)}))],
    )
    return SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=lambda **_: reply)))


class Rules(unittest.TestCase):
    def test_negation_is_narrow(self):
        self.assertEqual(rules.detect("I don't have a fever"), set())
        self.assertIn("cough", rules.detect("No fever, but I have a cough"))
        self.assertIn("cough", rules.detect("not sleeping because of cough"))
        self.assertIn("breathless", rules.detect("I can’t breathe"))

    def test_hinglish_danger_phrases_need_no_model(self):
        self.assertIn("vision_loss", rules.detect("achanak dikhna band ho gaya"))
        self.assertIn("chest_pain", rules.detect("seene mein bahut dard hai"))
        self.assertNotIn("chest_pain", rules.detect("seene mein dard nahi hai"))

    def test_made_up_cases(self):
        self.assertEqual(evaluate(), ([], [], []))


class Conversation(unittest.TestCase):
    def test_unsure_counts_as_yes_for_emergencies(self):
        s = Session("A", 50, "chest pain")
        s.answer("breathless", "unsure")
        self.assertTrue(s.patient_result()["emergency"])

    def test_patient_never_sees_tb(self):
        s = Session("A", 40, "coughing up blood")
        self.assertNotIn("TB", json.dumps(s.patient_result()))
        self.assertIn("TB", json.dumps(s.doctor_record()["flags"]))

    def test_out_of_order_and_bad_answers_are_rejected(self):
        s = Session("A", 40, "knee pain")
        with self.assertRaises(ValueError):
            s.answer("days", "2")
        with self.assertRaises(ValueError):
            s.answer("severity", "11")


def finish(session):
    while question := session.next_question():
        session.answer(question["id"], "no" if question["kind"] == "yesno" else "3")
    return session


class Privacy(unittest.TestCase):
    def test_private_answers_reach_only_the_doctor(self):
        s = finish(Session("A", 30, "stomach pain"))
        s.submit_private({"alcohol": "most_days", "sex_risk": "yes"}, True)
        for view in (s.patient_result(), s.front_desk_record()):
            text = json.dumps(view).lower()
            for word in ("alcohol", "sexual", "hiv", "stomach pain", "private"):
                self.assertNotIn(word, text)
        names = " ".join(c["name"] for c in s.doctor_record()["considerations"])
        self.assertIn("Liver disease", names)
        self.assertIn("Sexually transmitted", names)

    def test_minors_are_not_asked(self):
        s = finish(Session("A", 16, "knee pain"))
        self.assertEqual(s.private_questions(), [])
        with self.assertRaises(ValueError):
            s.submit_private({"tobacco": "yes"}, False)

    def test_doctor_key_is_required(self):
        with self.assertRaises(HTTPException):
            server.doctor_only("wrong")
        server.doctor_only(server.DOCTOR_KEY)


class Dental(unittest.TestCase):
    def test_routing_and_swelling(self):
        self.assertEqual(finish(Session("A", 30, "toothache")).patient_result()["department"], "Dentistry")
        s = Session("A", 30, "toothache and swollen jaw")
        s.answer("swallow", "yes")
        self.assertTrue(s.patient_result()["emergency"])


class RatingsAndPlanning(unittest.TestCase):
    def rate(self, complaint, age=30):
        record = finish(Session("A", age, complaint)).doctor_record()
        return record["risk"], record["spread"]

    def test_scale_ends(self):
        self.assertEqual(self.rate("heart attack feeling"), (10, 0))
        self.assertEqual(self.rate("nail injury", age=80), (1, 0))
        self.assertEqual(self.rate("fever with red spots")[1], 10)
        self.assertEqual(self.rate("mouth ulcer")[1], 0)

    def test_private_history_does_not_change_ratings(self):
        s = finish(Session("A", 30, "cough"))
        before = s.front_desk_record()
        s.submit_private({"hiv": "yes", "tobacco": "yes"}, False)
        self.assertEqual(s.front_desk_record(), before)

    def test_serious_patients_go_first(self):
        records = [finish(Session(n, 30, c)).front_desk_record()
                   for n, c in (("knee", "knee pain"), ("heart", "heart attack feeling"), ("knee2", "knee pain"), ("knee3", "knee pain"))]
        slots = planning.schedule(records)
        self.assertEqual((slots[0]["name"], slots[0]["wait_minutes"]), ("heart", 0))
        self.assertEqual([s["wait_minutes"] for s in slots[1:]], [0, 0, 15])

    def test_demand(self):
        rows = {r["department"]: r for r in planning.demand(sample.records())}
        self.assertEqual(sum(r["patients"] for r in rows.values()), 300)
        self.assertEqual(rows["Emergency"]["verdict"], "Keep on standby")


class Model(unittest.TestCase):
    def test_adds_only_known_symptoms(self):
        client = fake_client(symptoms=["cough", "made_up"])
        self.assertEqual(llm.extract("khansi", client), {"cough"})

    def test_refusal_or_failure_returns_nothing(self):
        self.assertEqual(llm.extract("x", fake_client("refusal")), set())
        with self.assertLogs("intake.llm"):
            self.assertEqual(llm.extract("x", SimpleNamespace()), set())


class LocalModel(unittest.TestCase):
    def test_reads_ollama_reply_and_drops_unknown_codes(self):
        post = lambda payload: {"message": {"content": json.dumps({"symptoms": ["cough", "made_up"]})}}
        self.assertEqual(llm.extract("khansi", post=post), {"cough"})

    def test_ollama_down_returns_nothing(self):
        def down(payload):
            raise OSError("not running")

        with self.assertLogs("intake.llm"):
            self.assertEqual(llm.extract("khansi", post=down), set())


def passage(pid, text):
    return {"id": pid, "title": "Fixture", "heading": pid, "url": f"https://example.test/{pid}",
            "source": "Test fixture", "text": text}


FIXTURE = retrieval.Index([
    passage("cough-1", "Fixture text: a cough that lasts a long time should be checked by a doctor."),
    passage("knee-1", "Fixture text: knee pain after a fall should be examined."),
])


class Brief(unittest.TestCase):
    def test_search_finds_the_matching_passage(self):
        self.assertEqual(FIXTURE.search("Cough")[0]["id"], "cough-1")

    def test_symptom_without_a_page_gets_nothing(self):
        result = brief.make(finish(Session("A", 30, "knee pain after a fall")), index=FIXTURE)
        self.assertEqual(result["sources"], [])

    def test_every_made_up_patient_with_passages_has_a_saved_brief(self):
        with mock.patch.dict("os.environ", {"BRIEF_LLM": ""}):
            for s in demo.patients():
                result = brief.make(s)
                if result["sources"]:
                    self.assertTrue(result["points"], s.complaint)

    def test_missing_gemini_key_falls_back(self):
        with mock.patch.dict("os.environ", {"BRIEF_LLM": "gemini", "GEMINI_API_KEY": ""}):
            result = brief.make(finish(Session("A", 30, "cough")), index=FIXTURE)
        self.assertNotIn("could not be reached", result["note"])

    def test_invented_quotes_are_removed(self):
        points = [
            {"point": "a long cough", "passage": "[cough-1]", "quote": "a cough that lasts a long time"},
            {"point": "cough means cancer", "passage": "cough-1", "quote": "a cough always means cancer"},
            {"point": "wrong page", "passage": "knee-1", "quote": "a cough that lasts a long time"},
        ]
        kept = brief.grounded(points, FIXTURE.passages)
        self.assertEqual([k["point"] for k in kept], ["a long cough"])

    def test_hosted_model_never_gets_private_or_typed_text(self):
        s = finish(Session("Zed", 30, "cough, my secret words"))
        s.submit_private({"hiv": "yes", "drugs": "yes"}, False)
        text = " ".join(brief.describe(s, "gemini")[:2])
        for word in ("Zed", "secret", "HIV", "drug"):
            self.assertNotIn(word, text)

    def test_hosted_model_is_skipped_for_typed_entries_in_demo(self):
        def never(prompt):
            raise AssertionError("hosted model was called")

        with mock.patch.dict("os.environ", {"BRIEF_LLM": "gemini"}):
            result = brief.make(finish(Session("A", 30, "cough")), allow_hosted=False, ask=never, index=FIXTURE)
        self.assertEqual(result["points"], [])
        self.assertEqual(result["sources"][0]["id"], "cough-1")

    def test_reads_the_gemini_reply_and_does_not_store_it(self):
        sent = {}

        def send(url, payload, headers):
            sent.update(payload)
            text = json.dumps({"points": [{"point": "p", "passage": "x", "quote": "q"}]})
            return {"steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}]}

        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "test-value"}):
            self.assertEqual(brief.ask_gemini("hi", send)[0]["point"], "p")
        self.assertFalse(sent["store"])


class Api(unittest.TestCase):
    def test_only_suggested_tests_can_be_approved(self):
        state = server.start(server.Start(name="A", age=40, complaint="coughing up blood"), "")
        with self.assertRaises(HTTPException):
            server.approve_tests(state["id"], server.Approval(tests=["MRI"]), "")
        record = server.approve_tests(state["id"], server.Approval(tests=["Chest X-ray"]), "")
        self.assertEqual(record["approved_tests"], ["Chest X-ray"])


class PublicDemo(unittest.TestCase):
    def test_visitors_cannot_see_each_other(self):
        with mock.patch.object(server, "DEMO_MODE", True), mock.patch.dict(server.SESSIONS, clear=True):
            state = server.start(server.Start(name="A", age=40, complaint="knee pain"), "one")
            self.assertEqual(server.doctor_patients("two"), [])
            with self.assertRaises(HTTPException):
                server.answer(state["id"], server.Answer(question_id="severity", value="2"), "two")
            self.assertEqual(len(server.doctor_patients("one")), 1)

    def test_sample_patients(self):
        with mock.patch.object(server, "DEMO_MODE", True), mock.patch.dict(server.SESSIONS, clear=True):
            server.add_sample_patients("one")
            server.add_sample_patients("one")  # a second press adds nothing
            self.assertEqual(len(server.front_desk_patients("one")), 6)

    def test_sample_patients_only_in_the_demo(self):
        with self.assertRaises(HTTPException):
            server.add_sample_patients("one")


if __name__ == "__main__":
    unittest.main()
