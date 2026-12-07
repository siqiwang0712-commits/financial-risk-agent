import pytest

from research.finriskbench.challenge import challenge, score


def test_stale_attribution():
    tasks, answers = challenge()
    assert len(tasks) == len(answers) > 0
    predictions = [{"key": t["key"], "supported": None} for t in tasks]
    assert score(predictions, answers)["conditional_error"] is None
    for row in predictions:
        row["supported"] = answers[row["key"]] == "match"
    assert score(predictions, answers)["conditional_error"] == 0
    predictions[0] = predictions[1]
    with pytest.raises(ValueError):
        score(predictions, answers)
