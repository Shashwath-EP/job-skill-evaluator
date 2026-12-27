# Synonym policy

Normalize surrounding whitespace and case, then apply approved globally consistent equivalent terms. Maintain the source, canonical vocabulary skill and rationale in the synonym CSV.

Possible equivalents for human review include Excel / Microsoft Excel and Postgres / PostgreSQL. Broad or context-dependent terms such as API / REST APIs are not strict synonyms. RapidFuzz may suggest candidate terms for inspection only. No fuzzy match automatically changes a prediction or annotation.

Keep every raw tag, including unrecognized terms. After approved mapping, an unmapped tag counts as Wrong. Multiple raw aliases that resolve to the same canonical skill count once per JD.

