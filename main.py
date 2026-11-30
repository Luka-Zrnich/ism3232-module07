import argparse

import database
from agent import SupportChatbot
from keyword_model import KeywordModel
from settings import DB_FILE, INSTRUCTIONS, MODEL_NAME
from tools import Box2BoxTools


def main():
    parser = argparse.ArgumentParser(
        description="Box2Box rankings chat and staff review"
    )
    parser.add_argument(
        "--ollama",
        action="store_true",
        help="Use the local Ollama model with keyword fallback",
    )
    parser.add_argument(
        "--list-records",
        action="store_true",
        help="Print every archived pick after staff review",
    )
    args = parser.parse_args()
    database.create_tables(DB_FILE)
    tools = Box2BoxTools(DB_FILE)
    model = KeywordModel(tools.club_names())
    if args.ollama:
        from fallback_model import FallbackModel
        from ollama_model import OllamaModel

        model = FallbackModel(OllamaModel(MODEL_NAME), model)
    bot = SupportChatbot("Box2Box", INSTRUCTIONS, tools, model)
    print("Box2Box rankings. Type quit to finish chat and open staff review.")
    while True:
        message = input("Fan> ").strip()
        if message.lower() == "quit":
            break
        print(bot.respond(message))
    print("Staff review")
    waiting = database.list_waiting_requests(DB_FILE)
    if not waiting:
        print("No waiting requests.")
    for row in waiting:
        number = row["number"]
        print(
            f"#{number} | episode, host, rank: {row['record_id']} | suggested club: {row['new_value']} | {row['source_url']}"
        )
        choice = input("Approve, reject, or skip? ").lower().strip()
        if choice in ("approve", "yes"):
            database.approve_request(DB_FILE, number)
        elif choice in ("reject", "no"):
            database.reject_request(DB_FILE, number)
        episode, host, rank = row["record_id"].split("|")
        print(
            database.find_request(DB_FILE, number)["status"],
            tools.look_up_pick(int(episode), host, int(rank)),
        )

    if args.list_records:
        for pick in database.all_rankings(DB_FILE):
            print(
                f"Episode {pick['episode_number']} | {pick['host']} #{pick['rank_position']} | {pick['club']}"
            )


if __name__ == "__main__":
    main()
