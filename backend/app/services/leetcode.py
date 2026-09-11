import httpx
from app.utils.logging import logger
from typing import Dict, Any, List, Optional
import json

LEETCODE_URL = "https://leetcode.com/graphql"

def get_headers() -> Dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Referer": "https://leetcode.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }

async def _post_graphql(query: str, variables: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Helper to execute GraphQL queries on LeetCode."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(
                LEETCODE_URL,
                json={"query": query, "variables": variables},
                headers=get_headers()
            )
            if resp.status_code == 200:
                return resp.json()
            else:
                logger.error("leetcode_graphql_error", status_code=resp.status_code, response=resp.text[:300])
        except Exception as e:
            logger.error("leetcode_graphql_request_failed", error=str(e))
    return None

async def get_user_stats(handle: str) -> Dict[str, Any]:
    """
    Fetches generic user profile statistics like ranking, reputation, and badges list.
    """
    handle = handle.strip()
    if not handle:
        return {}

    query = """
    query getLeetCodeUserStats($username: String!) {
        matchedUser(username: $username) {
            username
            profile {
                ranking
                reputation
                starRating
                aboutMe
            }
            badges {
                id
                name
                icon
            }
        }
    }
    """
    data = await _post_graphql(query, {"username": handle})
    if data:
        user = data.get("data", {}).get("matchedUser") or {}
        profile = user.get("profile") or {}
        badges = user.get("badges") or []
        return {
            "username": user.get("username", handle),
            "ranking": profile.get("ranking", 0),
            "reputation": profile.get("reputation", 0),
            "star_rating": profile.get("starRating", 0),
            "badges": [{"name": b.get("name"), "id": b.get("id")} for b in badges]
        }
    return {}

async def get_difficulty_breakdown(handle: str) -> Dict[str, int]:
    """
    Fetches count of solved problems classified by difficulty (Easy, Medium, Hard).
    """
    handle = handle.strip()
    if not handle:
        return {"Easy": 0, "Medium": 0, "Hard": 0, "Total": 0}

    query = """
    query getDifficultyStats($username: String!) {
        matchedUser(username: $username) {
            submitStats {
                acSubmissionNum {
                    difficulty
                    count
                }
            }
        }
    }
    """
    data = await _post_graphql(query, {"username": handle})
    results = {"Easy": 0, "Medium": 0, "Hard": 0, "Total": 0}
    if data:
        user = data.get("data", {}).get("matchedUser") or {}
        ac_subs = user.get("submitStats", {}).get("acSubmissionNum") or []
        for sub in ac_subs:
            diff = sub.get("difficulty")
            count = sub.get("count", 0)
            if diff in ["Easy", "Medium", "Hard"]:
                results[diff] = count
            elif diff == "All":
                results["Total"] = count
        return results
    return results

async def get_submission_timeline(handle: str) -> Dict[str, Any]:
    """
    Fetches user active years, total active days, and daily submission counts calendar JSON.
    """
    handle = handle.strip()
    if not handle:
        return {"active_years": [], "total_active_days": 0, "calendar": {}}

    query = """
    query getUserTimeline($username: String!) {
        matchedUser(username: $username) {
            userCalendar {
                activeYears
                totalActiveDays
                submissionCalendar
            }
        }
    }
    """
    data = await _post_graphql(query, {"username": handle})
    if data:
        user = data.get("data", {}).get("matchedUser") or {}
        calendar_data = user.get("userCalendar") or {}
        
        # LeetCode returns submissionCalendar as a serialized JSON string: {"1612137600": 2, ...}
        # which maps Unix timestamp to submissions count.
        raw_calendar = calendar_data.get("submissionCalendar") or "{}"
        try:
            parsed_calendar = json.loads(raw_calendar)
        except Exception:
            parsed_calendar = {}
            
        return {
            "active_years": calendar_data.get("activeYears") or [],
            "total_active_days": calendar_data.get("totalActiveDays") or 0,
            "calendar": parsed_calendar
        }
    return {"active_years": [], "total_active_days": 0, "calendar": {}}

async def get_contest_history(handle: str) -> Dict[str, Any]:
    """
    Fetches contest ratings and rankings details.
    """
    handle = handle.strip()
    if not handle:
        return {"contests_count": 0, "rating": 0.0, "global_ranking": 0, "top_percentage": 0.0, "history": []}

    query = """
    query getContestInfo($username: String!) {
        userContestRanking(username: $username) {
            attendedContestsCount
            rating
            globalRanking
            topPercentage
        }
        userContestRankingHistory(username: $username) {
            attended
            rating
            ranking
            contest {
                title
                startTime
            }
        }
    }
    """
    data = await _post_graphql(query, {"username": handle})
    if data:
        resp_data = data.get("data") or {}
        ranking = resp_data.get("userContestRanking") or {}
        raw_history = resp_data.get("userContestRankingHistory") or []
        
        # Clean history to only include attended contests
        history = []
        for h in raw_history:
            if h.get("attended"):
                history.append({
                    "contest_name": h.get("contest", {}).get("title"),
                    "start_time": h.get("contest", {}).get("startTime"),
                    "rating": h.get("rating"),
                    "ranking": h.get("ranking")
                })
        
        # Sort history by start time
        history.sort(key=lambda x: x.get("start_time", 0))
        
        return {
            "contests_count": ranking.get("attendedContestsCount", 0),
            "rating": round(ranking.get("rating", 0.0), 2),
            "global_ranking": ranking.get("globalRanking", 0),
            "top_percentage": ranking.get("topPercentage", 0.0),
            "history": history
        }
    return {"contests_count": 0, "rating": 0.0, "global_ranking": 0, "top_percentage": 0.0, "history": []}

async def get_topic_breakdown(handle: str) -> List[Dict[str, Any]]:
    """
    Fetches topic category tags breakdown (e.g. Fundamental, Medium, Advanced problem topic tags solved).
    """
    handle = handle.strip()
    if not handle:
        return []

    query = """
    query getTopicBreakdown($username: String!) {
        matchedUser(username: $username) {
            tagProblemCounts {
                fundamental {
                    tagName
                    problemsSolved
                }
                medium {
                    tagName
                    problemsSolved
                }
                advanced {
                    tagName
                    problemsSolved
                }
            }
        }
    }
    """
    data = await _post_graphql(query, {"username": handle})
    breakdown = []
    if data:
        user = data.get("data", {}).get("matchedUser") or {}
        tags = user.get("tagProblemCounts") or {}
        
        # Flatten fundamental, medium, and advanced categories
        for tier in ["fundamental", "medium", "advanced"]:
            items = tags.get(tier) or []
            for item in items:
                breakdown.append({
                    "tag_name": item.get("tagName"),
                    "problems_solved": item.get("problemsSolved", 0),
                    "tier": tier
                })
        
        # Sort by problems solved
        breakdown.sort(key=lambda x: x.get("problems_solved", 0), reverse=True)
    return breakdown
