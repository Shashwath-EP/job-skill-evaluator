# Evaluation methodology

The unit is one unique skill per job description. The supplied job CSV contains `jd_id,title,company,description,model_tags` (50 jobs) and the vocabulary CSV contains `skill` (54 entries). The model tags are semicolon-separated, totaling 200 raw predictions. The files have no duplicate job IDs or vocabulary entries, blank required fields or repeated tags within a job. Before normalization, 34 predictions are outside the vocabulary. This is a validation finding, not a final error count.

Preserve descriptions and original predictions. Review each JD independently using only explicit vocabulary mentions and exact evidence. Apply strict approved synonym mappings to predictions. Compare unique canonical predictions with the union of required and preferred annotations. Unmapped predictions remain false-positive candidates. Deduplicate repeated aliases per job. Completed zero-skill jobs are explicitly recorded; unreviewed jobs are excluded from provisional scores.

Complete all reviews and confirm actual recurring patterns before final export. Record any revisions after prediction reveal. The dataset fingerprint, annotation CSV, review checkpoint, synonym mapping and outputs allow the evaluation to be repeated.

