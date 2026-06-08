import json
import os
from groq import Groq
from dotenv import load_dotenv
from core.json_helper import extract_json

load_dotenv()


def verify_claim(claim_dict, evidence):
    """Verify a single claim against provided evidence using Groq."""
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    claim_text = claim_dict.get("claim", "")
    category = claim_dict.get("category", "general")

    prompt = f"""You are a strict resume fact-checker. Verify this claim against the evidence provided.

Claim: {claim_text}
Category: {category}

Evidence from external sources:
{evidence}

Respond with ONLY a valid JSON object with these exact keys:
{{
  "verdict": "VERIFIED" or "PARTIAL" or "UNVERIFIABLE",
  "confidence": <integer 0-100>,
  "reasoning": "<one sentence explaining your verdict>",
  "supporting_sources": ["github", "leetcode", "portfolio"],
  "risk_flag": <true if claim seems inflated or exaggerated, false otherwise>
}}

Rules:
- VERIFIED: Clear evidence supports the claim
- PARTIAL: Some evidence exists but doesn't fully confirm
- UNVERIFIABLE: No evidence found to support or deny
- Be strict: only mark VERIFIED if evidence clearly supports it
- risk_flag should be true if the claim uses superlatives or seems exaggerated"""

    fallback = {
        "verdict": "UNVERIFIABLE",
        "confidence": 0,
        "reasoning": "Could not verify - analysis failed.",
        "supporting_sources": [],
        "risk_flag": False,
    }

    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "You are a precise JSON generator. Return ONLY valid JSON objects."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                max_tokens=500,
            )
            content = response.choices[0].message.content.strip()
            result = extract_json(content, expect_array=False)
            if result and isinstance(result, dict):
                # Validate and sanitize required keys
                required = ["verdict", "confidence", "reasoning", "supporting_sources", "risk_flag"]
                if all(k in result for k in required):
                    result["confidence"] = max(0, min(100, int(result["confidence"])))
                    if result["verdict"] not in ["VERIFIED", "PARTIAL", "UNVERIFIABLE"]:
                        result["verdict"] = "UNVERIFIABLE"
                    if not isinstance(result["supporting_sources"], list):
                        result["supporting_sources"] = []
                    else:
                        clean_sources = []
                        for src in result["supporting_sources"]:
                            if isinstance(src, dict):
                                if "source" in src:
                                    clean_sources.append(str(src["source"]).lower())
                                else:
                                    vals = [str(v).lower() for v in src.values() if isinstance(v, str)]
                                    if vals:
                                        clean_sources.append(vals[0])
                            elif isinstance(src, str):
                                clean_sources.append(src.lower())
                        result["supporting_sources"] = clean_sources
                    return result
        except Exception:
            continue

    return fallback
