from __future__ import annotations

from earnings_tone_intelligence.config import get_settings
from earnings_tone_intelligence.services.collectors.base import BaseCollector


class RedditCollector(BaseCollector):
    def __init__(self) -> None:
        super().__init__()
        settings = get_settings()
        self.client.headers["User-Agent"] = settings.reddit_user_agent

    def fetch_mentions(self, ticker: str, limit: int = 15) -> list[dict[str, object]]:
        subreddits = ["stocks", "investing", "wallstreetbets"]
        ticker_upper = ticker.upper()
        collected: list[dict[str, object]] = []
        for subreddit in subreddits:
            url = f"https://www.reddit.com/r/{subreddit}/new.json?limit={limit}"
            try:
                data = self.fetch_json(url)
            except Exception:
                continue
            posts = data.get("data", {}).get("children", [])
            for post in posts:
                payload = post.get("data", {})
                title = payload.get("title", "")
                body = payload.get("selftext", "")
                if ticker_upper not in title.upper() and ticker_upper not in body.upper():
                    continue
                permalink = payload.get("permalink", "")
                link = f"https://www.reddit.com{permalink}" if permalink else url
                collected.append(
                    {
                        "source_type": "reddit_post",
                        "event_type": "retail_sentiment",
                        "title": title,
                        "canonical_url": link,
                        "source_priority": 40,
                        "published_at": self.parse_datetime(payload.get("created_utc")),
                        "speaker_map": {"speaker": payload.get("author")},
                        "raw_text": f"{title}. {body}"[:25000],
                        "metadata_json": {"subreddit": subreddit, "score": payload.get("score", 0)},
                        "url_hash": self.hash_url(link),
                    }
                )
        return collected

