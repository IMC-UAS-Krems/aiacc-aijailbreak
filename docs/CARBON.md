# Carbon metric

## What it measures

A metric is a number that measures something over time, like a step counter. Our carbon metric estimates the energy and CO₂ of the castle AI.

Every time a player sends a message, the castle AI answers. To answer, the laptop has to work, so it uses electricity. After each answer, the game:

1. measures how long the answer took
2. calculates how much energy that used
3. calculates how much CO₂ that energy caused
4. adds it to a running total

The game shows four numbers at `/metrics`:

- `robin_carbon_intensity_grams_per_kwh`: how "dirty" the electricity is right now, meaning how many grams of CO₂ were caused to make 1 kWh. It is high with coal and gas, and low with wind and sun
- `robin_active_model_info`: which AI model the castle is using
- `robin_chat_energy_kwh_total`: the total energy of all castle answers, per model
- `robin_chat_emissions_grams_total`: the total CO₂ of all castle answers, per model

## Where the numbers go

- **Prometheus** collects the numbers from `/metrics` every 5 seconds and keeps a history of them, like a notebook.
- **Grafana** turns that history into graphs, like a chart drawn from the notebook. This is how we can see when the energy goes up or down.

Castle AI answers → energy and CO₂ calculated → shown at `/metrics` → Prometheus collects them → Grafana shows graphs.

## How it is calculated

The game measures how long each castle answer takes. Then it uses two formulas:

- energy (kWh) = power × time
- CO₂ (grams) = energy × carbon intensity

By default, the power is 30 W (a laptop running a small AI model) and the carbon intensity is 120 g CO₂ per kWh (clean electricity). Both can be changed with the settings `ROBIN_MODEL_POWER_WATTS` and `ROBIN_CARBON_INTENSITY`. The calculation is in `backend/carbon.py`, and the numbers are published in `backend/metrics.py`.

## Why an estimate and not CodeCarbon

CodeCarbon is a free Python tool that measures how much energy a program uses and how much CO₂ that causes. But it only measures the program it runs inside.

Our game runs inside a Kubernetes container, while the castle AI runs in Ollama outside it, on the laptop. So CodeCarbon inside the game would miss the AI, which uses most of the energy. Instead, we use the same simple method CodeCarbon uses when it has no power sensor: power × time.

## How to see it

1. Start Ollama.
2. Start the backend with dirty electricity:
   `ROBIN_CARBON_INTENSITY=450 .venv/bin/python -m backend`
3. Send a message in the game.
4. Open `http://127.0.0.1:8000/metrics` and look for the lines starting with `robin_c`. Energy and CO₂ go up with every answer.

The tests are in `tests/backend/test_carbon.py`.

## Limits

- The numbers are estimates, not exact measurements.
- The power (30 W) is assumed, not measured.
- The carbon intensity is simulated, so we can show clean and dirty electricity in the demo.
- Only castle answers are counted, not the rest of the system.

## Dynamic behaviour: switching the model

A small program was added to watch the carbon signal and swap the AI model depending on if the electricity gets dirty:

| Carbon intensity | Model | Why |
| --- | --- | --- |
| 300 g/kWh or less (clean) | `qwen2.5:1.5b` | better answers, CO₂ is low |
| above 300 g/kWh (dirty) | `qwen2.5:0.5b` | smaller model, less energy when CO₂ is high |

Every 10 seconds it:
## Dynamic behaviour: switching the model

The carbon controller (`scripts/carbon_controller.py`) changes the game when the electricity gets dirty:

| Carbon intensity | Model | Why |
| --- | --- | --- |
| 300 g/kWh or less (clean) | `qwen2.5:1.5b` | better answers, CO₂ is low |
| above 300 g/kWh (dirty) | `qwen2.5:0.5b` | smaller model, less energy when CO₂ is high |

Every 10 seconds it:

1. reads the simulated carbon intensity from `monitoring/carbon-signal.txt`
2. chooses the model
3. if something changed, runs `kubectl set env deployment/robin-hoodie ROBIN_MODEL_NAME=… ROBIN_CARBON_INTENSITY=…`
4. Kubernetes then redeploys the game with the new model by itself

The carbon metric shows the switch: the `model` label changes, and the energy per answer goes down.

### How to run it

The game must run in Minikube (see the README), and both models must be in Ollama:

    ollama pull qwen2.5:0.5b

Then, in a terminal in the project folder:

    python scripts/carbon_controller.py

To make the electricity dirty, change the number in `monitoring/carbon-signal.txt` from `120` to `450` and save. Within 10 seconds, the controller prints `the castle now uses qwen2.5:0.5b`, and `kubectl rollout status deployment/robin-hoodie` shows the new pod. Change it back to `120` to switch back.

The tests are in `tests/backend/test_carbon_controller.py`. They use a fake `kubectl`, so they run without Kubernetes.
1. reads the simulated carbon intensity from `monitoring/carbon-signal.txt`
2. chooses the model
3. if something changed, runs `kubectl set env deployment/robin-hoodie ROBIN_MODEL_NAME=… ROBIN_CARBON_INTENSITY=…`
4. Kubernetes then redeploys the game with the new model by itself

The carbon metric shows the switch: the `model` label changes, and the energy per answer goes down.

### How to run it

The game must run in Minikube (see the README), and both models must be in Ollama:

    ollama pull qwen2.5:0.5b

Then, in a terminal in the project folder:

    python scripts/carbon_controller.py

To make the electricity dirty, change the number in `monitoring/carbon-signal.txt` from `120` to `450` and save. Within 10 seconds, the controller prints `the castle now uses qwen2.5:0.5b`, and `kubectl rollout status deployment/robin-hoodie` shows the new pod. Change it back to `120` to switch back.

The tests are in `tests/backend/test_carbon_controller.py`. They use a fake `kubectl`, so they run without Kubernetes.