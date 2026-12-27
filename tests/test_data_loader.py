import pytest
from src.data_loader import load_dataset

def test_supplied_csv():
    d = load_dataset("data/input/job-descriptions-tagged.csv", "data/input/skill-list.csv")
    assert len(d.jobs) == 50
    assert len(d.skills) == 54
    assert sum(len(j.tags) for j in d.jobs) == 200

def test_invalid_headers():
    with pytest.raises(ValueError):
        load_dataset(b"id,description\n1,Text", b"skill\nPython")

