from agent import SupportChatbot
from database import create_tables
from fake_model import FakeModel
from keyword_model import KeywordModel
from settings import INSTRUCTIONS
from tools import Box2BoxTools


def test_conflict_handoff_before_model():
    model = FakeModel([])
    bot = SupportChatbot("Box2Box", INSTRUCTIONS, Box2BoxTools(":memory:"), model)
    assert "maintainer" in bot.respond("The video and Instagram disagree about Pala.")
    assert model.calls == 0


def test_email_never_reaches_history_or_model():
    model = FakeModel([])
    bot = SupportChatbot("Box2Box", INSTRUCTIONS, Box2BoxTools(":memory:"), model)
    assert "resend" in bot.respond("Send the pick to fan@example.com")
    assert model.calls == 0
    assert bot.history == []


def test_keyword_lookup_from_sentence(tmp_path):
    db = tmp_path / "test.db"
    create_tables(db)
    tools = Box2BoxTools(db)
    bot = SupportChatbot(
        "Box2Box", INSTRUCTIONS, tools, KeywordModel(tools.club_names())
    )
    assert "12 host picks" in bot.respond("How often was Newcastle picked?")
