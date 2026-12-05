import sqlite3


def query_all(db_file, sql, values=()):
    """Run a SELECT and return all matching rows as dictionaries."""
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, values).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def query_one(db_file, sql, values=()):
    """Return the first matching row, or None if nothing matches."""
    rows = query_all(db_file, sql, values)
    if not rows:
        return None
    return rows[0]


def change(db_file, sql, values=()):
    """Save an INSERT or UPDATE. For an INSERT, return the new row ID."""
    conn = sqlite3.connect(db_file)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.execute(sql, values)
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def create_tables(db_file):
    """Create the tables and load the sample data from schema.sql."""
    with open("schema.sql", encoding="utf-8") as file:
        script = file.read()

    conn = sqlite3.connect(db_file)
    try:
        conn.executescript(script)
        conn.commit()
    finally:
        conn.close()


def reset_database(db_file):
    """Rebuild the evaluation tables from the seed data in schema.sql."""
    conn = sqlite3.connect(db_file)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")
        conn.execute("DROP TABLE IF EXISTS change_requests")
        conn.execute("DROP TABLE IF EXISTS rankings")
        conn.execute("DROP TABLE IF EXISTS matches")
        conn.execute("DROP TABLE IF EXISTS teams")
        conn.execute("DROP TABLE IF EXISTS episodes")
        conn.commit()
    finally:
        conn.close()
    create_tables(db_file)


def find_pick(db_file, episode_number, host, rank_position):
    """Return the club a host picked at one position in an episode."""
    sql = """
        SELECT club
        FROM rankings
        WHERE episode_number = ? AND host = ? AND rank_position = ?
    """
    return query_one(db_file, sql, (episode_number, host, rank_position))


def get_host_rankings(db_file, episode_number, host):
    """Return a host's picks for one episode in rank order."""
    sql = """
        SELECT rank_position, club
        FROM rankings
        WHERE episode_number = ? AND host = ?
        ORDER BY rank_position
    """
    return query_all(db_file, sql, (episode_number, host))


def get_club_appearances(db_file, club):
    """Count a club's total host picks and distinct episodes."""
    sql = """
        SELECT teams.club,
        COUNT(rankings.rank_position) AS host_picks,
        COUNT(DISTINCT rankings.episode_number) AS episodes_ranked,
        ROUND(AVG(rankings.rank_position), 2) AS average_rank
        FROM teams
        LEFT JOIN rankings ON rankings.club = teams.club
        WHERE teams.club = ? COLLATE NOCASE
        GROUP BY teams.club
    """
    return query_one(db_file, sql, (club,))


def get_club_matches(db_file, episode_number, club):
    """Return a club's matches during one episode's ranking period."""
    sql = """
        SELECT m.match_date, m.opponent, m.result, m.opponent_elo
        FROM episodes AS e
        JOIN matches AS m
          ON m.match_date >= e.stats_start_date
         AND m.match_date < e.youtube_post_date
        WHERE e.episode_number = ? AND m.club = ? COLLATE NOCASE
        ORDER BY m.match_date, m.match_id
    """
    return query_all(db_file, sql, (episode_number, club))


def get_club_record(db_file, episode_number, club):
    """Summarize a club's recorded matches for one episode."""
    matches = get_club_matches(db_file, episode_number, club)
    if not matches:
        return None

    results = [match["result"] for match in matches]
    ratings = [
        match["opponent_elo"] for match in matches if match["opponent_elo"] is not None
    ]

    return {
        "wins": results.count("W"),
        "draws": results.count("D"),
        "losses": results.count("L"),
        "rated_matches": len(ratings),
        "total_matches": len(matches),
        "average_opponent_elo": round(sum(ratings) / len(ratings), 2)
        if ratings
        else None,
    }


def add_change_request(db_file, episode_number, host, rank_position, club, source_url):
    """File a ranking correction for staff review and return its request number."""
    record_id = f"{episode_number}|{host}|{rank_position}"
    sql = """
        INSERT INTO change_requests (record_id, new_value, source_url)
        VALUES (?, ?, ?)
    """
    return change(db_file, sql, (record_id, club, source_url))


def find_request(db_file, number):
    """Return the correction request with this number, or None if it doesn't exist."""
    sql = "SELECT * FROM change_requests WHERE number = ?"
    return query_one(db_file, sql, (number,))


def list_waiting_requests(db_file):
    """Return corrections waiting for staff review, oldest first."""
    sql = """
        SELECT number, record_id, new_value, source_url
        FROM change_requests
        WHERE status = 'waiting'
        ORDER BY number
    """
    return query_all(db_file, sql)


def reject_request(db_file, number):
    """Mark a waiting correction as rejected."""
    sql = """
        UPDATE change_requests
        SET status = 'rejected'
        WHERE number = ? AND status = 'waiting'
    """
    change(db_file, sql, (number,))


def approve_request(db_file, number):
    """Apply a waiting correction and mark it approved in one transaction."""
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            request = conn.execute(
                """
                SELECT record_id, new_value FROM change_requests
                WHERE number = ? AND status = 'waiting'
                """,
                (number,),
            ).fetchone()

            if request is None:
                return False

            episode, host, position = request["record_id"].split("|")
            updated = conn.execute(
                """
                UPDATE rankings SET club = ?
                WHERE episode_number = ? AND host = ? AND rank_position = ?
                """,
                (request["new_value"], episode, host, position),
            )
            if updated.rowcount == 0:
                return False

            conn.execute(
                "UPDATE change_requests SET status = 'approved' WHERE number = ?",
                (number,),
            )
        return True
    finally:
        conn.close()


def all_rankings(db_file):
    """List archive picks in episode, host and rank order for staff."""
    return query_all(
        db_file,
        "SELECT episode_number, host, rank_position, club FROM rankings ORDER BY episode_number, host, rank_position",
    )


def club_rankings_report(db_file):
    """Show how often each ranked club appeared and its average rank."""
    sql = """
        SELECT club,
               COUNT(*) AS host_picks,
               COUNT(DISTINCT episode_number) AS episodes_ranked,
               ROUND(AVG(rank_position), 2) AS average_rank
        FROM rankings
        GROUP BY club
        ORDER BY host_picks DESC, club
    """
    return query_all(db_file, sql)


def matches_for_dropdown(db_file):
    """List recorded matches so staff can choose one to edit."""
    sql = """
        SELECT match_id, match_date, club, opponent, opponent_elo
        FROM matches
        ORDER BY match_date DESC, club, opponent
    """
    return query_all(db_file, sql)


def set_opponent_elo(db_file, match_id, opponent_elo):
    """Update the opponent Elo for one recorded match."""
    sql = "UPDATE matches SET opponent_elo = ? WHERE match_id = ?"
    change(db_file, sql, (opponent_elo, match_id))


def get_episode_schedule_strength(db_file, episode_number):
    """Compare ranked clubs by average opponent Elo for one episode."""
    sql = """WITH ranked_clubs AS (
    SELECT DISTINCT episode_number, club
    FROM rankings
    WHERE episode_number = ?
)
SELECT
    r.club,
    COUNT(m.match_id) AS matches_played,
    COUNT(CASE WHEN m.result = 'W' THEN 1 END) AS wins,
    COUNT(CASE WHEN m.result = 'D' THEN 1 END) AS draws,
    COUNT(CASE WHEN m.result = 'L' THEN 1 END) AS losses,
    COUNT(m.opponent_elo) AS rated_matches,
    ROUND(AVG(m.opponent_elo), 1) AS average_opponent_elo
FROM ranked_clubs AS r
JOIN episodes AS e ON e.episode_number = r.episode_number
LEFT JOIN matches AS m
    ON m.club = r.club
    AND m.match_date >= e.stats_start_date
    AND m.match_date < e.youtube_post_date
GROUP BY r.club
ORDER BY average_opponent_elo DESC, r.club;
    """
    return query_all(db_file, sql, (episode_number,))
