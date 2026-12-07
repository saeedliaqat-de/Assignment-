import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from urllib.parse import urlsplit

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from .ai import Agents
from .config import ROOT, Settings
from .sessions import ActionError, Matchmaker, send
from .storage import SessionStore


log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings.load()
    store = SessionStore(
        os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017"),
        os.getenv("MONGODB_DATABASE", "experiment_platform"),
    )
    agents = Agents.from_environment()
    matchmaker = Matchmaker(settings, store, agents)
    app.state.store = store
    app.state.matchmaker = matchmaker
    try:
        yield
    finally:
        await matchmaker.close()
        await agents.close()
        await store.close()


app = FastAPI(lifespan=lifespan)


@app.get("/api/health")
async def health():
    try:
        await app.state.store.ping()
    except PyMongoError:
        return JSONResponse({"api": "ok", "database": "unavailable"}, status_code=503)
    return {"api": "ok", "database": "ok"}


@app.websocket("/ws")
async def connect(socket: WebSocket):
    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return
    await socket.accept()
    matchmaker: Matchmaker = app.state.matchmaker
    connection = None
    try:
        try:
            join = await asyncio.wait_for(socket.receive_json(), timeout=5)
            if not isinstance(join, dict) or join.get("type") != "join":
                raise ValueError("Expected join")
            token = join.get("token")
            if token is not None and (not isinstance(token, str) or len(token) > 128):
                raise ValueError("Invalid token")
        except (ValueError, KeyError, TimeoutError):
            await socket.close(code=1008)
            return

        room, seat = connection = await matchmaker.join(socket, token)
        while True:
            try:
                message = await socket.receive_json()
                if not isinstance(message, dict):
                    raise ValueError("Expected object")
                await room.command(seat, socket, message)
            except ActionError as error:
                await send(socket, {"type": "error", "message": str(error)})
            except (ValueError, KeyError):
                await send(socket, {"type": "error", "message": "The received action was invalid."})
            except PyMongoError:
                await send(socket, {"type": "error", "message": "Could not save your action. Try again."})
    except WebSocketDisconnect:
        pass
    except PyMongoError:
        log.warning("Could not open a session")
        with suppress(WebSocketDisconnect, OSError, RuntimeError):
            await socket.close(code=1011)
    finally:
        if connection is not None:
            await matchmaker.disconnect(*connection, socket)


frontend = ROOT / "frontend" / "dist"
if frontend.is_dir():
    app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
