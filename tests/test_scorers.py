import pytest

from aiharness.scorers import get_scorer


@pytest.mark.parametrize(
    "name,out,exp,score",
    [
        ("exact_match", " au ", "Au", 1.0),
        ("exact_match", "Gold", "Au", 0.0),
        ("contains", "It is PARIS.", "paris", 1.0),
        ("regex", "code 404 here", r"\b404\b", 1.0),
        ("regex", "code 4040", r"\b404\b", 0.0),
        ("numeric", "17 * 3 = 51", "51", 1.0),
        ("numeric", "no digits", "51", 0.0),
        ("json_valid", '{"name": "a", "age": 1}', "name,age", 1.0),
        ("json_valid", '{"name": "a"}', "name,age", 0.0),
        ("json_valid", "not json", None, 0.0),
    ],
)
def test_scorers(name, out, exp, score):
    assert get_scorer(name)(out, exp) == score


def test_unknown_scorer():
    with pytest.raises(ValueError):
        get_scorer("nope")
