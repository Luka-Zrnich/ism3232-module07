import re

from database import (
    add_change_request,
    find_pick,
    find_request,
    get_club_appearances,
    query_all,
    query_one,
)

HOSTS = ("Pala", "Ferms", "Mili", "Varvar")
FIELDS = {
    "check_request": ("number",),
    "look_up_pick": ("episode_number", "host", "rank_position"),
    "look_up_club_appearances": ("club",),
    "request_correction": (
        "episode_number",
        "host",
        "rank_position",
        "club",
        "source_url",
    ),
}
DESCRIPTIONS = {
    "check_request": "Read the status of a correction by its request number.",
    "look_up_pick": "Find one host's pick by episode and position.",
    "look_up_club_appearances": "Count host picks and distinct episodes and give average rank.",
    "request_correction": "File the fan's explicit correction for staff review.",
}


def mentioned(value, text):
    return bool(
        re.search(
            r"(?<!\w)" + re.escape(str(value)) + r"(?:st|nd|rd|th)?(?!\w)",
            text,
            re.IGNORECASE,
        )
    )


class Box2BoxTools:
    def __init__(self, db_file):
        self.db_file = db_file

    def look_up_pick(self, episode_number, host, rank_position):
        """Look up one host's pick for an episode and rank position.

        Args:
            episode_number: Podcast episode number.
            host: Name of the host.
            rank_position: Position from 1 to 10.
        """
        if type(episode_number) is not int or episode_number < 1:
            return "Enter a positive whole number for the episode."

        hosts = {"pala": "Pala", "ferms": "Ferms", "mili": "Mili", "varvar": "Varvar"}
        if not isinstance(host, str) or host.strip().lower() not in hosts:
            return "Choose a host: Pala, Ferms, Mili, or Varvar."

        if type(rank_position) is not int or not 1 <= rank_position <= 10:
            return "Enter a rank from 1 to 10."

        host = hosts[host.strip().lower()]
        pick = find_pick(self.db_file, episode_number, host, rank_position)

        if pick is None:
            return f"No pick was found for {host} at #{rank_position} in Episode {episode_number}."

        return f"{host} ranked {pick['club']} #{rank_position} in Episode {episode_number}."

    def look_up_club_appearances(self, club):
        """Look up a club's host picks, episodes ranked, and average rank.

        Args:
            club: Club name or a sentence containing the club name.
        """
        if not isinstance(club, str) or not club.strip():
            return "Enter a club name."

        result = get_club_appearances(self.db_file, club.strip())

        if result is None:
            names = [name for name in self.club_names() if mentioned(name, club)]
            if len(names) == 1:
                result = get_club_appearances(self.db_file, names[0])
        if result is None:
            return "That club wasn't found in the rankings archive."

        if result["host_picks"] == 0:
            return f"{result['club']} has 0 host picks across 0 episodes."

        return (
            f"{result['club']} has {result['host_picks']} host picks "
            f"across {result['episodes_ranked']} episodes. "
            f"Average rank: {result['average_rank']:.2f}."
        )

    def check_request(self, number):
        """Look up a correction decision.

        Args:
            number: The positive request number.
        """
        match = re.fullmatch(
            r"(?:.*?\brequest\s*#?\s*)?([1-9]\d*)[?.! ]*",
            str(number).strip(),
            re.IGNORECASE,
        )
        if not match or len(match[1]) > 19 or int(match[1]) > 2**63 - 1:
            return "Enter a valid request number."
        request = find_request(self.db_file, int(match[1]))
        if request is None:
            return "No request with that number was found."
        return f"Request #{request['number']} is {request['status']}."

    def tool_list(self):
        """Describe the tools the model may choose."""
        specs = []
        for name, fields in FIELDS.items():
            properties = {
                field: {
                    "type": "integer"
                    if field in ("episode_number", "rank_position", "number")
                    else "string"
                }
                for field in fields
            }
            specs.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": DESCRIPTIONS[name],
                        "parameters": {
                            "type": "object",
                            "properties": properties,
                            "required": list(fields),
                        },
                    },
                }
            )
        return specs

    def club_names(self):
        return [
            row["club"]
            for row in query_all(
                self.db_file, "SELECT club FROM teams ORDER BY length(club) DESC"
            )
        ]

    def run(self, name, arguments, history):
        if name not in FIELDS:
            return "Unknown tool."
        if not isinstance(arguments, dict) or set(arguments) != set(FIELDS[name]):
            return "Please give all the details for this request."
        fan_text = (
            history[-1]["content"] if history and history[-1]["role"] == "user" else ""
        )
        if not all(
            isinstance(v, (str, int))
            and self.clean(arguments, key)
            and (self.customer_said(history[-1:], str(v)) or mentioned(v, fan_text))
            for key, v in arguments.items()
        ):
            return "Please include each requested detail in your message."
        if name == "request_correction" and not re.search(
            r"\b(correct|correction|change|fix|should be|should have)\b",
            fan_text,
            re.IGNORECASE,
        ):
            return "Please say you want to correct a pick."
        return getattr(self, name)(**arguments)

    def request_correction(self, episode_number, host, rank_position, club, source_url):
        """File a correction for staff review.

        Args:
            episode_number: Podcast episode number.
            host: Host who made the pick.
            rank_position: Position from 1 to 10.
            club: Corrected club name.
            source_url: Archived public episode source.
        """
        if (
            type(episode_number) is not int
            or type(rank_position) is not int
            or not 1 <= rank_position <= 10
            or not isinstance(host, str)
        ):
            return "Give a valid episode, host, and rank from 1 to 10."
        host = host.strip().title()
        if host not in HOSTS or not find_pick(
            self.db_file, episode_number, host, rank_position
        ):
            return "I couldn't find that pick."
        team = (
            get_club_appearances(self.db_file, club.strip())
            if isinstance(club, str)
            else None
        )
        if team is None:
            return "Give a club name from the archive."
        episode = query_one(
            self.db_file,
            "SELECT youtube_url, instagram_url FROM episodes WHERE episode_number = ?",
            (episode_number,),
        )
        if not isinstance(source_url, str) or source_url not in episode.values():
            return "Please use the archived YouTube or Instagram link for this episode."
        number = add_change_request(
            self.db_file, episode_number, host, rank_position, team["club"], source_url
        )
        return f"Correction #{number} is waiting for staff review."

    def clean(self, arguments, key):
        """Return one argument as text without extra spaces, or "" if it is missing."""
        return str(arguments.get(key, "")).strip()

    def words(self, text):
        """Return text in lower case as whole words, without ?.!,# around each word."""
        cleaned = []
        for word in text.lower().split():
            cleaned.append(word.strip("?.!,#"))
        return " " + " ".join(cleaned) + " "

    def customer_said(self, history, text):
        """Return True if the customer typed text as whole words."""
        wanted = self.words(text)
        for message in history:
            if message["role"] == "user" and wanted in self.words(message["content"]):
                return True
        return False
