# Group Decision Experiment

Three anonymous players discuss who should make a decision on behalf of their group. They chat and vote over two rounds, then see the elected Decision Maker.

## Quick start

**Prerequisite** — Docker with Compose installed and running.

1. Clone the repository.

   ```sh
   git clone https://github.com/saeedliaqat-de/Assignment-.git Project
   ```

2. Open the project folder in your terminal.

   ```sh
   cd Project
   ```

3. Start the React/FastAPI app, MongoDB, and the local model.

   ```sh
   docker compose up --build
   ```

4. Open [the app](http://127.0.0.1:8080) and click **Join session**. The default is one human and two AI players, so one browser tab is enough.

## Switch participant configurations

1. Open [config.yml](config.yml) in the project root.
2. Set `participants` to one of these values.

   | Configuration | `participants` | Browser tabs |
   | --- | --- | ---: |
   | Three humans | `[human, human, human]` | 3 |
   | Two humans and one AI | `[human, human, ai]` | 2 |
   | One human and two AIs | `[human, ai, ai]` | 1 |

3. Save the file. From a terminal in `Project/`, restart the app container.

   ```sh
   docker compose restart app
   ```

4. Open one fresh tab per human seat and click **Join session** in each. The session starts when the human seats are filled. FastAPI runs the AI seats automatically, and the app identifies all players by seat label.

The standard timings are 60 seconds of discussion and 30 seconds of voting. Set shorter durations in `config.yml` for a quick demo.

## Design decisions

- The lobby fills human seats in arrival order. Once a group starts, new arrivals fill the next lobby. Active sessions run independently.
- Each ballot stays open for the full voting window. One vote per seat is accepted per round. A missed vote is an abstention. All three seats remain eligible if someone leaves, and ballots already cast still count.
- The first round gives each voter a private acknowledgment. The final result adds both rounds. A tie is resolved by a uniform draw among the tied leaders. If all ballots are empty, the draw includes all three seats and the result explains why.
- Each AI seat gets up to three staggered chat turns and one ballot per round. The model receives the full transcript so far, including earlier rounds, with neutral labels. The scripted fallback handles timeouts, failed requests, and invalid replies. Scripted votes choose randomly from the other two players. FastAPI keeps participant types, individual ballots, and action sources in the researcher record.
- The `llm` service downloads the 92 MB SmolLM2 135M Instruct Q4_0 model on first launch and caches it in a Docker volume. The app can use scripted replies while the model loads. [Model file](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/blob/main/SmolLM2-135M-Instruct-Q4_0.gguf)
- FastAPI owns each room's timer, matches players, and broadcasts a participant-facing view over WebSockets. A seat token in the current tab covers refreshes and network drops. While the group is waiting, a departing player releases the seat. Once the group starts, its seats stay assigned.
- MongoDB keeps one document per session in a separate Docker volume. Each round embeds messages and ballot slots. A conditional write prevents a retry from replacing a ballot, and the final winner is stored once.
- One backend process owns live rooms. Restarting it ends those rooms and leaves recorded data available in MongoDB.

## Optional Docker settings

- **Scripted mode.** Run `AI_PROVIDER=scripted docker compose up --build app` to start the app and database with scripted AI.
- **Hosted model.** Set `AI_PROVIDER=openai` and `OPENAI_API_KEY` in `.env`, then run `docker compose up --build app`.
- **Browser port.** Set `APP_PORT` if port 8080 is occupied.

## Run the development servers

Use Python 3.11+, Node.js 22.12+, and a local MongoDB server listening on `127.0.0.1:27017`. The commands below use macOS or Linux shells. [MongoDB Community installation guide](https://www.mongodb.com/docs/manual/administration/install-community/)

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

Open [the development app](http://127.0.0.1:5173). The [health endpoint](http://127.0.0.1:5173/api/health) checks FastAPI and MongoDB through Vite. Restart FastAPI after changing `config.yml`. After `npm run build` in `frontend/`, a FastAPI restart also serves the compiled React app from the backend address.

For a model server running outside Docker, set `LOCAL_LLM_BASE_URL` to its OpenAI-compatible base URL and `LOCAL_LLM_MODEL` to its model ID. The defaults are `http://127.0.0.1:1234/v1` and `smollm2`.

## Inspect saved sessions

Open the Docker MongoDB shell and query `sessions`.

```sh
docker compose exec db mongosh experiment_platform
```

```js
db.sessions.findOne({ phase: 'results' }, { seats: 1, rounds: 1, result: 1 })
```

An action's `source` is `llm` for a model reply or `scripted` for a fallback reply. Use the database name configured by `MONGODB_DATABASE` if you changed it in `.env`.

## AI usage log

See the [AI usage log](ai_prompts.md) for the prompts and tools used during development.
