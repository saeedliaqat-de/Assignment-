from datetime import UTC, datetime
from random import choice, shuffle
from uuid import uuid4

from .config import ROUND_COUNT, SEATS, Settings


def new_session(settings: Settings) -> dict:
    roles = list(settings.participants)
    shuffle(roles)
    return {
        "_id": str(uuid4()),
        "createdAt": datetime.now(UTC),
        "phase": "waiting",
        "currentRound": 0,
        "phaseEndsAt": None,
        "settings": {
            "discussionSeconds": settings.discussion_seconds,
            "votingSeconds": settings.voting_seconds,
        },
        "seats": dict(zip(SEATS, roles)),
        "rounds": {
            f"round{number}": {"messages": [], "ballots": dict.fromkeys(SEATS)}
            for number in range(1, ROUND_COUNT + 1)
        },
        "result": None,
    }


def final_result(rounds: dict) -> dict:
    totals = dict.fromkeys(SEATS, 0)
    for round_data in rounds.values():
        for ballot in round_data["ballots"].values():
            if ballot is not None:
                totals[ballot["candidate"]] += 1

    most_votes = max(totals.values())
    leaders = [seat for seat in SEATS if totals[seat] == most_votes]
    if most_votes == 0:
        method = "no_ballots"
    elif len(leaders) > 1:
        method = "tie_break"
    else:
        method = "highest_total"
    return {"winner": choice(leaders), "totals": totals, "selectionMethod": method}


def visible_messages(messages: list[dict]) -> list[dict]:
    return [{"seat": item["seat"], "text": item["text"]} for item in messages]


def discussion_transcript(session: dict) -> list[dict]:
    return [
        {"round": number, **message}
        for number in range(1, session["currentRound"] + 1)
        for message in visible_messages(session["rounds"][f"round{number}"]["messages"])
    ]


def participant_state(session: dict, seat: str) -> dict:
    round_number = session["currentRound"]
    round_data = session["rounds"].get(f"round{round_number}")
    phase = session["phase"]
    deadline = session["phaseEndsAt"]
    vote = round_data["ballots"][seat] if phase == "voting" else None
    return {
        "type": "state",
        "seat": seat,
        "players": SEATS,
        "phase": phase,
        "round": round_number,
        "phaseEndsAt": deadline.isoformat() if deadline else None,
        "serverTime": datetime.now(UTC).isoformat(),
        "messages": visible_messages(round_data["messages"]) if round_data else [],
        "myVote": vote["candidate"] if vote else None,
        "result": session["result"],
    }
