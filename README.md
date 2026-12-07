# Group Decision Experiment

Three anonymous human or AI players chat and vote in two timed rounds to elect a Decision Maker for a hypothetical follow-up task. The app shows the combined tally and the winner at the end.

Built for the Center for Humans and Machines full-stack developer assessment using React, FastAPI, MongoDB, and SmolLM2.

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

4. Open [the app](http://127.0.0.1:8080) in one tab per human seat and click **Join session** in each. The experiment starts when the human seats are filled. The model downloads on first launch, with scripted replies available while it loads.

## Switch participant configurations

1. Open [config.yml](config.yml) in the project root.
2. Set `participants` for the mix you want to test.

   | Configuration | `participants` | Browser tabs |
   | --- | --- | ---: |
   | Three humans | `[human, human, human]` | 3 |
   | Two humans and one AI | `[human, human, ai]` | 2 |
   | One human and two AIs | `[human, ai, ai]` | 1 |

3. Save the file and restart the app container.

   ```sh
   docker compose restart app
   ```

The default is 60 seconds of discussion and 30 seconds of voting per round. Adjust both durations in `config.yml`.

## Design and trade-offs

- Round one confirms your own vote privately. The final result adds votes from both rounds and breaks ties with a uniform draw among tied players.
- AI players receive the transcript so far and use scripted responses when the local model cannot return a usable response in time.
- We chose MongoDB for simplicity. A single document holds each session’s chat, ballots, and result. FastAPI enforces the experiment’s data rules.

[Project notes](docs/project-notes.md) cover the remaining trade-offs, development setup, and MongoDB inspection. The [AI usage log](ai_prompts.md) records the prompts, models, and tools used during development.
