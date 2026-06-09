"""
analyze.py -- build a ready-to-copy prompt for Meta AI.

This script pulls the last 50 WhatsApp messages from the running backend
(/export endpoint) and wraps them in an analysis prompt. It does NOT call
any external AI API: you copy the printed prompt and paste it into Meta AI
(in WhatsApp or Instagram) to get buyer personas, an Advantage+ audience
description, ad headlines and the top objection.

Usage:
    python analyze.py
    python analyze.py --limit 50 --url http://localhost:8000
"""

import argparse
import json
import sys

import requests

# Prompt template that Meta AI will receive. {CHATS_JSON} is replaced at runtime.
PROMPT_TEMPLATE = """You are Meta AI analyst. Analyze these {COUNT} real WhatsApp messages from a store in Almaty, Kazakhstan (mix of Kazakh and Russian):

{CHATS_JSON}

Return STRICT JSON only:
{{
  "avatars": ["3 buyer personas in 1 sentence each"],
  "advantage_audience": "One paragraph in English for Meta Advantage+ 'Describe Your Audience' field",
  "headlines": ["3 Instagram ad headlines under 40 chars"],
  "objections": ["top customer objection"]
}}"""


def main():
    parser = argparse.ArgumentParser(description="Build a Meta AI analysis prompt from WhatsApp chats.")
    parser.add_argument("--limit", type=int, default=50, help="How many recent messages to analyze")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the running backend")
    args = parser.parse_args()

    export_url = f"{args.url.rstrip('/')}/export?limit={args.limit}"

    # 1. Fetch the chats from the backend
    try:
        resp = requests.get(export_url, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"ERROR: could not reach {export_url}\n{e}")
        print("Is the backend running?  ->  uvicorn main:app --port 8000")
        sys.exit(1)

    data = resp.json()
    chats = data.get("chats", [])

    if not chats:
        print("No messages found yet. Send some WhatsApp test messages first, then re-run.")
        sys.exit(0)

    # 2. Pretty-print the chats as JSON for the prompt
    chats_json = json.dumps(chats, ensure_ascii=False, indent=2)

    # 3. Fill the template
    prompt = PROMPT_TEMPLATE.format(COUNT=len(chats), CHATS_JSON=chats_json)

    # 4. Print a clearly delimited block the user can copy-paste into Meta AI
    print("=" * 70)
    print("COPY EVERYTHING BELOW INTO META AI (WhatsApp/Instagram chat):")
    print("=" * 70)
    print()
    print(prompt)
    print()
    print("=" * 70)
    print(f"Done. {len(chats)} messages included.")
    print("=" * 70)


if __name__ == "__main__":
    main()
