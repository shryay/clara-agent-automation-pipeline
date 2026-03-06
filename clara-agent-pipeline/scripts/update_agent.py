import ollama
import json
import sys
import os
import re
from copy import deepcopy

OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "phi3:mini")

UPDATE_PROMPT = """
You are a business configuration update specialist for Clara Answers, an AI voice agent platform.

You have two inputs:
1. An existing Account Memo JSON (v1, from demo call)
2. A new onboarding call transcript with more precise operational details

Your job:
- Extract new/updated fields from the onboarding transcript
- Merge them into the v1 memo to produce v2
- Produce a detailed change log

Rules:
- ONLY update fields that are EXPLICITLY confirmed in the onboarding transcript
- Do NOT invent or assume information
- Preserve all v1 fields that are not contradicted
- If there is a conflict between v1 and onboarding, onboarding always wins
- Add any remaining unknowns to questions_or_unknowns

Return ONLY valid JSON (no markdown, no code fences) with this exact structure:

{
  "v2_memo": {
    <full updated Account Memo JSON with all fields>
  },
  "change_log": {
    "version": "v2",
    "updated_from": "onboarding_call",
    "changes": [
      {
        "field": "<field name>",
        "old_value": "<previous value or null>",
        "new_value": "<new value>",
        "reason": "<why this changed - cite the transcript>"
      }
    ],
    "no_change_fields": ["<field1>", "<field2>"],
    "new_unknowns": ["<anything still unclear after onboarding>"]
  }
}

The v2_memo must include ALL original Account Memo fields:
account_id, company_name, business_hours, office_address, services_supported,
emergency_definition, emergency_routing_rules, non_emergency_routing_rules,
call_transfer_rules, integration_constraints, after_hours_flow_summary,
office_hours_flow_summary, questions_or_unknowns, notes
"""

def extract_json_from_response(text):
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'\s*```$', '', text, flags=re.MULTILINE)
    text = text.strip()
    return json.loads(text)

def update_agent(v1_memo, onboarding_transcript):
    print(f"[update_agent] Calling Ollama model '{OLLAMA_MODEL}' for update extraction...", file=sys.stderr)

    user_content = f"""## Existing v1 Account Memo:
{json.dumps(v1_memo, indent=2)}

## Onboarding Call Transcript:
{onboarding_transcript}
"""

    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": UPDATE_PROMPT},
            {"role": "user", "content": user_content}
        ]
    )

    raw = response["message"]["content"]

    try:
        result = extract_json_from_response(raw)
        v2_memo = result["v2_memo"]
        change_log = result["change_log"]
    except (json.JSONDecodeError, KeyError) as e:
        print(f"[update_agent] WARNING: Could not parse response: {e}", file=sys.stderr)
        print(f"[update_agent] Raw:\n{raw}", file=sys.stderr)
        # Fallback: return original memo with error noted
        v2_memo = deepcopy(v1_memo)
        v2_memo["notes"] = (v2_memo.get("notes", "") + " | v2 update failed - manual review required").strip(" | ")
        change_log = {
            "version": "v2",
            "updated_from": "onboarding_call",
            "changes": [],
            "error": "LLM did not return valid JSON",
            "raw_response": raw
        }

    # Ensure version is tagged
    v2_memo["_version"] = "v2"
    change_log["account_id"] = v1_memo.get("account_id", "unknown")

    return v2_memo, change_log

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: update_agent.py <v1_memo_json> <onboarding_transcript> [output_dir]")
        print()
        print("Outputs (saved to output_dir or current directory):")
        print("  account_memo_v2.json")
        print("  change_log.json")
        sys.exit(1)

    v1_memo_file = sys.argv[1]
    onboarding_file = sys.argv[2]
    output_dir = sys.argv[3] if len(sys.argv) >= 4 else os.path.dirname(os.path.abspath(v1_memo_file))

    # Load inputs
    with open(v1_memo_file) as f:
        v1_memo = json.load(f)

    with open(onboarding_file) as f:
        onboarding_transcript = f.read()

    print(f"[update_agent] Updating account: {v1_memo.get('account_id', 'unknown')}", file=sys.stderr)
    print(f"[update_agent] v1 memo: {v1_memo_file}", file=sys.stderr)
    print(f"[update_agent] Onboarding transcript: {onboarding_file}", file=sys.stderr)

    # Run update
    v2_memo, change_log = update_agent(v1_memo, onboarding_transcript)

    # Save outputs
    os.makedirs(output_dir, exist_ok=True)

    v2_memo_path = os.path.join(output_dir, "account_memo_v2.json")
    change_log_path = os.path.join(output_dir, "change_log.json")

    with open(v2_memo_path, "w") as f:
        json.dump(v2_memo, f, indent=2)

    with open(change_log_path, "w") as f:
        json.dump(change_log, f, indent=2)

    print(f"[update_agent] ✓ v2 memo saved: {v2_memo_path}", file=sys.stderr)
    print(f"[update_agent] ✓ Change log saved: {change_log_path}", file=sys.stderr)

    # Print summary of changes
    changes = change_log.get("changes", [])
    print(f"\n[update_agent] Changes made: {len(changes)}", file=sys.stderr)
    for c in changes:
        print(f"  - {c.get('field')}: {c.get('old_value')} → {c.get('new_value')}", file=sys.stderr)
