import asyncio
import logging
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

from fastapi import WebSocket, WebSocketDisconnect
from pymongo.errors import PyMongoError

from .ai import Agents
from .config import MAX_MESSAGE_LENGTH, ROUND_COUNT, SEATS, Settings
from .experiment import discussion_transcript, final_result, new_session, participant_state
from .storage import SessionStore


log = logging.getLogger(__name__)
AI_CHAT_TURNS = 3


class ActionError(ValueError):
    pass


async def send(socket: WebSocket, payload: dict) -> None:
    with suppress(WebSocketDisconnect, OSError, RuntimeError):
        await asyncio.wait_for(socket.send_json(payload), timeout=1)


@dataclass
class Player:
    token: str
    socket: WebSocket | None


class Room:
    def __init__(self, session: dict, settings: Settings, store: SessionStore, agents: Agents) -> None:
        self.session = session
        self.settings = settings
        self.store = store
        self.agents = agents
        self.players: dict[str, Player] = {}
        self.lock = asyncio.Lock()
        self.timer: asyncio.Task | None = None
        self.agent_jobs: set[asyncio.Task] = set()

    async def broadcast(self) -> None:
        await asyncio.gather(*(
            send(player.socket, participant_state(self.session, seat))
            for seat, player in self.players.items() if player.socket is not None
        ))

    async def set_phase(self, phase: str, round_number: int, *, result: dict | None = None) -> None:
        durations = {"discussion": self.settings.discussion_seconds, "voting": self.settings.voting_seconds}
        duration = durations.get(phase)
        deadline = datetime.now(UTC) + timedelta(seconds=duration) if duration else None
        previous = {"phase": self.session["phase"], "currentRound": self.session["currentRound"]}
        saved = await self.store.update(self.session["_id"], {"$set": {
            "phase": phase,
            "currentRound": round_number,
            "phaseEndsAt": deadline,
            "result": result,
        }}, previous)
        if saved is None:
            # A retry can follow a write that committed before the connection dropped.
            saved = await self.store.get(self.session["_id"])
            if saved is None or (saved["phase"], saved["currentRound"]) != (phase, round_number):
                raise RuntimeError("Session phase changed unexpectedly")
        self.session = saved

        ai_seats = [seat for seat in SEATS if self.session["seats"][seat] == "ai"]
        if phase == "discussion" and ai_seats:
            self.track_agent_job(self.agent_discussion(ai_seats, round_number, saved["phaseEndsAt"], duration))
        elif phase == "voting":
            for seat in ai_seats:
                self.track_agent_job(self.agent_turn(seat, phase, round_number))

    def track_agent_job(self, turn) -> None:
        job = asyncio.create_task(turn)
        self.agent_jobs.add(job)
        job.add_done_callback(self.agent_jobs.discard)

    async def run_timer(self) -> None:
        while self.session["phase"] != "results":
            deadline = self.session["phaseEndsAt"]
            await asyncio.sleep(max(0, (deadline - datetime.now(UTC)).total_seconds()))
            try:
                async with self.lock:
                    if datetime.now(UTC) < deadline:
                        continue
                    round_number = self.session["currentRound"]
                    if self.session["phase"] == "discussion":
                        await self.set_phase("voting", round_number)
                    elif round_number < ROUND_COUNT:
                        await self.set_phase("discussion", round_number + 1)
                    else:
                        await self.set_phase("results", round_number, result=final_result(self.session["rounds"]))
                    await self.broadcast()
            except PyMongoError:
                log.warning("Could not save phase transition. Retrying.")
                await asyncio.sleep(0.5)

    def phase_is_open(self, phase: str, round_number: int, now: datetime) -> bool:
        return (
            self.session["phase"] == phase
            and self.session["currentRound"] == round_number
            and now < self.session["phaseEndsAt"]
        )

    async def record_action(self, phase: str, seat: str, round_number: int, value: str, source: str) -> None:
        now = datetime.now(UTC)
        if not self.phase_is_open(phase, round_number, now):
            raise ActionError("This action belongs to a phase that has closed.")

        round_path = f"rounds.round{round_number}"
        match = {"phase": phase, "currentRound": round_number, "phaseEndsAt": {"$gt": now}}
        if phase == "discussion":
            update = {"$push": {f"{round_path}.messages": {"seat": seat, "text": value, "source": source}}}
        else:
            ballot_path = f"{round_path}.ballots.{seat}"
            match[ballot_path] = None
            update = {"$set": {ballot_path: {"candidate": value, "source": source}}}

        saved = await self.store.update(self.session["_id"], update, match)
        if saved is None:
            raise ActionError("Your ballot is already recorded." if phase == "voting" else "Discussion has closed.")
        self.session = saved
        await self.broadcast()

    async def command(self, seat: str, socket: WebSocket, payload: dict) -> None:
        async with self.lock:
            if self.players[seat].socket is not socket:
                return
            number = payload.get("round")
            if type(number) is not int or number not in range(1, ROUND_COUNT + 1):
                raise ActionError("The action must include the current round.")
            if payload.get("type") == "chat":
                text = payload.get("text")
                if not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_MESSAGE_LENGTH:
                    raise ActionError(f"Enter a message from 1 to {MAX_MESSAGE_LENGTH} characters.")
                try:
                    text.encode("utf-8")
                except UnicodeError as error:
                    raise ActionError("The message contains invalid text.") from error
                await self.record_action("discussion", seat, number, text.strip(), "human")
            elif payload.get("type") == "vote" and payload.get("candidate") in SEATS:
                await self.record_action("voting", seat, number, payload["candidate"], "human")
            else:
                raise ActionError("Select a valid action and player.")

    async def agent_discussion(self, seats: list[str], round_number: int, deadline: datetime, duration: int) -> None:
        turns = seats * AI_CHAT_TURNS
        interval = duration / (len(turns) + 1)
        for index, seat in enumerate(turns, start=1):
            scheduled = deadline - timedelta(seconds=duration - index * interval)
            await asyncio.sleep(max(0, (scheduled - datetime.now(UTC)).total_seconds()))
            # Finish each response before reading the transcript for the next seat.
            await self.agent_turn(seat, "discussion", round_number, min(5, interval - 0.15))

    async def agent_turn(self, seat: str, phase: str, round_number: int, budget: float = 5) -> None:
        async with self.lock:
            now = datetime.now(UTC)
            if not self.phase_is_open(phase, round_number, now):
                return
            remaining = (self.session["phaseEndsAt"] - now).total_seconds()
            messages = discussion_transcript(self.session)

        action = await self.agents.act(phase, seat, round_number, messages, min(budget, remaining - 0.25))
        try:
            async with self.lock:
                await self.record_action(phase, seat, round_number, action.value, action.source)
        except ActionError:
            pass  # A result arriving after the phase closes has no effect.
        except PyMongoError:
            log.warning("Could not save automated action")

    async def close(self) -> None:
        jobs = set(self.agent_jobs)
        if self.timer is not None:
            jobs.add(self.timer)
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)


class Matchmaker:
    def __init__(self, settings: Settings, store: SessionStore, agents: Agents) -> None:
        self.settings = settings
        self.store = store
        self.agents = agents
        self.waiting: Room | None = None
        self.rooms: set[Room] = set()
        self.seats_by_token: dict[str, tuple[Room, str]] = {}
        self.lock = asyncio.Lock()

    async def join(self, socket: WebSocket, token: str | None) -> tuple[Room, str]:
        async with self.lock:
            existing = self.seats_by_token.get(token) if token else None
            if existing is not None:
                room, seat = existing
                async with room.lock:
                    previous = room.players[seat].socket
                    room.players[seat].socket = socket
                    if previous is not None:
                        with suppress(WebSocketDisconnect, OSError, RuntimeError):
                            await asyncio.wait_for(previous.close(code=4001), timeout=1)
                    await send(socket, {"type": "joined", "token": token})
                    await send(socket, participant_state(room.session, seat))
                return room, seat

            if self.waiting is None:
                session = new_session(self.settings)
                await self.store.create(session)
                self.waiting = Room(session, self.settings, self.store, self.agents)
                self.rooms.add(self.waiting)

            room = self.waiting
            async with room.lock:
                seat = next(seat for seat, role in room.session["seats"].items() if role == "human" and seat not in room.players)
                token = token_urlsafe(32)
                full = len(room.players) + 1 == self.settings.participants.count("human")
                if full:
                    await room.set_phase("discussion", 1)
                    self.waiting = None
                    room.timer = asyncio.create_task(room.run_timer())
                room.players[seat] = Player(token, socket)
                self.seats_by_token[token] = (room, seat)
                await send(socket, {"type": "joined", "token": token})
                await room.broadcast()
            return room, seat

    async def disconnect(self, room: Room, seat: str, socket: WebSocket) -> None:
        async with self.lock, room.lock:
            player = room.players.get(seat)
            if player is None or player.socket is not socket:
                return
            if room.session["phase"] == "waiting":
                del self.seats_by_token[player.token]
                del room.players[seat]
            else:
                player.socket = None

    async def close(self) -> None:
        await asyncio.gather(*(room.close() for room in self.rooms))
