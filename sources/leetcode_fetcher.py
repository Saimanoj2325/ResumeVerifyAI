import requests


def fetch_leetcode_content(username):
    """Fetch LeetCode stats via GraphQL API."""
    chunks = []
    if not username or not username.strip():
        return chunks

    username = username.strip()
    url = "https://leetcode.com/graphql"
    headers = {
        "Content-Type": "application/json",
        "Referer": "https://leetcode.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }

    # Fetch user stats
    query = """
    query getUserProfile($username: String!) {
        matchedUser(username: $username) {
            submitStats {
                acSubmissionNum {
                    difficulty
                    count
                }
            }
            profile {
                ranking
                reputation
                starRating
            }
        }
    }
    """

    try:
        resp = requests.post(
            url,
            json={"query": query, "variables": {"username": username}},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        user = data.get("data", {}).get("matchedUser")
        if not user:
            return []

        # Parse submission stats
        stats = user.get("submitStats", {}).get("acSubmissionNum", [])
        profile = user.get("profile", {})
        ranking = profile.get("ranking", "N/A")

        stat_lines = [f"LeetCode Profile: {username}", f"Ranking: {ranking}"]
        for s in stats:
            diff = s.get("difficulty", "")
            count = s.get("count", 0)
            stat_lines.append(f"{diff}: {count} solved")

        content = "\n".join(stat_lines)
        chunks.append({"source": "leetcode", "content": content})

    except Exception:
        pass

    # Fetch recent accepted submissions
    recent_query = """
    query getRecentSubmissions($username: String!, $limit: Int!) {
        recentAcSubmissionList(username: $username, limit: $limit) {
            title
            titleSlug
            timestamp
        }
    }
    """

    try:
        resp = requests.post(
            url,
            json={"query": recent_query, "variables": {"username": username, "limit": 15}},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        submissions = data.get("data", {}).get("recentAcSubmissionList", [])
        if submissions:
            sub_lines = ["Recent Accepted Submissions:"]
            for sub in submissions:
                title = sub.get("title", "Unknown")
                sub_lines.append(f"  - {title}")
            content = "\n".join(sub_lines)
            chunks.append({"source": "leetcode", "content": content})

    except Exception:
        pass

    return chunks
