import whisper
import sys
import os
import json

model = whisper.load_model("base")

def transcribe(audio_path):
    print(f"[transcribe] Transcribing: {audio_path}", file=sys.stderr)
    result = model.transcribe(audio_path)
    return result["text"].strip()

def transcribe_to_file(audio_path, output_path):
    text = transcribe(audio_path)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        f.write(text)
    print(f"[transcribe] Saved transcript to: {output_path}", file=sys.stderr)
    return text

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: transcribe.py <audio_file> [output_txt_file]")
        sys.exit(1)

    audio_file = sys.argv[1]
    if not os.path.exists(audio_file):
        print(f"[transcribe] ERROR: File not found: {audio_file}", file=sys.stderr)
        sys.exit(1)

    text = transcribe(audio_file)

    if len(sys.argv) >= 3:
        output_path = sys.argv[2]
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "w") as f:
            f.write(text)
        print(f"[transcribe] Saved to: {output_path}", file=sys.stderr)
    else:
        print(text)