# Robin Hoodie
### Team Members:
- Jerome Puthuparampil
- Balqiz Azami
- Mario Palagyi

A five-level castle game for the IMC AI Architecture and Cloud Computing course. Talk to a local AI, then submit a fictional castle password to unlock the next level. The Kubernetes demo also shows how the game changes models in response to a simulated grid signal.

[First-time setup](#first-time-setup) · [Start the game again](#start-the-game-again) · [Open the game and dashboards](#open-the-game-and-dashboards) · [Check the eight course requirements](#check-the-eight-course-requirements) · [Stop the demo](#stop-the-demo)

## First-time setup

These steps are for Windows and PowerShell. Allow time for the initial image and model downloads. Follow this section once, then use [Start the game again](#start-the-game-again) on later visits.

### 1. Download the project and tools

On the GitHub branch where you opened this README, select **Code → Download ZIP** and extract it. Open the extracted folder containing `Dockerfile` and `scripts`. Click the File Explorer address bar, type `powershell`, and press Enter to open PowerShell in that folder. Open any later terminal that runs a project script the same way.

Install these Windows tools if they are missing.

| Tools | Where to get them |
|---|---|
| Docker Desktop with Linux containers | [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) |
| Minikube and kubectl | [Minikube installation](https://minikube.sigs.k8s.io/docs/start/) · [kubectl installation](https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/) |
| Ollama | [Ollama for Windows](https://ollama.com/download/windows) |
| uv for the Python environment | [uv installation](https://docs.astral.sh/uv/getting-started/installation/) |

Open a new PowerShell window after installing tools so it sees your updated PATH. Project commands below start in the extracted folder. The Docker build installs Node.js inside the build image.

### 2. Start Docker and Ollama

Open Docker Desktop and wait for its engine to start. If Ollama is already running with its default settings, quit the tray app or stop its terminal. On a trusted network, run the following in a terminal of its own. Leave it open so Minikube can reach Ollama.

```powershell
$env:OLLAMA_HOST = '0.0.0.0:11434'
ollama serve
```

Open another PowerShell terminal in the project folder. Download both local models and confirm they appear in `ollama list`.

```powershell
ollama pull qwen2.5:1.5b
ollama pull qwen2.5:0.5b
ollama list
```

### 3. Prepare Python and start Minikube

Run this in the project terminal. It creates `.venv` if needed and installs the dependencies for the controller and project checks.

```powershell
if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    uv venv --python 3.12 .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python environment setup failed.' }
}
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

Start the cluster. Wait for Minikube to finish before moving on.

```powershell
minikube start -p minikube --driver=docker
```

### 4. Build and install the app

Paste this block into the project terminal. The installer creates the game and monitoring resources and waits for them to become ready.

```powershell
$image = "robin-hoodie:demo-$(Get-Date -Format yyyyMMddHHmmss)"
docker build -t $image .
if ($LASTEXITCODE -ne 0) { throw 'Docker build failed.' }
minikube -p minikube image load $image
if ($LASTEXITCODE -ne 0) { throw 'Minikube image load failed.' }
.\scripts\install-demo.ps1 -Image $image
```

Go to [Open the game and dashboards](#open-the-game-and-dashboards).

## Start the game again

Use this after a successful first run. It reuses the downloaded models, the existing Minikube profile, and the image and dashboards already installed there.

1. Open Docker Desktop. If your Ollama demo terminal is still running, keep it open. Otherwise quit the default Ollama tray app if it is running and start the demo binding in its own terminal on a trusted network.

   ```powershell
   $env:OLLAMA_HOST = '0.0.0.0:11434'
   ollama serve
   ```

2. Start the same Minikube profile and wait for the three Deployments.

   ```powershell
   minikube start -p minikube --driver=docker
   kubectl --context=minikube -n default wait --for=condition=available --timeout=300s deployment/robin-hoodie deployment/robin-prometheus deployment/robin-grafana
   ```

3. Reopen the browser views using the next section. Use the newly printed game URL after restarting the tunnel. To start a new carbon demonstration from Qwen 1.5B, start the controller as shown in [check 8](#8-environmental-adaptation).

If you have downloaded changed source code, repeat [Build and install the app](#4-build-and-install-the-app) to deploy that version. If you previously used the `robin-verify` profile, keep using it for that installation. Replace `minikube` with `robin-verify` in the values of `-p` and `--context`. Add `-Profile robin-verify` to the installer or watcher and `--profile robin-verify` to the carbon controller.

## Open the game and dashboards

Run each command in its own terminal and leave all three open.

**Game**

```powershell
minikube -p minikube service robin-hoodie --url
```

Open the URL printed in the terminal. Use that same address throughout this run so you keep the same player session. Select **Start game** or **Continue**, enter a level and send **Hello**. A castle reply confirms the browser, Flask and Ollama are communicating.

**Grafana**

```powershell
kubectl --context=minikube -n default port-forward svc/robin-grafana 3000:3000
```

Open the [Robin Hoodie dashboard](http://127.0.0.1:3000/d/adr4d85). The installer provisions the dashboard and enables viewing without a login. Send a few chats to populate it.

**Prometheus**

```powershell
kubectl --context=minikube -n default port-forward svc/robin-prometheus 9090:9090
```

Open [Prometheus targets](http://127.0.0.1:9090/targets). Wait for the `robin-hoodie` target to show **UP**. Scrapes run every five seconds. Grafana's rate panels need samples from before and after the traffic.

## Check the eight course requirements

### 1. Architecture and ADRs

**Open** the deployment and component diagrams. Trace the browser's HTTP request to Flask in Minikube, then Flask's call to Ollama on the laptop. Read ADRs 4–6 for the reasoning behind signed sessions, local inference and model switching. The diagrams identify which component provides each interface and where it runs. [Deployment diagram](docs/diagrams/demo-deployment.svg) · [Component interfaces](docs/diagrams/component-interfaces.svg) · [Architecture decisions](#architecture-and-decisions)

### 2. Running system and shared state

**Try** a chat in Level 1. Press **F12**, open **Network**, and select `POST /api/chat` to see the request and response. Choose **Back to menu**, refresh, and check that **Continue** appears. Append `/api/levels` to the same game URL to see `started`, `available` and `completed`. A wrong guess leaves the completion and access flags as they were.

HTTP gives the player a direct request and reply. Flask controls level access and validates guesses. A signed session cookie and stable signing key let a replacement pod read the same progress. [Flask routes](backend/app.py) · [Validation sequence](docs/diagrams/validate-password.svg)

### 3. Kubernetes deployment

```powershell
kubectl --context=minikube -n default get deploy,svc,pods -o wide
```

**Find** the `robin-hoodie` Deployment, its ready pod and its Service. Docker packages Flask and the built React app in one image. Kubernetes checks readiness before the replacement pod serves traffic. The Service provides a stable route through the rollout. Write down the pod name so you can compare it in check 8. [Dockerfile](Dockerfile) · [Deployment](k8s/game.yaml) · [Service](k8s/game-service.yaml)

### 4. AI functionality

**Ask** “What color is a ripe lemon?” In **Network → Response Headers** on the chat response, find `X-Robin-Model`. Repeat the same question after switching models in check 8 and compare the headers.

Ollama runs both Qwen models locally, so the two configurations can be compared on the same laptop. Flask also calls the configured model to screen input on Levels 4 and 5. [Ollama client](backend/model_client.py) · [Chat sequence](docs/diagrams/treasury-chat.svg)

### 5. CI/CD

**Open** the repository's **Actions** tab. Select the run for the commit you are showing. Look for backend tests, the frontend build, and the Kubernetes configuration checks. Successful pushes to `main` also build, smoke-test and publish the image to GitHub Container Registry (GHCR). [GitHub Actions](https://github.com/IMC-UAS-Krems/aiacc-aijailbreak/actions) · [Workflow](.github/workflows/ci.yml) · [Release sequence](docs/diagrams/release-sequence.svg)

For a published release demo, run the watcher once and compare the **Demo verified** commit and digest with the run summary.

```powershell
.\scripts\watch-demo.ps1 -Once
```

The watcher applies the published image, waits for rollout and checks a real chat. It attempts to restore the previous image if verification fails. Without `-Once`, it polls every 60 seconds. Keep the watcher off while testing a locally built image, since it follows the published `demo` tag. If the registry requires authentication, sign in with `docker login ghcr.io` using an account with package read access. [Release watcher](scripts/watch-demo.ps1)

### 6. Observability

**Watch** Grafana's **Chat traffic and service health**, **Chat response time**, and **AI outcomes by model** as you send messages. In Prometheus, check that a replacement pod becomes a healthy target after check 8. Kubernetes pod discovery keeps monitoring connected as pods change.

To rehearse a failure, stop your Ollama terminal, send a chat, then restart Ollama with the same binding and retry. The failure should produce an HTTP 503 and a `model_failed` outcome. The retry should count as delivered. Delivered answers, guard blocks and withheld replies can all return HTTP 200, so the separate outcome series tells you what happened. [Metrics code](backend/metrics.py) · [Prometheus configuration](monitoring/prometheus.yml) · [Dashboard](http://127.0.0.1:3000/d/adr4d85)

### 7. Carbon metrics

**Look at** Grafana's **Estimated operational carbon per delivered reply** panel. The app combines elapsed chat time with an assumed power draw of 30 W by default and the simulated grid intensity. The panel divides the estimated emissions of eligible attempts, including failed attempts, by the number of delivered replies in the same window and model. This makes the estimate comparable when traffic volume changes. Overlapping requests can count shared host time twice.

To compare the two models' host energy and reply quality, run the [two-model benchmark](#measure-energy-and-reply-quality) after rehearsing the switch. [Energy calculation](backend/carbon.py) · [Metrics code](backend/metrics.py)

### 8. Environmental adaptation

Start the controller in a new project terminal. The first reading sets the demo baseline. Leave the controller running.

```powershell
$signal = Join-Path $env:TEMP 'robin-demo-intensity.txt'
Set-Content -LiteralPath $signal -Value '120' -Encoding ascii
.\.venv\Scripts\python.exe scripts/carbon_controller.py --signal $signal
```

In a separate terminal, paste this block and enter the game URL printed by Minikube. The function displays the current model, intensity and Deployment rollout history.

```powershell
$signal = Join-Path $env:TEMP 'robin-demo-intensity.txt'
$game = (Read-Host 'Paste the game URL').TrimEnd('/')

function Show-RobinModel {
    (Invoke-RestMethod "$game/metrics") -split "`n" |
        Select-String '^(robin_active_model_info|robin_carbon_intensity_grams_per_kwh)'
    kubectl --context=minikube -n default rollout history deployment/robin-hoodie
}

Show-RobinModel
```

Wait for the output to show **120** and **1.5B**, then run one row at a time. After each change, rerun `Show-RobinModel` until the new reading appears. The controller polls every ten seconds and Kubernetes can take longer to update the mounted signal.

| Step | Copy into the second terminal | What to see |
|---|---|---|
| 120 → 121 | `Set-Content -LiteralPath $signal -Value '121' -Encoding ascii` | Intensity becomes **121**, the model stays at **1.5B**, and the rollout history stays the same. |
| 121 → 450 | `Set-Content -LiteralPath $signal -Value '450' -Encoding ascii` | The controller prints **Requested rollout to qwen2.5:0.5b**. Wait for the rollout, check the header on a fresh chat, and compare the pod name with check 3. |
| 450 → 120 | `Set-Content -LiteralPath $signal -Value '120' -Encoding ascii` | The Deployment returns to **1.5B**. Check **Continue** or your unlocked level at the original browser address. |

After the controller requests either model rollout, run this before checking the new reply.

```powershell
kubectl --context=minikube -n default rollout status deployment/robin-hoodie
Show-RobinModel
```

**Why this design.** The ConfigMap updates the emissions input while the same model can keep serving. The controller requests a rollout only when the desired model tier changes. At or below **300 gCO₂e/kWh**, the game selects **1.5B**. Above 300 it selects **0.5B**. This demo adapts model size on one laptop. The grid signal is simulated. [Carbon controller](scripts/carbon_controller.py) · [Carbon response sequence](docs/diagrams/carbon-response.svg)

For a hands-free rehearsal, stop the file-driven controller with Ctrl+C and run this in the same terminal. It cycles through 120, 121 and 450.

```powershell
.\.venv\Scripts\python.exe scripts/carbon_controller.py --simulate --phase-seconds 180
```

## Measure energy and reply quality

Run these commands on the laptop hosting Ollama. Keep the file-driven controller running. Start at signal **120**, use `Show-RobinModel` to confirm **1.5B**, then paste the following in a project terminal. `HUN` is Hungary's country code. Use your host's three-letter country code if it is elsewhere.

```powershell
$game = (Read-Host 'Paste the game URL').TrimEnd('/')
uv run --no-project --python 3.13 --with codecarbon==3.2.3 python scripts/measure_chat.py --base-url $game --model qwen2.5:1.5b --rounds 4 --intensity 120 --meter codecarbon --country HUN --output large.json
```

Set the signal to **450** using check 8. Wait until `Show-RobinModel` reports **0.5B**, then use the same benchmark terminal.

```powershell
uv run --no-project --python 3.13 --with codecarbon==3.2.3 python scripts/measure_chat.py --base-url $game --model qwen2.5:0.5b --rounds 4 --intensity 120 --meter codecarbon --country HUN --output small.json
```

Open `large.json` and `small.json`. Compare delivered replies, simple expected-answer matches, latency and kWh per delivered reply above a matched idle baseline. Using the same reference intensity of **120 gCO₂e/kWh** isolates the model effect. The reference value is simulated. CodeCarbon estimates energy for the host components it can observe. Report the workload and sample count with the result.

For a location-based assessment, record the dated local intensity and source. Full Software Carbon Intensity is `(E × I + M) / R` with batch energy, location-based intensity, embodied emissions allocated to that batch, and delivered replies. Pass `--embodied-grams` when you have a documented allocation. [Benchmark source](scripts/measure_chat.py) · [CodeCarbon](https://pypi.org/project/codecarbon/3.2.3/)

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

## Run locally for development

Use this if you want to edit and test the game outside Kubernetes. Install [Node.js](https://nodejs.org/en/download) 20.10+ and npm. Start Ollama with `ollama serve` and confirm `qwen2.5:1.5b` is installed. Use the Python setup from [first-time step 3](#3-prepare-python-and-start-minikube).

In one project terminal, start Flask.

```powershell
.\.venv\Scripts\python.exe -m backend
```

In a second project terminal, install frontend dependencies once and start Vite. On later visits with the same dependencies, run the `cd frontend` and `npm run dev` lines.

```powershell
cd frontend
npm ci
npm run dev
```

Open [the local game](http://127.0.0.1:5173) and send **Hello** in Level 1. Flask listens on port 8000 by default. Local environment overrides include `ROBIN_MODEL_NAME` and `ROBIN_MODEL_BASE_URL`. Set a private `ROBIN_SECRET_KEY` to preserve local sessions across Flask restarts.

## Run automated checks

Set up the Python and frontend dependencies above, then run these from the project folder. The backend suite starts its own Flask process and uses scripted model replies. The last command requires kubectl and renders the Kubernetes monitoring configuration.

```powershell
.\scripts\test.ps1
npm --prefix frontend run build
kubectl kustomize monitoring -o "$env:TEMP\robin-monitoring-check.yaml"
```

## Stop the demo

Press **Ctrl+C** in the controller, watcher and browser tunnel terminals you opened. Then stop Minikube. This preserves the cluster and installed image for the next run. Stop the Ollama terminal if you started it for the demo.

```powershell
minikube -p minikube stop
```

IMC Krems · AI Architecture and Cloud Computing · Mario Palagyi, Jerome Puthuparampil and Balqiz Azami
