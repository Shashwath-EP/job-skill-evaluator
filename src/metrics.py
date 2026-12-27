def ratio(numerator, denominator):
    return numerator / denominator if denominator else None

def calculate(correct, wrong, missing, exact_matches=0, reviewed=0):
    return {"correct": correct, "wrong": wrong, "missing": missing,
            "precision": ratio(correct, correct + wrong),
            "recall": ratio(correct, correct + missing),
            "f1": ratio(2 * correct, 2 * correct + wrong + missing),
            "exact_matches": exact_matches, "reviewed": reviewed,
            "exact_match_rate": ratio(exact_matches, reviewed)}

def display(value):
    return "N/A" if value is None else f"{value:.1%}"

