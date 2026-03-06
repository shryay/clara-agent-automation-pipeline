## Clara Answers Intern Assignment – Zero-Cost Agent Pipeline

This repo contains a complete implementation of the Clara Answers intern assignment:

- A **Python pipeline** that converts demo + onboarding calls into Retell agent configs.
- An **n8n workflow** (run via Docker) that automates running the pipeline across all accounts.

---

## Folder Structure

- `clara-agent-pipeline/` – core Python pipeline
  - `run_pipeline.py` – batch orchestrator (Pipeline A + B)
  - `scripts/` – individual steps:
    - `transcribe.py` – Whisper transcription
    - `extract_account_memo.py` – transcript → Account Memo JSON (via Ollama + Mistral)
    - `generate_agent_spec.py` – Account Memo → Retell Agent Spec JSON (v1/v2)
    - `update_agent.py` – v1 memo + onboarding transcript → v2 memo + change log
  - `dataset/` – input folders (one per account)
  - `outputs/` – generated JSON + transcripts + `task_tracker.json`
- `workflows/`
  - `clara-agent-pipeline-n8n.json` – n8n workflow that runs `run_pipeline.py` via Execute Command
- `docker-compose.yml` – runs n8n locally with this repo mounted into `/data`

For pipeline details (JSON schemas, file examples, Retell import steps), see `clara-agent-pipeline/README.md`.

---

## What the System Does

- **Pipeline A: Demo → Agent v1**
  - Input: demo call recording or transcript in `clara-agent-pipeline/dataset/<account>/`.
  - Output (per account, in `clara-agent-pipeline/outputs/<account_id>/`):
    - `transcript.txt` – demo call transcript (from Whisper or provided)
    - `account_memo_v1.json` – structured business config (Account Memo v1)
    - `agent_spec_v1.json` – Retell Agent config v1

- **Pipeline B: Onboarding → Agent v2**
  - Input: onboarding call recording / transcript / `chat.txt` supplement.
  - Output (per account, in `outputs/<account_id>/`):
    - `transcript_onboarding.txt` – onboarding transcript (or reuse of main transcript)
    - `account_memo_v2.json` – updated Account Memo
    - `agent_spec_v2.json` – updated Retell Agent config v2
    - `change_log.json` – field-by-field list of what changed from v1 → v2

- **Task Tracker**
  - Global summary in `clara-agent-pipeline/outputs/task_tracker.json`, including:
    - which accounts ran
    - status of Pipeline A + B
    - paths of all generated artifacts

---

## Running the Pipeline Directly (No n8n)

Requirements:

- Python 3.9+ installed
- [Ollama](https://ollama.com) installed and running locally
  - Model: `mistral`
- FFmpeg installed (required by Whisper)

Install Python dependencies (example):

```bash
cd clara-agent-pipeline
pip install openai-whisper ollama
```

Start Ollama:

```bash
ollama pull mistral
ollama serve
```

Run the pipeline for all accounts:

```bash
cd clara-agent-pipeline
python3 run_pipeline.py
```

Run for a single account (partial folder name match):

```bash
python3 run_pipeline.py --account bens_electric
```

---

## Running via n8n + Docker

### 1. Start n8n with Docker Compose

From the repo root (`shry_assign/`):

```bash
docker compose up
```

This starts n8n on `http://localhost:5678` and mounts the repo into `/data` inside the container.

> Note: The `N8N_NODES_INCLUDE` env var enables the **Execute Command** node, which is disabled by default in newer n8n versions.

### 2. Import the Workflow

1. Open `http://localhost:5678` in your browser.
2. Create an n8n user (first-time setup).
3. In the top-right menu, choose **Import from file**.
4. Select `workflows/clara-agent-pipeline-n8n.json`.

You should now see a workflow named **“Clara Agent Pipeline - Run All Accounts”** with:

- **Manual Trigger** → **Run Clara Pipeline (Execute Command)**.

### 3. Configure the Command (if needed)

The workflow uses an **Execute Command** node with:

- Command: `python3 /data/clara-agent-pipeline/run_pipeline.py`
- Working directory: `/data`

Adjust the command if:

- Python is `python` instead of `python3`, or
- Your pipeline lives at a different path inside the container.

### 4. Run All Accounts from n8n

1. In n8n, open the workflow.
2. Click **Execute Workflow** (Manual Trigger).
3. The **Run Clara Pipeline** node will:
   - run `python3 /data/clara-agent-pipeline/run_pipeline.py` inside the container
   - process all account folders under `clara-agent-pipeline/dataset/`
   - write outputs under `clara-agent-pipeline/outputs/`

You can then inspect:

- per-account JSONs under `outputs/<account_id>/`
- `outputs/task_tracker.json` for a run summary.

---

## Matching the Assignment Requirements

- **Zero-cost tools**
  - LLM: Ollama + Mistral (local).
  - Transcription: Whisper (local).
  - Orchestrator: n8n (self-hosted via Docker).
  - Storage: local JSON files.

- **Outputs per account**
  - v1 + v2 Account Memo JSON.
  - v1 + v2 Agent Spec JSON.
  - Changelog (`change_log.json`).

- **Batch + idempotent workflow**
  - `run_pipeline.py` processes all accounts under `dataset/` and writes a `task_tracker.json` summary.
  - n8n workflow provides a one-click “Run all dataset” entrypoint via Docker.

