from collections import defaultdict
from .metrics import calculate
from .annotation import validate_annotations

LABEL_FIELDS = ["jd_id", "skill", "raw_predictions", "canonical_skill", "label", "requirement", "evidence", "note", "mapping_status"]

def evaluate_job(job, annotations, normalizer):
    gold = {row["skill"]: row for row in annotations}
    predictions = defaultdict(list)
    for raw in job.tags:
        predictions[normalizer.prediction_key(raw)].append(raw)
    rows = []
    found = set()
    for (kind, skill), raw in sorted(predictions.items()):
        canonical = skill if kind == "canonical" else ""
        annotation = gold.get(canonical, {})
        if annotation:
            found.add(skill)
        rows.append(dict(jd_id=job.jd_id, skill=canonical or raw[0], raw_predictions="; ".join(raw),
                         canonical_skill=canonical, label="Correct" if annotation else "Wrong",
                         requirement=annotation.get("requirement", ""), evidence=annotation.get("evidence", ""),
                         note=annotation.get("note", ""), mapping_status="Mapped" if canonical else "Unmapped"))
    for skill in sorted(gold.keys() - found):
        row = gold[skill]
        rows.append(dict(jd_id=job.jd_id, skill=skill, raw_predictions="", canonical_skill=skill,
                         label="Missing", requirement=row["requirement"], evidence=row["evidence"],
                         note=row.get("note", ""), mapping_status="Not predicted"))
    return rows

def evaluate(dataset, store, normalizer):
    labels, per_job = [], []
    for job in dataset.jobs:
        review = store.get(job.jd_id)
        if not review["complete"]:
            continue
        annotations = validate_annotations(job, review["rows"], dataset.skills)
        rows = evaluate_job(job, annotations, normalizer)
        labels.extend(rows)
        counts = [sum(row["label"] == label for row in rows) for label in ("Correct", "Wrong", "Missing")]
        result = calculate(*counts, exact_matches=int(counts[1] == counts[2] == 0), reviewed=1)
        result.update(jd_id=job.jd_id,
                      missed_required=sum(r["label"] == "Missing" and r["requirement"] == "Required" for r in rows),
                      missed_preferred=sum(r["label"] == "Missing" and r["requirement"] == "Preferred" for r in rows))
        per_job.append(result)
    totals = calculate(*(sum(row[key] for row in per_job) for key in ("correct", "wrong", "missing")),
                       exact_matches=sum(row["exact_matches"] for row in per_job), reviewed=len(per_job))
    totals.update(total_jobs=len(dataset.jobs), missed_required=sum(r["missed_required"] for r in per_job),
                  missed_preferred=sum(r["missed_preferred"] for r in per_job))
    return labels, per_job, totals

