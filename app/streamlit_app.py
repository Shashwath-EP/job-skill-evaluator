import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.annotation import ReviewStore, ANNOTATION_FIELDS, csv_bytes, validate_annotations
from src.data_loader import load_dataset
from src.normalizer import Normalizer
from src.evaluator import evaluate
from src.metrics import display
from src.error_analysis import candidates, example_id, validate_patterns
from src.report_generator import build_exports, save_exports

st.set_page_config(page_title="Job Skill Evaluator", layout="wide", page_icon="📋")

with st.sidebar:
    st.title("Skill evaluation")
    with st.expander("Dataset", expanded=False):
        job_file = st.file_uploader("Job descriptions CSV", type="csv", max_upload_size=2048)
        skill_file = st.file_uploader("Valid skills CSV", type="csv", max_upload_size=2048)
    if bool(job_file) != bool(skill_file):
        st.info("Upload both files or use the supplied dataset.")
        st.stop()
try:
    jobs_source = job_file.getvalue() if job_file else ROOT / "data/input/job-descriptions-tagged.csv"
    skills_source = skill_file.getvalue() if skill_file else ROOT / "data/input/skill-list.csv"
    dataset = load_dataset(jobs_source, skills_source)
    # Identical inputs reopen the same review; a different upload gets a separate workspace.
    supplied = load_dataset(ROOT / "data/input/job-descriptions-tagged.csv", ROOT / "data/input/skill-list.csv")
    is_supplied = dataset.fingerprint == supplied.fingerprint
    working = ROOT / "data/working" if is_supplied else ROOT / "data/working" / dataset.fingerprint
    store = ReviewStore(working / "review-state.json", dataset)
    normalizer = Normalizer(dataset.skills, store.state["aliases"])
except (ValueError, OSError, UnicodeError, json.JSONDecodeError) as error:
    st.error(str(error))
    st.stop()

reviewed = len(store.reviewed_ids())
with st.sidebar:
    st.caption("REVIEW PROGRESS")
    st.progress(reviewed / len(dataset.jobs), text=f"{reviewed} of {len(dataset.jobs)} jobs reviewed")
    page = st.radio("Workflow", ["Data audit", "Synonyms", "Manual annotation", "Dashboard", "Error analysis", "Exports"], index=2)
    st.divider()
    with st.expander("Review backup"):
        st.download_button("Download review backup", json.dumps(store.state, indent=2, ensure_ascii=False), "review-state.json", "application/json", width="stretch")
        st.download_button("Download annotation CSV", csv_bytes(store.annotation_rows(), ANNOTATION_FIELDS), "human-annotations.csv", "text/csv", width="stretch")
        st.caption("Back up progress regularly. Hosted app storage can reset.")
        backup = st.file_uploader("Restore a review backup", type="json", key=f"restore-{dataset.fingerprint}")
        if backup is not None:
            confirm_restore = st.checkbox("Replace this dataset's saved review with the uploaded backup")
            if st.button("Restore backup", disabled=not confirm_restore):
                try:
                    store.restore(backup.getvalue())
                    st.session_state["restored_backup"] = True
                    st.rerun()
                except (ValueError, OSError) as error:
                    st.error(str(error))
        if st.session_state.pop("restored_backup", False):
            st.success("Review backup restored.")

if page == "Data audit":
    st.title("Input validation")
    c1, c2, c3 = st.columns(3)
    c1.metric("Jobs", len(dataset.jobs))
    c2.metric("Vocabulary skills", len(dataset.skills))
    c3.metric("Raw predictions", sum(len(j.tags) for j in dataset.jobs))
    st.success("CSV structure is valid.")
    st.dataframe(pd.DataFrame([{"jd_id": j.jd_id, "title": j.title, "company": j.company, "description": j.description} for j in dataset.jobs]), hide_index=True)
    st.dataframe(pd.DataFrame({"skill": dataset.skills}), hide_index=True)
    with st.expander("Validation findings and aggregate prediction vocabulary"):
        st.write(list(dataset.warnings) or ["No findings."])
    st.caption(f"Dataset SHA-256: {dataset.fingerprint}")

elif page == "Synonyms":
    st.title("Approve strict synonyms")
    st.info("Choose equivalents only when their meanings match across all jobs. Suggestions never approve mappings.")
    unknown = sorted({tag for job in dataset.jobs for tag in job.tags if not normalizer.normalize(tag)})
    if unknown:
        source = st.selectbox("Unmapped model tag", unknown)
        st.caption("Candidate matches: " + ", ".join(normalizer.suggestions(source)))
        with st.form("alias-form"):
            canonical = st.selectbox("Canonical vocabulary skill", [""] + sorted(dataset.skills))
            rationale = st.text_area("Reason for equivalence")
            if st.form_submit_button("Approve mapping"):
                try:
                    store.set_aliases(store.state["aliases"] + [{"source": source, "canonical": canonical, "rationale": rationale}])
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
    if store.state["aliases"]:
        st.dataframe(pd.DataFrame(store.state["aliases"]), hide_index=True)
        remove = st.selectbox("Remove approved alias", [""] + [row["source"] for row in store.state["aliases"]])
        if st.button("Remove mapping", disabled=not remove):
            store.set_aliases([row for row in store.state["aliases"] if row["source"] != remove])
            st.rerun()
    else:
        st.caption("No aliases approved yet.")

elif page == "Manual annotation":
    st.title("Manual annotation")
    job_ids = [job.jd_id for job in dataset.jobs]
    default_id = next((i for i, jd_id in enumerate(job_ids) if jd_id not in store.reviewed_ids()), 0)
    selected = st.selectbox("Job description", job_ids, index=default_id,
                            format_func=lambda jd_id: f"{jd_id} {'✓' if jd_id in store.reviewed_ids() else '·'}",
                            key=f"job-{dataset.fingerprint}")
    job = next(j for j in dataset.jobs if j.jd_id == selected)
    review = store.get(selected)
    editor_key = f"annotation-{dataset.fingerprint}-{selected}"
    editing_key = f"{editor_key}-editing"
    reset_key = f"{editor_key}-reset"
    editing_review = st.session_state.get(editing_key, False)
    columns = ["skill", "requirement", "evidence", "note"]
    saved = pd.DataFrame(review["rows"], columns=columns)
    st.subheader(f"{job.title} · {job.company}")
    st.write(job.description)
    if review["complete"] and not editing_review:
        st.success("Review complete. Original model predictions are now visible.")
        st.write("**Your saved annotations**")
        st.dataframe(saved, hide_index=True, width="stretch")
        if st.button("Edit annotations", type="primary", key=f"{editor_key}-edit"):
            st.session_state[editing_key] = True
            st.session_state[reset_key] = st.session_state.get(reset_key, 0) + 1
            st.rerun()
        st.write("**Original model tags**")
        st.code(job.model_tags or "(none)")
        labels, _, _ = evaluate(dataset, store, normalizer)
        st.dataframe(pd.DataFrame([r for r in labels if r["jd_id"] == selected]), hide_index=True)
    else:
        if editing_review:
            st.info("Editing a completed review. The saved annotations remain active until you explicitly save your changes.")
        else:
            st.info("Choose explicit vocabulary skills and paste exact supporting excerpts. Default ambiguous requirement levels to Required. Model predictions are hidden until completion.")
        st.subheader("Edit skill annotations")
        st.caption("Click a cell to edit its skill, requirement, evidence or note. Use the + row control to add a skill, or select a row and delete it to remove a skill. Validate your work and save before switching jobs.")
        st.caption(f"Saved annotations: {len(saved)}. Each skill can appear only once.")
        form_key = f"{editor_key}-{len(review['history'])}-{st.session_state.get(reset_key, 0)}"
        with st.form(form_key, enter_to_submit=False):
            edited = st.data_editor(saved, num_rows="dynamic", hide_index=True, width="stretch",
                column_config={
                    "skill": st.column_config.SelectboxColumn("Vocabulary skill", options=sorted(dataset.skills), required=True),
                    "requirement": st.column_config.SelectboxColumn("Requirement", options=["Required", "Preferred"], default="Required", required=True),
                    "evidence": st.column_config.TextColumn("Exact evidence", required=True, width="large"),
                    "note": st.column_config.TextColumn("Review note", width="medium"),
                })
            zero = st.checkbox("I confirm this job has no valid skill mentions", value=False)
            validate = st.form_submit_button("Validate annotations")
            save = st.form_submit_button("Save draft")
            complete = st.form_submit_button(
                "Save changes and confirm review" if editing_review else "Mark reviewed and reveal predictions",
                type="primary",
            )
            cancel = st.form_submit_button("Cancel editing" if editing_review else "Discard unsaved changes")
            if cancel:
                st.session_state.pop(editing_key, None)
                st.session_state[reset_key] = st.session_state.get(reset_key, 0) + 1
                st.rerun()
            if validate or save or complete:
                rows = edited.fillna("").to_dict("records")
                try:
                    if rows and zero:
                        raise ValueError("Uncheck the zero-skill confirmation when annotations are present.")
                    if (complete or validate) and not rows and not zero:
                        raise ValueError("Confirm zero valid skill mentions before completing an empty annotation.")
                    clean = validate_annotations(job, rows, dataset.skills)
                    if validate:
                        st.success(f"Validation passed for {len(clean)} skills. Check the meaning and requirement level, then save or confirm the review.")
                    else:
                        store.save(job, clean, complete)
                        st.session_state.pop(editing_key, None)
                        st.session_state[reset_key] = st.session_state.get(reset_key, 0) + 1
                        st.rerun()
                except ValueError as error:
                    st.error(str(error))
    with st.expander("Review history"):
        st.write(review.get("history", []) or "No revisions.")

elif page == "Dashboard":
    st.title("Evaluation overview")
    st.caption("Human-reviewed skill identification performance")
    labels, per_job, totals = evaluate(dataset, store, normalizer)
    with st.container(border=True):
        coverage, exact = st.columns(2)
        coverage.metric("Review coverage", f"{reviewed} / {len(dataset.jobs)}")
        exact.metric("Exact-match jobs", f"{totals['exact_matches']} / {reviewed}" if reviewed else "N/A")
        st.progress(reviewed / len(dataset.jobs), text=f"{reviewed / len(dataset.jobs):.0%} reviewed")
        if reviewed < len(dataset.jobs):
            st.caption("Provisional results · Only reviewed descriptions are included.")
        else:
            st.caption("All descriptions reviewed.")
    if not reviewed:
        st.info("Complete your first job to see results.")
        st.stop()
    st.subheader("Performance")
    for column, key, label in zip(st.columns(4), ["precision", "recall", "f1", "exact_match_rate"], ["Precision", "Recall", "F1 score", "Exact match"]):
        column.metric(label, display(totals[key]), border=True)
    st.subheader("Evaluation results")
    for column, key, label in zip(st.columns(3), ["correct", "wrong", "missing"], ["Correct", "Wrong", "Missing"]):
        column.metric(label, totals[key], border=True)
    plot_data = pd.DataFrame({"Result": ["Correct", "Wrong", "Missing"], "Count": [totals["correct"], totals["wrong"], totals["missing"]]})
    chart, impact = st.columns([2, 1])
    with chart:
        with st.container(border=True):
            figure = px.bar(plot_data, x="Count", y="Result", orientation="h", color="Result",
                            color_discrete_map={"Correct": "#17685B", "Wrong": "#BA534D", "Missing": "#C68B36"},
                            text="Count")
            figure.update_traces(textposition="outside", cliponaxis=False)
            figure.update_layout(showlegend=False, height=270, margin=dict(l=8, r=45, t=12, b=10),
                                 xaxis_title=None, yaxis_title=None, yaxis=dict(autorange="reversed"))
            st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})
    with impact:
        with st.container(border=True):
            st.markdown("**Missing skill impact**")
            st.metric("Required skills", totals["missed_required"])
            st.metric("Preferred skills", totals["missed_preferred"])
    st.subheader("Review details")
    jobs_tab, comparison_tab = st.tabs(["Per-job results", "Skill comparison"])
    with jobs_tab:
        job_results = pd.DataFrame(per_job)[["jd_id", "correct", "wrong", "missing", "precision", "recall", "f1", "exact_matches"]]
        for metric in ("precision", "recall", "f1"):
            job_results[metric] = job_results[metric].map(lambda value: "N/A" if pd.isna(value) else display(value))
        job_results["exact_matches"] = job_results["exact_matches"].map({1: "Yes", 0: "No"})
        job_results.columns = ["JD ID", "Correct", "Wrong", "Missing", "Precision", "Recall", "F1", "Exact match"]
        st.dataframe(job_results, hide_index=True, width="stretch")
    with comparison_tab:
        choice = st.selectbox("Inspect reviewed job", sorted(store.reviewed_ids()))
        job = next(j for j in dataset.jobs if j.jd_id == choice)
        st.markdown(f"**{job.title} · {job.company}**")
        st.write(job.description)
        st.caption("Original model predictions")
        st.code(job.model_tags or "(none)")
        st.dataframe(pd.DataFrame([r for r in labels if r["jd_id"] == choice]), hide_index=True, width="stretch")

elif page == "Error analysis":
    st.title("Recurring error patterns")
    if reviewed != len(dataset.jobs):
        st.info("Complete all job reviews to confirm recurring patterns.")
        st.stop()
    labels, _, _ = evaluate(dataset, store, normalizer)
    errors = candidates(labels)
    st.dataframe(pd.DataFrame(errors), hide_index=True)
    choices = [example_id(row) for row in errors]
    prior = store.state["patterns"]
    with st.form(f"patterns-{dataset.fingerprint}"):
        patterns = []
        for index in range(3):
            previous = prior[index] if index < len(prior) else {"name": "", "explanation": "", "examples": []}
            st.subheader(f"Pattern {index + 1}")
            name = st.text_input("Pattern name", previous["name"], key=f"name-{index}", max_chars=70)
            explanation = st.text_area("Explain the recurring mistake using the source descriptions", previous["explanation"], key=f"explain-{index}", max_chars=350)
            examples = st.multiselect("Select two or three actual errors from different jobs", choices, default=[e for e in previous["examples"] if e in choices], key=f"examples-{index}", max_selections=3)
            patterns.append(dict(name=name, explanation=explanation, examples=examples))
        if st.form_submit_button("Confirm patterns", type="primary"):
            try:
                store.state["patterns"] = validate_patterns(patterns, labels)
                store.persist()
                st.success("Confirmed patterns saved.")
            except ValueError as error:
                st.error(str(error))

else:
    st.title("Final evaluation exports")
    if reviewed != len(dataset.jobs):
        st.info(f"Review {len(dataset.jobs) - reviewed} remaining jobs to unlock final exports.")
        st.stop()
    labels, per_job, totals = evaluate(dataset, store, normalizer)
    try:
        exports = build_exports(dataset, store, labels, per_job, totals)
    except ValueError as error:
        st.info(str(error))
        st.stop()
    st.success("All job reviews and recurring patterns are confirmed.")
    if st.button("Save all files to data/output", type="primary"):
        output = ROOT / "data/output" if is_supplied else ROOT / "data/output" / dataset.fingerprint
        save_exports(output, exports)
        st.success("Final files saved.")
    for filename, content in exports.items():
        mime = {"pdf": "application/pdf", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "csv": "text/csv"}[filename.rsplit(".", 1)[-1]]
        st.download_button(f"Download {filename}", content, filename, mime)

