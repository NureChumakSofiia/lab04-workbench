from eval.sus import sus_score


def test_sus():
    assert sus_score([4, 2] * 5) == 75
