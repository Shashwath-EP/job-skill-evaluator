from src.metrics import calculate

def test_micro_metrics():
    result = calculate(8, 2, 4, 1, 3)
    assert result["precision"] == 0.8
    assert result["recall"] == 8 / 12
    assert result["f1"] == 16 / 22
    assert result["exact_match_rate"] == 1 / 3

def test_undefined_metrics():
    assert calculate(0, 0, 1)["precision"] is None
    assert calculate(0, 0, 1)["f1"] == 0
    assert calculate(0, 0, 0, 1, 1)["exact_match_rate"] == 1
    assert calculate(0, 0, 0)["f1"] is None

