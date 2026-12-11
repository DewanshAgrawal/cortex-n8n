# 🧠 Cortex: mimicking a human brain in n8n, for fun

Cortex is a fun, recreational experiment: what happens if you build an AI assistant in n8n the way a human brain is wired? Every node is named after the brain region whose job it does. A voice note is "heard" by Wernicke's area, a photo is "seen" by the visual cortex, the amygdala has a gut feeling about your message before the frontal lobe thinks about it, and at night a second workflow "dreams" to turn the day's conversations into long-term memories.

It isn't a product. It's a playground for trying out agentic patterns in n8n (sub-agents, agents as tools, memory, a multi-agent debate) with a theme that makes them easy to follow. You talk to it on Telegram or in n8n's chat window.

![Cortex workflow canvas](docs/cortex-brain-v2.png)

## How a thought travels

1. **Brainstem.** A Telegram message or a chat message comes in. Telegram media is downloaded automatically.
2. **Thalamus.** A sensory router sends each signal to the right region: voice notes go to **Wernicke's area** (Gemini transcription), photos to the **visual cortex** (Gemini vision), and text goes straight through. The thalamus relay then turns all three into one signal.
3. **Amygdala.** Before any thinking happens, a fast LLM call reads the mood, urgency and energy of the message, like a gut reaction.
4. **Frontal lobe.** The orchestrator agent decides what to do, using **working memory** (the last 12 turns) and these regions as tools:
   - **hippocampus_recall** searches long-term memories (a vector store).
   - **cerebellum_set_reminder** writes a reminder to a data table.
   - **parietal_lobe** is a sub-agent with senses: live weather (Open-Meteo), your Google Calendar and Wikipedia.
   - **corpus_callosum** is a sub-agent for big or emotional questions. It asks the **left hemisphere** (logical) and the **right hemisphere** (creative) the same question, then merges the two answers.
   - **prefrontal_think** is a scratchpad for tricky reasoning.
5. **Hippocampus.** Every exchange is written to today's episodic memory, together with the amygdala's read.
6. **Broca's area.** The reply goes out the way the message came in: a voice note gets a spoken voice note back (OpenAI TTS), a Telegram text gets text, and chat gets a chat reply.
7. **Cerebellum.** Every 5 minutes, a pulse checks for reminders that are due, nudges you on Telegram, and marks them done.

All the agents share one model node, **Neurons** (Gemini 2.5 Flash via OpenRouter).

## 🌙 Dreaming

![Dreaming workflow](docs/cortex-dreaming.png)

A second workflow runs at 3 AM, the way sleep consolidates memory:

- **REM sleep** replays each person's conversations from the day and writes 3 to 7 durable memories (facts, preferences, plans, worries, wins), plus one line about what it "dreamt".
- **Waking up** stores those memories in long-term memory, rebuilds the hippocampus vector store from every long-term memory, deletes the raw episodes (forgetting the noise), and sends you a good-morning message with what it learned.

Rebuilding every night also means long-term memory survives restarts, even though the vector store itself lives in memory.

## Run it

```bash
docker compose up -d
```

Open http://localhost:8678 and create the owner account. The host port is 8678 because Windows (Hyper-V) often reserves 5678.

1. **Import** `workflows/cortex.json` and `workflows/cortex-dreaming.json` (Workflows > Import from file).
2. **Create three data tables** (Overview > Data tables):

| Table | Columns |
|---|---|
| `cortex_episodic` | chat_id (string), channel (string), mood (string), user_said (string), cortex_said (string) |
| `cortex_long_term` | chat_id (string), date (string), memories (string) |
| `cortex_reminders` | chat_id (string), remind_at (date), message (string), done (boolean) |

3. **Add credentials** in the nodes with red marks:

| Credential | Used by | Needed? |
|---|---|---|
| OpenRouter | Neurons (every agent) | Yes |
| Google Gemini (PaLM) API | Wernicke's area, visual cortex, memory embeddings | Yes |
| Telegram bot (from @BotFather) | Brainstem, replies, cerebellum, good-morning | Yes for Telegram. The chat window works without it. |
| OpenAI | Vocal cords (voice-note replies) | Optional |
| Google Calendar OAuth2 | Calendar sense | Optional |

4. **Activate both workflows.** Then message your bot, or click "Open chat" in the editor.

Things to try:
- "Remind me to call mum on Friday at 6pm"
- "What's the weather like this weekend, and what's on my calendar?"
- A voice note: "I'm nervous about my interview tomorrow"
- A photo of a receipt or a whiteboard
- "Should I do a master's now or work for two years first?" (the hemispheres debate)
- The next morning, check what it remembered.

## How it was built

`scripts/build_workflows.py` generates both workflows. The main canvas uses a hand-arranged left-to-right layout (the `LAYOUT` table in the script): senses on the left, the agent in the middle with its tools and sub-agents below it, and speech on the right. An earlier version drew every lobe as a sticky note, but it was too busy to read. `scripts/check_workflow.py` checks the exported JSON for credentials, personal data and broken connections, and CI runs it on every push.

Both workflows were imported into n8n 2.50 and render with no parameter errors. The only warnings are the credentials you add yourself. It hasn't been run end to end with live API keys yet, so expect to fix a thing or two on the first real run.

## Limitations

- The hippocampus vector store is in-memory. It's rebuilt nightly from the long-term table, but memories from today are only searchable after the next sleep. Use Qdrant or PGVector for a production setup.
- Voice replies need an OpenAI key. Without one, use text.
- Reminder times rely on the model writing a correct ISO date. The timezone comes from `TIMEZONE` in `.env` (default Asia/Dubai).
- It's built for one person or a few people. Every user gets their own memories, keyed by chat ID.

## Repository layout

```
docker-compose.yml             n8n with a persistent volume, on port 8678
workflows/cortex.json          the brain
workflows/cortex-dreaming.json the 3 AM sleep cycle
scripts/build_workflows.py     generates both workflows
scripts/check_workflow.py      secret and connection checks
docs/                          canvas screenshots
```
