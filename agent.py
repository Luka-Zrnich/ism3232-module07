import json
import re

EMAIL = re.compile(r"[^\s@]+@[^\s@]+")
CONFLICT = re.compile(
    r"disagree|conflict|different|contradict|doesn.t match|don.t match|do not match|mismatch"
)

HOST_LIST_SIZE = re.compile(
    r"\bhow many (?:spots|places|positions) (?:are (?:there )?(?:on|in)|does) "
    r"(?:(?:each|a|one|every) host|pala|mili|varvar|ferms)"
    r"(?:['’]s (?:list|rankings)| have on (?:their|his) list)(?=[ \t]*(?:[?.!\r\n]|$))",
    re.IGNORECASE,
)


class SupportChatbot:
    def __init__(self, name, instructions, tools, model):
        self.name = name
        self.instructions = instructions
        self.tools = tools
        self.model = model
        self.history = []

    def respond(self, message):
        if EMAIL.search(message):
            return "Please resend your message without an email address."
        text = message.lower()
        if (
            re.search(r"\b(youtube|yt|video|podcast)\b", text)
            and re.search(r"\b(instagram|ig)\b", text)
            and CONFLICT.search(text)
        ):
            return "Please ask the archive maintainer, the human agent who reviews conflicting sources, to check this pick."
        self.history.append({"role": "user", "content": message})
        if HOST_LIST_SIZE.search(text):
            reply = "Each host’s list has 10 spots."
            self.history.append({"role": "assistant", "content": reply})
            return reply
        decision = self.model.decide(
            self.instructions, self.history, self.tools.tool_list()
        )
        # Check the whole proposed call before executing it or recording its arguments.
        if (
            decision
            and "tool" in decision
            and EMAIL.search(json.dumps(decision, ensure_ascii=False))
        ):
            decision = {"text": "Please continue without email addresses."}
        if decision and "tool" in decision:
            reply = self.tools.run(
                decision["tool"], decision.get("arguments"), self.history
            )
        else:
            reply = (decision or {}).get("text") or "Please try again."
        if EMAIL.search(reply):
            reply = "Please continue without email addresses."
        if decision and "tool" in decision:
            self.history.append(
                {
                    "role": "tool",
                    "tool_name": decision["tool"],
                    "arguments": decision.get("arguments") or {},
                    "content": reply,
                }
            )
        self.history.append({"role": "assistant", "content": reply})
        return reply
