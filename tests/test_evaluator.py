from src.data_loader import Job
from src.normalizer import Normalizer
from src.evaluator import evaluate_job

def test_correct_wrong_missing_and_alias_dedup():
    job = Job("J1", "Intern", "Company", "Python required. Excel is a plus.", "Python; python; Leadership; leadership")
    gold = [{"skill": "Python", "requirement": "Required", "evidence": "Python required."},
            {"skill": "Excel", "requirement": "Preferred", "evidence": "Excel is a plus."}]
    rows = evaluate_job(job, gold, Normalizer(["Python", "Excel"]))
    assert {row["skill"]: row["label"] for row in rows} == {"Python": "Correct", "Leadership": "Wrong", "Excel": "Missing"}
    assert next(row for row in rows if row["label"] == "Missing")["requirement"] == "Preferred"

