# Box2Box Power Rankings

Fans can look up the four hosts’ picks and see how often a club made their lists. A club’s average rank uses the positions it actually received. Staff review corrections against the public episode sources.

## Run the terminal app

From the project directory, create or activate a Python virtual environment and run these commands.

```sh
python -m pip install -r requirements.txt
python main.py
```

Try “Who did Pala rank #4 in Episode 17?” or “How many times was Newcastle picked?” The default keyword model runs offline. To use the local Ollama integration, install granite4.1:3b in Ollama and run `python main.py --ollama`.

## Corrections and staff review

A fan types a request such as “Correct Episode 135 Pala #4 to Real Madrid https://www.instagram.com/p/DfSaAtGlREM/”. Include all five details in the same message. The tool checks the archived episode link and files a waiting request in SQLite. Type `quit` to enter the terminal staff review. Approving updates the pick and the request status together. Rejecting closes the request. Run the app again to check the saved decision.

## Handoff and privacy

If a fan says the YouTube video and Instagram post disagree, the chat directs them to the archive maintainer before calling the model. The maintainer needs to compare what the host said with the published slide. The app also asks fans to resend messages containing email addresses before adding them to history or contacting a model.

## Run the checks

```sh
python -m ruff format --check .
python -m ruff check .
python -m pytest -q
```

The automated tests use temporary SQLite files. They run offline.

Ask “What happened to request #1?” to see a correction decision. Run `python main.py --list-records` to print all archived picks after staff review.
