"""Deterministic citation formatting engines.

Why this exists: the previous implementation asked an LLM for EVERY
citation — slow, non-deterministic, quota-hungry, and the model it used
(qwen-qwq-32b) was retired in July 2025, so citations silently broke.

Engines (``CITATION_ENGINE`` env var):
    internal  — pure-Python formatter (always available, offline, instant)
    citeproc  — real CSL styles via citeproc-py; APA/MLA/Chicago/Harvard/IEEE
                vendored in ``backend/vendor/csl`` (Vancouver has no CSL in
                the public styles repo → internal engine handles it)
    llm       — Groq (the old behaviour; costs quota, non-deterministic).
                Handled by citation_service — this module never calls Groq.
    auto      — citeproc where a style file exists, else internal
                (DEFAULT: never burns LLM quota, works with zero network)

Every function here is total: hostile input yields a clean
``{"success": False}`` dict or a best-effort string — never an exception.
"""

import logging
import os
import re
from pathlib import Path

logger = logging.getLogger("apps")

SUPPORTED_STYLES = ("apa", "mla", "chicago", "harvard", "ieee", "vancouver")
_ENGINES = ("auto", "internal", "citeproc", "llm")

CSL_DIR = Path(__file__).resolve().parent.parent / "vendor" / "csl"
STYLE_FILES = {
    "apa": "apa.csl",
    "mla": "modern-language-association.csl",
    "chicago": "chicago-author-date.csl",
    "harvard": "harvard-cite-them-right.csl",
    "ieee": "ieee.csl",
    # vancouver: not published in the CSL styles repo → internal engine
}


def engine() -> str:
    """Resolved citation engine (env ``CITATION_ENGINE``, default ``auto``)."""
    value = str(os.environ.get("CITATION_ENGINE", "auto")).strip().lower()
    return value if value in _ENGINES else "auto"


# ---------------------------------------------------------------------------
# Field helpers — every one of them total on hostile input
# ---------------------------------------------------------------------------


def _clean(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    value = re.sub(r"<[^>]+>", "", value)  # strip markup coming from APIs
    value = value.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", value).strip()


def _as_list(value) -> list:
    """Authors arrive as str or list-of-str; everything else is junk."""
    if isinstance(value, dict):
        return []
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            if not isinstance(item, str):
                continue  # ints/dicts/lists are never author names
            cleaned = _clean(item)
            if cleaned:
                out.append(cleaned)
        return out
    if isinstance(value, str):
        single = _clean(value)
        return [single] if single else []
    return []


def _year(value) -> str:
    match = re.search(r"\b(?:1[5-9]\d{2}|20\d{2}|21\d{2})\b", str(value or ""))
    return match.group(0) if match else ""


def _doi_url(source: dict) -> str:
    doi = _clean(source.get("doi"))
    if doi:
        doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.I)
        doi = re.sub(r"^doi:\s*", "", doi, flags=re.I)
        if doi:
            return f"https://doi.org/{doi}"
    return _clean(source.get("url"))


def _strip_dot(value: str) -> str:
    return value.rstrip(". ")


def _sentence(names: str) -> str:
    """Append the sentence period — unless initials already ended with one.

    Without this, ``Smith, J. A.`` + ``. (2020)`` renders as
    ``Smith, J. A.. (2020)`` (double period) in every style.
    """
    return names if names.endswith(".") else names + "."


def _split_name(raw: str) -> tuple:
    """``"John Smith" | "Smith, John" | "Smith"`` → ``(family, given)``."""
    raw = _clean(raw).strip('"').strip()
    if not raw:
        return "", ""
    raw = re.sub(r"^(?:dr|prof|mr|mrs|ms|phd)\.?\s+", "", raw, flags=re.I)
    if not raw:
        return "", ""
    if "," in raw:
        family, given = raw.split(",", 1)
        return family.strip(), given.strip()
    parts = raw.split()
    if len(parts) == 1:
        return parts[0], ""
    if parts[-1].rstrip(".").lower() in ("jr", "sr", "ii", "iii", "iv"):
        return " ".join(parts[-2:]).strip(), " ".join(parts[:-2])
    return parts[-1], " ".join(parts[:-1])


def _initials(given: str) -> str:
    tokens = re.split(r"[\s.\-]+", given)
    return " ".join(f"{t[0].upper()}." for t in tokens if t and t[0].isalpha())


def _join(parts: list, conj: str = "&") -> str:
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{parts[0]} {conj} {parts[1]}"
    return ", ".join(parts[:-1]) + f", {conj} {parts[-1]}"


# ---------------------------------------------------------------------------
# Per-style author lists (with the real-world et al. caps)
# ---------------------------------------------------------------------------


def _names_apa(authors: list) -> str:
    split = [_split_name(a) for a in authors]
    if len(split) > 20:  # APA 7: first 19, ellipsis, then the final author
        split = split[:19] + [("", "et al."), split[-1]]
    formatted = []
    for family, given in split:
        if family == "" and given == "et al.":
            formatted.append("et al.")
            continue
        ini = _initials(given)
        formatted.append(f"{family}, {ini}" if ini else family)
    if not formatted:
        return ""
    # APA serial comma: "A, B" / "A, B, & C" (note the comma before &)
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]}, & {formatted[1]}"
    return ", ".join(formatted[:-1]) + f", & {formatted[-1]}"


def _names_mla(authors: list) -> str:
    split = [_split_name(a) for a in authors]
    if len(split) > 3:
        family, given = split[0]
        head = f"{family}, {given}" if given else family
        return f"{head}, et al."
    formatted = [f"{f}, {g}" if g else f for f, g in split]
    return _join(formatted, "and")


def _names_chicago(authors: list) -> str:
    split = [_split_name(a) for a in authors]
    if len(split) > 7:
        family, given = split[0]
        head = f"{family}, {given}" if given else family
        return f"{head}, et al."
    formatted = []
    for index, (family, given) in enumerate(split):
        if index == 0:
            formatted.append(f"{family}, {given}" if given else family)
        else:
            formatted.append(f"{given} {family}".strip() if given else family)
    if not formatted:
        return ""
    # Chicago uses ", and" even for two authors: "Smith, J., and J. Doe."
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]}, and {formatted[1]}"
    return ", ".join(formatted[:-1]) + f", and {formatted[-1]}"


def _names_harvard(authors: list) -> str:
    split = [_split_name(a) for a in authors]
    if len(split) > 6:
        family, given = split[0]
        ini = _initials(given).replace(" ", "")
        head = f"{family}, {ini}" if ini else family
        return f"{head} et al."
    formatted = []
    for family, given in split:
        ini = _initials(given).replace(" ", "")
        formatted.append(f"{family}, {ini}" if ini else family)
    return _join(formatted, "and")


def _names_ieee(authors: list) -> str:
    split = [_split_name(a) for a in authors]
    over_cap = len(split) > 6
    split = split[:6]
    formatted = []
    for family, given in split:
        ini = _initials(given)
        formatted.append(f"{ini} {family}".strip() if ini else family)
    if over_cap:
        formatted.append("et al.")
    if not formatted:
        return ""
    if len(formatted) == 1:
        return formatted[0]
    if formatted[-1] == "et al.":
        return ", ".join(formatted[:-1]) + ", et al."
    return _join(formatted, "and")


def _names_vancouver(authors: list) -> str:
    split = [_split_name(a) for a in authors]
    over_cap = len(split) > 6
    split = split[:6]
    formatted = []
    for family, given in split:
        # Vancouver convention: initials WITHOUT periods ("Smith JA")
        ini = _initials(given).replace(" ", "").replace(".", "")
        formatted.append(f"{family} {ini}".strip() if ini else family)
    if over_cap:
        formatted.append("et al.")
    return ", ".join(formatted)


# ---------------------------------------------------------------------------
# Reference builders — one per style
# ---------------------------------------------------------------------------


def _reference_apa(src: dict) -> str:
    names = _names_apa(_as_list(src.get("authors"))) or "Anonymous"
    year = _year(src.get("year")) or "n.d."
    title = _strip_dot(_clean(src.get("title"))) or _strip_dot(_doi_url(src)) or "Untitled"
    ref = f"{_sentence(names)} ({year}). {title}."
    journal = _clean(src.get("journal"))
    if journal:
        volume, issue, pages = _clean(src.get("volume")), _clean(src.get("issue")), _clean(src.get("pages"))
        clause = journal
        if volume:
            clause += f", {volume}"
            if issue:
                clause += f"({issue})"
        elif issue:
            clause += f" ({issue})"
        if pages:
            clause += f", {pages}"
        ref += f" {clause}."
    link = _doi_url(src)
    if link:
        ref += f" {link}"
    return ref


def _reference_mla(src: dict) -> str:
    names = _names_mla(_as_list(src.get("authors"))) or "Anonymous"
    year = _year(src.get("year"))
    title = _strip_dot(_clean(src.get("title"))) or _strip_dot(_doi_url(src)) or "Untitled"
    ref = f'{_sentence(names)} "{title}."'
    journal = _clean(src.get("journal"))
    if journal:
        volume, issue, pages = _clean(src.get("volume")), _clean(src.get("issue")), _clean(src.get("pages"))
        clause = journal
        if volume:
            clause += f", vol. {volume}"
        if issue:
            clause += f", no. {issue}"
        if year:
            clause += f", {year}"
        if pages:
            clause += f", pp. {pages}"
        ref += f" {clause}."
    elif year:
        ref += f" {year}."
    link = _doi_url(src)
    if link:
        ref += f" {link}"
    return ref


def _reference_chicago(src: dict) -> str:
    names = _names_chicago(_as_list(src.get("authors"))) or "Anonymous"
    year = _year(src.get("year")) or "n.d."
    title = _strip_dot(_clean(src.get("title"))) or _strip_dot(_doi_url(src)) or "Untitled"
    ref = f'{_sentence(names)} {year}. "{title}."'
    journal = _clean(src.get("journal"))
    if journal:
        volume, issue, pages = _clean(src.get("volume")), _clean(src.get("issue")), _clean(src.get("pages"))
        clause = journal
        if volume:
            clause += f" {volume}"
        if issue:
            clause += f" ({issue})"
        if pages:
            clause += f": {pages}"
        ref += f" {clause}."
    link = _doi_url(src)
    if link:
        ref += f" {link}"
    return ref


def _reference_harvard(src: dict) -> str:
    names = _names_harvard(_as_list(src.get("authors"))) or "Anonymous"
    year = _year(src.get("year")) or "n.d."
    title = _strip_dot(_clean(src.get("title"))) or _strip_dot(_doi_url(src)) or "Untitled"
    ref = f"{names} ({year}) '{title}'"
    journal = _clean(src.get("journal"))
    if journal:
        volume, issue, pages = _clean(src.get("volume")), _clean(src.get("issue")), _clean(src.get("pages"))
        clause = journal
        if volume:
            clause += f", {volume}"
            if issue:
                clause += f"({issue})"
        if pages:
            clause += f", pp. {pages}"
        ref += f", {clause}."
    else:
        ref += "."
    link = _doi_url(src)
    if link:
        ref += f" {link}"
    return ref


def _reference_ieee(src: dict) -> str:
    names = _names_ieee(_as_list(src.get("authors"))) or "Anonymous"
    year = _year(src.get("year"))
    title = _strip_dot(_clean(src.get("title"))) or _strip_dot(_doi_url(src)) or "Untitled"
    ref = f'{names}, "{title},"'
    journal = _clean(src.get("journal"))
    if journal:
        volume, issue, pages = _clean(src.get("volume")), _clean(src.get("issue")), _clean(src.get("pages"))
        clause = journal
        if volume:
            clause += f", vol. {volume}"
        if issue:
            clause += f", no. {issue}"
        if pages:
            clause += f", pp. {pages}"
        if year:
            clause += f", {year}"
        ref += f" {clause}."
    elif year:
        ref += f" {year}."
    link = _doi_url(src)
    if link:
        ref += f" {link}"
    return ref


def _reference_vancouver(src: dict) -> str:
    names = _names_vancouver(_as_list(src.get("authors"))) or "Anonymous"
    year = _year(src.get("year"))
    title = _strip_dot(_clean(src.get("title"))) or _strip_dot(_doi_url(src)) or "Untitled"
    ref = f"{_sentence(names)} {title}."
    journal = _clean(src.get("journal"))
    if journal:
        volume, issue, pages = _clean(src.get("volume")), _clean(src.get("issue")), _clean(src.get("pages"))
        ref += f" {journal}."
        tail = year
        if volume:
            tail += f";{volume}"
            if issue:
                tail += f"({issue})"
        if pages:
            tail += f":{pages}"
        if tail:
            ref += f" {tail}."
    elif year:
        ref += f" {year}."
    link = _doi_url(src)
    if link:
        ref += f" {link}"
    return ref


_INTERNAL = {
    "apa": _reference_apa,
    "mla": _reference_mla,
    "chicago": _reference_chicago,
    "harvard": _reference_harvard,
    "ieee": _reference_ieee,
    "vancouver": _reference_vancouver,
}


# ---------------------------------------------------------------------------
# citeproc (CSL) engine
# ---------------------------------------------------------------------------


def _csl_item(source: dict, item_id: str = "item-0") -> dict:
    title = _clean(source.get("title"))
    journal = _clean(source.get("journal"))
    item = {
        "id": item_id,
        "type": "article-journal" if journal else "article",
        "title": title or "Untitled",
    }
    authors = []
    for raw in _as_list(source.get("authors")):
        family, given = _split_name(raw)
        if not family and not given:
            continue
        entry = {"family": family or given}
        if family and given:
            entry["given"] = given
        authors.append(entry)
    if authors:
        item["author"] = authors
    year = _year(source.get("year"))
    if year:
        item["issued"] = {"date-parts": [[int(year)]]}
    if journal:
        item["container-title"] = journal
    for field in ("volume", "issue", "pages"):
        value = _clean(source.get(field))
        if value:
            item["page" if field == "pages" else field] = value
    doi = _clean(source.get("doi"))
    if doi:
        doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.I)
        doi = re.sub(r"^doi:\s*", "", doi, flags=re.I)
    if doi:
        item["DOI"] = doi
        item["URL"] = f"https://doi.org/{doi}"
    elif _clean(source.get("url")):
        item["URL"] = _clean(source.get("url"))
    return item


def _citeproc_render(source: dict, style: str):
    """Render one reference with the real CSL style; None → use internal."""
    filename = STYLE_FILES.get(style)
    if not filename:
        return None
    path = CSL_DIR / filename
    if not path.exists():
        return None
    try:
        from citeproc import (
            Citation,
            CitationItem,
            CitationStylesBibliography,
            CitationStylesStyle,
        )
        from citeproc.source.json import CiteProcJSON
        import citeproc.formatter as citeproc_formatter

        cs = CitationStylesStyle(str(path), validate=False)
        bib = CitationStylesBibliography(
            cs, CiteProcJSON([_csl_item(source)]), citeproc_formatter.plain
        )
        citation = Citation([CitationItem("item-0")])
        bib.register(citation)
        try:
            bib.sort()
        except Exception:  # noqa: BLE001 — single item: sorting is a no-op
            pass
        entries = bib.bibliography()
        if not entries:
            return None
        text = str(entries[0])
        # IEEE CSL numbers bibliography entries ([1]) — meaningless for a
        # single generated citation; numbering is supplied in-text instead.
        if style == "ieee":
            text = re.sub(r"^\s*\[\d+\]\s*", "", text)
        text = _clean(text)
        return text or None
    except Exception as e:  # noqa: BLE001 — any CSL failure → internal engine
        logger.warning(f"citeproc render failed (style={style}): {e}")
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def format_citation(source: dict, style: str = "apa") -> dict:
    """Format one source deterministically.

    Returns ``{"success": True, "citation": str, "engine": str}`` or
    ``{"success": False, "error": str, "citation": ""}``.
    """
    if not isinstance(source, dict):
        return {
            "success": False,
            "error": "source must be an object",
            "citation": "",
        }

    style = str(style or "apa").strip().lower()
    if style not in SUPPORTED_STYLES:
        style = "apa"

    if not (_clean(source.get("title")) or _doi_url(source)):
        return {
            "success": False,
            "error": "a title or identifier (DOI/URL) is required",
            "citation": "",
        }

    resolved = engine()
    if resolved in ("auto", "citeproc"):
        try:
            rendered = _citeproc_render(source, style)
        except Exception as e:  # noqa: BLE001 — patched/crashing CSL → internal
            logger.warning(f"citeproc engine crashed (style={style}): {e}")
            rendered = None
        if rendered:
            return {"success": True, "citation": rendered, "engine": "citeproc"}

    try:
        ref = _INTERNAL[style](source)
    except Exception as e:  # noqa: BLE001 — must never raise into a view
        logger.warning(f"internal citation formatting failed: {e}")
        return {
            "success": False,
            "error": f"formatting failed: {str(e)[:200]}",
            "citation": "",
        }

    ref = re.sub(r"\s+", " ", ref).strip()
    if not ref:
        return {"success": False, "error": "empty citation", "citation": ""}
    return {"success": True, "citation": ref, "engine": "internal"}


def format_bibliography(sources, style: str = "apa") -> dict:
    """Format a full reference list; mirrors the legacy contract:
    ``success`` only when EVERY source formatted cleanly, with a visible
    placeholder for each failure (never a silently missing entry)."""
    citations = []
    failed = []
    for source in sources if isinstance(sources, list) else []:
        result = format_citation(source, style)
        if result["success"]:
            citations.append(result["citation"])
        else:
            title = ""
            if isinstance(source, dict):
                title = _clean(source.get("title"))
            title = title or "Unknown title"
            failed.append(title)
            citations.append(f"[Citation generation failed for: {title}]")

    citations.sort(key=lambda x: x.split(",")[0] if "," in x else x)
    return {
        "success": not failed,
        "citations": citations,
        "failed": failed,
        "style": style,
        "count": len(citations),
    }
