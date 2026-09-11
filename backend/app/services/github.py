import httpx
from bs4 import BeautifulSoup
from app.config import settings
from app.utils.logging import logger
from typing import List, Dict, Any, Optional
import datetime
import re


# Helper to build headers with GITHUB_TOKEN
def get_headers() -> Dict[str, str]:
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "ResumeVerifyAI-Agent"
    }
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"token {settings.GITHUB_TOKEN}"
    return headers

async def _check_rate_limit(client: httpx.AsyncClient) -> None:
    """Helper to check GitHub API rate limits and log warnings if low."""
    try:
        resp = await client.get("https://api.github.com/rate_limit", headers=get_headers())
        if resp.status_code == 200:
            limit_data = resp.json()
            remaining = limit_data.get("resources", {}).get("core", {}).get("remaining", 5000)
            if remaining < 100:
                logger.warning("github_rate_limit_warning", remaining=remaining)
    except Exception as e:
        logger.error("github_rate_limit_check_failed", error=str(e))

async def get_repo_list(username: str) -> List[Dict[str, Any]]:
    """
    Fetches the candidate's top repositories (up to 30) sorted by stars and updates.
    Returns details like name, description, stars, default branch, etc.
    """
    username = username.strip()
    if not username:
        return []

    async with httpx.AsyncClient(timeout=30.0) as client:
        await _check_rate_limit(client)
        url = f"https://api.github.com/users/{username}/repos"
        params = {"sort": "updated", "per_page": 30}
        
        try:
            resp = await client.get(url, headers=get_headers(), params=params)
            if resp.status_code == 404:
                logger.info("github_user_not_found", username=username)
                return []
            resp.raise_for_status()
            repos = resp.json()
            # Sort by stargazers count then recency
            repos.sort(key=lambda r: (r.get("stargazers_count", 0), r.get("updated_at", "")), reverse=True)
            return repos
        except Exception as e:
            logger.error("get_repo_list_failed", username=username, error=str(e))
            return []

async def get_file_tree(username: str, repo: str) -> List[str]:
    """
    Retrieves the flat list of all file paths inside a repository recursively
    using GitHub Git Trees API.
    """
    username = username.strip()
    repo = repo.strip()
    if not username or not repo:
        return []

    async with httpx.AsyncClient(timeout=30.0) as client:
        # First get default branch from repo details
        default_branch = "main"
        try:
            repo_url = f"https://api.github.com/repos/{username}/{repo}"
            resp = await client.get(repo_url, headers=get_headers())
            if resp.status_code == 200:
                default_branch = resp.json().get("default_branch", "main")
        except Exception:
            pass

        url = f"https://api.github.com/repos/{username}/{repo}/git/trees/{default_branch}"
        params = {"recursive": "1"}
        try:
            resp = await client.get(url, headers=get_headers(), params=params)
            if resp.status_code == 404:
                return []
            resp.raise_for_status()
            tree_data = resp.json()
            
            # Extract file paths (skip directories)
            paths = []
            for item in tree_data.get("tree", []):
                if item.get("type") == "blob":
                    paths.append(item.get("path", ""))
            return paths
        except Exception as e:
            logger.error("get_file_tree_failed", username=username, repo=repo, error=str(e))
            return []

async def get_file_content(username: str, repo: str, path: str) -> str:
    """
    Fetches the raw text content of a file. First attempts raw.githubusercontent.com,
    falling back to standard REST API if authentication or other errors occur.
    """
    username = username.strip()
    repo = repo.strip()
    path = path.strip("/")
    
    if not username or not repo or not path:
        return ""

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Strategy 1: Call raw.githubusercontent.com directly (helps avoid API rate limit consumption)
        # We try 'main' first, then 'master'
        for branch in ["main", "master"]:
            raw_url = f"https://raw.githubusercontent.com/{username}/{repo}/{branch}/{path}"
            try:
                resp = await client.get(raw_url)
                if resp.status_code == 200:
                    return resp.text
            except Exception:
                pass
        
        # Strategy 2: Rest API fallback
        api_url = f"https://api.github.com/repos/{username}/{repo}/contents/{path}"
        try:
            resp = await client.get(api_url, headers=get_headers())
            if resp.status_code == 200:
                import base64
                data = resp.json()
                content = data.get("content", "")
                encoding = data.get("encoding", "")
                if encoding == "base64":
                    return base64.b64decode(content).decode("utf-8", errors="ignore")
                return content
        except Exception as e:
            logger.error("get_file_content_failed", username=username, repo=repo, path=path, error=str(e))
            
    return ""

async def get_commit_history(username: str, repo: str) -> List[Dict[str, Any]]:
    """
    Fetches commit details (messages, author, dates) up to 100 commits.
    """
    username = username.strip()
    repo = repo.strip()
    if not username or not repo:
        return []

    async with httpx.AsyncClient(timeout=30.0) as client:
        url = f"https://api.github.com/repos/{username}/{repo}/commits"
        params = {"per_page": 100}
        try:
            resp = await client.get(url, headers=get_headers(), params=params)
            if resp.status_code == 404:
                return []
            resp.raise_for_status()
            commits = []
            for item in resp.json():
                commit_info = item.get("commit", {})
                author_info = commit_info.get("author", {})
                commits.append({
                    "sha": item.get("sha", ""),
                    "message": commit_info.get("message", ""),
                    "author_name": author_info.get("name", ""),
                    "author_email": author_info.get("email", ""),
                    "date": author_info.get("date", ""),
                })
            return commits
        except Exception as e:
            logger.error("get_commit_history_failed", username=username, repo=repo, error=str(e))
            return []

async def get_repo_languages(username: str, repo: str) -> Dict[str, int]:
    """
    Retrieves the distribution of programming languages in the repository by bytes.
    """
    username = username.strip()
    repo = repo.strip()
    if not username or not repo:
        return {}

    async with httpx.AsyncClient(timeout=30.0) as client:
        url = f"https://api.github.com/repos/{username}/{repo}/languages"
        try:
            resp = await client.get(url, headers=get_headers())
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            logger.error("get_repo_languages_failed", username=username, repo=repo, error=str(e))
    return {}

async def get_contribution_calendar(username: str) -> Dict[str, int]:
    """
    Fetches the 52-week contribution calendar of the user.
    Scrapes the public contributions chart HTML to get commits per day.
    Avoids scopes and credentials entirely.
    """
    username = username.strip()
    if not username:
        return {}

    url = f"https://github.com/users/{username}/contributions"
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # We fetch with a browser-like User Agent
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                return {}
            
            soup = BeautifulSoup(resp.text, "html.parser")
            days = soup.find_all("td", class_="ContributionCalendar-day") or soup.find_all("rect", class_="ContributionCalendar-day")
            
            calendar = {}
            for day in days:
                date = day.get("data-date")
                if not date:
                    continue
                
                # Check for either data-count (older format) or parse content text
                count_str = day.get("data-count")
                if count_str is not None:
                    count = int(count_str)
                else:
                    # Parse count from tooltip text or accessibility text (e.g. "No contributions on...", "5 contributions on...")
                    desc = day.get("id") or ""
                    tooltip = soup.find("tool-tip", attrs={"for": desc})
                    if tooltip:
                        txt = tooltip.text.strip().lower()
                    else:
                        txt = day.text.strip().lower()
                    
                    if "no contributions" in txt or "no commit" in txt or txt == "":
                        count = 0
                    else:
                        match = re.search(r'(\d+)\s+contribution', txt)
                        count = int(match.group(1)) if match else 0
                
                calendar[date] = count
                
            return calendar
        except Exception as e:
            logger.error("get_contribution_calendar_failed", username=username, error=str(e))
            return {}

async def get_user_pr_activity(username: str) -> Dict[str, int]:
    """
    Fetches the candidate's pull request statistics using GitHub search API.
    Returns: {"prs_opened": X, "prs_reviewed": Y}
    """
    username = username.strip()
    if not username:
        return {"prs_opened": 0, "prs_reviewed": 0}

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Query 1: PRs authored
        q_authored = f"author:{username} type:pr"
        # Query 2: PRs reviewed (excluding PRs authored by them)
        q_reviewed = f"reviewed-by:{username} -author:{username} type:pr"
        
        results = {"prs_opened": 0, "prs_reviewed": 0}
        
        try:
            # Authored
            resp_auth = await client.get(
                "https://api.github.com/search/issues",
                headers=get_headers(),
                params={"q": q_authored, "per_page": 1}
            )
            if resp_auth.status_code == 200:
                results["prs_opened"] = resp_auth.json().get("total_count", 0)
                
            # Reviewed
            resp_rev = await client.get(
                "https://api.github.com/search/issues",
                headers=get_headers(),
                params={"q": q_reviewed, "per_page": 1}
            )
            if resp_rev.status_code == 200:
                results["prs_reviewed"] = resp_rev.json().get("total_count", 0)
        except Exception as e:
            logger.error("get_user_pr_activity_failed", username=username, error=str(e))
            
        return results
