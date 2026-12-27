import io
import json
import re
import pytest
from openpyxl import load_workbook
from src.annotation import ReviewStore
from src.data_loader import load_dataset
from src.evaluator import evaluate
from src.normalizer import Normalizer
from src.report_generator import build_exports

def fixture_dataset():
    return load_dataset(
        b"jd_id,title,company,description,model_tags\nJ1,Intern,C,Python required.,Python; Extraneous\nJ2,Intern,C,Python required.,Extraneous\nJ3,Intern,C,No skills.,\n",
        b"skill\nPython\n",
    )

def test_review_completion_persistence_and_exports(tmp_path):
    dataset = fixture_dataset()
    path = tmp_path / "review-state.json"
    store = ReviewStore(path, dataset)
    normalizer = Normalizer(dataset.skills)
    labels, results, totals = evaluate(dataset, store, normalizer)
    assert totals["reviewed"] == 0 and not labels
    with pytest.raises(ValueError):
        build_exports(dataset, store, labels, results, totals)
    for job in dataset.jobs[:2]:
        store.save(job, [dict(skill="Python", requirement="Required", evidence="Python required.", note="")], True)
    store.save(dataset.jobs[2], [], True)
    store = ReviewStore(path, dataset)
    labels, results, totals = evaluate(dataset, store, normalizer)
    assert (totals["correct"], totals["wrong"], totals["missing"]) == (1, 2, 1)
    assert totals["exact_matches"] == 1
    assert totals["missed_required"] == 1
    with pytest.raises(ValueError):
        build_exports(dataset, store, labels, results, totals)
    # Synthetic test patterns exercise export validation, not findings about the assessment.
    store.state["patterns"] = [
        dict(name=f"Test pattern {i}", explanation="Synthetic test", examples=["J1 | Wrong | Extraneous", "J2 | Wrong | Extraneous"])
        for i in range(3)]
    exports = build_exports(dataset, store, labels, results, totals)
    wb = load_workbook(io.BytesIO(exports["evaluation-results.xlsx"]))
    assert wb["Labels"].max_row == 5
    assert len(re.findall(rb"/Type\s*/Page\b", exports["final-report.pdf"])) == 1
    store.save(dataset.jobs[0], [], False)
    assert not store.state["patterns"]

def test_evidence_validation(tmp_path):
    dataset = fixture_dataset()
    store = ReviewStore(tmp_path / "review.json", dataset)
    with pytest.raises(ValueError):
        store.save(dataset.jobs[0], [dict(skill="Python", requirement="Required", evidence="made up")], True)

def test_reviewed_annotation_edit_preserves_previous_revision(tmp_path):
    dataset = fixture_dataset()
    path = tmp_path / "review.json"
    store = ReviewStore(path, dataset)
    job = dataset.jobs[0]
    original = dict(skill="Python", requirement="Required", evidence="Python required.")
    store.save(job, [original], True)
    with pytest.raises(ValueError):
        store.save(job, [{**original, "evidence": "invalid excerpt"}], True)
    assert ReviewStore(path, dataset).get(job.jd_id)["rows"][0]["evidence"] == "Python required."
    revised = {**original, "note": "Rechecked the requirement"}
    store.save(job, [revised], True)
    review = ReviewStore(path, dataset).get(job.jd_id)
    assert review["complete"]
    assert review["rows"][0]["note"] == revised["note"]
    assert review["history"][-1]["rows"][0]["note"] == ""

def test_restore_review_backup(tmp_path):
    dataset = fixture_dataset()
    source = ReviewStore(tmp_path / "source" / "review.json", dataset)
    job = dataset.jobs[0]
    source.save(job, [dict(skill="Python", requirement="Required", evidence="Python required.")], True)
    checkpoint = json.dumps(source.state)
    destination = ReviewStore(tmp_path / "destination" / "review.json", dataset)
    destination.restore(checkpoint)
    assert destination.reviewed_ids() == {"J1"}
    assert destination.annotation_rows() == source.annotation_rows()
    invalid = json.loads(checkpoint)
    invalid["fingerprint"] = "different"
    with pytest.raises(ValueError):
        destination.restore(json.dumps(invalid))
    assert destination.reviewed_ids() == {"J1"}

