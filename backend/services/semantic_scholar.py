import logging
import os
import time
import requests

logger = logging.getLogger("apps")

SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1"


class SemanticScholarEngine:
    """Semantic Scholar API with strict rate limiting for free tier.

    A free API key (``SEMANTIC_SCHOLAR_API_KEY`` from
    semanticscholar.org/dashboard) is sent as ``x-api-key``: unauthenticated
    requests share one global IP pool, so a key lifts the org out of the
    crowd. The key is read at CALL time — tests and deploys can set it after
    construction.
    """

    def __init__(self):
        self.base_url = SEMANTIC_SCHOLAR_API
        self.last_request_time = 0
        self.min_interval = 1.0  # free tier: 1 req/sec
        self.max_retries = 3
        self.consecutive_failures = 0
        self.disabled = False
        self.disabled_at = 0
        self.circuit_breaker_reset_seconds = 300  # Reset after 5 minutes

    @staticmethod
    def _headers() -> dict:
        key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "").strip()
        return {"x-api-key": key} if key else {}

    def _wait_for_rate_limit(self):
        """Enforce minimum interval between requests."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()

    def search(self, query: str, limit: int = 3) -> list:
        """Search Semantic Scholar with strict rate limiting."""
        if self.disabled:
            if time.time() - self.disabled_at > self.circuit_breaker_reset_seconds:
                self.disabled = False
                self.consecutive_failures = 0
                logger.info("Semantic Scholar circuit breaker reset")
            else:
                return []

        for attempt in range(self.max_retries):
            try:
                self._wait_for_rate_limit()
                url = f"{self.base_url}/paper/search"
                params = {
                    "query": query[:150],
                    "limit": min(limit, 3),
                    "fields": "title,abstract,url,year,authors,citationCount",
                }
                response = requests.get(
                    url, params=params, timeout=8, headers=self._headers()
                )

                if response.status_code == 429:
                    wait_time = 5 * (attempt + 1)  # 5s, 10s, 15s
                    logger.warning(f"Semantic Scholar 429, waiting {wait_time}s")
                    time.sleep(wait_time)
                    continue

                if response.status_code != 200:
                    logger.warning(f"Semantic Scholar HTTP {response.status_code}")
                    return []

                data = response.json()
                self.consecutive_failures = 0  # reset on success

                papers = data.get("data") if isinstance(data, dict) else None
                if not isinstance(papers, list):
                    return []

                results = []
                for paper in papers:
                    if not isinstance(paper, dict):
                        continue
                    abstract = paper.get("abstract") or ""
                    if not isinstance(abstract, str):
                        abstract = str(abstract)
                    title = paper.get("title")
                    if not isinstance(title, str):
                        title = str(title) if title is not None else ""
                    raw_authors = paper.get("authors")
                    author_names = []
                    if isinstance(raw_authors, list):
                        for a in raw_authors[:3]:
                            if isinstance(a, dict):
                                name = a.get("name", "")
                                author_names.append(
                                    name if isinstance(name, str) else str(name)
                                )
                    citations = paper.get("citationCount")
                    results.append(
                        {
                            "url": str(paper.get("url") or ""),
                            "title": title,
                            "source_snippet": abstract[:500],
                            "year": paper.get("year"),
                            "authors": author_names,
                            "citation_count": citations
                            if isinstance(citations, int)
                            else 0,
                        }
                    )
                return results

            except requests.exceptions.RequestException as e:
                logger.error(f"Semantic Scholar failed: {e}")
                # Fall through to the shared tail: the old `return []` here
                # skipped the failure counter, so the circuit breaker NEVER
                # tripped on network outages and every scan kept hammering a
                # dead endpoint.
                break
            except Exception as e:
                logger.error(f"Semantic Scholar error: {e}")
                return []

        # All retries exhausted
        self.consecutive_failures += 1
        if self.consecutive_failures >= 3:
            self.disabled = True
            self.disabled_at = time.time()
            logger.warning("Semantic Scholar: disabled after 3 consecutive failures (circuit breaker)")
        return []

    def get_paper(self, paper_id: str) -> dict:
        try:
            url = f"{self.base_url}/paper/{paper_id}"
            params = {"fields": "title,abstract,url,year,authors,citationCount"}
            response = requests.get(
                url, params=params, timeout=10, headers=self._headers()
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Semantic Scholar paper fetch failed: {e}")
            return {}

    def search_by_title(self, title: str) -> list:
        try:
            url = f"{self.base_url}/paper/search"
            params = {"query": title, "limit": 3, "fields": "title,abstract,url,year"}
            response = requests.get(
                url, params=params, timeout=10, headers=self._headers()
            )
            response.raise_for_status()
            return response.json().get("data", [])
        except Exception as e:
            logger.error(f"Semantic Scholar title search failed: {e}")
            return []
