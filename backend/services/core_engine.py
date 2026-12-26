"""CORE.ac.uk open-access search engine for the plagiarism scanner.

CORE aggregates ~300M open-access papers and its API is free — but it
REQUIRES a key (https://core.ac.uk/dashboard/api-credentials, issued
instantly for free accounts). Without ``CORE_API_KEY`` the engine reports
``enabled = False`` and the scanner never fires anonymous requests that
would 401 on every call.

The result dict shape matches the other engines exactly
(``url / title / source_snippet / year / authors / citation_count``) so the
plagiarism engine's similarity scoring and caching work unchanged.
"""

import logging
import os
import time
import requests

logger = logging.getLogger("apps")

CORE_API_URL = "https://api.core.ac.uk/v3/search/works"


class CoreEngine:
    """CORE.ac.uk v3 search works — Bearer-auth, same interface as peers."""

    def __init__(self):
        self.base_url = CORE_API_URL
        self.min_interval = 0.5  # comfortable for CORE's free tier
        self.last_request_time = 0
        self.max_retries = 2

    # Key read at CALL time so tests/deploys can set it after construction.
    @property
    def api_key(self) -> str:
        return os.environ.get("CORE_API_KEY", "").strip()

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def _wait_for_rate_limit(self):
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()

    @staticmethod
    def _parse_results(data, limit: int) -> list:
        """Map CORE's payload onto the shared result shape — total on junk."""
        items = data.get("results") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return []

        results = []
        for item in items[: min(limit, 3)]:
            if not isinstance(item, dict):
                continue

            title = item.get("title")
            if not isinstance(title, str):
                title = str(title) if title is not None else ""
            if not title.strip():
                continue  # a citation match with no title is worthless

            abstract = (
                item.get("abstract")
                or item.get("abstractText")
                or item.get("description")
                or ""
            )
            if not isinstance(abstract, str):
                abstract = str(abstract)

            authors = item.get("authors")
            if isinstance(authors, list):
                author_names = [
                    a.get("name", "") if isinstance(a, dict) else str(a)
                    for a in authors[:3]
                ]
            elif isinstance(authors, str) and authors.strip():
                author_names = [authors]
            else:
                author_names = []

            year = item.get("yearPublished") or item.get("year")
            if not isinstance(year, int):
                year = None

            citations = item.get("citationCount")
            url = (
                item.get("downloadUrl")
                or item.get("url")
                or item.get("landingPageUrl")
                or ""
            )
            if not isinstance(url, str):
                url = ""

            results.append(
                {
                    "url": url,
                    "title": title.strip(),
                    "source_snippet": abstract[:500],
                    "year": year,
                    "authors": author_names,
                    "citation_count": citations if isinstance(citations, int) else 0,
                }
            )
        return results

    def search(self, query: str, limit: int = 3) -> list:
        if not self.enabled:
            return []

        headers = {"Authorization": f"Bearer {self.api_key}"}

        for attempt in range(self.max_retries):
            try:
                self._wait_for_rate_limit()
                response = requests.get(
                    self.base_url,
                    params={"q": query[:200], "limit": min(limit, 3)},
                    headers=headers,
                    timeout=8,
                )

                if response.status_code == 429:
                    wait_time = 2 * (attempt + 1)
                    logger.warning(f"CORE.ac.uk 429, waiting {wait_time}s")
                    time.sleep(wait_time)
                    continue

                if response.status_code in (401, 403):
                    logger.warning(
                        "CORE.ac.uk rejected the API key — engine idle until key rotates"
                    )
                    return []

                if response.status_code != 200:
                    logger.warning(f"CORE.ac.uk HTTP {response.status_code}")
                    return []

                try:
                    data = response.json()
                except ValueError:
                    logger.warning("CORE.ac.uk returned malformed JSON")
                    return []
                return self._parse_results(data, limit)

            except requests.exceptions.RequestException as e:
                logger.error(f"CORE.ac.uk search failed: {e}")
                return []
            except Exception as e:  # noqa: BLE001 — one bad item must not kill the scan
                logger.error(f"CORE.ac.uk error: {e}")
                return []

        return []  # 429s exhausted our retries
