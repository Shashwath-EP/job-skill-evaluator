# Improvement proposal

## My proposed solution

My first change would be to make the tagging process requirement-aware, because this could reduce unrelated predictions and missed skills.

- I would check each job description for explicit skill mentions before generating tags.
- I would identify whether each mentioned skill is required or preferred.
- I would normalize approved synonyms and return only skills from the given vocabulary.
- I would retain the exact supporting text with each tag so it can be checked.

## How I would test it

I would run the updated process on the same 50 descriptions and keep the input dataset fingerprint, human annotations, vocabulary, synonym mappings and evaluation rules fixed. I would compare the original and updated predictions using the same correct, wrong and missing counts, micro precision, recall, F1, exact match and missed required and preferred skill counts.

I would also check the previously identified error examples and report both any measurable improvements and any regressions. I would only claim an improvement after seeing the results of the test.

