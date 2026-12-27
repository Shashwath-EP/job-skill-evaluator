from collections import Counter

def key(value):
    return value.strip().casefold()

def validate(jobs, skills):
    if not jobs or not skills:
        raise ValueError("Both source files must contain data.")
    ids = set()
    warnings = []
    for job in jobs:
        if not all(getattr(job, field).strip() for field in ("jd_id", "title", "company", "description")):
            raise ValueError("Job IDs, titles, companies and descriptions must be nonempty.")
        if job.jd_id != job.jd_id.strip() or key(job.jd_id) in ids:
            raise ValueError(f"Duplicate or whitespace-padded job ID: {job.jd_id!r}")
        ids.add(key(job.jd_id))
        if len(set(map(key, job.tags))) != len(job.tags):
            warnings.append(f"{job.jd_id}: duplicate predictions; deduplicated during evaluation.")
        if job.model_tags.strip() and any(not t.strip() for t in job.model_tags.split(";")):
            warnings.append(f"{job.jd_id}: empty tag segment.")
    if any(not skill for skill in skills) or len({key(skill) for skill in skills}) != len(skills):
        raise ValueError("Vocabulary contains blank or duplicate skills.")
    vocabulary = set(map(key, skills))
    counts = Counter(t for job in jobs for t in job.tags if key(t) not in vocabulary)
    for tag, count in sorted(counts.items()):
        warnings.append(f"Unmapped before synonym approval: {tag} ({count})")
    if len(jobs) != 50:
        warnings.append(f"Expected assessment dataset of 50 jobs; loaded {len(jobs)}.")
    return warnings

