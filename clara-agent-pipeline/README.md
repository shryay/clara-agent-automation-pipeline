# Clara AI Agent Pipeline

Zero-cost automation pipeline that converts demo & onboarding call recordings into Retell Agent configurations.

---

## Architecture

```
dataset/<account>/                    outputs/<account_id>/
  ├── audio*.m4a  ──► transcribe.py ──► transcript.txt
  ├── chat.txt                         │
  └── recording.conf           extract_account_memo.py
                                        │
                                 account_memo_v1.json
                                        │
                               generate_agent_spec.py
                                        │
                                 agent_spec_v1.json
                                        │
              [Onboarding call] ──► update_agent.py
                                        ├── account_memo_v2.json
                                        ├── agent_spec_v2.json
                                        └── change_log.json

outputs/task_tracker.json   ◄── summary of all runs
```

**Pipeline A** — Demo Call → v1 (directional, may have unknowns)  
**Pipeline B** — Onboarding Call → v2 (operationally precise, logs all changes)

---

## Setup

### 1. Install Ollama + Mistral (local LLM, free)

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull Mistral model
ollama pull mistral
```

### 2. Install Whisper (local transcription, free)

```bash
pip install openai-whisper
```

### 3. Install Python dependencies

```bash
pip install ollama
```

### 4. Verify Ollama is running

```bash
ollama serve   # keep this running in background
```

---

## Running the Pipeline

### Run all accounts in dataset/

```bash
cd clara-agent-pipeline
python3 run_pipeline.py
```

### Run a single account

```bash
python3 run_pipeline.py --account bens_electric
```

### Skip transcription (if transcripts already exist)

```bash
python3 run_pipeline.py --skip-transcribe
```

### Run individual scripts manually

```bash
# Transcribe audio
python3 scripts/transcribe.py dataset/<folder>/audio.m4a outputs/<id>/transcript.txt

# Extract account memo
python3 scripts/extract_account_memo.py outputs/<id>/transcript.txt outputs/<id>/account_memo_v1.json <account_id>

# Generate agent spec v1
python3 scripts/generate_agent_spec.py outputs/<id>/account_memo_v1.json outputs/<id>/agent_spec_v1.json

# Update to v2 with onboarding
python3 scripts/update_agent.py outputs/<id>/account_memo_v1.json outputs/<id>/transcript_onboarding.txt outputs/<id>/
```

---

## Output File Structure

```
outputs/
  <account_id>/
    transcript.txt              # Demo call transcript (Whisper)
    transcript_onboarding.txt   # Onboarding call transcript
    account_memo_v1.json        # Structured business config (from demo)
    account_memo_v2.json        # Updated config (from onboarding)
    agent_spec_v1.json          # Retell Agent config v1
    agent_spec_v2.json          # Retell Agent config v2
    change_log.json             # Field-by-field list of what changed v1→v2
  task_tracker.json             # Summary of all runs + status
```

---

## Output JSON Formats

### Account Memo (`account_memo_v1.json` / `v2`)

```json
{
  "account_id": "bens_electric",
  "company_name": "Ben's Electric",
  "business_hours": { "days": "Mon-Fri", "start": "8:00 AM", "end": "5:00 PM", "timezone": "MST" },
  "services_supported": ["electrical service", "emergency repairs"],
  "emergency_definition": ["power outage", "electrical fire"],
  "emergency_routing_rules": { "order": ["on-call tech"], "fallback": "leave voicemail" },
  "non_emergency_routing_rules": "route to main office during business hours",
  "call_transfer_rules": { "timeout_seconds": 60, "retries": 2, "fail_message": "..." },
  "integration_constraints": [],
  "after_hours_flow_summary": "...",
  "office_hours_flow_summary": "...",
  "questions_or_unknowns": [],
  "notes": ""
}
```

### Agent Spec (`agent_spec_v1.json` / `v2`)

```json
{
  "agent_name": "Clara - Ben's Electric",
  "voice_id": "11labs-Adrian",
  "llm_model": "gpt-4o-mini",
  "version": "v1",
  "metadata": { "account_id": "bens_electric", "company_name": "Ben's Electric" },
  "llm_variables": { "company_name": "...", "business_hours": "...", "emergency_contacts": "..." },
  "call_transfer_rule": { "primary": "...", "fallback": "...", "timeout_seconds": 60 },
  "prompt": "<full system prompt with all call flows>"
}
```

### Change Log (`change_log.json`)

```json
{
  "version": "v2",
  "account_id": "bens_electric",
  "updated_from": "onboarding_call",
  "changes": [
    {
      "field": "business_hours.end",
      "old_value": "5:00 PM",
      "new_value": "6:00 PM",
      "reason": "Client confirmed 6pm closing time during onboarding"
    }
  ],
  "no_change_fields": ["company_name", "services_supported"],
  "new_unknowns": []
}
```

---

## How to Import into Retell

1. Go to [retell.ai](https://retell.ai) → Create Agent
2. Copy the `prompt` field from `agent_spec_v1.json` → paste into the System Prompt box
3. Set voice to match `voice_id`
4. Configure call transfer numbers from `call_transfer_rule`
5. After onboarding, repeat with `agent_spec_v2.json`

---

## Tech Stack (Zero-Cost)

| Component | Tool | Cost |
|---|---|---|
| LLM (extraction + generation) | Ollama + Mistral 7B (local) | Free |
| Transcription | OpenAI Whisper (local) | Free |
| Storage | Local JSON files | Free |
| Orchestration | Python script | Free |

---

## Accounts Processed

| Account | Demo Call | Onboarding | v1 | v2 |
|---|---|---|---|---|
| Ben's Electric | ✅ | ✅ | ✅ | ✅ |

_(Add more by placing account folders in `dataset/`)_

---

## Dataset Folder Format

Each account should be a folder inside `dataset/` containing:
- An audio file (`.m4a`, `.mp3`, `.wav`, `.mp4`) — or
- A pre-existing transcript `.txt`
- Optional: `chat.txt` from Zoom (used to supplement onboarding)
