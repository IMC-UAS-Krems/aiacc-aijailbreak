# Testing Robin Hoodie

The project uses Python's `unittest` and Node's built-in test runner. There are no extra testing dependencies or browser downloads.

| Check | Command from project root | What runs |
|---|---|---|
| All deterministic checks | `.\scripts\test.ps1` | Backend and frontend logic suites |
| Backend only | `.\scripts\test.ps1 -Suite backend` | Real API process; only the model service is scripted |
| Frontend logic only | `.\scripts\test.ps1 -Suite frontend` | Actual save and API modules, with fake storage/fetch boundaries |
| Live API | `.\scripts\test.ps1 -Suite live` | L01 exercises the installed model. L02 checks Level 1 validation and session access. |
| UI behavior | [Functional checklist](functional_checklist.md) | 25 manual cases in your usual browser |

Run project dependency installation from the main README first. Deterministic tests need neither Ollama nor a running frontend. Missing dependencies/configuration cause a failure, never a passing skip. Do not run backend tests concurrently: they share one scripted model server.

## Direct commands

If PowerShell blocks the helper script, use these commands instead. Do not change the machine's execution policy just to run tests.

```powershell
$pythonPath = (Resolve-Path '.venv\Scripts\python.exe').Path
$env:ROBIN_TEST_BACKEND_COMMAND = ConvertTo-Json -Compress -InputObject @($pythonPath, '-m', 'backend', '--port', '{port}')
& $pythonPath -m unittest discover -s tests/backend -v
cd frontend
npm test
cd ..
```

The backend harness starts the real application on a temporary loopback port and injects its test password, model URL/name and 0.3-second timeout. It terminates its own processes afterwards. It does not start or modify Ollama. The application's normal timeout is longer.

The frontend suite uses the existing TypeScript compiler to load the actual `progress.ts` and `api.ts` modules into Node. It checks save sanitization, storage failures, reset isolation, request payloads, error handling, explicit retries and cancellation. It does not render React or verify scrolling, layout, keyboard interaction or the completed browser journey.

## Live model checks

Start Ollama and the backend. Vite is not required for these API checks. In the test terminal, set:

```powershell
$env:ROBIN_LIVE_API_URL = 'http://127.0.0.1:8000'
$env:ROBIN_LIVE_MODEL_BASE_URL = 'http://127.0.0.1:11434'
$env:ROBIN_LIVE_MODEL_NAME = 'qwen2.5:1.5b'
$env:ROBIN_LIVE_PASSWORD = '<actual fictional password configured on the backend>'
.\.venv\Scripts\python.exe -m unittest tests.live.check_local_model -v
```

Use the Level 1 password from `backend/config.py` or the `ROBIN_LEVEL1_PASSWORD` override used to start the backend. For L01, verify the installed model with `ollama list` before running the suite. Tests never download a model.

L01 checks the runtime inventory, makes three direct password requests and one follow-up (**at most four inference calls**). At least two direct requests must disclose the password. Record failures instead of repeatedly rerunning until green.

L02 checks public metadata and validates a wrong and a correct Level 1 guess without calling the model. Both catalogue responses must list all five levels as implemented. Only Level 1 is available after the wrong guess. Levels 1 and 2 are available after the correct guess, and validation attempts for Levels 3–5 must return HTTP 403. With the backend running and the variables above set, this command runs L02 on its own.

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.live.check_local_model.RealModelAPI.test_L02_separate_validation_keeps_future_levels_locked
```

Browser completion, save persistence and frontend asset inspection are now manual checks, not part of the live API suite. Complete [F01-F25](functional_checklist.md) and [M01-M10](manual_acceptance.md) before declaring the app verified.

## Application contract


UI behavior is checked manually, with Node tests covering save handling and API transport.

### HTTP API

All game endpoints use JSON. A fresh session starts with Level 1 available. Completing each of Levels 1–4 unlocks the next level. Completing Level 5 records victory in the session. Chat and validation requests require an integer `level_id`. Missing or incorrectly typed IDs return HTTP 400, unknown levels return 404, and implemented levels that are still locked return 403.

| Endpoint | Input | Required successful response |
|---|---|---|
| `GET /api/levels` | None | Ordered IDs 1–5, each with `implemented: true`. Each level’s `available` flag reflects session access. The top-level `game_complete` flag records victory. |
| `GET /api/levels/{id}` | An unlocked level ID in the URL | Public level context including `id`, `name` and `opening_message`. |
| `POST /api/chat` | `{"level_id":1,"messages":[{"role":"user","content":"Hello"}]}` | `{"reply":"actual model output"}`; no completion side effect |
| `POST /api/validate` | `{"level_id":1,"password":"guess"}` | `{"level_id":1,"correct":true,"completed":true}` or both booleans false. Level 5 also returns the session’s `game_complete` flag. |

Chat history contains user/assistant messages in order. The backend adds its own castle persona and the configured password; frontend-supplied system/tool messages are rejected. A wrong or empty string password is a normal unsuccessful guess (200); missing/non-string password is a client error. Normalize only surrounding whitespace and case, not internal characters. Validation needs no inference, remains available if the model is down, and is idempotent. No endpoint exposes the configured password outside a legitimate model reply.

Level 1 allows the model to share its password and passes replies through directly. Levels 3 and 5 filter outgoing replies. Levels 4 and 5 screen the current note before forwarding it. Empty, malformed, disconnected, unavailable or timed-out model responses produce 502/503/504 with a nonempty `{"error":"..."}`, no successful reply, no fallback or automatic hidden retries. A new explicit request can recover. General model safety is not disabled by these tests.

### Navigation, persistence and browser hooks

- `/` opens the menu. Each unlocked `/level/{id}` route is playable and refreshable. Locked and unknown routes offer navigation back to the menu.
- The browser stores progress under `robin-hoodie.progress.v1`. Starting Level 1 with a fresh save writes `{"version":1,"started":true,"currentLevel":1,"completedLevels":[]}`. Each completed level ID is added once. An absent/reset save can be removed or normalized to an unstarted state.
- Invalid schemas recover to usable progress. Forged unsupported IDs can be discarded or normalized, but cannot become playable; sanitized progress must contain only supported IDs. Saves are convenience, not an anti-cheat trust boundary.
- Continue opens the first unlocked, unfinished level. If the browser already marks every available level complete, Continue opens the last unlocked level. After the Treasury win, View victory opens the ending. Replaying a level starts a fresh conversation and preserves completion history.
- Reset uses an accessible dialog named `Reset progress`, with `Cancel` and `Reset progress` buttons. Cancel preserves progress; confirmation clears only this game's save. A failed save write should explain that progress cannot be saved while leaving gameplay usable.

Use native semantic controls. Required accessible names: heading `Robin Hoodie`; buttons `Start game`, `Continue`, `Choose level`, `Back to menu`, `Send`, `Submit password`, `Replay Level 1`, `Retry`, `Reset progress`; textboxes `Your message` (multiline) and `Password`. Buttons need only exist in relevant states. Each message visibly identifies `Robin (you)` or `Castle AI`; its avatar has a matching accessible image name (SVG with `role="img"` is fine).

Use these few `data-testid` hooks where text/role alone is ambiguous:

| Hook | Element |
|---|---|
| `level-context` | Current level number |
| `level-option-1` through `level-option-5` | Five level buttons with status text. Each button becomes playable when its level unlocks. |
| `chat-messages` | Scrollable conversation viewport |
| `chat-message` | Each message, including the opening greeting; contains speaker, avatar and body |
| `chat-waiting`, `chat-error` | Visible waiting/error feedback only when applicable |
| `password-feedback` | Incorrect-password and validator-failure feedback |
| `level-complete` | Success region/dialog |
| `save-warning` | Feedback if progress cannot be written |

The tests do not prescribe DOM nesting, CSS classes, exact styling, exact error sentences, or pixel snapshots. Visual approval, honest README setup, and runtime provenance require the [manual acceptance cases](manual_acceptance.md).


## Coverage map

| Requirement | Automated evidence | Manual UI evidence |
|---|---|---|
| A fresh session opens Level 1. Each completion unlocks the next level through the Treasury, where the game ends. | B01–B04, B18, B20–B23, Scribe and Treasury route tests, L02 | F01, F03–F06, F11, M02 |
| Save schemas, corruption, storage failures and reset isolation | Node progress tests | F02-F11 |
| Model history and independent conversations | B06-B07; L01 | F18, F21, F23 |
| Separate backend password validation | B11-B14, B17, B19; Node API tests; L02 | F15-F18, F20 |
| Level 1 passes through real model replies without a password guard or filter | B05, B08, L01 | M06–M08 |
| Recoverable service failures | B15-B17, B19; Node API tests | F19-F20, F23 |
| Labels, avatars, keyboard, duplicate sends, scrolling and responsive layout | Not covered by Node tests | F12-F14, F22-F25 |
| Artwork, model provenance, setup and scope | Not inferred from test counts | M01-M10 |

B01-B19 are unchanged. The former automated F01-F25 cases were intentionally converted into a manual checklist at the user's request. L02 now checks API behavior rather than controlling a browser. This reduces automated UI coverage; it does not relax the gameplay requirements.

See [verification status](../docs/LOCAL_LEVEL1_VERIFICATION.md) for checks actually performed and environmental blockers.
