import ollama
import json
import sys
import os
import re

OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "phi3:mini")

PROMPT = """
You are a business configuration extractor for Clara Answers, an AI voice agent platform.

Extract structured business configuration from the provided call transcript.

Return ONLY valid JSON with exactly these fields (no markdown, no extra text):

{
  "account_id": "<slug from company name, lowercase, underscores>",
  "company_name": "<company name>",
  "business_hours": {
    "days": "<e.g. Monday-Friday>",
    "start": "<e.g. 8:00 AM>",
    "end": "<e.g. 5:00 PM>",
    "timezone": "<e.g. MST>"
  },
  "office_address": "<full address or null>",
  "services_supported": ["<service1>", "<service2>"],
  "emergency_definition": ["<trigger1>", "<trigger2>"],
  "emergency_routing_rules": {
    "order": ["<contact1>", "<contact2>"],
    "fallback": "<what to do if all fail>"
  },
  "non_emergency_routing_rules": "<description>",
  "call_transfer_rules": {
    "timeout_seconds": null,
    "retries": null,
    "fail_message": "<what agent says if transfer fails>"
  },
  "integration_constraints": ["<constraint1>"],
  "after_hours_flow_summary": "<description>",
  "office_hours_flow_summary": "<description>",
  "questions_or_unknowns": ["<unanswered question or unclear item>"],
  "notes": "<any other relevant notes>"
}

Rules:
- Do NOT invent or assume missing information.
- If a field is unknown, use null or an empty list [].
- If something is unclear or missing, add it to questions_or_unknowns.
- Return ONLY the JSON object, no explanation, no markdown code fences.
"""

def extract_json_from_response(text):
    """Try to parse JSON from LLM response, handling markdown fences."""
    text = text.strip()
    # Remove markdown code fences if present
    text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'\s*```$', '', text, flags=re.MULTILINE)
    text = text.strip()
    return json.loads(text)

def extract(transcript, account_id_hint=None):
    print(f"[extract_memo] Calling Ollama model '{OLLAMA_MODEL}'...", file=sys.stderr)
    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": transcript}
        ]
    )

    raw = response["message"]["content"]

    try:
        memo = extract_json_from_response(raw)
    except json.JSONDecodeError as e:
        print(f"[extract_memo] WARNING: Could not parse JSON response: {e}", file=sys.stderr)
        print(f"[extract_memo] Raw response:\n{raw}", file=sys.stderr)
        # Return a best-effort structure
        memo = {
            "account_id": account_id_hint or "unknown",
            "company_name": "Unknown",
            "raw_extraction": raw,
            "questions_or_unknowns": ["LLM did not return valid JSON - manual review needed"],
            "notes": "Extraction failed - raw output stored in raw_extraction field"
        }

    # Inject account_id hint if not set
    if account_id_hint and (not memo.get("account_id") or memo["account_id"] == "unknown"):
        memo["account_id"] = account_id_hint

    return memo

def extract_to_file(transcript, output_path, account_id_hint=None):
    memo = extract(transcript, account_id_hint)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(memo, f, indent=2)
    print(f"[extract_memo] Saved to: {output_path}", file=sys.stderr)
    return memo

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: extract_account_memo.py <transcript_file> [output_json] [account_id]")
        sys.exit(1)

    transcript_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) >= 3 else None
    account_id = sys.argv[3] if len(sys.argv) >= 4 else None

    # Derive account_id from filename if not given
    if not account_id:
        basename = os.path.splitext(os.path.basename(transcript_file))[0]
        account_id = basename.lower().replace(" ", "_").replace("-", "_")

    with open(transcript_file) as f:
        transcript = f.read()

    memo = extract(transcript, account_id)

    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, "w") as f:
            json.dump(memo, f, indent=2)
        print(f"[extract_memo] Saved to: {output_file}", file=sys.stderr)
    else:
        print(json.dumps(memo, indent=2))