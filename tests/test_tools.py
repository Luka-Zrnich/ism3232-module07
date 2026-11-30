from database import create_tables
from tools import Box2BoxTools


def test_look_up_palas_fourth_pick(tmp_path):
    db_file = tmp_path / "box2box.db"
    create_tables(db_file)
    tools = Box2BoxTools(db_file)

    answer = tools.look_up_pick(17, " pala ", 4)

    assert answer.startswith("Pala ranked Bayern")
    assert answer.endswith(" #4 in Episode 17.")


def test_look_up_newcastle_appearances(tmp_path):
    db_file = tmp_path / "box2box.db"
    create_tables(db_file)
    tools = Box2BoxTools(db_file)

    answer = tools.look_up_club_appearances(" newcastle ")

    assert (
        answer == "Newcastle has 12 host picks across 4 episodes. Average rank: 8.58."
    )


def test_unknown_tool_refused():
    assert Box2BoxTools(":memory:").run("approve_request", {}, []) == "Unknown tool."


def test_missing_field_refused():
    result = Box2BoxTools(":memory:").run("look_up_pick", {"host": "Pala"}, [])
    assert "all the details" in result


def test_model_cannot_invent_a_club():
    history = [{"role": "user", "content": "How often was Inter picked?"}]
    result = Box2BoxTools(":memory:").run(
        "look_up_club_appearances", {"club": "Arsenal"}, history
    )
    assert "include each requested detail" in result


def test_fan_correction_waits(tmp_path):
    from database import find_pick, list_waiting_requests

    db = tmp_path / "test.db"
    create_tables(db)
    source = "https://www.instagram.com/p/DfSaAtGlREM/"
    history = [
        {"role": "user", "content": f"Correct Pala Episode 135 #4 to Arsenal {source}"}
    ]
    result = Box2BoxTools(db).run(
        "request_correction",
        {
            "host": "Pala",
            "episode_number": 135,
            "rank_position": 4,
            "club": "Arsenal",
            "source_url": source,
        },
        history,
    )
    assert "waiting" in result
    assert len(list_waiting_requests(db)) == 1
    assert find_pick(db, 135, "Pala", 4)["club"] == "Real Madrid"


def test_club_lookup_inside_sentence(tmp_path):
    db = tmp_path / "archive.db"
    create_tables(db)
    assert "12 host picks" in Box2BoxTools(db).look_up_club_appearances(
        "Who picked Newcastle?"
    )


def test_check_request_tracks_staff_decision(tmp_path):
    import database

    db = tmp_path / "archive.db"
    create_tables(db)
    number = database.add_change_request(
        db, 135, "Pala", 4, "Arsenal", "https://www.instagram.com/p/DfSaAtGlREM/"
    )
    tools = Box2BoxTools(db)
    history = [{"role": "user", "content": f"What happened to request #{number}?"}]
    args = {"number": number}
    assert "waiting" in tools.run("check_request", args, history)
    database.reject_request(db, number)
    assert "rejected" in tools.run("check_request", args, history)
