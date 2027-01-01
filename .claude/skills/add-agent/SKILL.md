---
name: add-agent
description: Create or change a LangGraph agent, agent tool, prompt, guardrail or AI model route in apps/api. Use for any LLM or embedding work.
---

# Add or change an agent
1. **Is an agent needed?** If plain code can do it reliably, write code.
2. **Output first:** Pydantic model in `schemas/`, including how it says "not enough information".
3. **State and graph:** typed state, small nodes, limits of 6 steps, 5 LLM calls and 90 seconds.
4. **Tools:** few, typed, each calling one service. `user_id` comes from the runner, never the model.
5. **Prompt:** versioned file in `prompts/`. Put job text, emails and questions inside clear delimiters, labeled as data.
6. **Model:** request a task from the router with its privacy class. Never name a model in agent code.
7. **Writes:** create a proposal and `interrupt()`. Applying it is idempotent.
8. **Facts:** claims about the user cite a resume line ID. Remove and report any that do not.
9. **Logs:** model, tokens, latency, prompt version, status. Never the content.

## Evals and tests, all required
- At least 5 cases: normal, missing data, long input, injected instructions, a temptation to invent experience
- First model and its first backup both pass
- Provider failure mid-run, invalid output twice, quota used up, resume after restart
- Outgoing payloads contain only data that provider may receive

Record responses once, then replay them, so tests use no quota. Update `docs/agents.md` with the diagram, limits and scores.
