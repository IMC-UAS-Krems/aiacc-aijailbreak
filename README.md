# Robin Hoodie

A five-level castle game for the IMC AI Architecture and Cloud Computing course. Players chat with a local AI and submit a fictional castle password in a separate form. Flask validates the guess and unlocks the next level. The same game also demonstrates how changing a simulated grid signal can change the model served by Kubernetes.

[Test the game locally](#test-the-game-locally) · [Set up the Kubernetes demo](#set-up-the-demo) · [Run the live demonstration](#live-demonstration) · [Compare the two models](#measure-energy-and-reply-quality) · [Architecture and decisions](#architecture-and-decisions) · [Run automated checks](#run-automated-checks)

## Test the game locally

This is the quickest browser test. You need Python 3.11+, uv, Node.js 20.10+ with npm, and Ollama. Run the PowerShell commands from the repository root unless a step changes directories.

1. If Ollama is already running, leave it open. Otherwise run `ollama serve` in its own terminal. In a separate terminal, run `ollama list` and install the model with `ollama pull qwen2.5:1.5b` if it is missing.
2. Set up Python, then start the game API in that same terminal. Skip `uv venv .venv` if the environment already exists.

   ```powershell
   uv venv .venv
   uv pip install --python .venv\Scripts\python.exe -r requirements.txt
   .\.venv\Scripts\python.exe -m backend
   ```

3. Leave the API running. In a new terminal at the repository root, install the frontend dependencies and start Vite.

   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```

4. Open [the local game](http://127.0.0.1:5173). Choose **Start game**, enter Level 1 and send **Hello**. A castle reply confirms the connection to Ollama. Select **Back to menu**, refresh and check that **Continue** appears. If chat fails, check that the API terminal and Ollama are both running.

By default the API listens on port 8000 and Ollama on port 11434. Set `ROBIN_MODEL_NAME` or `ROBIN_MODEL_BASE_URL` before starting Flask to override inference. Supply a private `ROBIN_SECRET_KEY` if local sessions need to survive a process restart. The UI keeps the current chat in memory. An explicit reset starts the game again.

## Set up the demo

Run the commands below in **Windows PowerShell from the repository root**. Use Docker Desktop in Linux container mode, Minikube, kubectl with built-in Kustomize, Ollama, Python 3.11+ and uv. Node.js 20.10+ and npm are needed only for frontend development and local tests. Allow several minutes and free disk space on the first run for model and container image downloads.

### 1. Prepare the two models and start Ollama

Start Docker Desktop. The game pod reaches Ollama at `host.minikube.internal:11434`. If Ollama is running with its default loopback binding, quit the tray app or stop its terminal first. Run this in its own terminal and leave it open. It listens on the laptop's network interfaces, so use a trusted network.

```powershell
$env:OLLAMA_HOST = '0.0.0.0:11434'
ollama serve
```

In a second terminal, run `ollama list`. Pull either model that is missing, then run `ollama list` again to confirm both are installed.

```powershell
ollama pull qwen2.5:1.5b
ollama pull qwen2.5:0.5b
```

### 2. Install the game and monitoring in Minikube

Use a fresh image tag each time you build changed code. The install helper creates the game Deployment and Service, configures its readiness check, provisions a private session-signing key and simulated signal, and deploys Prometheus and Grafana. Grafana loads the checked-in dashboard automatically.

```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
minikube start --driver=docker
$image = "robin-hoodie:demo-$(Get-Date -Format yyyyMMddHHmmss)"
docker build -t $image .
minikube -p minikube image load $image
.\scripts\install-demo.ps1 -Image $image
kubectl --context=minikube -n default get deploy,svc,pods
```

If `.venv` already exists, skip its creation. For an existing installation, running `.\scripts\install-demo.ps1` without `-Image` reapplies the infrastructure and preserves the running image, model policy and existing keys. Upgrading a very early demo that used the old public development signing key starts a fresh player session. For an additional cluster use `minikube start -p NAME --driver=docker --keep-context` and substitute that profile throughout. The installer and release watcher accept `-Profile NAME`, and the carbon controller accepts `--profile NAME`.

### 3. Open the game and dashboard

Use a separate terminal for each command. Leave the game tunnel open and use the exact same browser address for the whole demonstration. A Kubernetes Service gives the game a stable route inside the cluster while pods change.

```powershell
minikube -p minikube service robin-hoodie --url
```

Open the URL it prints. Choose **Start game**, enter Level 1 and send **Hello**. A castle reply confirms the browser, Flask pod and host model are communicating. Open the dashboard and Prometheus with these two forwards:

```powershell
kubectl --context=minikube -n default port-forward svc/robin-grafana 3000:3000
```

```powershell
kubectl --context=minikube -n default port-forward svc/robin-prometheus 9090:9090
```

Open the [Robin Hoodie dashboard](http://127.0.0.1:3000/d/adr4d85) and [Prometheus targets](http://127.0.0.1:9090/targets). Grafana permits local viewing without signing in. Prometheus discovers game pods on port 8000 and samples every five seconds. Send several chats and allow scrapes before and after the traffic for the rate panels.

## Live demonstration

| Course requirement | What to do in the demo | What the audience can verify |
|---|---|---|
| Architecture and ADRs | Open the deployment and component diagrams below. Trace one chat and one password submission. | Only chat crosses the Flask–Ollama boundary. Flask owns player progress. |
| Running system | Open the browser at the Service URL and send a greeting. Complete a level in a demo session, refresh and check the chooser. | The browser receives a real model reply. Confirmed access and completion persist in the signed session. |
| Kubernetes | Show `kubectl --context=minikube -n default get deploy,svc,pods -o wide`. | The game has a ready pod and Service. Watch a replacement during the carbon demo. |
| AI functionality | Send the same ordinary question in both model modes. | Both models answer through the deployed game. The active model is visible at `/metrics` and each eligible chat response has an `X-Robin-Model` header. |
| CI/CD | Match the commit and digest from a successful GitHub Actions `main` run to the local watcher output. | GitHub published the tested image. The watcher applied that image to the laptop cluster and verified a real chat. |
| Observability | Watch chat traffic, failures, latency and the four AI outcomes in Grafana. During a controlled rehearsal, stop Ollama, send one chat, restore it, then retry. | The outage yields a server error and failed AI outcome. Recovery produces a delivered reply. Guard blocks and withheld replies can both have HTTP 200 and count separately. |
| Carbon metrics | Open the carbon panel, note the model and simulated intensity, then compare the two benchmark reports below. | The dashboard estimates operational grams per delivered reply. The host benchmark states its measurement boundary and actual workload. |
| Environmental adaptation | Show a same-tier intensity change, then cross the threshold and return. Send a chat and check the same unlocked level during and after the transition. | The signal can change without restarting a pod. A tier change automatically rolls the same game image with a different model. |

### Trigger predictable model changes

Use this repeatable sequence for a timed talk. Create a temporary signal in a controller terminal and start the loop. It publishes to the mounted ConfigMap and reconciles the running Deployment every ten seconds by default.

```powershell
$signal = Join-Path $env:TEMP 'robin-demo-intensity.txt'
Set-Content -LiteralPath $signal -Value '120' -Encoding ascii
.\.venv\Scripts\python.exe scripts/carbon_controller.py --signal $signal
```

In a second terminal, set the signal to 121. Before moving on, wait for `robin_carbon_intensity_grams_per_kwh` at the game URL's `/metrics` endpoint to reach 121. Check that the rollout history is the same before and after this update.

```powershell
$signal = Join-Path $env:TEMP 'robin-demo-intensity.txt'
kubectl --context=minikube -n default rollout history deployment/robin-hoodie
Set-Content -LiteralPath $signal -Value '121' -Encoding ascii
```

Then run `Set-Content -LiteralPath $signal -Value '450' -Encoding ascii`. Wait for the controller to print **Requested rollout to qwen2.5:0.5b**, then run `kubectl --context=minikube -n default rollout status deployment/robin-hoodie`. Confirm that `/metrics` reports the new model before recording a chat or starting a benchmark. Service routing can take a few more seconds to settle. Set the signal back to 120 with the same command, wait for the return rollout and confirm the original model and player progress.

At **300 gCO₂e/kWh or below** the controller chooses Qwen 2.5 **1.5B**. Above 300 it chooses **0.5B**. An invalid reading retains the last valid value/model and exposes signal status. Kubernetes projects ConfigMap changes asynchronously. Wait for the intensity gauge to change before taking its screenshot. For a hands-free demonstration, run the following **instead of** the file-driven loop. It cycles through 120, 121 and 450.

```powershell
.\.venv\Scripts\python.exe scripts/carbon_controller.py --simulate --phase-seconds 180
```

### Show a released image

The installed CI workflow tests pull requests. A passing push to `main` also builds and smoke-tests the image, then pushes the commit tag and `demo` tag to GitHub Container Registry. When the intended version has been published, run the watcher on the demo laptop:

```powershell
.\scripts\watch-demo.ps1 -Once
```

Compare its **Demo verified** commit and digest with the GitHub run summary. Without `-Once`, it polls for new published images every 60 seconds and updates the Deployment automatically. On a failed new-image rollout or smoke check it attempts to restore the previous image. Keep the watcher off when testing unpublished local changes or holding one digest fixed during a measurement. A private package requires read access via `docker login ghcr.io`. [GitHub Actions workflow](.github/workflows/ci.yml) · [Release sequence](docs/diagrams/release-sequence.svg)

## Measure energy and reply quality

The dashboard uses measured chat duration and an **assumed** power draw (`ROBIN_MODEL_POWER_WATTS`, default 30 W). It estimates kWh as watts × seconds / 3,600,000 and operational gCO₂e as kWh × simulated intensity. The numerator includes delivered, blocked, withheld and failed eligible chat attempts. The denominator counts delivered replies over the same time window and model. Concurrent requests share hardware, so these time-based estimates can overcount actual machine energy.

For a reproducible host comparison, run the benchmark on the **same laptop as Ollama** against the Service URL printed earlier. Use the same questions, count, baseline and reference intensity for both models. Run one command at a time after the corresponding model has finished rolling out. The benchmark checks the serving model, excludes warm-up, and reports latency, outcomes and answers meeting a simple expected-answer check. An external meter can be used to cross-check the host estimate.

```powershell
$game = Read-Host 'Paste the game Service URL'
# Start at 120 and wait for 1.5B to serve a reply.
uv run --no-project --python 3.13 --with codecarbon==3.2.3 python scripts/measure_chat.py --base-url $game --model qwen2.5:1.5b --rounds 4 --intensity 120 --meter codecarbon --country HUN --output large.json
# Set the signal to 450 and wait for 0.5B. Keep the reference intensity identical.
uv run --no-project --python 3.13 --with codecarbon==3.2.3 python scripts/measure_chat.py --base-url $game --model qwen2.5:0.5b --rounds 4 --intensity 120 --meter codecarbon --country HUN --output small.json
```

Replace `HUN` with the three-letter country code of the inference host. The 120 used above is a simulated reference for comparing models. For location-based reporting, record the dated local intensity and source. CodeCarbon in machine mode estimates CPU, GPU and memory energy according to available sensors and hardware models. Record its reported coverage, idle-adjusted kWh per delivered reply, response quality and sample count. Use longer batches when the energy difference is close to the idle noise. The script's timing-only mode runs without CodeCarbon. For full Software Carbon Intensity use `(E × I + M) / R` with batch kWh, location-based intensity, allocated embodied grams and delivered replies. Supply `--embodied-grams` only with a documented allocation for that batch. [Benchmark source](scripts/measure_chat.py) · [CodeCarbon measurement method](https://pypi.org/project/codecarbon/3.2.3/)

## Architecture and decisions

![Robin Hoodie demo deployment](docs/diagrams/demo-deployment.svg)

All diagrams are editable PlantUML, with SVG previews for the presentation. In the logical view, a solid provider connection exposes an interface and a dashed dependency shows its consumer. Numbered sequence messages show request order and dashed returns carry results.

| View | Presentation preview | Editable source |
|---|---|---|
| Player and operator goals | [Use cases](docs/diagrams/use-cases.svg) | [PlantUML](docs/diagrams/use-cases.puml) |
| Logical services and contracts | [Component interfaces](docs/diagrams/component-interfaces.svg) | [PlantUML](docs/diagrams/component-interfaces.puml) |
| Physical services on the laptop and cluster | [Deployment](docs/diagrams/demo-deployment.svg) | [PlantUML](docs/diagrams/demo-deployment.puml) |
| Guarded chat and controlled failures | [Treasury chat](docs/diagrams/treasury-chat.svg) | [PlantUML](docs/diagrams/treasury-chat.puml) |
| Validation and signed player progress | [Password validation](docs/diagrams/validate-password.svg) | [PlantUML](docs/diagrams/validate-password.puml) |
| Signal, model choice and rollout | [Carbon response](docs/diagrams/carbon-response.svg) | [PlantUML](docs/diagrams/carbon-response.puml) |
| Publication, deployment and recovery | [Release sequence](docs/diagrams/release-sequence.svg) | [PlantUML](docs/diagrams/release-sequence.puml) |

| ADR | Implemented choice and trade-off |
|---|---|
| 1. Package the UI with the Game API | React/Vite builds static assets. Flask serves them from the same image with Waitress in Kubernetes. One release keeps UI and API compatible, at the cost of rebuilding the image for UI changes. |
| 2. Call local inference over HTTP | The player awaits an answer immediately. Guard and castle generation use the same host Ollama process and configured model. This avoids separate model services and duplicates of the weights. A guarded turn can need two calls and shares their outage boundary. |
| 3. Keep level rules and validation in Flask | The game applies different input/output checks across five levels. Levels 4 and 5 screen the incoming note. Levels 3 and 5 check the complete reply before delivery. Only a separate correct submission completes a level. |
| 4. Use signed anonymous sessions | Flask owns started, completed, unlocked and final-victory state. React renders the catalogue. A stable Kubernetes Secret lets a replacement pod verify the same browser cookie. This avoids a player database, while losing the cookie starts a fresh anonymous session. Older saves retain confirmed access. |
| 5. Keep inference on the laptop | Minikube deploys the web app and monitoring. Kubernetes can scale the game pods independently, while all pods still share one Ollama runtime. A NodePort Service carries player traffic across pod replacements. |
| 6. Switch model size using simulated intensity | Publish valid intensity through a mounted ConfigMap and change the Deployment's model only when the desired tier differs. This permits same-tier updates without restarting the game. Compare energy per delivered reply and reply quality on the actual hardware to evaluate the trade-off. |

## Run automated checks

Set up the Python and frontend dependencies using the local setup above. Run these checks from the repository root. The backend suite starts its own Flask process and uses scripted model replies. The last command requires kubectl and renders the Kubernetes monitoring configuration.

```powershell
.\scripts\test.ps1
npm --prefix frontend run build
kubectl kustomize monitoring -o "$env:TEMP\robin-monitoring-check.yaml"
```

**After the demo**, stop the controller, watcher and tunnels with Ctrl+C. Run `minikube -p minikube stop` to preserve the cluster for next time and stop the Ollama terminal if it was started for the demo. On the next run, restart the same profile and model host, then reopen the tunnels. Grafana already has the provided dashboard.

IMC Krems · AI Architecture and Cloud Computing · Mario Palagyi, Jerome Puthuparampil and Balqiz Azami
