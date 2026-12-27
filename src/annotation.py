import csv
import io
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ValidationError

LEVELS = ("Required", "Preferred")
ANNOTATION_FIELDS = ["jd_id", "skill", "requirement", "evidence", "note"]

class SkillAnnotation(BaseModel):
    jd_id: str
    skill: str
    requirement: Literal["Required", "Preferred"]
    evidence: str
    note: str = ""

def validate_annotations(job, rows, vocabulary):
    seen = set()
    validated = []
    for row in rows:
        skill = row.get("skill", "")
        evidence = row.get("evidence", "").strip()
        requirement = row.get("requirement", "")
        if skill not in vocabulary or skill in seen:
            raise ValueError(f"Invalid or duplicate skill: {skill}")
        if requirement not in LEVELS or not evidence or evidence not in job.description:
            raise ValueError(f"{skill}: choose requirement and provide an exact excerpt from the description.")
        seen.add(skill)
        try:
            annotation = SkillAnnotation(jd_id=job.jd_id, skill=skill, requirement=requirement,
                                         evidence=evidence, note=row.get("note", "").strip())
        except ValidationError as error:
            raise ValueError(f"Invalid annotation for {skill}: {error}") from error
        validated.append(annotation.model_dump())
    return validated

def csv_bytes(rows, columns):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")

def atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(data)
    os.replace(temp, path)

class ReviewStore:
    def __init__(self, path, dataset):
        self.path = Path(path)
        self.dataset = dataset
        self.state = {"fingerprint": dataset.fingerprint, "jobs": {}, "aliases": [], "patterns": []}
        if self.path.exists():
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if loaded["fingerprint"] != dataset.fingerprint:
                raise ValueError("Saved review belongs to a different dataset.")
            self.state = loaded

    def get(self, jd_id):
        return self.state["jobs"].get(jd_id, {"rows": [], "complete": False, "history": []})

    def save(self, job, rows, complete):
        clean = validate_annotations(job, rows, self.dataset.skills)
        previous = self.get(job.jd_id)
        history = previous.get("history", [])
        if previous["rows"] != clean or previous["complete"] != complete:
            history = history + [{"timestamp": datetime.now(timezone.utc).isoformat(),
                                  "rows": previous["rows"], "complete": previous["complete"]}]
            self.state["patterns"] = []
        self.state["jobs"][job.jd_id] = {"rows": clean, "complete": complete,
                                           "history": history}
        self.persist()

    def set_aliases(self, aliases):
        from .normalizer import Normalizer
        Normalizer(self.dataset.skills, aliases)
        if aliases != self.state["aliases"]:
            self.state["patterns"] = []
        self.state["aliases"] = aliases
        self.persist()

    def reviewed_ids(self):
        return {job.jd_id for job in self.dataset.jobs if self.get(job.jd_id)["complete"]}

    def annotation_rows(self):
        return [row for job in self.dataset.jobs for row in self.get(job.jd_id)["rows"]]

    def restore(self, content):
        """Restore a human-created checkpoint for the exact same input dataset."""
        from .normalizer import Normalizer
        from .error_analysis import validate_patterns
        from .evaluator import evaluate

        try:
            restored = json.loads(content)
            if not isinstance(restored, dict) or restored.get("fingerprint") != self.dataset.fingerprint:
                raise ValueError("Backup belongs to a different dataset.")
            jobs = {job.jd_id: job for job in self.dataset.jobs}
            if not isinstance(restored["jobs"], dict) or not isinstance(restored["aliases"], list) or not isinstance(restored["patterns"], list):
                raise ValueError("Invalid review backup structure.")
            normalizer = Normalizer(self.dataset.skills, restored["aliases"])
            for jd_id, review in restored["jobs"].items():
                if jd_id not in jobs or not isinstance(review["history"], list):
                    raise ValueError(f"Invalid backup job: {jd_id}")
                for version in [review, *review["history"]]:
                    if not isinstance(version["complete"], bool) or not isinstance(version["rows"], list):
                        raise ValueError(f"Invalid review status for {jd_id}")
                    if any(row.get("jd_id") != jd_id for row in version["rows"]):
                        raise ValueError(f"Backup annotation has the wrong job ID: {jd_id}")
                    validate_annotations(jobs[jd_id], version["rows"], self.dataset.skills)
        except (KeyError, TypeError, AttributeError, UnicodeError) as error:
            raise ValueError("Invalid review backup.") from error

        previous = self.state
        self.state = restored
        try:
            if restored["patterns"]:
                labels, _, totals = evaluate(self.dataset, self, normalizer)
                if totals["reviewed"] != len(self.dataset.jobs):
                    raise ValueError("Backup contains patterns for an incomplete review.")
                validate_patterns(restored["patterns"], labels)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            self.state = previous
            raise ValueError(f"Invalid review backup: {error}") from error
        self.persist()

    def persist(self):
        atomic_write(self.path, json.dumps(self.state, ensure_ascii=False, indent=2).encode("utf-8"))
        atomic_write(self.path.parent / "human-annotations.csv", csv_bytes(self.annotation_rows(), ANNOTATION_FIELDS))
        atomic_write(self.path.parent / "synonym-mapping.csv", csv_bytes(self.state["aliases"], ["source", "canonical", "rationale"]))

