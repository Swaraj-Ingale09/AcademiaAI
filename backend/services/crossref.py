import logging
import requests

logger = logging.getLogger("apps")

CROSSREF_API = "https://api.crossref.org"


class CrossRefService:
    """CrossRef API for citation metadata and verification."""

    def lookup_doi(self, doi: str) -> dict:
        """Fetch citation metadata from CrossRef by DOI."""
        try:
            url = f"{CROSSREF_API}/works/{doi}"
            headers = {"User-Agent": "AcademiaAI/1.0 (mailto:admin@academiaai.com)"}
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json().get("message", {})

            authors = []
            for author in data.get("author", []):
                name = f"{author.get('given', '')} {author.get('family', '')}".strip()
                if name:
                    authors.append(name)

            return {
                "doi": doi,
                "title": data.get("title", [""])[0] if data.get("title") else "",
                "authors": authors,
                "year": self._extract_year(data),
                "journal": data.get("container-title", [""])[0] if data.get("container-title") else "",
                "volume": data.get("volume", ""),
                "issue": data.get("issue", ""),
                "pages": data.get("page", ""),
                "publisher": data.get("publisher", ""),
                "url": f"https://doi.org/{doi}",
                "type": data.get("type", ""),
                "verified": True,
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"CrossRef lookup failed for {doi}: {e}")
            return {"doi": doi, "verified": False, "error": str(e)}
        except Exception as e:
            logger.error(f"CrossRef error: {e}")
            return {"doi": doi, "verified": False, "error": str(e)}

    def search(self, query: str, rows: int = 5) -> list:
        """Search CrossRef for papers."""
        try:
            url = f"{CROSSREF_API}/works"
            params = {"query": query, "rows": rows, "sort": "relevance"}
            headers = {"User-Agent": "AcademiaAI/1.0 (mailto:admin@academiaai.com)"}
            response = requests.get(url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            items = response.json().get("message", {}).get("items", [])

            results = []
            for item in items:
                authors = [
                    f"{a.get('given', '')} {a.get('family', '')}".strip()
                    for a in item.get("author", [])[:5]
                ]
                results.append({
                    "doi": item.get("DOI", ""),
                    "title": item.get("title", [""])[0] if item.get("title") else "",
                    "authors": authors,
                    "year": self._extract_year(item),
                    "journal": item.get("container-title", [""])[0] if item.get("container-title") else "",
                    "url": f"https://doi.org/{item.get('DOI', '')}",
                })
            return results
        except Exception as e:
            logger.error(f"CrossRef search failed: {e}")
            return []

    def verify_citation(self, citation: dict) -> dict:
        """Verify a citation against CrossRef database."""
        doi = citation.get("doi", "")
        if doi:
            result = self.lookup_doi(doi)
            if result.get("verified"):
                mismatches = []
                if citation.get("title", "").lower() != result.get("title", "").lower():
                    mismatches.append("title")
                if str(citation.get("year", "")) != str(result.get("year", "")):
                    mismatches.append("year")
                return {
                    "verified": True,
                    "mismatches": mismatches,
                    "crossref_data": result,
                }
        return {"verified": False, "mismatches": [], "error": "DOI not found"}

    def _extract_year(self, data: dict) -> str:
        """Extract publication year from CrossRef data."""
        date_parts = data.get("published-print", {}).get("date-parts", [[]])
        if date_parts and date_parts[0]:
            return str(date_parts[0][0])
        date_parts = data.get("created", {}).get("date-parts", [[]])
        if date_parts and date_parts[0]:
            return str(date_parts[0][0])
        return ""
