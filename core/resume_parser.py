import json
import pdfplumber
from groq import Groq
from dotenv import load_dotenv
import re
import os

load_dotenv()


def _extract_json_array(text):
    """Robustly extract a JSON array from LLM output."""
    if not text:
        return None
    text = text.strip()

    # Strategy 1: Direct parse
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass

    # Strategy 2: Extract from markdown code fences
    for pattern in [r'```json\s*\n?(.*?)```', r'```\s*\n?(.*?)```']:
        matches = re.findall(pattern, text, re.DOTALL)
        for match in matches:
            try:
                result = json.loads(match.strip())
                if isinstance(result, list):
                    return result
            except json.JSONDecodeError:
                continue

    # Strategy 3: Find [ ... ] via bracket matching
    start_idx = text.find('[')
    if start_idx != -1:
        depth = 0
        in_string = False
        escape_next = False
        for i in range(start_idx, len(text)):
            ch = text[i]
            if escape_next:
                escape_next = False
                continue
            if ch == '\\' and in_string:
                escape_next = True
                continue
            if ch == '"' and not escape_next:
                in_string = not in_string
                continue
            if in_string:
                continue
            if ch == '[':
                depth += 1
            elif ch == ']':
                depth -= 1
                if depth == 0:
                    candidate = text[start_idx:i + 1]
                    try:
                        result = json.loads(candidate)
                        if isinstance(result, list):
                            return result
                    except json.JSONDecodeError:
                        break

    # Strategy 4: Fix trailing commas and retry
    cleaned = re.sub(r',\s*([}\]])', r'\1', text)
    start_idx = cleaned.find('[')
    if start_idx != -1:
        end_idx = cleaned.rfind(']')
        if end_idx > start_idx:
            try:
                result = json.loads(cleaned[start_idx:end_idx + 1])
                if isinstance(result, list):
                    return result
            except json.JSONDecodeError:
                pass

    return None


def extract_text(pdf_file):
    """Extract text from uploaded PDF file using pdfplumber."""
    text = ""
    try:
        with pdfplumber.open(pdf_file) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception:
        text = ""
    return text.strip()


def extract_claims(resume_text):
    """Use Groq LLM to extract technical claims from resume text.

    Returns:
        list: List of claim dicts, empty list on failure.
              If errors occur, the last error is stored in extract_claims.last_error
    """
    extract_claims.last_error = None

    if not resume_text:
        extract_claims.last_error = "Resume text is empty."
        return []

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "your_key_here":
        extract_claims.last_error = "GROQ_API_KEY is not set or still has the placeholder value. Update your .env file."
        return []

    client = Groq(api_key=api_key)
    truncated = resume_text[:3500]

    prompt = f"""You are a STRICT technical resume analyst. Extract ONLY core technical claims, specific projects, measurable metrics, and DSA achievements from this resume.

STRICT RULES:
1. IGNORE non-technical claims (e.g. GPA, course names, degrees, university names, soft skills like "team player", "leadership").
2. IGNORE contact info, hobbies, and generic background summaries.
3. ONLY extract hard technical skills, specific projects built, tools/frameworks used, algorithms/data structures achievements, or concrete technical metrics.
4. DO NOT extract anything that is not directly verifiable via code repositories or technical profiles.

For each valid technical claim, return a JSON object with:
- "claim": the specific claim text
- "category": one of "project", "skill", "metric", "tool", "achievement", "dsa"

Return ONLY a valid JSON array of objects. Example format:
[
  {{"claim": "Built a REST API using Flask and PostgreSQL", "category": "project"}},
  {{"claim": "Proficient in Python, C++, and JavaScript", "category": "skill"}}
]

Resume:
{truncated}"""

    errors = []
    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a STRICT technical resume analyst. You ONLY extract hard technical claims, projects, tools, and metrics. You completely ignore GPA, degrees, soft skills, and generic info. Always respond with a JSON array of objects, each having 'claim' and 'category' keys. No other text.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                max_tokens=4000,
            )
            content = response.choices[0].message.content.strip()
            claims = _extract_json_array(content)
            if claims and len(claims) > 0:
                valid_claims = []
                for c in claims:
                    if isinstance(c, dict) and "claim" in c:
                        if "category" not in c:
                            c["category"] = "general"
                        valid_claims.append(c)
                if valid_claims:
                    return valid_claims
                else:
                    errors.append(f"Attempt {attempt+1}: LLM returned list but no valid claim objects. Raw: {content[:300]}")
            else:
                errors.append(f"Attempt {attempt+1}: Could not parse JSON array. Raw: {content[:300]}")
        except Exception as e:
            errors.append(f"Attempt {attempt+1}: {type(e).__name__}: {e}")

    extract_claims.last_error = "\n".join(errors)
    return []
