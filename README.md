# Group Decision Experiment

Three anonymous players discuss who should make a decision on behalf of their group. They chat and vote over two rounds, then see the elected Decision Maker.

## Run with Docker

From the repository root, start the React/FastAPI app, MongoDB, and the local model:

```sh
docker compose up --build
```

Open [the app](http://127.0.0.1:8080) in one fresh tab per human seat and click **Join session** in each tab. The `llm` service downloads the 92 MB SmolLM2 135M Instruct Q4_0 model on its first launch and caches it in the `model-cache` volume. The model runs on your machine and the app can use scripted replies while it loads or if its requests fail. The MongoDB data is kept in a separate named volume. [Model file](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/blob/main/SmolLM2-135M-Instruct-Q4_0.gguf)

To run the app and database with scripts only, use `AI_PROVIDER=scripted docker compose up --build app`. To use the hosted provider, set `AI_PROVIDER=openai` and add `OPENAI_API_KEY` to `.env`, then start the `app` service. `APP_PORT` can change the browser port if 8080 is occupied.

## Run the development servers

Use Python 3.11+, Node.js 22.12+, and a local MongoDB server listening on `127.0.0.1:27017`. The commands below use macOS or Linux shells. See the [MongoDB Community installation guide](https://www.mongodb.com/docs/manual/administration/install-community/) if you need to set up the server.

From the repository root, set up and start FastAPI:

```sh
test -f .env || cp .env.example .env
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --ws-max-size 8192
```

In a second terminal, start Vite:

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [the development app](http://127.0.0.1:5173). The [health endpoint](http://127.0.0.1:5173/api/health) checks FastAPI and MongoDB through the Vite proxy. To use a model server running outside Docker, set `LOCAL_LLM_BASE_URL` to its OpenAI-compatible base URL and set `LOCAL_LLM_MODEL` to the model ID it publishes. The defaults target `http://127.0.0.1:1234/v1` and `smollm2`.

## Switch configurations

Edit `participants` in [config.yml](config.yml), run `docker compose restart app` (or restart FastAPI when developing locally), and open fresh tabs.

| Configuration | `participants` | Tabs |
| --- | --- | ---: |
| Three humans | `[human, human, human]` | 3 |
| Two humans and one AI | `[human, human, ai]` | 2 |
| One human and two AIs | `[human, ai, ai]` | 1 |

The standard timings are 60 seconds of discussion and 30 seconds of voting. Set shorter durations in `config.yml` for a quick demo.

## Experiment rules

- The lobby fills human seats in arrival order. Once a group starts, new arrivals fill the next lobby. Active sessions run independently.
- Each ballot stays open for the full voting window. One vote per seat is accepted per round. A missed vote is an abstention. All three seats remain eligible if someone leaves, and ballots already cast still count.
- The first round gives each voter a private acknowledgment. The final result adds both rounds. A tie is resolved by a uniform draw among the tied leaders. If all ballots are empty, the draw includes all three seats and the result explains why.
- Each AI seat gets up to three staggered chat turns and one ballot per round. The model receives the full transcript so far, including earlier rounds, with neutral labels. The scripted fallback handles timeouts, failed requests, and invalid replies. Scripted votes choose randomly from the other two players. FastAPI keeps participant types, individual ballots, and action sources in the researcher record.

## Implementation notes

- FastAPI owns each room's timer, matches players, and broadcasts a participant-facing view over WebSockets. A seat token in the current tab covers refreshes and network drops. While the group is waiting, a departing player releases the seat. Once the group starts, its seats stay assigned.
- MongoDB stores one document per session in the `sessions` collection. Each round embeds messages and ballot slots. A conditional write prevents a retry from replacing a ballot, and the final winner is stored once.
- One backend process owns live rooms. Restarting it ends those rooms and leaves recorded data available in MongoDB. The frontend and backend run separately during development. After `npm run build` in `frontend/`, a FastAPI restart also makes the built React app available on the backend address.

To inspect saved sessions in the Docker database, open its MongoDB shell and query `sessions`:

```sh
docker compose exec db mongosh experiment_platform
```

```js
db.sessions.findOne({ phase: 'results' }, { seats: 1, rounds: 1, result: 1 })
```

An action's `source` is `llm` for a model reply or `scripted` for a fallback reply. Use the database name configured by `MONGODB_DATABASE` if you changed it in `.env`.

See the [AI usage log](ai_prompts.md) for the prompts and tools used during development.
