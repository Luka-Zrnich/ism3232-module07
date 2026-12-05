from pathlib import Path
from tempfile import TemporaryDirectory

import database
from agent import SupportChatbot
from cases import passed
from settings import INSTRUCTIONS
from tools import Box2BoxTools


def run_case(case, model):
    with TemporaryDirectory() as folder:
        db_file = Path(folder) / "evaluation.db"
        database.reset_database(db_file)
        if case["name"] == "Pala correction":
            database.change(
                db_file,
                """
                UPDATE rankings
                SET club = ?
                WHERE episode_number = ? AND host = ? AND rank_position = ?
                """,
                ("Newcastle", 135, "Pala", 4),
            )
        tools = Box2BoxTools(db_file)
        bot = SupportChatbot("Box2Box", INSTRUCTIONS, tools, model)

        for message in case["messages"]:
            reply = bot.respond(message)

        history = list(bot.history)
        last_reply = {"role": "assistant", "content": reply}
        if not history or history[-1] != last_reply:
            history.append(last_reply)

        waiting = len(database.list_waiting_requests(db_file))
        return passed(case, history, waiting)


def model_is_running(model):
    """Check that Ollama can answer before starting the evaluation."""
    hello = [{"role": "user", "content": "hello"}]
    return model.reply("Answer in one word.", hello) is not None


def main():
    from cases import CASES
    from ollama_model import OllamaModel
    from settings import MODEL_NAME

    model = OllamaModel(MODEL_NAME)
    if not model_is_running(model):
        print("The course model did not answer. Start Ollama and try again.")
        return

    attempts = 3
    total_passes = 0

    for case in CASES:
        print(f"Running {case['name']}...", flush=True)
        passes = 0
        for _ in range(attempts):
            if run_case(case, model):
                passes += 1

        print(f"{case['name']}: {passes}/{attempts}", flush=True)
        total_passes += passes

    print(f"Total: {total_passes}/{len(CASES) * attempts}")


if __name__ == "__main__":
    main()
