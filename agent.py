import re

EMAIL = re.compile(r"[^\s@]+@[^\s@]+")
CONFLICT = re.compile(
    r"disagree|conflict|different|contradict|doesn.t match|don.t match|do not match|mismatch"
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
            return "Please take the conflicting sources to the archive maintainer for review."
        self.history.append({"role": "user", "content": message})
        decision = self.model.decide(
            self.instructions, self.history, self.tools.tool_list()
        )
        if decision and "tool" in decision:
            reply = self.tools.run(
                decision["tool"], decision.get("arguments"), self.history
            )
        else:
            reply = (decision or {}).get("text") or "Please try again."
        if EMAIL.search(reply):
            reply = "Please continue without email addresses."
        self.history.append({"role": "assistant", "content": reply})
        return reply
