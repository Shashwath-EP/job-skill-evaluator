def candidates(labels):
    return [row for row in labels if row["label"] in ("Wrong", "Missing")]

def example_id(row):
    return f'{row["jd_id"]} | {row["label"]} | {row["skill"]}'

def validate_patterns(patterns, labels):
    if len(patterns) != 3:
        raise ValueError("Confirm exactly three patterns.")
    available = {example_id(row): row for row in candidates(labels)}
    names = set()
    result = []
    for pattern in patterns:
        name = pattern["name"].strip()
        explanation = pattern["explanation"].strip()
        examples = pattern["examples"]
        if not name or name.casefold() in names or not explanation:
            raise ValueError("Pattern names must be unique and explanations are required.")
        if not 2 <= len(examples) <= 3 or len(set(examples)) != len(examples):
            raise ValueError("Choose two or three different error examples per pattern.")
        if any(example not in available for example in examples):
            raise ValueError("Every example must refer to an observed error.")
        if len({available[e]["jd_id"] for e in examples}) < 2:
            raise ValueError("Each recurring pattern needs errors from at least two jobs.")
        names.add(name.casefold())
        result.append({"name": name, "explanation": explanation, "examples": examples})
    return result

