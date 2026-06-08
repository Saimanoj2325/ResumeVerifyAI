"""Quick diagnostic to find out why claim extraction fails."""
import os
import sys
import json

# 1. Check .env and API key
from dotenv import load_dotenv
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")
print(f"[1] GROQ_API_KEY loaded: {'YES' if api_key and api_key != 'your_key_here' else 'NO / placeholder'}")
print(f"    Key prefix: {api_key[:10]}..." if api_key and len(api_key) > 10 else f"    Key value: {api_key!r}")

# 2. Check imports
try:
    from core.json_helper import extract_json
    print("[2] core.json_helper imported OK")
except Exception as e:
    print(f"[2] IMPORT ERROR core.json_helper: {e}")

try:
    from groq import Groq
    print("[3] groq imported OK")
except Exception as e:
    print(f"[3] IMPORT ERROR groq: {e}")

# 3. Test a simple Groq call
if api_key and api_key != "your_key_here":
    print("\n[4] Testing Groq API call...")
    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You extract resume claims into JSON. Always respond with a JSON array of objects."},
                {"role": "user", "content": """Extract ALL technical claims from this resume snippet. Return ONLY a JSON array.
Example: [{"claim": "Built a REST API", "category": "project"}]

Resume:
- Developed a full-stack web application using React and Node.js
- Proficient in Python, Java, and C++
- Solved 500+ problems on LeetCode
- Built a machine learning model with 95% accuracy for sentiment analysis
- Experience with AWS, Docker, and Kubernetes
"""},
            ],
            temperature=0.1,
            max_tokens=2000,
        )
        raw = response.choices[0].message.content
        print(f"    Raw response (first 500 chars):\n---\n{raw[:500]}\n---")
        
        # Test json_helper
        parsed = extract_json(raw, expect_array=True)
        if parsed:
            print(f"\n    extract_json SUCCESS: got {len(parsed)} claims")
            for c in parsed[:3]:
                print(f"      - {c}")
        else:
            print(f"\n    extract_json FAILED: returned None")
            # Try manual parsing to diagnose
            print(f"    Attempting manual json.loads...")
            try:
                result = json.loads(raw.strip())
                print(f"    Manual parse succeeded: {type(result)}")
            except json.JSONDecodeError as e:
                print(f"    Manual parse failed: {e}")
    except Exception as e:
        print(f"    Groq API call FAILED: {type(e).__name__}: {e}")
else:
    print("\n[4] SKIPPED Groq test - API key not set")
    print("    Please add your key to .env: GROQ_API_KEY=gsk_...")
