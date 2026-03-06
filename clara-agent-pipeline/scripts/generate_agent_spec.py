import ollama
import json
import sys
import os
import re

OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "phi3:mini")

PROMPT = """
You are a Retell AI voice agent configuration specialist for Clara Answers.

Using the provided Account Memo JSON, generate a complete Retell Agent configuration spec.

Return ONLY valid JSON with exactly these fields (no markdown, no extra text):

{
  "agent_name": "<descriptive name e.g. 'Clara - Ben's Electric'>",
  "voice_id": "11labs-Adrian",
  "llm_model": "gpt-4o-mini",
  "version": "v1",
  "metadata": {
    "account_id": "<from memo>",
    "company_name": "<from memo>",
    "created_from": "demo_call"
  },
  "llm_variables": {
    "company_name": "<from memo>",
    "business_hours": "<formatted hours>",
    "office_address": "<from memo or null>",
    "emergency_contacts": "<formatted contact list>",
    "services": "<comma-separated services>"
  },
  "call_transfer_rule": {
    "primary": "<first contact>",
    "fallback": "<fallback contact or action>",
    "timeout_seconds": 60,
    "fail_message": "<what agent says if transfer fails>"
  },
  "prompt": "<FULL system prompt for the agent - see instructions below>"
}

The prompt field MUST be a full, production-ready system prompt that includes ALL of the following sections:

## ROLE
You are Clara, an AI receptionist for {company_name}...

## BUSINESS HOURS CALL FLOW
1. Greeting: warm, professional
2. Ask purpose of call
3. Collect caller name and phone number
4. Route or transfer to appropriate person/department
5. If transfer fails: apologize, take message, confirm follow-up
6. Ask if they need anything else
7. Close call professionally

## AFTER-HOURS CALL FLOW
1. Greeting: acknowledge after-hours
2. Ask purpose of call
3. Confirm if emergency
4. IF EMERGENCY: collect name, phone number, address immediately then attempt transfer
5. If transfer fails: apologize and assure urgent follow-up
6. IF NON-EMERGENCY: collect details, confirm follow-up during business hours
7. Ask if they need anything else
8. Close

## EMERGENCY HANDLING
Define what constitutes an emergency (from memo)...

## CALL TRANSFER PROTOCOL
- Who to call, in what order
- What to say while transferring
- Fallback if all transfers fail

## CONSTRAINTS
- Never mention "function calls" to the caller
- Do not ask more questions than necessary
- Be professional and empathetic at all times
- Only collect information needed for routing and dispatch

Fill in all specifics from the account memo. If detail is missing, use a reasonable placeholder but mark it with [CONFIRM].

Return ONLY the JSON object, no explanation, no markdown code fences.
"""

def extract_json_from_response(text):
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'\s*```$', '', text, flags=re.MULTILINE)
    text = text.strip()
    return json.loads(text)

def generate(memo):
    print(f"[generate_spec] Calling Ollama model '{OLLAMA_MODEL}'...", file=sys.stderr)
    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps(memo, indent=2)}
        ]
    )

    raw = response["message"]["content"]

    try:
        spec = extract_json_from_response(raw)
    except json.JSONDecodeError as e:
        print(f"[generate_spec] WARNING: Could not parse JSON: {e}", file=sys.stderr)
        print(f"[generate_spec] Raw response:\n{raw}", file=sys.stderr)
        spec = {
            "agent_name": f"Clara - {memo.get('company_name', 'Unknown')}",
            "version": "v1",
            "metadata": {
                "account_id": memo.get("account_id", "unknown"),
                "company_name": memo.get("company_name", "Unknown"),
                "created_from": "demo_call"
            },
            "raw_generation": raw,
            "notes": "JSON parse failed - raw output stored in raw_generation field"
        }

    return spec

def generate_to_file(memo, output_path):
    spec = generate(memo)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(spec, f, indent=2)
    print(f"[generate_spec] Saved to: {output_path}", file=sys.stderr)
    return spec

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: generate_agent_spec.py <memo_json_file> [output_json]")
        sys.exit(1)

    memo_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) >= 3 else None

    with open(memo_file) as f:
        memo = json.load(f)

    spec = generate(memo)

    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, "w") as f:
            json.dump(spec, f, indent=2)
        print(f"[generate_spec] Saved to: {output_file}", file=sys.stderr)
    else:
        print(json.dumps(spec, indent=2))