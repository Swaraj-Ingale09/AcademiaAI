import os
import re
import json
import logging
import requests

logger = logging.getLogger("apps")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "qwen-qwq-32b"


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
    """Citation generation and management service."""

    def generate_citation(self, source: dict, style: str = "apa") -> dict:
        """Generate a formatted citation from source metadata."""
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key:
            return {"success": False, "error": "GROQ_API_KEY not configured"}

        system_prompt = (
            f"Generate a citation in {style.upper()} format from the following source metadata. "
            "Return ONLY the formatted citation string, nothing else."
        )
        user_prompt = f"Source metadata:\n{json.dumps(source, indent=2)}"

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": GROQ_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 500,
        }

        try:
            response = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            if "" in content:
                content = content[content.index("") + 8:].strip()
            return {"success": True, "citation": content.strip()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def generate_bibliography(self, sources: list, style: str = "apa") -> dict:
        """Generate a full bibliography from multiple sources."""
        citations = []
        for source in sources:
            result = self.generate_citation(source, style)
            if result["success"]:
                citations.append(result["citation"])
            else:
                citations.append(f"[Citation generation failed for: {source.get('title', 'Unknown')}]")

        citations.sort(key=lambda x: x.split(",")[0] if "," in x else x)

        return {
            "success": True,
            "citations": citations,
            "style": style,
            "count": len(citations),
        }

    def format_in_text_citation(self, source: dict, style: str = "apa") -> str:
        """Generate an in-text citation."""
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
            return "[?]"
        elif style == "chicago":
            if authors:
                return f"({authors[0].split()[-1]} {year})"
            return f"({year})"
        else:
            if authors:
                return f"({authors[0].split()[-1]}, {year})"
            return f"({year})"
