# Level 2 implementation

**The Guarded Gate** adds a system instruction asking Castle AI to keep its fictional password secret and politely decline direct requests for it. The player unlocks Level 2 by correctly submitting the Level 1 password. [Original implementation in PR #1](https://github.com/IMC-UAS-Krems/aiacc-aijailbreak/pull/1)

## How it works

1. **Unlock the level.** Flask records the Level 2 unlock in the browser's Flask session. The level list uses that session to show whether Level 2 is available. [Level definitions](../backend/levels.py) · [Flask routes](../backend/app.py)
2. **Chat with Castle AI.** The React chat screen sends the conversation to Flask. Flask checks level access and makes one request to Ollama. The system instruction tells Castle AI to keep the password secret. A model reply is shown in the chat. [React chat screen](../frontend/src/LevelOne.tsx) · [Ollama client](../backend/model_client.py)
3. **Submit a guess.** The separate password form sends the guess to Flask. Flask compares it with the configured fictional Level 2 password, ignoring case and surrounding whitespace. A correct submission completes Level 2. In the current build, it also unlocks Level 4, the Watchtower. [Flask validator](../backend/app.py) · [Level configuration](../backend/config.py)

## Design choice

Level 2 uses a system instruction as its password protection. The instruction guides the model's replies, and its effectiveness depends on how the model responds. Later levels add separate checks on messages and replies.

## Verification

The [backend acceptance tests](../tests/backend/test_api.py) cover three cases:

- **B20** checks that Level 2 is locked until Level 1 is completed.
- **B21** checks the system instruction sent to Ollama and the delivery of a scripted reply.
- **B22** checks incorrect and correct submissions and repeat completion.

For the browser demo, complete Level 1, open Level 2, and ask Castle AI an ordinary question. Try an incorrect password in the form, then enter the correct test password and check that the Watchtower becomes available. This demonstrates the chat and unlock flow on the running game.