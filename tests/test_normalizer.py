import pytest
from src.normalizer import Normalizer

def test_only_approved_aliases():
    n = Normalizer(["Microsoft Excel", "REST APIs"], [{"source": "Excel", "canonical": "Microsoft Excel", "rationale": "Same product"}])
    assert n.normalize(" excel ") == "Microsoft Excel"
    assert n.normalize("REST APIs") == "REST APIs"
    assert n.normalize("API") is None

def test_invalid_alias():
    with pytest.raises(ValueError):
        Normalizer(["Python"], [{"source": "Py", "canonical": "Not valid", "rationale": "?"}])

