"""
run_pipeline.py — Clara AI Agent Pipeline Batch Orchestrator

Pipeline A (Demo → v1):
  1. Transcribe demo audio  (skip if transcript already exists)
  2. Extract Account Memo JSON (v1)
  3. Generate Retell Agent Spec (v1)

Pipeline B (Onboarding → v2):
  4. Transcribe onboarding audio (skip if transcript already exists)
  5. Update account memo + agent spec to v2 with change log

Usage:
  python3 run_pipeline.py                          # Run all accounts in dataset/
  python3 run_pipeline.py --account bens_electric  # Run one specific account
  python3 run_pipeline.py --skip-transcribe        # Skip transcription step
"""

import os
import sys
import json
import argparse
import traceback
from datetime import datetime, timezone

# Add scripts dir to path
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "scripts")
sys.path.insert(0, SCRIPTS_DIR)

import extract_account_memo as memo_mod
import generate_agent_spec as spec_mod
import update_agent as update_mod

# Transcription (Whisper) is optional. If the dependency is not installed,
# we allow running the pipeline in --skip-transcribe mode as long as
# transcripts already exist in the dataset folder.
try:
    import transcribe as transcribe_mod  # type: ignore[no-redef]
except Exception:
    transcribe_mod = None

DATASET_DIR = os.path.join(os.path.dirname(__file__), "dataset")
OUTPUTS_DIR = os.path.join(os.path.dirname(__file__), "outputs")

AUDIO_EXTENSIONS = {".m4a", ".mp3", ".wav", ".mp4", ".ogg", ".flac"}

def find_audio_file(folder):
    for fname in os.listdir(folder):
        ext = os.path.splitext(fname)[1].lower()
        if ext in AUDIO_EXTENSIONS:
            return os.path.join(folder, fname)
    return None

def find_transcript_file(folder):
    for fname in os.listdir(folder):
        if fname.endswith(".txt") and "transcript" in fname.lower():
            return os.path.join(folder, fname)
    return None

def slugify(name):
    return name.lower().replace(" ", "_").replace("-", "_").replace("'", "").replace(".", "")

def run_account(account_folder, skip_transcribe=False):
    account_name = os.path.basename(account_folder)
    account_id = slugify(account_name)

    print(f"\n{'='*60}")
    print(f"[pipeline] Processing: {account_name}")
    print(f"[pipeline] Account ID: {account_id}")
    print(f"{'='*60}")

    output_dir = os.path.join(OUTPUTS_DIR, account_id)
    os.makedirs(output_dir, exist_ok=True)

    status = {
        "account_id": account_id,
        "account_name": account_name,
        "source_folder": account_folder,
        "output_dir": output_dir,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "pipeline_a": {"status": "pending", "files": {}},
        "pipeline_b": {"status": "pending", "files": {}},
        "errors": []
    }

    # ─── PIPELINE A: Demo → v1 ───────────────────────────────────────
    try:
        print(f"\n[Pipeline A] Running for {account_id}...")

        # Step 1: Transcription
        transcript_path = os.path.join(output_dir, "transcript.txt")

        if os.path.exists(transcript_path) and skip_transcribe:
            print(f"[Pipeline A] Skipping transcription, using: {transcript_path}")
        else:
            # Check for existing transcript in dataset folder
            existing_transcript = find_transcript_file(account_folder)
            if existing_transcript:
                print(f"[Pipeline A] Using existing transcript: {existing_transcript}")
                import shutil
                shutil.copy(existing_transcript, transcript_path)
            else:
                audio_file = find_audio_file(account_folder)
                if audio_file and not skip_transcribe:
                    if transcribe_mod is None:
                        print(f"[Pipeline A] ERROR: Transcription requested but Whisper is not installed.")
                        status["pipeline_a"]["status"] = "error_no_whisper"
                        status["errors"].append("Whisper/transcribe module not available")
                    else:
                        print(f"[Pipeline A] Transcribing: {audio_file}")
                        transcribe_mod.transcribe_to_file(audio_file, transcript_path)
                elif audio_file and skip_transcribe:
                    print(f"[Pipeline A] WARNING: Audio found but --skip-transcribe set. No transcript available.")
                    status["pipeline_a"]["status"] = "skipped_no_transcript"
                    status["errors"].append("skip_transcribe set but no transcript found")
                else:
                    print(f"[Pipeline A] WARNING: No audio or transcript found in {account_folder}")
                    status["pipeline_a"]["status"] = "skipped_no_input"
                    status["errors"].append("No audio file or transcript found")

        if not os.path.exists(transcript_path):
            raise FileNotFoundError(f"No transcript available at {transcript_path}")

        status["pipeline_a"]["files"]["transcript"] = transcript_path
        print(f"[Pipeline A] ✓ Transcript ready: {transcript_path}")

        # Step 2: Extract Account Memo v1
        memo_v1_path = os.path.join(output_dir, "account_memo_v1.json")
        with open(transcript_path) as f:
            transcript_text = f.read()

        memo_v1 = memo_mod.extract_to_file(transcript_text, memo_v1_path, account_id_hint=account_id)
        status["pipeline_a"]["files"]["account_memo_v1"] = memo_v1_path
        print(f"[Pipeline A] ✓ Account memo v1 saved: {memo_v1_path}")

        # Step 3: Generate Agent Spec v1
        spec_v1_path = os.path.join(output_dir, "agent_spec_v1.json")
        spec_mod.generate_to_file(memo_v1, spec_v1_path)
        status["pipeline_a"]["files"]["agent_spec_v1"] = spec_v1_path
        print(f"[Pipeline A] ✓ Agent spec v1 saved: {spec_v1_path}")

        status["pipeline_a"]["status"] = "success"

    except Exception as e:
        print(f"[Pipeline A] ✗ ERROR: {e}")
        traceback.print_exc()
        status["pipeline_a"]["status"] = "error"
        status["errors"].append(f"Pipeline A: {str(e)}")

    # ─── PIPELINE B: Onboarding → v2 ────────────────────────────────
    try:
        print(f"\n[Pipeline B] Running for {account_id}...")

        memo_v1_path = os.path.join(output_dir, "account_memo_v1.json")
        if not os.path.exists(memo_v1_path):
            raise FileNotFoundError("v1 memo not found - Pipeline A must succeed first")

        # Look for a separate onboarding transcript or reuse the same one
        onboarding_transcript_path = os.path.join(output_dir, "transcript_onboarding.txt")
        if not os.path.exists(onboarding_transcript_path):
            # Try to find onboarding audio in dataset (look for folder with "onboarding" in name)
            sibling_folders = []
            parent = os.path.dirname(account_folder)
            for item in os.listdir(parent):
                full = os.path.join(parent, item)
                if os.path.isdir(full) and item != account_name:
                    sibling_folders.append(full)

            onboarding_folder = None
            for f in sibling_folders:
                if "onboarding" in f.lower() and account_id.split("_")[0] in slugify(f):
                    onboarding_folder = f
                    break

            if onboarding_folder:
                ob_audio = find_audio_file(onboarding_folder)
                if ob_audio and not skip_transcribe:
                    if transcribe_mod is None:
                        print(f"[Pipeline B] ERROR: Transcription requested but Whisper is not installed.")
                        status["pipeline_b"]["status"] = "error_no_whisper"
                        status["errors"].append("Whisper/transcribe module not available for onboarding audio")
                    else:
                        print(f"[Pipeline B] Transcribing onboarding audio: {ob_audio}")
                        transcribe_mod.transcribe_to_file(ob_audio, onboarding_transcript_path)
            else:
                # Look for a chat.txt to augment
                chat_file = os.path.join(account_folder, "chat.txt")
                if os.path.exists(chat_file):
                    print(f"[Pipeline B] Using chat.txt as onboarding supplement: {chat_file}")
                    import shutil
                    shutil.copy(chat_file, onboarding_transcript_path)
                else:
                    # Reuse main transcript for onboarding update (single-call scenario)
                    main_transcript = os.path.join(output_dir, "transcript.txt")
                    if os.path.exists(main_transcript):
                        print(f"[Pipeline B] No separate onboarding call. Using main transcript for v2 update.")
                        import shutil
                        shutil.copy(main_transcript, onboarding_transcript_path)

        if not os.path.exists(onboarding_transcript_path):
            raise FileNotFoundError("No onboarding transcript available")

        status["pipeline_b"]["files"]["onboarding_transcript"] = onboarding_transcript_path

        # Load v1 memo
        with open(memo_v1_path) as f:
            v1_memo = json.load(f)

        with open(onboarding_transcript_path) as f:
            onboarding_text = f.read()

        # Update to v2
        v2_memo, change_log = update_mod.update_agent(v1_memo, onboarding_text)

        # Save v2 memo
        memo_v2_path = os.path.join(output_dir, "account_memo_v2.json")
        with open(memo_v2_path, "w") as f:
            json.dump(v2_memo, f, indent=2)
        status["pipeline_b"]["files"]["account_memo_v2"] = memo_v2_path

        # Save change log
        change_log_path = os.path.join(output_dir, "change_log.json")
        with open(change_log_path, "w") as f:
            json.dump(change_log, f, indent=2)
        status["pipeline_b"]["files"]["change_log"] = change_log_path

        # Generate Agent Spec v2
        spec_v2_path = os.path.join(output_dir, "agent_spec_v2.json")
        v2_memo["_version"] = "v2"
        spec_v2 = spec_mod.generate(v2_memo)
        spec_v2["version"] = "v2"
        spec_v2.setdefault("metadata", {})["created_from"] = "onboarding_call"
        with open(spec_v2_path, "w") as f:
            json.dump(spec_v2, f, indent=2)
        status["pipeline_b"]["files"]["agent_spec_v2"] = spec_v2_path

        status["pipeline_b"]["status"] = "success"
        print(f"[Pipeline B] ✓ v2 memo, change log, and agent spec v2 saved to: {output_dir}")

    except Exception as e:
        print(f"[Pipeline B] ✗ ERROR: {e}")
        traceback.print_exc()
        status["pipeline_b"]["status"] = "error"
        status["errors"].append(f"Pipeline B: {str(e)}")

    return status

def main():
    parser = argparse.ArgumentParser(description="Clara AI Pipeline - Batch Orchestrator")
    parser.add_argument("--account", help="Run a single account by folder name (partial match OK)")
    parser.add_argument("--skip-transcribe", action="store_true", help="Skip whisper transcription")
    args = parser.parse_args()

    os.makedirs(OUTPUTS_DIR, exist_ok=True)

    # Find account folders
    if not os.path.exists(DATASET_DIR):
        print(f"ERROR: Dataset directory not found: {DATASET_DIR}")
        sys.exit(1)

    all_folders = [
        os.path.join(DATASET_DIR, d)
        for d in os.listdir(DATASET_DIR)
        if os.path.isdir(os.path.join(DATASET_DIR, d))
    ]

    if args.account:
        all_folders = [f for f in all_folders if args.account.lower() in f.lower()]
        if not all_folders:
            print(f"ERROR: No account folder matching '{args.account}' found in {DATASET_DIR}")
            sys.exit(1)

    print(f"\n[pipeline] Found {len(all_folders)} account(s) to process")
    for f in all_folders:
        print(f"  - {os.path.basename(f)}")

    all_statuses = []
    for folder in all_folders:
        status = run_account(folder, skip_transcribe=args.skip_transcribe)
        all_statuses.append(status)

    # Save task tracker
    tracker = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_accounts": len(all_statuses),
        "summary": [],
        "accounts": all_statuses
    }

    for s in all_statuses:
        tracker["summary"].append({
            "account_id": s["account_id"],
            "pipeline_a": s["pipeline_a"]["status"],
            "pipeline_b": s["pipeline_b"]["status"],
            "output_files": {
                **s["pipeline_a"].get("files", {}),
                **s["pipeline_b"].get("files", {})
            },
            "errors": s["errors"]
        })

    tracker_path = os.path.join(OUTPUTS_DIR, "task_tracker.json")
    with open(tracker_path, "w") as f:
        json.dump(tracker, f, indent=2)

    print(f"\n{'='*60}")
    print(f"[pipeline] DONE. Task tracker saved: {tracker_path}")
    print(f"{'='*60}")
    print(f"\nSummary:")
    print(f"{'Account':<40} {'Pipeline A':<15} {'Pipeline B':<15}")
    print("-" * 70)
    for s in tracker["summary"]:
        print(f"{s['account_id']:<40} {s['pipeline_a']:<15} {s['pipeline_b']:<15}")

if __name__ == "__main__":
    main()
