# Project notes

## Design trade-offs

- **Deployment.** The Docker build compiles React with Vite, and FastAPI serves the built frontend. This gives the demo one browser address. Frontend and backend code can run independently during development, and they ship together in the app container.
- **Storage.** MongoDB holds one document per session, including both rounds, messages, ballots, and the result. This makes a whole session easy to retrieve and lets a conditional write enforce one ballot per seat per round. FastAPI owns validation and the stored document structure. MongoDB keeps records in a Docker volume.
- **Live rooms and reconnects.** One FastAPI process matches players in arrival order, runs timers, and sends state over WebSockets. This keeps the lobby and countdowns simple. Restarting FastAPI ends active rooms, while records remain in MongoDB. A token in the current tab lets a player reclaim their seat after a refresh or brief network drop. Leaving before the start frees the waiting seat. After the start, the seat stays assigned and missed votes count as abstentions.
- **Blinding.** The server shuffles the roles and shows players neutral seat labels. The player view omits role assignments, message sources, and other players’ ballots. The AI turns are staggered so each can see earlier replies and both agents get time to speak. That schedule can still make AI participation easier to infer.
- **Local AI.** The llama.cpp service downloads the 92 MB SmolLM2 135M Instruct Q4_0 model on first launch and caches it in a Docker volume. It runs without an API key. The small model can give generic replies even though it receives the full discussion transcript so far. Each AI gets up to three chat turns and one ballot per round. Scripted replies cover timeouts, failed requests, and invalid output. Scripted ballots randomly select one of the other two seats. [Model file](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/blob/main/SmolLM2-135M-Instruct-Q4_0.gguf)
- **Voting.** Round one confirms each player’s own vote privately. Both rounds carry equal weight, and human and AI ballots count equally. A uniform draw resolves ties, so identical tied tallies can produce different winners in different sessions. If nobody votes, the draw includes all three seats. The database records the winner and selection method.

## Optional Docker settings

- **Scripted mode.** Run `AI_PROVIDER=scripted docker compose up --build app` to start the app and MongoDB with scripted AI.
- **Hosted model.** Set `AI_PROVIDER=openai` and `OPENAI_API_KEY` in `.env`, then run `docker compose up --build app`.
- **Browser port.** Set `APP_PORT` if port 8080 is occupied.

## Run the development servers

Use Python 3.11+, Node.js 22.12+, and a local MongoDB server on `127.0.0.1:27017`. These commands use macOS or Linux shells. [MongoDB Community installation guide](https://www.mongodb.com/docs/manual/administration/install-community/)

From the repository root, set up and start FastAPI.

```sh
test -f .env || cp .env.example .env
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --ws-max-size 8192
```

In a second terminal, start Vite.

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [the development app](http://127.0.0.1:5173). The [health endpoint](http://127.0.0.1:5173/api/health) checks FastAPI and MongoDB through Vite. Restart FastAPI after changing [config.yml](../config.yml). After `npm run build` in `frontend/`, a FastAPI restart also serves the compiled React app from the backend address.

For a model server running outside Docker, set `LOCAL_LLM_BASE_URL` to its OpenAI-compatible base URL and `LOCAL_LLM_MODEL` to its model ID. The defaults are `http://127.0.0.1:1234/v1` and `smollm2`.

## Inspect saved sessions

Open the Docker MongoDB shell. Use your `MONGODB_DATABASE` value if you changed it in `.env`.

```sh
docker compose exec db mongosh experiment_platform
```

```js
db.sessions.findOne({ phase: 'results' }, { seats: 1, rounds: 1, result: 1 })
```

The saved record includes the role mapping and individual ballots. An action’s `source` is `human`, `llm`, or `scripted`.
