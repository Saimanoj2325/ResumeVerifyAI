import json
import os
os.environ["TQDM_DISABLE"] = "1"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
import transformers
transformers.utils.logging.disable_progress_bar()
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from groq import Groq
from dotenv import load_dotenv
from core.json_helper import extract_json

load_dotenv()

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def match_jd(verified_claims, jd_text):
    """Match verified claims against a job description."""
    if not verified_claims or not jd_text:
        return {
            "verified_match_pct": 0,
            "unverified_match_pct": 0,
            "missing_skills": [],
            "risky_claims": [],
            "summary": "Insufficient data for JD matching.",
        }

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    model = _get_model()

    # Extract JD requirements using simple splitting
    jd_lines = [line.strip() for line in jd_text.split("\n") if line.strip() and len(line.strip()) > 10]
    if not jd_lines:
        jd_lines = [jd_text[:500]]

    # Prepare claim texts and their verdicts
    claim_texts = []
    claim_verdicts = []
    for vc in verified_claims:
        claim_texts.append(vc.get("claim", ""))
        claim_verdicts.append(vc.get("verdict", "UNVERIFIABLE"))

    # Embed claims and build index
    if claim_texts:
        claim_embeddings = model.encode(claim_texts, show_progress_bar=False)
        claim_embeddings = np.array(claim_embeddings, dtype="float32")
        claim_index = faiss.IndexFlatL2(claim_embeddings.shape[1])
        claim_index.add(claim_embeddings)
    else:
        return {
            "verified_match_pct": 0,
            "unverified_match_pct": 0,
            "missing_skills": [],
            "risky_claims": [],
            "summary": "No claims to match against.",
        }

    # For each JD requirement, find closest claim
    jd_embeddings = model.encode(jd_lines, show_progress_bar=False)
    jd_embeddings = np.array(jd_embeddings, dtype="float32")

    matches = []
    for i, jd_emb in enumerate(jd_embeddings):
        jd_emb = jd_emb.reshape(1, -1)
        k = min(1, len(claim_texts))
        distances, indices = claim_index.search(jd_emb, k)
        if len(indices[0]) > 0:
            idx = int(indices[0][0])
            if 0 <= idx < len(claim_texts):
                matches.append({
                    "jd_req": jd_lines[i],
                    "closest_claim": claim_texts[idx],
                    "verdict": claim_verdicts[idx],
                    "distance": float(distances[0][0]),
                })

    # Build a summary for Groq
    match_summary = "\n".join(
        [f"JD: {m['jd_req']} -> Claim: {m['closest_claim']} [{m['verdict']}]" for m in matches]
    )

    prompt = f"""Analyze how well these resume claims match the job description requirements.

Matches found:
{match_summary[:3000]}

Full JD:
{jd_text[:1500]}

Return ONLY a valid JSON object (no markdown, no code fences) with:
{{
  "verified_match_pct": <int 0-100, percentage of JD requirements matched by VERIFIED claims>,
  "unverified_match_pct": <int 0-100, percentage matched by PARTIAL or UNVERIFIABLE claims>,
  "missing_skills": [<list of skills/requirements from JD not covered by any claim>],
  "risky_claims": [<list of claim texts that match JD but are UNVERIFIABLE>],
  "summary": "<2-3 sentence overall assessment>"
}}"""

    fallback = {
        "verified_match_pct": 0,
        "unverified_match_pct": 0,
        "missing_skills": ["Could not analyze"],
        "risky_claims": [],
        "summary": "JD matching analysis could not be completed.",
    }

    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "You are a precise JSON generator. Return ONLY valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=1000,
            )
            content = response.choices[0].message.content.strip()
            result = extract_json(content, expect_array=False)
            if result and isinstance(result, dict):
                required = ["verified_match_pct", "unverified_match_pct", "missing_skills", "risky_claims", "summary"]
                if all(k in result for k in required):
                    return result
        except Exception:
            continue

    return fallback
