# Error analysis

Once all jobs are reviewed, inspect Wrong and Missing rows alongside original descriptions, requirement levels and evidence. Group recurring mistakes into patterns supported by the labels, such as unsupported predictions, omitted required/preferred skills or actual synonym mistakes.

Confirm three distinct patterns with names and explanations and two or three examples from at least two different jd_id values each. The application validates that each example is an actual observed error. Review whether a selected example supports its claimed pattern. Errors and patterns are exported to CSV, Excel and PDF.

## Completed evaluation

All 50 job descriptions were reviewed and three patterns were confirmed by the human reviewer.

The evaluation found 172 Correct, 28 Wrong and 56 Missing skills. Precision was 86.00%, recall was 75.44% and F1 was 80.37%. Four of the 50 descriptions matched exactly (8.00%). Of the missing skills, 26 were required and 30 were preferred.

### 1. Unsupported skill predictions

The model predicts skills that are not supported by the job description, including unrelated technical skills and soft skills. These false positives introduce irrelevant information and reduce tagging precision.

- JD003: Leadership was predicted but was not mentioned in the backend developer description.
- JD004: SAP was predicted but was absent from the content writer description.
- JD007: Kubernetes was predicted but was absent from the finance description.

### 2. Missing required skills

The model sometimes fails to identify explicitly stated required skills, even when they appear in clearly defined requirement lists. These omissions exclude essential job qualifications.

- JD002: React was listed among the tools used every day.
- JD043: PostgreSQL appeared in the explicit required skills list.
- JD044: Copy Editing appeared in the explicit required skills list.

### 3. Missing preferred skills

The model overlooks optional skills introduced through phrases such as nice to have, bonus, and a plus. These are valid mentions under the evaluation methodology, and their omission reduces recall.

- JD001: Data Cleaning was described as a plus.
- JD017: GST was described as a bonus.
- JD045: Canva was explicitly described as nice to have.

The results use the saved, human-approved synonym map and annotations. The requirement classifications for JD006, JD013 and JD030 were revised before the final evaluation.

