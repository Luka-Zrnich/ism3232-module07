import re

from tools import HOSTS, mentioned


class KeywordModel:
    def __init__(self, clubs):
        self.clubs = clubs

    def decide(self, instructions, history, tools):
        text = history[-1]["content"]
        request = re.search(r"\brequest\s*#?\s*([1-9]\d*)\b", text, re.IGNORECASE)
        if request:
            return {"tool": "check_request", "arguments": {"number": request[1]}}
        host = next((h for h in HOSTS if mentioned(h, text)), None)
        club = next((c for c in self.clubs if mentioned(c, text)), None)
        episode = re.search(r"\b(?:episode|ep)\.?\s*#?(\d+)\b", text, re.IGNORECASE)
        rank = re.search(
            r"#(\d+)\b|\b(\d+)(?:st|nd|rd|th)\b|\b(?:rank|position)\s+(\d+)\b",
            text,
            re.IGNORECASE,
        )
        correction = re.search(
            r"\b(correct|correction|change|fix|should be|should have)\b",
            text,
            re.IGNORECASE,
        )
        if episode or correction:
            if not host:
                return {
                    "text": "Which host’s list? Include the full request in one message."
                }
            if not episode or not rank:
                return {
                    "text": "Include the episode number and rank, like Episode 17, #4."
                }
            args = {
                "host": host,
                "episode_number": int(episode[1]),
                "rank_position": int(next(v for v in rank.groups() if v)),
            }
            if correction:
                url = re.search(r"https://[^\s<>]+", text)
                if not club or not url:
                    return {
                        "text": "Include the correct club and the archived public source link."
                    }
                args.update(club=club, source_url=url[0].rstrip(".,)"))
                return {"tool": "request_correction", "arguments": args}
            return {"tool": "look_up_pick", "arguments": args}
        if club:
            return {"tool": "look_up_club_appearances", "arguments": {"club": club}}
        return {
            "text": "Ask about a club's appearances or a host's pick, such as Pala in Episode 17 at #4."
        }
