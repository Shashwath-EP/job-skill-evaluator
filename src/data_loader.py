import csv
import hashlib
import io
from dataclasses import dataclass
from pathlib import Path

JOB_COLUMNS = ("jd_id", "title", "company", "description", "model_tags")
SKILL_COLUMNS = ("skill",)

@dataclass(frozen=True)
class Job:
    jd_id: str
    title: str
    company: str
    description: str
    model_tags: str

    @property
    def tags(self):
        return [tag.strip() for tag in self.model_tags.split(";") if tag.strip()]

@dataclass(frozen=True)
class Dataset:
    jobs: tuple[Job, ...]
    skills: tuple[str, ...]
    fingerprint: str
    warnings: tuple[str, ...]

def read_csv(content, columns):
    raw = content if isinstance(content, bytes) else Path(content).read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(reader.fieldnames or ()) != columns:
        raise ValueError(f"Expected CSV columns: {', '.join(columns)}")
    rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("Malformed CSV: inconsistent number of fields.")
    return raw, rows

def load_dataset(jobs_source, skills_source):
    from .data_validator import validate
    raw_jobs, job_rows = read_csv(jobs_source, JOB_COLUMNS)
    raw_skills, skill_rows = read_csv(skills_source, SKILL_COLUMNS)
    jobs = tuple(Job(**row) for row in job_rows)
    skills = tuple(row["skill"].strip() for row in skill_rows)
    warnings = validate(jobs, skills)
    fingerprint = hashlib.sha256(raw_jobs + b"\0" + raw_skills).hexdigest()
    return Dataset(jobs, skills, fingerprint, tuple(warnings))

