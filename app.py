import streamlit as st

import database
from agent import SupportChatbot
from fallback_model import FallbackModel
from keyword_model import KeywordModel
from settings import DB_FILE, INSTRUCTIONS, MODEL_NAME
from tools import Box2BoxTools

COURSE_MODEL = "Course model, keyword rules if it is down"
KEYWORDS_ONLY = "Keyword rules only (no AI)"

st.title("Box2Box Power Rankings")

choice = st.sidebar.radio("Model", [COURSE_MODEL, KEYWORDS_ONLY])
st.sidebar.caption("Choose how the rankings chat answers your questions.")

chat_tab, staff_tab = st.tabs(["Chat", "Staff"])

if "bot" not in st.session_state:
    database.create_tables(DB_FILE)
    tools = Box2BoxTools(DB_FILE)
    keywords = KeywordModel(tools.club_names())
    st.session_state.keywords = keywords
    st.session_state.bot = SupportChatbot("Box2Box", INSTRUCTIONS, tools, keywords)

bot = st.session_state.bot
keywords = st.session_state.keywords
bot.model = keywords
if choice == COURSE_MODEL:
    try:
        from ollama_model import OllamaModel
    except ImportError:
        st.sidebar.caption("The Ollama client is unavailable. Using keyword rules.")
    else:
        bot.model = FallbackModel(OllamaModel(MODEL_NAME), keywords)

with chat_tab:
    for message in bot.history:
        if message["role"] == "tool":
            continue
        with st.chat_message(message["role"]):
            st.text(message["content"])

    question = st.chat_input("Ask about a host’s pick or a club’s appearances")
    if question:
        previous_length = len(bot.history)
        with st.spinner("Checking the rankings..."):
            reply = bot.respond(question)
        if len(bot.history) == previous_length:
            st.info(reply)
        else:
            st.rerun()

    st.subheader("Strength of schedule")

    episodes = database.query_all(
        DB_FILE,
        "SELECT episode_number, ranking_label FROM episodes ORDER BY episode_number DESC",
    )
    labels = {
        row[
            "episode_number"
        ]: f"Episode {row['episode_number']} · {row['ranking_label']}"
        for row in episodes
    }
    episode_number = st.selectbox(
        "Choose an episode", labels.keys(), format_func=labels.get
    )

    st.caption(
        "Competitive matches in this episode’s date window. Average opponent Elo uses only matches with a rating."
    )
    comparison = database.get_episode_schedule_strength(DB_FILE, episode_number)
    st.dataframe(comparison, hide_index=True)

with staff_tab:
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))

    st.subheader("Waiting for approval")
    waiting = database.list_waiting_requests(DB_FILE)
    if not waiting:
        st.write("Nothing is waiting.")
    for request in waiting:
        number = request["number"]
        episode, host, rank = request["record_id"].split("|")
        details, approve, reject = st.columns([4, 1, 1])
        details.text(
            f"Request #{number}: Episode {episode}, {host} #{rank} → {request['new_value']}"
        )
        details.text(request["source_url"])
        if approve.button("Approve", key=f"approve{number}"):
            database.approve_request(DB_FILE, number)
            status = database.find_request(DB_FILE, number)["status"]
            st.session_state.notice = f"Request #{number} is {status}."
            st.rerun()
        if reject.button("Reject", key=f"reject{number}"):
            database.reject_request(DB_FILE, number)
            status = database.find_request(DB_FILE, number)["status"]
            st.session_state.notice = f"Request #{number} is {status}."
            st.rerun()

    st.subheader("Host rankings")
    st.dataframe(database.all_rankings(DB_FILE), hide_index=True)
    st.subheader("Club appearances and average rank")
    st.dataframe(database.club_rankings_report(DB_FILE), hide_index=True)

    st.subheader("Match records and opponent Elo")
    matches = database.matches_for_dropdown(DB_FILE)
    if matches:
        st.dataframe(matches, hide_index=True)
        records = {row["match_id"]: row for row in matches}

        def match_label(match_id):
            row = records[match_id]
            return f"{row['match_date']} · {row['club']} vs {row['opponent']}"

        match_id = st.selectbox("Match to edit", list(records), format_func=match_label)
        with st.form(f"edit_elo_{match_id}", clear_on_submit=True):
            rating = st.number_input(
                "Opponent Elo", value=records[match_id]["opponent_elo"], step=1.0
            )
            if st.form_submit_button("Save Elo"):
                if rating is None:
                    st.warning("Enter an Elo rating to save.")
                else:
                    database.set_opponent_elo(DB_FILE, match_id, rating)
                    st.session_state.notice = (
                        f"Saved opponent Elo {rating:g} for {match_label(match_id)}."
                    )
                    st.rerun()
    else:
        st.write("No matches in the archive yet.")
