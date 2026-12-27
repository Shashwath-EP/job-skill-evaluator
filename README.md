# AI Job Skill Tagging Evaluation Tool

A local CSV-based audit of an existing tagging model. The supplied data contains 50 job descriptions, 54 vocabulary skills and 200 raw predictions. All ground truth and synonym decisions are human-reviewed.

## Run

Use Python 3.11 and install the requirements.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

If the project already contains the provisioned environment, simply run the last command. Run checks with `.venv\Scripts\python -m pytest -q`.

The CSV upload limit is 2,048 MB per file. The evaluation tool retains parsed records in memory, so very large files require sufficient available RAM.

For Streamlit Community Cloud, use Python 3.11 and the entrypoint `app/streamlit_app.py`. Deploy from a private GitHub repository. Download a review backup before moving to the hosted app and restore it using the sidebar. Download updated backups regularly because hosted filesystem storage can reset.

## Workflow

1. Open Data audit to inspect the supplied CSVs or upload both replacements.
2. In Synonyms, approve only unambiguous equivalent terms with a rationale. RapidFuzz suggestions are optional.
3. In Manual annotation, select a job, add rows for explicit skills using the searchable vocabulary, assign Required or Preferred and copy exact evidence. Save drafts or explicitly mark reviewed. Mark a zero-skill job only after reading the entire description.
4. Reveal the original predictions after review. Dashboard shows reviewed-job metrics and coverage. Use Edit annotations to revise a completed job, Validate annotations to check the changes, and save or cancel explicitly. The history records saved revisions.
5. After all reviews, inspect actual errors and confirm three recurring patterns with two or three examples from different job IDs per pattern.
6. Exports unlock after review and error analysis. Download or save the source-backed CSVs, Excel workbook and one-page PDF.

The authoritative review checkpoint stores completion, annotations, aliases, revision history and pattern confirmations in JSON. CSVs are generated as audit-friendly projections. Dataset fingerprints prevent mixing reviews for different data. The final report cannot be generated until review and confirmation are complete.

See [evaluation methodology](docs/01_evaluation_methodology.md), [annotation guidelines](docs/02_annotation_guidelines.md), [synonym policy](docs/03_synonym_policy.md), [metrics definitions](docs/04_metrics_definition.md), [error analysis](docs/05_error_analysis.md), [improvement proposal](docs/06_improvement_proposal.md), [AI disclosure](docs/07_ai_usage_disclosure.md) and [validation checklist](docs/08_validation_checklist.md).

