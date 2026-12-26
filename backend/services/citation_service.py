import os
import re
import json
import logging
import requests

from services import citation_formatter
from services.groq_service import _call_groq

logger = logging.getLogger("apps")


class CrossRefEngine:
    """CrossRef API for academic paper search."""

    def __init__(self):
        self.base_url = "https://api.crossref.org/works"
        self.email = os.environ.get("CROSSREF_EMAIL", "")
        self.enabled = True  # CrossRef is free, no key needed

    def search(self, query: str, limit: int = 5) -> list:
        if not self.enabled:
            return []
        try:
            params = {
                "query": query[:200],
                "rows": min(limit, 5),
                "select": "DOI,title,author,abstract,published-print,container-title",
            }
            if self.email:
                params["mailto"] = self.email

            response = requests.get(self.base_url, params=params, timeout=10)
            if response.status_code != 200:
                return []

            data = response.json()
            results = []
            for item in data.get("message", {}).get("items", []):
                title_list = item.get("title", [])
                title = title_list[0] if title_list else ""
                abstract = item.get("abstract", "")
                # Clean HTML from abstract
                abstract = re.sub(r"<[^>]+>", "", abstract) if abstract else ""

                authors = []
                for author in item.get("author", []):
                    name = f"{author.get('given', '')} {author.get('family', '')}".strip()
                    if name:
                        authors.append(name)

                container = item.get("container-title", [])
                journal = container[0] if container else ""

                published = item.get("published-print", {}).get("date-parts", [[""]])
                year = str(published[0][0]) if published and published[0] else ""

                results.append({
                    "url": f"https://doi.org/{item.get('DOI', '')}",
                    "title": title,
                    "source_snippet": abstract[:500],
                    "year": year,
                    "authors": authors[:3],
                    "journal": journal,
                    "doi": item.get("DOI", ""),
                })
            return results

        except Exception as e:
            logger.warning(f"CrossRef search failed: {e}")
            return []


class OpenAlexEngine:
    """OpenAlex API for academic paper search."""

    def __init__(self):
        self.base_url = "https://api.openalex.org/works"
        self.email = os.environ.get("OPENALEX_EMAIL", "")
        self.enabled = True  # OpenAlex is free, no key needed

    def search(self, query: str, limit: int = 5) -> list:
        if not self.enabled:
            return []
        try:
            params = {
                "search": query[:200],
                "per_page": min(limit, 5),
                "select": "id,title,authorships,abstract_inverted_index,publication_year,primary_location",
            }
            if self.email:
                params["mailto"] = self.email

            response = requests.get(self.base_url, params=params, timeout=10)
            if response.status_code != 200:
                return []

            data = response.json()
            results = []
            for work in data.get("results", []):
                title = work.get("title", "")
                year = work.get("publication_year", "")

                # Reconstruct abstract from inverted index
                abstract = ""
                inv_index = work.get("abstract_inverted_index")
                if inv_index:
                    word_positions = []
                    for word, positions in inv_index.items():
                        for pos in positions:
                            word_positions.append((pos, word))
                    word_positions.sort()
                    abstract = " ".join(w for _, w in word_positions)[:500]

                authors = []
                for authorship in work.get("authorships", [])[:3]:
                    name = authorship.get("author", {}).get("display_name", "")
                    if name:
                        authors.append(name)

                location = work.get("primary_location", {}) or {}
                source = location.get("source", {}) or {}
                journal = source.get("display_name", "")

                url = work.get("id", "")

                results.append({
                    "url": url,
                    "title": title,
                    "source_snippet": abstract,
                    "year": str(year) if year else "",
                    "authors": authors,
                    "journal": journal,
                })
            return results

        except Exception as e:
            logger.warning(f"OpenAlex search failed: {e}")
            return []


class CitationService:
    """Citation generation and management service.

    Formatting is deterministic by default (real CSL styles via citeproc,
    or the built-in engine as fallback) — zero network, zero LLM quota,
    byte-identical output for identical input. The LLM path only runs when
    ``CITATION_ENGINE=llm``, and even then degrades to the local engines
    instead of failing the request.
    """

    def generate_citation(self, source: dict, style: str = "apa") -> dict:
        """Generate a formatted citation from source metadata.

        Returns ``{"success": bool, "citation": str, "engine": str}``.
        """
        if citation_formatter.engine() == "llm":
            result = self._llm_citation(source, style)
            if result.get("success"):
                return result
            # LLM failed → deterministic engines rather than a dead request.
        return citation_formatter.format_citation(source, style)

    def _llm_citation(self, source: dict, style: str) -> dict:
        if not isinstance(source, dict):
            return {
                "success": False,
                "error": "source must be an object",
                "citation": "",
            }
        system_prompt = (
            f"Generate a citation in {style.upper()} format from the following source metadata. "
            "Return ONLY the formatted citation string, nothing else."
        )
        user_prompt = f"Source metadata:\n{json.dumps(source, indent=2, default=str)}"
        result = _call_groq(system_prompt, user_prompt, temperature=0.2, max_tokens=500)
        if not result.get("success"):
            return {
                "success": False,
                "error": result.get("error", "Citation generation failed"),
                "citation": "",
            }
        cleaned = self._strip_wrapping(result.get("content", ""))
        if not cleaned:
            return {
                "success": False,
                "error": "Empty citation returned by model",
                "citation": "",
            }
        return {"success": True, "citation": cleaned, "engine": "llm"}

    @staticmethod
    def _strip_wrapping(content: str) -> str:
        """Strip markdown fences / wrapping quotes the model sometimes adds.

        (A previous version sliced content by 8 chars on an empty-string
        match, which silently chopped the first 8 chars of EVERY citation.)
        """
        cleaned = (content or "").strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").strip()
            if cleaned.lower().startswith(("text", "bibtex", "apa", "mla", "chicago", "ieee")):
                cleaned = cleaned.split("\n", 1)[-1] if "\n" in cleaned else cleaned
        return cleaned.strip().strip('"').strip("'").strip()

    def generate_bibliography(self, sources: list, style: str = "apa") -> dict:
        """Generate a full bibliography from multiple sources.

        With ``CITATION_ENGINE=llm`` this is ONE batched LLM call for the
        whole list (the old code made N sequential calls, one per source —
        N× the quota and N× the latency). Any batch failure falls back to
        the deterministic engines, so callers always get a complete list
        with visible failure markers instead of a half-missing bibliography.
        """
        if citation_formatter.engine() == "llm":
            batch = self._llm_bibliography(sources, style)
            if batch is not None:
                citations = sorted(
                    batch, key=lambda x: x.split(",")[0] if "," in x else x
                )
                return {
                    "success": True,
                    "citations": citations,
                    "failed": [],
                    "style": style,
                    "count": len(citations),
                }
        return citation_formatter.format_bibliography(sources, style)

    def _llm_bibliography(self, sources: list, style: str):
        """Batch-format every source in ONE call; None → fall back local."""
        if not isinstance(sources, list) or not sources:
            return None
        if not all(isinstance(s, dict) for s in sources):
            return None
        system_prompt = (
            f"Format each object in the JSON array as a {style.upper()} reference. "
            "Return ONLY a JSON array of strings with exactly one entry per input "
            "object, in the same order. No markdown fences, no commentary."
        )
        result = _call_groq(
            system_prompt,
            json.dumps(sources, default=str),
            temperature=0.1,
            max_tokens=min(4096, 400 * len(sources) + 400),
        )
        if not result.get("success"):
            return None
        content = result.get("content", "")
        try:
            start = content.index("[")
            end = content.rindex("]") + 1
            parsed = json.loads(content[start:end])
        except (ValueError, json.JSONDecodeError):
            return None
        if not isinstance(parsed, list) or len(parsed) != len(sources):
            return None
        entries = []
        for item in parsed:
            text = item.strip() if isinstance(item, str) else ""
            if not text:
                return None
            entries.append(text)
        return entries

    def format_in_text_citation(self, source: dict, style: str = "apa", number: int | None = None) -> str:
        """Generate an in-text citation.

        IEEE is numeric, so pass ``number`` when the reference position is known.
        Without one we fall back to a meaningful author-year form rather than
        emitting a literal placeholder.
        """
        authors = source.get("authors", [])
        year = source.get("year", "n.d.")

        if style == "apa":
            if len(authors) == 0:
                return f"({year})"
            elif len(authors) == 1:
                return f"({authors[0].split()[-1]}, {year})"
            elif len(authors) == 2:
                return f"({authors[0].split()[-1]} & {authors[1].split()[-1]}, {year})"
            else:
                return f"({authors[0].split()[-1]} et al., {year})"
        elif style == "mla":
            if len(authors) == 0:
                return ""
            elif len(authors) == 1:
                return f"({authors[0].split()[-1]})"
            else:
                return f"({authors[0].split()[-1]} et al.)"
        elif style == "ieee":
            if number is not None:
                return f"[{number}]"
            surname = authors[0].split()[-1] if authors else "Author"
            return f"[{surname}, {year}]"
        elif style == "chicago":
            if authors:
                return f"({authors[0].split()[-1]} {year})"
            return f"({year})"
        else:
            if authors:
                return f"({authors[0].split()[-1]}, {year})"
            return f"({year})"
