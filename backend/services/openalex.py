import logging
import requests

logger = logging.getLogger("apps")

OPENALEX_API = "https://api.openalex.org"


class OpenAlexService:
    """OpenAlex API for academic paper search (free, no API key needed)."""

    def search(self, query: str, limit: int = 10) -> list:
        """Search OpenAlex for academic papers."""
        try:
            url = f"{OPENALEX_API}/works"
            params = {
                "search": query[:200],
                "per_page": limit,
                "mailto": "admin@academiaai.com",
            }
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            results = []
            for work in data.get("results", []):
                authorships = work.get("authorships", [])
                authors = [
                    a.get("author", {}).get("display_name", "")
                    for a in authorships[:5]
                ]

                results.append({
                    "id": work.get("id", ""),
                    "title": work.get("title", ""),
                    "abstract": self._reconstruct_abstract(
                        work.get("abstract_inverted_index", {})
                    ),
                    "authors": [a for a in authors if a],
                    "year": work.get("publication_year"),
                    "journal": work.get("primary_location", {}).get("source", {}).get("display_name", "") if work.get("primary_location", {}).get("source") else "",
                    "doi": work.get("doi", ""),
                    "url": work.get("doi", work.get("id", "")),
                    "citation_count": work.get("cited_by_count", 0),
                    "type": work.get("type", ""),
                })
            return results

        except requests.exceptions.RequestException as e:
            logger.error(f"OpenAlex search failed: {e}")
            return []
        except Exception as e:
            logger.error(f"OpenAlex error: {e}")
            return []

    def get_work(self, work_id: str) -> dict:
        """Get a specific work by OpenAlex ID."""
        try:
            url = f"{OPENALEX_API}/works/{work_id}"
            params = {"mailto": "admin@academiaai.com"}
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"OpenAlex work fetch failed: {e}")
            return {}

    def _reconstruct_abstract(self, inverted_index: dict) -> str:
        """Reconstruct abstract from OpenAlex inverted index format."""
        if not inverted_index:
            return ""

        word_positions = []
        for word, positions in inverted_index.items():
            for pos in positions:
                word_positions.append((pos, word))

        word_positions.sort(key=lambda x: x[0])
        return " ".join(w for _, w in word_positions)
