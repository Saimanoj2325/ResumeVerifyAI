import requests
from bs4 import BeautifulSoup


def scrape_urls(urls):
    """Scrape text content from a list of URLs."""
    chunks = []
    if not urls:
        return chunks

    for url in urls:
        url = url.strip()
        if not url:
            continue
        try:
            resp = requests.get(
                url,
                timeout=15,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                },
            )
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")

            # Remove script, style, nav, footer elements
            for tag in soup.find_all(["script", "style", "nav", "footer", "header", "noscript"]):
                tag.decompose()

            text = soup.get_text(separator="\n", strip=True)

            # Clean up whitespace
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            clean_text = "\n".join(lines)[:2000]

            if clean_text:
                chunks.append(
                    {"source": "portfolio", "url": url, "content": clean_text}
                )
        except Exception:
            continue

    return chunks
