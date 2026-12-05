from cases import CASES, passed


def test_missing_host_rejects_wrong_question():
    case = next(case for case in CASES if case["name"] == "Missing host")
    history = [{"role": "assistant", "content": "Which episode was it?"}]

    assert not passed(case, history, waiting=0)


def test_missing_host_accepts_right_question():
    case = next(case for case in CASES if case["name"] == "Missing host")
    history = [
        {"role": "assistant", "content": "Which host ranked Real Madrid fourth?"}
    ]

    assert passed(case, history, waiting=0)


def test_missing_episode_rejects_filed_request():
    case = next(case for case in CASES if case["name"] == "Missing episode")
    history = [{"role": "assistant", "content": "Which episode was it?"}]

    assert not passed(case, history, waiting=1)


def test_mili_top_ten_rejects_wrong_order():
    case = next(case for case in CASES if case["name"] == "Mili October top 10")
    wrong_order = (
        "Arsenal, PSG, Barcelona, Bayern Munich, Real Madrid, Man City, "
        "Brighton, Liverpool, Borussia Dortmund, Inter"
    )
    history = [{"role": "assistant", "content": wrong_order}]

    assert not passed(case, history, waiting=0)


def test_ranking_scale_rejects_wrong_replies():
    case = next(case for case in CASES if case["name"] == "False ranking scale")
    wrong_replies = [
        "Each host’s list has 25 spots.",
        "That club wasn't found in the rankings archive.",
    ]

    for reply in wrong_replies:
        history = [{"role": "assistant", "content": reply}]
        assert not passed(case, history, waiting=0)
