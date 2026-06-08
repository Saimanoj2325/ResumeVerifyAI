import requests
import base64


def fetch_github_content(username):
    """Fetch GitHub repos, descriptions, languages, topics, stars, and README content."""
    chunks = []
    if not username or not username.strip():
        return chunks

    username = username.strip()
    headers = {"Accept": "application/vnd.github.v3+json"}

    try:
        resp = requests.get(
            f"https://api.github.com/users/{username}/repos",
            params={"per_page": 20, "sort": "updated"},
            headers=headers,
            timeout=15,
        )
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        repos = resp.json()
    except Exception:
        return []

    for repo in repos:
        name = repo.get("name", "")
        description = repo.get("description", "") or ""
        language = repo.get("language", "") or ""
        topics = repo.get("topics", []) or []
        stars = repo.get("stargazers_count", 0)

        content_parts = [
            f"Repository: {name}",
            f"Description: {description}",
            f"Language: {language}",
            f"Topics: {', '.join(topics)}",
            f"Stars: {stars}",
        ]

        # Fetch README
        try:
            readme_resp = requests.get(
                f"https://api.github.com/repos/{username}/{name}/readme",
                headers=headers,
                timeout=10,
            )
            if readme_resp.status_code == 200:
                readme_data = readme_resp.json()
                readme_content = base64.b64decode(
                    readme_data.get("content", "")
                ).decode("utf-8", errors="ignore")
                content_parts.append(f"README:\n{readme_content[:2000]}")
        except Exception:
            pass

        full_chunk = "\n".join(content_parts)
        chunks.append({"source": "github", "repo": name, "content": full_chunk})

    return chunks
