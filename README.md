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

## Running via n8n + Docker (exact steps)

The pipeline runs **inside** the n8n container and talks to **Ollama on your host** via `host.docker.internal`. Do the following in order.

### 1. On the host: Ollama must be running

```bash
ollama pull phi3:mini
ollama serve
```

Leave this running. The container will call `http://host.docker.internal:11434`.

### 2. Dataset: each account folder must have a transcript

When using n8n, the container runs with `--skip-transcribe`, so it does **not** transcribe audio. Each account folder under `clara-agent-pipeline/dataset/<account_name>/` must contain at least one `.txt` file whose name contains `transcript` (e.g. `demo_transcript.txt`). Put your demo call transcript in that file. Optional: `chat.txt` for onboarding supplement.

### 3. Start n8n

From the repo root run `docker compose up --build`, then open `http://localhost:5678` and sign in or create a user.

### 4. Import and run the workflow

1. In n8n, choose **Import from file** and select `workflows/clara-agent-pipeline-n8n.json`.
2. Open the workflow and click **Execute Workflow**.

The workflow is named **“Clara Agent Pipeline - Run All Accounts”** with:

### 5. Check results

The Run Clara Pipeline node runs `cd /data/clara-agent-pipeline && python3 run_pipeline.py --skip-transcribe` inside the container (with `OLLAMA_HOST` and `OLLAMA_MODEL` set). Outputs go to `clara-agent-pipeline/outputs/` on your machine.

- Per account: `clara-agent-pipeline/outputs/<account_id>/*.json`, `transcript.txt`, `transcript_onboarding.txt`.
- Summary: `clara-agent-pipeline/outputs/task_tracker.json` (each account should show `pipeline_a: "success"`, `pipeline_b: "success"`).

---

## Matching the Assignment Requirements

- **Zero-cost tools**
  - LLM: Ollama + phi3:mini (local).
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

