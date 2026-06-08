import json
import re


def extract_json(text, expect_array=False):
    """Robustly extract JSON from LLM output that may contain markdown, preamble, etc.
    
    Args:
        text: Raw LLM response string.
        expect_array: If True, look for a JSON array. If False, look for a JSON object.
    
    Returns:
        Parsed JSON (list or dict), or None if parsing fails.
    """
    if not text:
        return None

    text = text.strip()

    # Strategy 1: Try direct parse first
    try:
        result = json.loads(text)
        if expect_array and isinstance(result, list):
            return result
        if not expect_array and isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    # Strategy 2: Extract from markdown code fences (```json ... ``` or ``` ... ```)
    fence_patterns = [
        r'```json\s*\n?(.*?)```',
        r'```\s*\n?(.*?)```',
    ]
    for pattern in fence_patterns:
        matches = re.findall(pattern, text, re.DOTALL)
        for match in matches:
            try:
                result = json.loads(match.strip())
                if expect_array and isinstance(result, list):
                    return result
                if not expect_array and isinstance(result, dict):
                    return result
            except json.JSONDecodeError:
                continue

    # Strategy 3: Find the outermost JSON structure using bracket matching
    open_char = '[' if expect_array else '{'
    close_char = ']' if expect_array else '}'

    start_idx = text.find(open_char)
    if start_idx != -1:
        # Find the matching closing bracket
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
            if ch == open_char:
                depth += 1
            elif ch == close_char:
                depth -= 1
                if depth == 0:
                    candidate = text[start_idx:i + 1]
                    try:
                        result = json.loads(candidate)
                        if expect_array and isinstance(result, list):
                            return result
                        if not expect_array and isinstance(result, dict):
                            return result
                    except json.JSONDecodeError:
                        break

    # Strategy 4: Try fixing common issues (trailing commas, single quotes)
    # Remove trailing commas before } or ]
    cleaned = re.sub(r',\s*([}\]])', r'\1', text)
    # Try to find JSON in cleaned text
    start_idx = cleaned.find(open_char)
    if start_idx != -1:
        end_idx = cleaned.rfind(close_char)
        if end_idx > start_idx:
            candidate = cleaned[start_idx:end_idx + 1]
            try:
                result = json.loads(candidate)
                if expect_array and isinstance(result, list):
                    return result
                if not expect_array and isinstance(result, dict):
                    return result
            except json.JSONDecodeError:
                pass

    return None
