"""Generates the Cortex workflows. Positions are laid out so the canvas reads as a brain (side view, facing left)."""
import json, uuid, pathlib

LC = "@n8n/n8n-nodes-langchain."
BASE = "n8n-nodes-base."
OUT = pathlib.Path(__file__).resolve().parent.parent / "workflows"


def uid(seed):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "cortex/" + seed))


class WF:
    def __init__(self, name):
        self.name, self.nodes, self.conn = name, [], {}

    def node(self, name, type_, ver, pos, params=None, **extra):
        n = {"parameters": params or {}, "type": type_, "typeVersion": ver, "position": list(pos), "id": uid(self.name + name), "name": name}
        n.update(extra)
        self.nodes.append(n)
        return name

    def sticky(self, key, text, x, y, w, h, color):
        self.nodes.append({"parameters": {"content": text, "height": h, "width": w, "color": color},
                           "type": BASE + "stickyNote", "typeVersion": 1, "position": [x, y], "id": uid(self.name + key), "name": key})

    def link(self, src, dst, kind="main", out=0, inp=0):
        c = self.conn.setdefault(src, {}).setdefault(kind, [])
        while len(c) <= out:
            c.append([])
        c[out].append({"node": dst, "type": kind, "index": inp})

    def dump(self, fname):
        wf = {"name": self.name, "nodes": self.nodes, "connections": self.conn, "settings": {"executionOrder": "v1"}}
        (OUT / fname).write_text(json.dumps(wf, indent=2, ensure_ascii=False) + "\n")


def table(name):
    return {"__rl": True, "mode": "name", "value": name}


def cols(values):
    return {"mappingMode": "defineBelow", "value": values, "matchingColumns": [], "schema": [], "attemptToConvertTypes": False, "convertFieldsToString": False}


def assign(fields, keep=False):
    p = {"assignments": {"assignments": [{"id": uid(k + str(v)), "name": k, "value": v, "type": t} for k, v, t in fields]}, "options": {}}
    if keep:
        p["includeOtherFields"] = True
    return p


def eq(left, right, op="equals", typ="string"):
    return {"id": uid(left + right + op), "leftValue": left, "rightValue": right, "operator": {"type": typ, "operation": op}}


def rule(key, *conds):
    return {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                           "conditions": list(conds), "combinator": "and"}, "renameOutput": True, "outputKey": key}


RELAY = "$('Thalamus relay').item.json"
TG = "$('Brainstem: Telegram').item.json.message"
NEURONS = "Neurons (OpenRouter)"

# ─────────────────────────────── Cortex (main) ───────────────────────────────
w = WF("Cortex")

# Lobes, drawn as coloured sticky notes. Brain faces left: frontal lobe on the left, cerebellum bottom right.
w.sticky("Title", "# 🧠 CORTEX\nA second brain you text. Every region below is a real agent, tool or step doing that region's job.", -460, -1320, 760, 280, 7)
w.sticky("Hemispheres", "## Left & right hemispheres\nBig open questions go to both halves. The corpus callosum merges logic and imagination into one answer.", 300, -1320, 1100, 280, 3)
w.sticky("Frontal lobe", "## Frontal lobe\nPlans, decides and calls the other regions as tools.", -460, -1040, 1000, 720, 5)
w.sticky("Parietal lobe", "## Parietal lobe\nSenses the outside world: weather, calendar, facts.", 1400, -1040, 760, 620, 6)
w.sticky("Occipital lobe", "## Occipital lobe\nVision: reads the photos you send.", 2160, -620, 520, 560, 2)
w.sticky("Temporal lobe", "## Temporal lobe\nWernicke's area understands speech. The hippocampus stores and recalls memories. The amygdala reads mood.", 540, -320, 1240, 560, 4)
w.sticky("Thalamus", "## Thalamus\nRelays every sense to the cortex.", 1780, -60, 600, 300, 1)
w.sticky("Broca's area", "## Broca's area\nSpeech: answers by text, voice note or chat.", -460, -320, 1000, 600, 3)
w.sticky("Cerebellum", "## Cerebellum\nTiming and habits: fires reminders the frontal lobe scheduled.", 2380, -60, 600, 600, 6)
w.sticky("Brainstem", "## Brainstem\nKeeps it alive: every signal enters here.", 1540, 260, 840, 400, 7)

# Brainstem: triggers
w.node("Brainstem: Telegram", BASE + "telegramTrigger", 1.2, (1600, 380), {"updates": ["message"], "additionalFields": {"download": True}}, webhookId=uid("tg-webhook"))
w.node("Brainstem: Chat", LC + "chatTrigger", 1.4, (1600, 540), {"public": True, "options": {"responseMode": "lastNode", "title": "Cortex", "subtitle": "Your second brain"}}, webhookId=uid("chat-webhook"))

# Thalamus: route by sense, then relay
w.node("Sensory router", BASE + "switch", 3.4, (1860, 380), {"rules": {"values": [
    rule("voice", eq(f"={{{{ {TG}.voice ? 'yes' : 'no' }}}}", "yes")),
    rule("photo", eq(f"={{{{ {TG}.photo ? 'yes' : 'no' }}}}", "yes")),
]}, "options": {"fallbackOutput": "extra", "renameFallbackOutput": "text"}})

w.node("Wernicke's area: transcribe", LC + "googleGemini", 1.2, (980, -40), {
    "resource": "audio", "operation": "transcribe", "modelId": {"__rl": True, "mode": "id", "value": "models/gemini-2.5-flash"},
    "inputType": "binary", "binaryPropertyName": "data", "options": {}})
w.node("Visual cortex: see photo", LC + "googleGemini", 1.2, (2300, -420), {
    "resource": "image", "operation": "analyze", "modelId": {"__rl": True, "mode": "id", "value": "models/gemini-2.5-flash"},
    "text": f"=Describe what is in this photo in 2-4 sentences, then pull out any text, numbers or dates you can read. The sender's caption: {{{{ {TG}.caption || 'none' }}}}",
    "inputType": "binary", "binaryPropertyName": "data", "options": {}})

GEM_TEXT = "$json.text || $json.content?.parts?.[0]?.text || ''"
base_fields = lambda modality: [("chat_id", f"={{{{ {TG}.chat.id }}}}", "string"), ("channel", "telegram", "string"), ("modality", modality, "string")]
w.node("Heard", BASE + "set", 3.4, (1180, -40), assign(base_fields("voice") + [("signal", f"={{{{ {GEM_TEXT} }}}}", "string")]))
w.node("Seen", BASE + "set", 3.4, (2300, -220), assign(base_fields("photo") + [("signal", f"=[Photo] {{{{ {GEM_TEXT} }}}}", "string")]))
w.node("Read", BASE + "set", 3.4, (1880, 100), assign(base_fields("text") + [("signal", f"={{{{ {TG}.text || '' }}}}", "string")]))
w.node("Typed", BASE + "set", 3.4, (1860, 540), assign([("chat_id", "={{ $json.sessionId }}", "string"), ("channel", "chat", "string"),
                                                        ("modality", "text", "string"), ("signal", "={{ $json.chatInput }}", "string")]))
w.node("Thalamus relay", BASE + "set", 3.4, (2100, 100), assign([("received_at", "={{ $now.toISO() }}", "string")], keep=True))

# Amygdala: fast gut reaction before the cortex thinks
w.node("Amygdala: gut feeling", LC + "chainLlm", 1.9, (1560, -200), {
    "promptType": "define", "text": f"={{{{ {RELAY}.signal }}}}",
    "messages": {"messageValues": [{"message": "You are the amygdala. Read the message and reply with ONE line only, in this format: mood=<one word>; urgency=<low|medium|high>; energy=<low|medium|high>. No other text."}]},
    "batching": {}})

# Frontal lobe: the orchestrator agent
SYSTEM = """You are Cortex, a second brain for one person. You are warm, sharp and brief, like a friend who remembers everything.

You are made of brain regions, and you can call them as tools:
- hippocampus_recall: search long-term memories about the person. Use it whenever the message touches their life, plans, preferences or past conversations.
- cerebellum_set_reminder: schedule a reminder. Use it whenever they ask to be reminded or mention a deadline they want help with.
- parietal_lobe: the outside world (weather, their calendar, facts). Use it for anything about now, today, or the real world.
- corpus_callosum: for big, open or emotional questions, it asks a logical and a creative hemisphere and merges both views.
- prefrontal_think: think step by step before a tricky answer.

The amygdala's read of the message is given to you. If urgency is high or mood is low, lead with care before facts.
If the message came as a voice note, answer in plain spoken sentences with no markdown, lists or emoji.
Never invent memories. If you don't know something about them, ask."""
w.node("Frontal lobe: Cortex agent", LC + "agent", 3.1, (0, -760), {
    "promptType": "define",
    "text": f"=Amygdala: {{{{ $json.text }}}}\nChannel: {{{{ {RELAY}.channel }}}} | Came in as: {{{{ {RELAY}.modality }}}}\nNow: {{{{ $now.toFormat('cccc d LLLL yyyy, HH:mm') }}}}\n\nMessage:\n{{{{ {RELAY}.signal }}}}",
    "options": {"systemMessage": SYSTEM, "maxIterations": 8}})
w.node(NEURONS, LC + "lmChatOpenRouter", 1, (860, -560), {"model": "google/gemini-2.5-flash", "options": {"temperature": 0.6}})
w.node("Working memory", LC + "memoryBufferWindow", 1.3, (-160, -520), {"sessionIdType": "customKey", "sessionKey": f"={{{{ {RELAY}.chat_id }}}}", "contextWindowLength": 12})
w.node("prefrontal_think", LC + "toolThink", 1.1, (-380, -520), {"description": "Think step by step before answering something tricky. Not visible to the user."})

# Hippocampus: long-term recall (vector store, rebuilt every night by the Dreaming workflow)
w.node("hippocampus_recall", LC + "vectorStoreInMemory", 1.3, (620, -200), {
    "mode": "retrieve-as-tool", "toolDescription": "Search long-term memories about the person (facts, preferences, plans, feelings).",
    "memoryKey": {"__rl": True, "mode": "list", "value": "cortex_long_term", "cachedResultName": "cortex_long_term"}, "topK": 6})
w.node("Memory embeddings", LC + "embeddingsGoogleGemini", 1, (700, 40), {"modelName": "models/gemini-embedding-001"})

# Cerebellum tool: write a reminder row
w.node("cerebellum_set_reminder", BASE + "dataTableTool", 1.1, (2500, 260), {
    "descriptionType": "manual", "toolDescription": "Schedule a reminder for the person. Give the exact time and the reminder text.",
    "resource": "row", "operation": "insert", "dataTableId": table("cortex_reminders"),
    "columns": cols({"chat_id": f"={{{{ {RELAY}.chat_id }}}}",
                     "remind_at": "={{ $fromAI('remind_at', 'When to send the reminder, as an ISO 8601 date-time with timezone offset', 'string') }}",
                     "message": "={{ $fromAI('message', 'The reminder text, written to the person', 'string') }}",
                     "done": False}), "options": {}})

# Parietal lobe: a sub-agent with senses
w.node("parietal_lobe", LC + "agentTool", 3, (1700, -720), {
    "toolDescription": "Senses the outside world: current weather and forecast, the person's calendar, and encyclopedic facts. Ask it in plain language.",
    "text": "={{ $fromAI('request', 'What you want to know about the outside world', 'string') }}",
    "options": {"systemMessage": "You are the parietal lobe. Use your tools to answer the request with facts only, briefly. Default location: Dubai (25.2, 55.27) unless told otherwise."}})
w.node("Weather sense", LC + "toolHttpRequest", 1.1, (1480, -480), {
    "toolDescription": "Current weather and 3-day forecast for a latitude and longitude.",
    "url": "https://api.open-meteo.com/v1/forecast?latitude={latitude}&longitude={longitude}&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&forecast_days=3&timezone=auto",
    "placeholderDefinitions": {"values": [{"name": "latitude", "description": "Latitude, e.g. 25.2", "type": "number"},
                                          {"name": "longitude", "description": "Longitude, e.g. 55.27", "type": "number"}]}})
w.node("Calendar sense", BASE + "googleCalendarTool", 1.3, (1700, -480), {
    "descriptionType": "manual", "toolDescription": "List the person's calendar events between two times.",
    "operation": "getAll", "calendar": {"__rl": True, "mode": "list", "value": "primary", "cachedResultName": "primary"},
    "returnAll": False, "limit": 15,
    "timeMin": "={{ $fromAI('after', 'Start of the time window, ISO 8601', 'string') }}",
    "timeMax": "={{ $fromAI('before', 'End of the time window, ISO 8601', 'string') }}", "options": {}})
w.node("Encyclopedic sense", LC + "toolWikipedia", 1, (1920, -480), {})

# Hemispheres
w.node("corpus_callosum", LC + "agentTool", 3, (840, -1160), {
    "toolDescription": "For big, open or emotional questions. Consults the logical left hemisphere and the creative right hemisphere, then merges both into one answer.",
    "text": "={{ $fromAI('question', 'The question, with any context the hemispheres need', 'string') }}",
    "options": {"systemMessage": "You are the corpus callosum. Always ask BOTH left_hemisphere and right_hemisphere the same question, then merge their answers into one short reply that keeps the best of each. Say where they disagree."}})
w.node("left_hemisphere", LC + "agentTool", 3, (460, -1160), {
    "toolDescription": "The logical hemisphere: structured, analytical, practical.",
    "text": "={{ $fromAI('question', 'The question', 'string') }}",
    "options": {"systemMessage": "You are the left hemisphere: logical, structured, evidence-first. Give a concise, practical answer with clear reasoning."}})
w.node("right_hemisphere", LC + "agentTool", 3, (1180, -1160), {
    "toolDescription": "The creative hemisphere: intuitive, imaginative, emotional.",
    "text": "={{ $fromAI('question', 'The question', 'string') }}",
    "options": {"systemMessage": "You are the right hemisphere: intuitive, creative and emotionally aware. Offer an unexpected angle, a metaphor or a bold idea, briefly."}})

# Hippocampus: encode today's episode (consolidated at night)
w.node("Hippocampus: encode episode", BASE + "dataTable", 1.1, (1180, -200), {
    "resource": "row", "operation": "insert", "dataTableId": table("cortex_episodic"),
    "columns": cols({"chat_id": f"={{{{ {RELAY}.chat_id }}}}", "channel": f"={{{{ {RELAY}.channel }}}}",
                     "mood": "={{ $('Amygdala: gut feeling').item.json.text }}", "user_said": f"={{{{ {RELAY}.signal }}}}",
                     "cortex_said": "={{ $('Frontal lobe: Cortex agent').item.json.output }}"}), "options": {}})

# Broca's area: choose how to speak
REPLY = "$('Frontal lobe: Cortex agent').item.json.output"
w.node("Broca's area: how to speak", BASE + "switch", 3.4, (320, -120), {"rules": {"values": [
    rule("voice note", eq(f"={{{{ {RELAY}.modality }}}}", "voice"), eq(f"={{{{ {RELAY}.channel }}}}", "telegram")),
    rule("telegram text", eq(f"={{{{ {RELAY}.channel }}}}", "telegram")),
]}, "options": {"fallbackOutput": "extra", "renameFallbackOutput": "chat"}})
w.node("Vocal cords: speak", LC + "openAi", 2.3, (60, -160), {"resource": "audio", "operation": "generate", "model": "tts-1",
                                                               "input": f"={{{{ {REPLY} }}}}", "voice": "nova", "options": {}})
w.node("Say it (voice note)", BASE + "telegram", 1.2, (-200, -160), {"operation": "sendAudio", "chatId": f"={{{{ {RELAY}.chat_id }}}}",
                                                                    "binaryData": True, "binaryPropertyName": "data", "additionalFields": {}})
w.node("Say it (text)", BASE + "telegram", 1.2, (-200, 20), {"chatId": f"={{{{ {RELAY}.chat_id }}}}", "text": f"={{{{ {REPLY} }}}}",
                                                            "additionalFields": {"appendAttribution": False}})
w.node("Say it (chat)", BASE + "set", 3.4, (60, 120), assign([("output", f"={{{{ {REPLY} }}}}", "string")]))

# Cerebellum: a pulse that fires due reminders
w.node("Cerebellum pulse", BASE + "scheduleTrigger", 1.2, (2460, 40), {"rule": {"interval": [{"field": "minutes", "minutesInterval": 5}]}})
w.node("Due reminders", BASE + "dataTable", 1.1, (2680, 40), {
    "resource": "row", "operation": "get", "dataTableId": table("cortex_reminders"), "matchType": "allConditions",
    "filters": {"conditions": [{"keyName": "done", "condition": "eq", "keyValue": "false"},
                               {"keyName": "remind_at", "condition": "lte", "keyValue": "={{ $now.toISO() }}"}]}, "returnAll": True})
w.node("Nudge", BASE + "telegram", 1.2, (2680, 220), {"chatId": "={{ $json.chat_id }}", "text": "=⏰ {{ $json.message }}", "additionalFields": {"appendAttribution": False}}, onError="continueRegularOutput")
w.node("Mark done", BASE + "dataTable", 1.1, (2680, 400), {
    "resource": "row", "operation": "update", "dataTableId": table("cortex_reminders"), "matchType": "allConditions",
    "filters": {"conditions": [{"keyName": "id", "condition": "eq", "keyValue": "={{ $('Due reminders').item.json.id }}"}]},
    "columns": cols({"done": True}), "options": {}})

# Wiring
w.link("Brainstem: Telegram", "Sensory router")
w.link("Sensory router", "Wernicke's area: transcribe", out=0)
w.link("Sensory router", "Visual cortex: see photo", out=1)
w.link("Sensory router", "Read", out=2)
w.link("Wernicke's area: transcribe", "Heard")
w.link("Visual cortex: see photo", "Seen")
w.link("Brainstem: Chat", "Typed")
for s in ("Heard", "Seen", "Read", "Typed"):
    w.link(s, "Thalamus relay")
w.link("Thalamus relay", "Amygdala: gut feeling")
w.link("Amygdala: gut feeling", "Frontal lobe: Cortex agent")
w.link("Frontal lobe: Cortex agent", "Hippocampus: encode episode")
w.link("Hippocampus: encode episode", "Broca's area: how to speak")
w.link("Broca's area: how to speak", "Vocal cords: speak", out=0)
w.link("Vocal cords: speak", "Say it (voice note)")
w.link("Broca's area: how to speak", "Say it (text)", out=1)
w.link("Broca's area: how to speak", "Say it (chat)", out=2)
w.link("Cerebellum pulse", "Due reminders")
w.link("Due reminders", "Nudge")
w.link("Nudge", "Mark done")
for parent in ("Amygdala: gut feeling", "Frontal lobe: Cortex agent", "parietal_lobe", "corpus_callosum", "left_hemisphere", "right_hemisphere"):
    w.link(NEURONS, parent, kind="ai_languageModel")
w.link("Working memory", "Frontal lobe: Cortex agent", kind="ai_memory")
for tool in ("prefrontal_think", "hippocampus_recall", "cerebellum_set_reminder", "parietal_lobe", "corpus_callosum"):
    w.link(tool, "Frontal lobe: Cortex agent", kind="ai_tool")
w.link("Memory embeddings", "hippocampus_recall", kind="ai_embedding")
for tool in ("Weather sense", "Calendar sense", "Encyclopedic sense"):
    w.link(tool, "parietal_lobe", kind="ai_tool")
for tool in ("left_hemisphere", "right_hemisphere"):
    w.link(tool, "corpus_callosum", kind="ai_tool")
w.dump("cortex.json")

# ─────────────────────────────── Dreaming ───────────────────────────────
d = WF("Cortex: Dreaming")
d.sticky("Sleep", "# 🌙 DREAMING\nEvery night at 3 AM Cortex sleeps: it replays the day, keeps what matters, forgets the noise, and rebuilds its long-term memory.", -40, -320, 2220, 160, 7)
d.sticky("REM", "## REM sleep\nReplay and consolidate", -40, -140, 1100, 420, 6)
d.sticky("Wake", "## Waking up\nRebuild memory, forget, say good morning", 1080, -140, 1100, 420, 4)
d.node("3 AM", BASE + "scheduleTrigger", 1.2, (40, 40), {"rule": {"interval": [{"triggerAtHour": 3}]}})
d.node("Replay the day", BASE + "dataTable", 1.1, (240, 40), {"resource": "row", "operation": "get", "dataTableId": table("cortex_episodic"), "returnAll": True})
d.node("Group by person", BASE + "code", 2, (440, 40), {"jsCode": """// One transcript per person, oldest first.
const byChat = {};
for (const { json: r } of $input.all()) {
  (byChat[r.chat_id] ??= { chat_id: r.chat_id, channel: r.channel, lines: [] }).lines.push(
    `[${r.createdAt}] (${r.mood}) They said: ${r.user_said}\\nCortex said: ${r.cortex_said}`);
}
return Object.values(byChat).map(c => ({ json: { chat_id: c.chat_id, channel: c.channel, transcript: c.lines.join('\\n\\n') } }));"""})
d.node("REM: consolidate", LC + "chainLlm", 1.9, (620, 40), {
    "promptType": "define", "text": "=Today's conversations:\n\n{{ $json.transcript }}",
    "messages": {"messageValues": [{"message": "You are Cortex, asleep. Replay today's conversations and write 3 to 7 durable memories about the person: facts, preferences, plans, worries, wins. One per line, each starting with '- '. Skip small talk and anything already obvious. Then a final line starting with 'Dream:' with one playful sentence about what you dreamt, inspired by their day."}]},
    "batching": {}})
d.node("Neurons (OpenRouter)", LC + "lmChatOpenRouter", 1, (640, 220), {"model": "google/gemini-2.5-flash", "options": {"temperature": 0.7}})
d.node("Store long-term memory", BASE + "dataTable", 1.1, (920, 40), {
    "resource": "row", "operation": "insert", "dataTableId": table("cortex_long_term"),
    "columns": cols({"chat_id": "={{ $('Group by person').item.json.chat_id }}", "date": "={{ $now.minus({ days: 1 }).toISODate() }}",
                     "memories": "={{ $json.text }}"}), "options": {}})
d.node("Good morning", BASE + "telegram", 1.2, (1160, -40), {
    "chatId": "={{ $('Group by person').item.json.chat_id }}",
    "text": "=☀️ Good morning. While you slept I remembered:\n\n{{ $('REM: consolidate').item.json.text }}",
    "additionalFields": {"appendAttribution": False}}, onError="continueRegularOutput")
d.node("All long-term memories", BASE + "dataTable", 1.1, (1360, -40), {"resource": "row", "operation": "get", "dataTableId": table("cortex_long_term"), "returnAll": True}, executeOnce=True)
d.node("Rebuild hippocampus", LC + "vectorStoreInMemory", 1.3, (1580, -40), {
    "mode": "insert", "memoryKey": {"__rl": True, "mode": "list", "value": "cortex_long_term", "cachedResultName": "cortex_long_term"}, "clearStore": True})
d.node("Memory embeddings", LC + "embeddingsGoogleGemini", 1, (1500, 180), {"modelName": "models/gemini-embedding-001"})
d.node("Memory loader", LC + "documentDefaultDataLoader", 1.1, (1680, 180), {"jsonMode": "expressionData", "jsonData": "=Memories from {{ $json.date }}:\n{{ $json.memories }}", "options": {}})
d.node("Forget the noise", BASE + "dataTable", 1.1, (1860, -40), {
    "resource": "row", "operation": "deleteRows", "dataTableId": table("cortex_episodic"),
    "filters": {"conditions": [{"keyName": "id", "condition": "gt", "keyValue": "0"}]}, "options": {}}, executeOnce=True)
d.link("3 AM", "Replay the day")
d.link("Replay the day", "Group by person")
d.link("Group by person", "REM: consolidate")
d.link("REM: consolidate", "Store long-term memory")
d.link("Store long-term memory", "Good morning")
d.link("Good morning", "All long-term memories")
d.link("All long-term memories", "Rebuild hippocampus")
d.link("Rebuild hippocampus", "Forget the noise")
d.link("Neurons (OpenRouter)", "REM: consolidate", kind="ai_languageModel")
d.link("Memory embeddings", "Rebuild hippocampus", kind="ai_embedding")
d.link("Memory loader", "Rebuild hippocampus", kind="ai_document")
d.dump("cortex-dreaming.json")
print("ok")
