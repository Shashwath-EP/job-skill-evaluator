from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from .annotation import ANNOTATION_FIELDS, atomic_write, csv_bytes
from .error_analysis import validate_patterns, example_id
from .evaluator import LABEL_FIELDS

IMPROVEMENT_INTRO = (
    "My first change would be to make the tagging process requirement-aware, because this could reduce "
    "unrelated predictions and missed skills."
)
IMPROVEMENT_STEPS = (
    "I would check each job description for explicit skill mentions before generating tags.",
    "I would identify whether each mentioned skill is required or preferred.",
    "I would normalize approved synonyms and return only skills from the given vocabulary.",
    "I would retain the exact supporting text with each tag so it can be checked.",
)
RETEST = (
    "I would run the updated process on the same job descriptions, keeping my human annotations, synonym "
    "mappings and evaluation rules fixed. I would compare precision, recall, F1, exact match and missed "
    "required and preferred skills with the current results, then check the previous error examples. "
    "I would only claim an improvement after seeing the results of that test."
)
IMPROVEMENT = " ".join((IMPROVEMENT_INTRO, *IMPROVEMENT_STEPS, RETEST))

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

def _pdf(totals, patterns, error_index, job_titles):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfgen import canvas
    from reportlab.platypus import KeepInFrame, Paragraph, Table, TableStyle

    buffer = BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margin = 32
    available_width = width - 2 * margin
    available_height = height - 2 * margin
    ink = colors.HexColor("#203332")
    accent = colors.HexColor("#17685B")
    title = ParagraphStyle("Report title", fontName="Helvetica-Bold", fontSize=18,
                           leading=22, textColor=ink, spaceAfter=6)
    heading = ParagraphStyle("Report heading", fontName="Helvetica-Bold", fontSize=11,
                             leading=13, textColor=accent, spaceBefore=6, spaceAfter=3)
    body = ParagraphStyle("Report body", fontName="Helvetica", fontSize=9.5,
                          leading=11.7, textColor=ink, spaceAfter=2)
    bullet = ParagraphStyle("Report bullet", parent=body, leftIndent=10, bulletIndent=0,
                            spaceAfter=1)
    example = ParagraphStyle("Report example", parent=body, leftIndent=10, spaceAfter=0)

    story = [
        Paragraph("AI Job Skill Tagging Evaluation", title),
        Paragraph(
            f"After completing the reviews of {totals['reviewed']} job descriptions from the given .csv file, "
            "I made a plan to annotate the data in the dashboard and generate the final evaluation report "
            "automatically using an evaluation report generator.", body),
        Paragraph("How it works", heading),
        Paragraph(
            "I built the dashboard using Streamlit. I first load and check the two CSV files containing the job "
            "descriptions, AI-generated tags and valid skill list. I review and approve synonym mappings, then "
            "read each description and annotate the skills manually. I mark each skill as required or preferred "
            "and copy the supporting text. Once I confirm a review, the dashboard reveals the original AI tags, "
            "compares them with my annotations and calculates the results. I can track how many jobs I have "
            "reviewed, edit previous annotations and view both the overall performance and each job's comparison. "
            "In Error analysis, I inspect the wrong and missing tags and select real examples by job ID. "
            "After confirming three patterns, the report generator produces the evaluation CSV, Excel workbook and PDF.",
            body),
        Paragraph("Evaluation rules", heading),
    ]
    rules = [
        "I include explicit mentions from the supplied skill list. Required and preferred skills both count.",
        "I mark nice-to-have skills as preferred and default unclear requirement levels to required.",
        "I use only approved synonym mappings, ignore case and surrounding spaces, and count each distinct skill once per job.",
        "Correct = predicted and supported. Wrong = predicted but unsupported or unmapped. Missing = present but not predicted.",
    ]
    story.extend(Paragraph(escape(rule), bullet, bulletText="•") for rule in rules)
    story.append(Paragraph("Performance", heading))
    correct, wrong, missing = (totals[key] for key in ("correct", "wrong", "missing"))
    predicted = correct + wrong
    annotated = correct + missing

    def percentage(value):
        return "N/A" if value is None else f"{value:.2%}"

    metrics = [
        ["Evaluation count", "Total", "Metric", "Calculation", "Result"],
        ["Correct tags", correct, "Precision", f"{correct} / {predicted}", percentage(totals["precision"])],
        ["Wrong tags", wrong, "Recall", f"{correct} / {annotated}", percentage(totals["recall"])],
        ["Missing skills", missing, "F1 score", f"{2 * correct} / {2 * correct + wrong + missing}", percentage(totals["f1"])],
        ["Missing required", totals["missed_required"], "Exact match", f"{totals['exact_matches']} / {totals['reviewed']}", percentage(totals["exact_match_rate"])],
        ["Missing preferred", totals["missed_preferred"], "Missed skill rate", f"{missing} / {annotated}", percentage(missing / annotated if annotated else None)],
    ]
    table = Table(metrics, colWidths=[available_width * fraction for fraction in (.28, .10, .21, .22, .19)])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("TEXTCOLOR", (0, 1), (-1, -1), ink),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F2F6F5"), colors.white]),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, accent),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, colors.HexColor("#D9E3E0")),
        ("LINEAFTER", (1, 1), (1, -1), 0.5, colors.HexColor("#D9E3E0")),
    ]))
    story.append(table)

    for i, pattern in enumerate(patterns, 1):
        story.append(Paragraph(f"Pattern {i} - {escape(pattern['name'])}", heading))
        story.append(Paragraph(escape(pattern["explanation"]), body))
        for identifier in pattern["examples"]:
            row = error_index[identifier]
            if row["label"] == "Wrong":
                description = f"{row['skill']} was predicted for {job_titles[row['jd_id']]}, but I found no valid support for it."
            else:
                evidence = " ".join(row["evidence"].split())
                if len(evidence) > 100:
                    evidence = evidence[:97].rstrip() + "..."
                description = f'I marked {row["skill"]} as {row["requirement"].lower()}, but it was missed. "{evidence}"'
            story.append(Paragraph(f"<b>{escape(row['jd_id'])}</b> - {escape(description)}", example))

    story.extend([
        Paragraph("My proposed solution", heading),
        Paragraph(escape(IMPROVEMENT_INTRO), body),
    ])
    story.extend(Paragraph(escape(step), bullet, bulletText="•") for step in IMPROVEMENT_STEPS)
    story.extend([
        Paragraph("How I would test it", heading),
        Paragraph(escape(RETEST), body),
    ])
    frame = KeepInFrame(available_width, available_height, story, mode="shrink")
    _, actual_height = frame.wrapOn(page, available_width, available_height)
    frame.drawOn(page, margin, height - margin - actual_height)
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
        "final-report.pdf": _pdf(totals, patterns, error_index, {job.jd_id: job.title for job in dataset.jobs}),
    }

def save_exports(directory, exports):
    for filename, data in exports.items():
        atomic_write(Path(directory) / filename, data)

