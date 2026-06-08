import json
import os
from groq import Groq
from dotenv import load_dotenv
from core.json_helper import extract_json

load_dotenv()


def suggest_fix(claim, verdict, evidence):
    """Suggest improvements for PARTIAL or UNVERIFIABLE claims."""
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    prompt = f"""You are a resume improvement advisor. A claim on a resume was marked as {verdict}.

Original claim: {claim}
Verdict: {verdict}
Evidence found: {evidence[:1500]}

Provide suggestions to make this claim more credible.
Return ONLY a valid JSON object (no markdown, no code fences) with:
{{
  "rewritten_claim": "<a safer, more honest version of the claim that better reflects the evidence>",
  "github_action": "<specific action to take on GitHub to better support this claim, e.g., create a repo, add documentation>",
  "should_remove": <true if the claim should be removed entirely because it's misleading, false otherwise>
}}"""

    fallback = {
        "rewritten_claim": claim,
        "github_action": "Consider creating a GitHub repository demonstrating this skill.",
        "should_remove": False,
    }

    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "You are a precise JSON generator. Return ONLY valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=500,
            )
            content = response.choices[0].message.content.strip()
            result = extract_json(content, expect_array=False)
            if result and isinstance(result, dict):
                required = ["rewritten_claim", "github_action", "should_remove"]
                if all(k in result for k in required):
                    return result
        except Exception:
            continue

    return fallback
