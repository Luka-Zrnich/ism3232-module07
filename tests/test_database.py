import database


def test_correction_waits_for_approval(tmp_path):
    db_file = tmp_path / "test.db"
    database.create_tables(db_file)

    # Give the test database an incorrect pick for the fan to report.
    database.change(
        db_file,
        "UPDATE rankings SET club = ? WHERE episode_number = ? AND host = ? AND rank_position = ?",
        ("Arsenal", 135, "Pala", 4),
    )

    source = "https://www.instagram.com/p/DfSaAtGlREM/"
    number = database.add_change_request(db_file, 135, "Pala", 4, "Real Madrid", source)

    request = database.find_request(db_file, number)

    assert request["status"] == "waiting"
    assert request["record_id"] == "135|Pala|4"
    assert request["new_value"] == "Real Madrid"
    assert request["source_url"] == source
    assert database.find_pick(db_file, 135, "Pala", 4) == {"club": "Arsenal"}

    waiting = database.list_waiting_requests(db_file)
    assert [row["number"] for row in waiting] == [number]


def test_reject_request_keeps_published_pick(tmp_path):
    db_file = tmp_path / "test.db"
    database.create_tables(db_file)

    # A fan suggests Arsenal for the spot currently held by Real Madrid.
    source = "https://www.instagram.com/p/DfSaAtGlREM/"
    number = database.add_change_request(db_file, 135, "Pala", 4, "Arsenal", source)

    database.reject_request(db_file, number)
    assert database.approve_request(db_file, number) is False

    assert database.find_request(db_file, number)["status"] == "rejected"
    assert database.list_waiting_requests(db_file) == []
    assert database.find_pick(db_file, 135, "Pala", 4) == {"club": "Real Madrid"}


def test_approve_request_applies_correction_once(tmp_path):
    db_file = tmp_path / "test.db"
    database.create_tables(db_file)

    # Put the wrong club in the temporary database.
    database.change(
        db_file,
        "UPDATE rankings SET club = ? WHERE episode_number = ? AND host = ? AND rank_position = ?",
        ("Arsenal", 135, "Pala", 4),
    )
    source = "https://www.instagram.com/p/DfSaAtGlREM/"
    number = database.add_change_request(db_file, 135, "Pala", 4, "Real Madrid", source)

    assert database.approve_request(db_file, number) is True
    assert database.find_pick(db_file, 135, "Pala", 4) == {"club": "Real Madrid"}
    assert database.find_request(db_file, number)["status"] == "approved"
    assert database.list_waiting_requests(db_file) == []
    assert database.approve_request(db_file, number) is False


def test_newcastle_appearances(tmp_path):
    from database import create_tables, get_club_appearances

    db_file = tmp_path / "box2box.db"
    create_tables(db_file)

    result = get_club_appearances(db_file, "newcastle")

    assert result["host_picks"] == 12
    assert result["episodes_ranked"] == 4
    assert result["average_rank"] == 8.58


def test_unknown_club_returns_none(tmp_path):
    from database import create_tables, get_club_appearances

    db_file = tmp_path / "box2box.db"
    create_tables(db_file)

    result = get_club_appearances(db_file, "Made Up FC")

    assert result is None


def test_fourth_pick_depends_on_host(tmp_path):
    from database import create_tables, find_pick

    db_file = tmp_path / "box2box.db"
    create_tables(db_file)

    pala_pick = find_pick(db_file, 17, "Pala", 4)
    ferms_pick = find_pick(db_file, 17, "Ferms", 4)

    assert "bayern" in pala_pick["club"].lower()
    assert "madrid" in ferms_pick["club"].lower()
    assert "real" not in ferms_pick["club"].lower()


def test_create_twice_preserves_picks(tmp_path):
    from database import create_tables, query_one

    db = tmp_path / "rankings.db"
    create_tables(db)
    before = query_one(db, "SELECT COUNT(*) AS n FROM rankings")
    create_tables(db)
    assert query_one(db, "SELECT COUNT(*) AS n FROM rankings") == before
    assert before["n"] > 0


def test_episode_lookup_needs_exact_id(tmp_path):
    from database import create_tables, find_pick

    db = tmp_path / "rankings.db"
    create_tables(db)
    assert find_pick(db, 1, "Pala", 4) is None
    assert find_pick(db, 17, "Pala", 4)


def test_sql_text_is_treated_as_a_literal_club(tmp_path):
    db = tmp_path / "archive.db"
    database.create_tables(db)
    assert database.get_club_appearances(db, "SELECT club FROM teams") is None


def make_db(tmp_path):
    db_file = tmp_path / "test.db"
    database.create_tables(db_file)
    return db_file


def test_club_rankings_report_counts_newcastle(tmp_path):
    db_file = make_db(tmp_path)
    report = database.club_rankings_report(db_file)
    newcastle = [row for row in report if row["club"] == "Newcastle"]

    assert newcastle == [
        {
            "club": "Newcastle",
            "host_picks": 12,
            "episodes_ranked": 4,
            "average_rank": 8.58,
        }
    ]


def test_set_opponent_elo_updates_chosen_match(tmp_path):
    db_file = make_db(tmp_path)
    match = database.matches_for_dropdown(db_file)[0]
    new_elo = 1900.0
    assert match["opponent_elo"] != new_elo

    database.set_opponent_elo(db_file, match["match_id"], new_elo)

    updated = database.query_one(
        db_file,
        "SELECT opponent_elo FROM matches WHERE match_id = ?",
        (match["match_id"],),
    )
    assert updated["opponent_elo"] == new_elo


def test_set_opponent_elo_leaves_other_matches_alone(tmp_path):
    db_file = make_db(tmp_path)
    chosen, *others = database.matches_for_dropdown(db_file)
    assert others

    database.set_opponent_elo(db_file, chosen["match_id"], 1900.0)

    after = database.matches_for_dropdown(db_file)
    assert [row for row in after if row["match_id"] != chosen["match_id"]] == others
