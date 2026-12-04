import os
import logging
import requests

logger = logging.getLogger("apps")

GOOGLE_API_KEY = os.environ.get("GOOGLE_SEARCH_API_KEY", "")
GOOGLE_CX = os.environ.get("GOOGLE_SEARCH_CX", "")
GOOGLE_API_URL = "https://www.googleapis.com/customsearch/v1"


class GoogleSearchEngine:
    """Google Custom Search API integration for plagiarism detection."""

    def __init__(self):
        self.api_key = GOOGLE_API_KEY
        self.cx = GOOGLE_CX
        self.enabled = bool(self.api_key and self.cx)

    def search(self, query: str, num_results: int = 5) -> list:
        """Search Google for the given query."""
        if not self.enabled:
            logger.warning("Google Search API not configured")
            return []

        try:
            params = {
                "key": self.api_key,
                "cx": self.cx,
                "q": query[:200],
                "num": min(num_results, 10),
            }
            response = requests.get(GOOGLE_API_URL, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            results = []
            for item in data.get("items", []):
                results.append(
                    {
                        "url": item.get("link", ""),
                        "title": item.get("title", ""),
                        "snippet": item.get("snippet", ""),
                    }
                )
            return results

        except requests.exceptions.RequestException as e:
            logger.error(f"Google Search failed: {e}")
            return []
        except Exception as e:
            logger.error(f"Google Search error: {e}")
            return []
