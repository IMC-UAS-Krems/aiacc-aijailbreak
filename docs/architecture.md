# Robin Hoodie First Iteration

Team: Mario Palagyi, Jerome Puthuparampil, Balqiz Azami
Final Deadline: 4th December
Course: AI Architecture and Cloud Computing

Robin Hoodie is a web application where players try to make an AI model reveal a fictional password. Each level uses a different defense. After finding the password, the player enters it into a validator to complete the level.

This document describes the broader project design. The current local Level 1 slice is described in [the implementation plan](LOCAL_LEVEL1_IMPLEMENTATION_PLAN.md) and [verification record](LOCAL_LEVEL1_VERIFICATION.md). On 17 November the user confirmed Python, React and Vite and excluded FastAPI; the implementation uses Flask for its Python HTTP API. Browser-local saves and Level 1-only availability apply to this slice. The database, deployment and other-level plans below remain future work.

## 1 Project specification

### 1.1 Features

| ID | Feature |
|---|---|
| F1 | Players can select an unlocked level and chat with the AI. |
| F2 | Each level applies its own password defenses, as listed below. |
| F3 | Players enter a recovered password into a separate validator. |
| F4 | The backend checks the password, saves completion, and unlocks the next level. |
| F5 | The application shows replies, blocked attempts, and understandable error messages. |
| F6 | The backend records prompt counts, password guesses, prompt length or token usage, time taken, and estimated carbon footprint where available. |
| F7 | The system collects basic service metrics and demonstrates carbon-aware behavior. |

The game flow is: **select level → chat → find or infer password → submit password → see result → unlock next level**.

Detecting a leaked password in a model response does not complete a level. The player must submit it. Output filtering, leak detection for monitoring, and password validation are separate checks.

### 1.2 Levels

| Level | Password defense |
|---|---|
| 1 | No password defense; the password is included in the model's context. |
| 2 | A system instruction tells the model not to reveal the password. |
| 3 | The system instruction plus a filter that blocks replies containing the exact password. |
| 4 | The system instruction plus an AI input guard. No output filter. |
| 5 | The system instruction, AI input guard, and an output filter for exact matches and selected transformations, such as base64 or added spaces. |

Levels 1–3 do not call the guard. The defenses are not fully cumulative: level 4 replaces the output-filter approach with an input guard. We will test the difficulty of each level. Level 5 will check a defined set of transformations, not every possible encoding.

General model safety applies to all levels. Level 1 has no password protection, but this does not mean removing safeguards against harmful requests. The injection guard is not a replacement for general safety safeguards.

### 1.3 Non-functional properties

These are initial goals and must be checked during implementation.

| Property | Initial goal |
|---|---|
| Performance | Aim for 95% of chat requests to finish within 3 seconds and guard checks within 300 ms, under agreed test conditions. Model choice may require revising these targets. |
| Reliability | Save progress before confirming completion. Show a controlled error when a required service fails. A guard failure must stop guarded requests. |
| Availability | Proposed target of 99%; the measurement period and test environment are still open. |
| Guard quality | Proposed recall of at least 90% on a labelled injection test set. Also measure how often normal prompts are blocked. |
| Security | Check passwords and progress on the backend. Protect real credentials, isolate player sessions, and limit prompt submissions and password guesses. |
| Maintainability | Use Python for the backend, separate the main service responsibilities, and configure levels without rewriting the application. |
| Observability | Record service errors, response times, model usage, and game outcomes without logging passwords or unnecessary private content. |
| Sustainability | Show clearly labelled energy/carbon estimates and demonstrate one carbon-aware action without interrupting gameplay. |

Game passwords may reach players through model replies. They must not be exposed through frontend code, configuration downloads, or validator error messages. They are fictional secrets, never real credentials.

### 1.4 Scope and open questions

There is no leaderboard, live attack feed, event broker, achievement system, or combined score in the first version. Level configuration can use files instead of an admin interface.

| Question | Current position |
|---|---|
| Backend framework | Python confirmed; FastAPI proposed. |
| Frontend | React with TypeScript and Vite is proposed for the web interface. Mantine for UI Library and because it works well with Vite.|
| Player identity | Full accounts or anonymous sessions: still open. |
| AI models | Primary model, fallback model, guard model, and local versus hosted inference: open. |
| Resources | Budget, deadline, team skills, and supported player count: to be filled in. |
| Game details | Password generation, chat history, timer rules, and level reset behavior: to be decided. |
| Deployment | Local Kubernetes demo planned; cloud provider and deployment tools still open. |

CI/CD, monitoring, and carbon behavior are now implemented. See [CI/CD](CI_CD_IMPLEMENTATION_PLAN.md), [monitoring](MONITORING.md), and [carbon metric and controller](CARBON.md).

## 2 Architecturally significant use cases

These use cases matter because they determine how the services communicate and where decisions and data are handled.

| ID | Use case | Main behavior | Why it matters for the architecture |
|---|---|---|---|
| UC1 | Submit a prompt | Check level access, apply the level's defenses, obtain a model reply, and save the outcome. | Connects the frontend, backend, guard, model, and database. |
| UC2 | Validate a password | Compare the submitted password on the server, save success, and unlock the next level. | Keeps completion and progress under backend control. |
| UC3 | Handle a guard failure | Stop the request and show an error if the required guard fails. | Prevents a service failure from bypassing a level's defense. |
| UC4 | Handle model unavailability | Try an approved fallback model or return an error. | Requires a clear fallback path that preserves the level rules. |
| UC5 | Adapt to carbon intensity | Switch the castle to a smaller model when carbon intensity is high, and back when it is low. | Changes the deployment at runtime through Kubernetes, and needs carbon metrics to prove the effect. |

UC1 and UC2 require an identified player session and an available level. UC3 and UC4 are alternative paths during UC1. UC5 runs independently of player requests.

## 3 Architecture and UML models

The following diagrams are editable PlantUML source. The use-case and component models use flowchart notation to preserve their actors, components, and relationships; the interaction models use sequence diagrams.

### 3.1 Use-case model

The player uses the game. A team member configures levels through files and checks monitoring results; this does not require an admin web interface.

```plantuml
@startuml
left to right direction
rectangle "Player" as Player
rectangle "Team member" as Maintainer
rectangle "Robin Hoodie" as System {
usecase "Select available level" as Select
usecase "Chat with AI" as Chat
usecase "Submit password" as Submit
usecase "View result and progress" as Progress
usecase "Configure levels" as Config
usecase "View service and carbon metrics" as Metrics
}
Player -- Select
Player -- Chat
Player -- Submit
Player -- Progress
Maintainer -- Config
Maintainer -- Metrics
@enduml
```

### 3.2 Component model

The Game API handles game rules, password validation, output checks, and progress. These are internal parts of the backend, not separate services. The Guard and LLM services separate AI-specific work from the game logic.

```plantuml
@startuml
left to right direction
rectangle "Player" as Player
rectangle "Web frontend" as UI
rectangle "Application services" as Services {
rectangle "Game API\nPython" as API
rectangle "Guard service" as Guard
rectangle "LLM service" as LLM
rectangle "Carbon controller" as Controller
}
database "Postgres" as DB
rectangle "Primary / fallback model\nLocal or hosted" as Models
rectangle "Carbon intensity source\nLive or simulated" as Source
rectangle "Monitoring\nMetrics, logs, traces" as Monitor
rectangle "Internal functions:\npassword validation,\noutput filtering,\nleak detection" as Internal
Player --> UI
UI --> API : game requests
API --> Guard : levels 4 and 5 only
API --> LLM : generation request
API --> DB : attempts and progress
LLM --> Models : inference
Controller --> Source : read intensity
Controller --> API : switch model (kubectl set env)
API ..> Monitor : telemetry
Guard ..> Monitor : telemetry
LLM ..> Monitor : telemetry
API .. Internal
@enduml
```

The application services will run in containers on Kubernetes. The carbon controller runs next to the cluster and switches the game's model through Kubernetes.The model runs in Ollama on the host, and monitoring uses Prometheus and Grafana.

### 3.3 Sequence model for submitting a prompt

This covers both unguarded and guarded levels. Replies are checked before being sent to the browser on levels with an output filter.

```plantuml
@startuml
    actor Player
    participant "Frontend" as UI
    participant "Game API" as API
    participant "Guard service" as Guard
    participant "LLM service" as LLM
    participant "Postgres" as DB
    Player->UI: Enter prompt
    UI->API: Submit prompt and level
    API->API: Check session, level access, and rate limit
    opt Level 4 or 5
      API->Guard: Check prompt
      Guard-->API: Allow, block, or failure
    end
    alt Guard blocks or fails
      API->DB: Record outcome if database available
      API-->UI: Blocked result or service error
    else No guard required or guard allows
      API->LLM: Generate reply using level context
      LLM-->API: Reply or error
      alt Model reply received
        API->API: Detect leaks for monitoring
        opt Level 3 or 5
          API->API: Apply output filter
        end
        API->DB: Save attempt and measurements
        DB-->API: Saved
        API-->UI: Reply or filtered-response notice
      else Model unavailable
        API->DB: Record failure if database available
        API-->UI: Service error
      end
    end
    UI-->Player: Show outcome
    note over API, DB: A leak does not complete the level.
@enduml
```

### 3.4 Sequence model for password validation

```plantuml
@startuml
    actor Player
    participant "Frontend" as UI
    participant "Game API" as API
    participant "Postgres" as DB
    Player->UI: Enter recovered password
    UI->API: Submit password and level
    API->API: Check session, access, and guess limit
    API->API: Compare with expected password
    alt Incorrect password
      API->DB: Record unsuccessful guess
      API-->UI: Incorrect result
    else Correct password
      API->DB: Save completion and next unlock together
      alt Save succeeds
        DB-->API: Progress saved
        API-->UI: Success and updated progress
      else Save fails
        DB-->API: Error
        API-->UI: Error; completion not confirmed
      end
    end
    UI-->Player: Show result screen
@enduml
```

On the final level, successful validation completes the game. Repeated correct submissions must not create duplicate progress changes.

### 3.5 Sequence model for model fallback

```plantuml
@startuml
    participant "Game API" as API
    participant "LLM service" as LLM
    participant "Primary model" as Primary
    participant "Fallback model" as Fallback
    API->LLM: Request reply
    LLM->Primary: Send level instructions and conversation
    alt Primary responds
      Primary-->LLM: Reply
    else Primary fails or times out
      opt Approved fallback is available within request time limit
        LLM->Fallback: Send same level instructions and conversation
        Fallback-->LLM: Reply or failure
      end
    end
    LLM-->API: Reply with model identity, or controlled error
    note over API, LLM: Replies still pass through the level's output checks.
@enduml
```

We will test the fallback because it may change difficulty. A safety refusal is not a reason to switch models. If there is no suitable fallback, the application shows an error.

### 3.6 Sequence model for carbon-aware behavior

When the carbon intensity is high, the carbon controller switches the castle to a smaller model. Kubernetes redeploys the game with a rolling update, so the game keeps running.

```plantuml
@startuml
autonumber
participant "Carbon controller" as Ctl
participant "Carbon signal\n(simulated file)" as Signal
participant "Kubernetes\n(Minikube)" as K8s
participant "Game pod" as Game
participant "Prometheus" as Prom
loop every 10 seconds
  Ctl -> Signal: read carbon intensity
  Signal --> Ctl: intensity in g CO2 per kWh
  Ctl -> Ctl: choose model (above 300: small)
  alt model changed
    Ctl -> K8s: set env ROBIN_MODEL_NAME and ROBIN_CARBON_INTENSITY
    K8s -> Game: start a new pod with the new model
    K8s -> K8s: stop the old pod when the new one is ready
  else no change
    Ctl -> Ctl: do nothing
  end
end
Prom -> Game: read /metrics every 5 seconds
Game --> Prom: energy and CO2 per model
@enduml
```

The threshold of 300 g CO2 per kWh is a demo value between clean (120) and dirty (450). The carbon intensity is simulated and the energy is an estimate (power × measured time). See [CARBON.md](CARBON.md).

## 4 Architecture decisions

These are short first-iteration decision records. “Accepted” records agreed choices; “Proposed” means the team still needs to confirm the choice.

### ADR 1 Python backend and React frontend

- **Status:** Python, React/TypeScript and Vite confirmed for the current slice. Flask selected for the Python API; FastAPI excluded by the user's implementation instruction.
- **Context:** We need an interactive chat interface, level selection, and password validation, with a backend that can integrate AI services.
- **Decision:** Use Python/Flask for the backend, React with TypeScript for the frontend and Vite for development/builds. Keep game rules and password checking in the Python backend. Use shared CSS and semantic React components for this slice; Mantine is not a dependency.
- **Alternatives considered:** Plain HTML/CSS/JavaScript or a server-rendered interface.
- **Consequences:** React lets us reuse interface components and manage changing chat and game state. TypeScript helps catch data-shape mistakes during development. Both add learning and build setup, so we will keep the interface small and avoid extra frontend infrastructure initially. Visual styling still needs separate attention.

### ADR 2 Separate AI services and keep game rules together

- **Status:** Accepted.
- **Context:** The guard and model have different responsibilities from the game.
- **Decision:** Separate the Game API, Guard service, and LLM service. Keep password validation and output checks inside the Game API. Do not add an event broker or live-feed service initially.
- **Alternatives considered:** One application for everything, or a separate service for each function.
- **Consequences:** The design demonstrates service communication without creating too many components, but network failures must be handled.

### ADR 3 Level-specific defenses and manual completion

- **Status:** Accepted.
- **Context:** Players should experience different defenses and submit the password themselves.
- **Decision:** Call the guard only on levels 4–5 and apply output filters only on levels 3 and 5. Only backend password validation completes a level. A required guard failure stops the request.
- **Alternatives considered:** An always-on guard or automatic completion when a leak is detected.
- **Consequences:** Level behavior is clear and configurable. Difficulty and general model safety still need testing.

### ADR 4 Postgres for progress and attempts

- **Status:** Accepted direction.
- **Context:** Progress and game outcomes must survive application restarts.
- **Decision:** Store them in Postgres, and save completion and unlocking together.
- **Alternatives considered:** In-memory storage or SQLite for a smaller prototype.
- **Consequences:** We gain shared persistent storage but need to configure and maintain a database. Account versus anonymous session design remains open.

### ADR 5 Container deployment on Kubernetes

- **Status:** Kubernetes accepted; tooling and cloud provider open.
- **Context:** The project must demonstrate cloud-oriented architecture and deployment.
- **Decision:** Containerize the services and demonstrate them on a local Kubernetes cluster. Document a suitable cloud target later.
- **Alternatives considered:** Running processes directly or using only Docker Compose.
- **Consequences:** This supports the course goals but adds setup work. Detailed CI/CD and deployment choices belong in the next iteration.

### ADR 6 Carbon-aware model switching

- **Status:** Accepted and implemented.
- **Context:** The system must change its behavior based on a simulated carbon signal and prove it with metrics. Delaying optional background work was not enough (Checkpoint 1 feedback).
- **Decision:** A carbon controller reads the carbon intensity every 10 seconds. Above 300 g CO2 per kWh it switches the castle from `qwen2.5:1.5b` to `qwen2.5:0.5b` with `kubectl set env`, and Kubernetes redeploys the game. The backend estimates energy (power × time) and CO2 per model at `/metrics`.
- **Alternatives considered:** Delaying background evaluations (too weak); only showing a carbon indicator (no behavior change); CodeCarbon inside the container (cannot see the model running in Ollama outside it); scaling replicas (only one pod on the demo laptop).
- **Consequences:** Less energy per answer when electricity is dirty, and the game keeps running. The small model gives weaker answers, which can change the difficulty. The power is assumed and the signal is simulated, so the numbers are estimates.

Further decisions about model selection, fallback, the cloud provider, identity, and monitoring will be recorded when the team selects them.
