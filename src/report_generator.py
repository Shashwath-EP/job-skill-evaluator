from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from .annotation import ANNOTATION_FIELDS, atomic_write, csv_bytes
from .error_analysis import validate_patterns, example_id
from .evaluator import LABEL_FIELDS
from .metrics import display

IMPROVEMENT = ("Use a requirement-aware tagging process: identify explicit mentions, distinguish required "
               "from preferred, normalize approved synonyms, restrict output to the vocabulary and retain evidence. "
               "Retest on the same descriptions and frozen human annotations using the same metrics; compare results "
               "before claiming improvement.")

def _workbook(sheets):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, columns, rows in sheets:
        sheet = workbook.create_sheet(title)
        sheet.append(columns)
        for row in rows:
            sheet.append([row.get(column) for column in columns])
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="173F4F")
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for index, column in enumerate(columns, 1):
            sheet.column_dimensions[get_column_letter(index)].width = min(65, max(16, len(column) + 2))
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()

def _pdf(totals, patterns):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfgen import canvas
    from reportlab.platypus import KeepInFrame, Paragraph, Spacer
    buffer = BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#173F4F")
    styles["Heading2"].textColor = colors.HexColor("#173F4F")
    body = styles["BodyText"]
    body.fontSize, body.leading = 10, 13
    story = [Paragraph("AI Job Skill Tagging Evaluation", styles["Title"]),
             Paragraph(f"Completed review of {totals['reviewed']} job descriptions", body), Spacer(1, 8)]
    def section(title, paragraph):
        story.extend([Paragraph(title, styles["Heading2"]), Paragraph(escape(paragraph), body), Spacer(1, 4)])
    section("Methodology", "Human reviewers annotated explicit vocabulary skills with required/preferred status and evidence before seeing model tags. Approved strict aliases were applied; distinct skills were compared per job. Unmapped predictions counted as wrong.")
    section("Performance", f"Correct {totals['correct']}  |  Wrong {totals['wrong']}  |  Missing {totals['missing']} "
            f"(required {totals['missed_required']}, preferred {totals['missed_preferred']}). "
            f"Precision {display(totals['precision'])}; recall {display(totals['recall'])}; "
            f"F1 {display(totals['f1'])}; exact match {totals['exact_matches']}/{totals['reviewed']} "
            f"({display(totals['exact_match_rate'])}).")
    for i, pattern in enumerate(patterns, 1):
        section(f"Pattern {i}: {escape(pattern['name'])}", pattern["explanation"] + " Examples: " + "; ".join(pattern["examples"]))
    section("Recommendation and retest", IMPROVEMENT)
    frame = KeepInFrame(width-72, height-72, story, mode="shrink")
    _, actual_height = frame.wrapOn(page, width-72, height-72)
    frame.drawOn(page, 36, height-36-actual_height)
    page.showPage()
    page.save()
    return buffer.getvalue()

def build_exports(dataset, store, labels, per_job, totals):
    if totals["reviewed"] != len(dataset.jobs) or store.reviewed_ids() != {job.jd_id for job in dataset.jobs}:
        raise ValueError("All jobs must be reviewed before final exports.")
    patterns = validate_patterns(store.state["patterns"], labels)
    error_index = {example_id(row): row for row in labels}
    errors = []
    for pattern in patterns:
        for example in pattern["examples"]:
            row = error_index[example]
            errors.append({"pattern": pattern["name"], "explanation": pattern["explanation"], **row})
    annotations = store.annotation_rows()
    metrics = [{key: "N/A" if value is None else value for key, value in totals.items()}]
    per_job_export = [{key: "N/A" if value is None else value for key, value in row.items()} for row in per_job]
    jobs = [dict(jd_id=job.jd_id, title=job.title, company=job.company,
                 description=job.description, model_tags=job.model_tags) for job in dataset.jobs]
    reviews = [{"jd_id": job.jd_id, "complete": store.get(job.jd_id)["complete"]} for job in dataset.jobs]
    aliases = store.state["aliases"]
    error_fields = ["pattern", "explanation"] + LABEL_FIELDS
    metric_fields = list(totals)
    job_fields = list(per_job[0]) if per_job else []
    sheets = [
        ("Annotations", ANNOTATION_FIELDS, annotations), ("Labels", LABEL_FIELDS, labels),
        ("Overall metrics", metric_fields, metrics), ("Per job", job_fields, per_job_export),
        ("Error analysis", error_fields, errors), ("Source predictions", list(jobs[0]), jobs),
        ("Review status", ["jd_id", "complete"], reviews),
        ("Synonyms", ["source", "canonical", "rationale"], aliases),
        ("Validation", ["finding"], [{"finding": w} for w in dataset.warnings]),
        ("Methodology", ["item", "definition"], [
            {"item": "Dataset fingerprint", "definition": dataset.fingerprint},
            {"item": "Precision", "definition": "Correct / (Correct + Wrong)"},
            {"item": "Recall", "definition": "Correct / (Correct + Missing)"},
            {"item": "F1", "definition": "2 × Correct / (2 × Correct + Wrong + Missing)"},
            {"item": "Exact match", "definition": "Jobs with no Wrong or Missing tags / reviewed jobs"},
            {"item": "Improvement and retest", "definition": IMPROVEMENT},
        ]),
    ]
    return {
        "human-annotations.csv": csv_bytes(annotations, ANNOTATION_FIELDS),
        "evaluation-labels.csv": csv_bytes(labels, LABEL_FIELDS),
        "metrics.csv": csv_bytes(metrics, metric_fields),
        "per-job-results.csv": csv_bytes(per_job_export, job_fields),
        "error-analysis.csv": csv_bytes(errors, error_fields),
        "evaluation-results.xlsx": _workbook(sheets),
        "final-report.pdf": _pdf(totals, patterns),
    }

def save_exports(directory, exports):
    for filename, data in exports.items():
        atomic_write(Path(directory) / filename, data)

