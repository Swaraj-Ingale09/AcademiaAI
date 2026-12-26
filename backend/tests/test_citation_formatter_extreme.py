"""Extreme-condition tests for the citation formatting engines.

Production bugs these pin down (Dec 2026 AI audit):
  * Every citation went through qwen-qwq-32b — RETIRED 2025-07-14 — so
    citation generation 400'd on every call, and `generate_bibliography`
    made N SEQUENTIAL LLM calls (N× quota, N× latency).
  * There was no offline path: no key / no quota / no network = no citation.
  * Hostile metadata (None fields, dict authors, HTML journals, absurd
    author counts) reached string formatting unguarded.

Contracts locked here:
  1. Default engine is deterministic (auto → CSL/internal): zero network,
     zero LLM quota, identical input → identical output.
  2. All six styles (apa, mla, chicago, harvard, ieee, vancouver) render
     from real metadata with the correct style-specific shapes.
  3. Hostile metadata NEVER raises — worst case is a clean success:False.
  4. CITATION_ENGINE=llm uses ONE batched call for a whole bibliography
     and degrades to the local engines on ANY failure (incl. quota).
  5. The citation API endpoint returns 201 with a non-empty citation
     without touching Groq at all.
"""

import pytest
from unittest.mock import patch

from services import citation_formatter
from services.citation_service import CitationService
from services.citation_formatter import (
    engine,
    format_citation,
    format_bibliography,
)

FULL_SOURCE = {
    "title": "Deep learning for scholarly text analysis",
    "authors": ["John A. Smith", "Bob Jones"],
    "year": "2020",
    "journal": "Journal of AI Research",
    "volume": "12",
    "issue": "3",
    "pages": "45-67",
    "doi": "10.1000/xyz123",
    "url": "https://example.org/paper",
}

STYLES = ("apa", "mla", "chicago", "harvard", "ieee", "vancouver")


@pytest.fixture(autouse=True)
def default_engine(monkeypatch):
    """Every test starts from the shipped default: CITATION_ENGINE unset."""
    monkeypatch.delenv("CITATION_ENGINE", raising=False)


def _no_network(*args, **kwargs):
    raise AssertionError("formatting must never touch the network")


# ---------------------------------------------------------------------------
# 1. Engine resolution
# ---------------------------------------------------------------------------


class TestEngineResolution:
    def test_default_engine_is_auto(self):
        assert engine() == "auto"

    @pytest.mark.parametrize("value", ["internal", "citeproc", "llm", "AUTO"])
    def test_env_overrides_engine(self, monkeypatch, value):
        monkeypatch.setenv("CITATION_ENGINE", value)
        assert engine() == value.lower()

    @pytest.mark.parametrize("value", ["", "  ", "gpt", "LLM-ish", 123])
    def test_garbage_engine_falls_back_to_auto(self, monkeypatch, value):
        monkeypatch.setenv("CITATION_ENGINE", str(value))
        assert engine() == "auto"


# ---------------------------------------------------------------------------
# 2. Default (auto) path: citeproc CSL styles, fully offline
# ---------------------------------------------------------------------------


class TestAutoEngineOffline:
    @pytest.mark.parametrize("style", ["apa", "mla", "chicago", "harvard", "ieee"])
    def test_auto_uses_real_csl_styles_without_network(self, style):
        # citation_formatter imports no HTTP client at all — patch the
        # global one so ANY network attempt during formatting explodes.
        with patch("requests.get", _no_network), patch("requests.post", _no_network):
            result = format_citation(FULL_SOURCE, style)
        assert result["success"] is True, result
        assert result["engine"] == "citeproc"
        # (MLA's CSL title-cases, APA's does not — compare case-insensitively)
        assert "deep learning" in result["citation"].lower()
        assert "Smith" in result["citation"]

    def test_auto_vancouver_falls_back_to_internal_no_csl(self):
        """Vancouver has no CSL in the public styles repo → internal engine."""
        result = format_citation(FULL_SOURCE, "vancouver")
        assert result["success"] is True
        assert result["engine"] == "internal"
        assert "Smith JA" in result["citation"]
        assert "2020;12(3):45-67" in result["citation"]

    def test_ieee_csl_leading_number_stripped(self):
        """Single-item bibliographies from CSL always say [1] — numbering
        belongs to the document, not to each generated citation."""
        result = format_citation(FULL_SOURCE, "ieee")
        assert result["success"]
        assert not result["citation"].lstrip().startswith("[")

    def test_citeproc_crash_degrades_to_internal(self):
        with patch(
            "services.citation_formatter._citeproc_render",
            side_effect=RuntimeError("lxml exploded"),
        ):
            result = format_citation(FULL_SOURCE, "apa")
        assert result["success"] is True
        assert result["engine"] == "internal"
        assert "(2020)" in result["citation"]

    def test_missing_style_file_degrades_to_internal(self, tmp_path):
        with patch.object(
            citation_formatter, "CSL_DIR", tmp_path  # empty dir → no files
        ):
            result = format_citation(FULL_SOURCE, "apa")
        assert result["success"] is True
        assert result["engine"] == "internal"

    def test_deterministic_same_input_same_output(self):
        first = format_citation(FULL_SOURCE, "apa")
        second = format_citation(FULL_SOURCE, "apa")
        assert first == second


# ---------------------------------------------------------------------------
# 3. Internal engine: all six style shapes
# ---------------------------------------------------------------------------


class TestInternalEngineStyles:
    @pytest.fixture(autouse=True)
    def force_internal(self, monkeypatch):
        monkeypatch.setenv("CITATION_ENGINE", "internal")

    @pytest.mark.parametrize("style", STYLES)
    def test_every_style_renders(self, style):
        result = format_citation(FULL_SOURCE, style)
        assert result["success"] is True, result
        assert result["engine"] == "internal"
        assert len(result["citation"]) > 30
        assert result["citation"].count("https://doi.org/10.1000/xyz123") == 1

    def test_apa_shape(self):
        cite = format_citation(FULL_SOURCE, "apa")["citation"]
        assert cite.startswith("Smith, J. A., & Jones, B. (2020).")
        assert "Journal of AI Research, 12(3), 45-67" in cite

    def test_mla_shape(self):
        cite = format_citation(FULL_SOURCE, "mla")["citation"]
        assert '"Deep learning for scholarly text analysis."' in cite
        assert "vol. 12" in cite and "no. 3" in cite and "pp. 45-67" in cite

    def test_chicago_shape(self):
        cite = format_citation(FULL_SOURCE, "chicago")["citation"]
        assert "Smith, John A., and Bob Jones. 2020." in cite
        assert "Journal of AI Research 12 (3): 45-67" in cite

    def test_harvard_shape(self):
        cite = format_citation(FULL_SOURCE, "harvard")["citation"]
        assert "Smith, J.A. and Jones, B. (2020)" in cite
        assert "pp. 45-67" in cite

    def test_ieee_shape(self):
        cite = format_citation(FULL_SOURCE, "ieee")["citation"]
        assert cite.startswith('J. A. Smith and B. Jones, "Deep learning')
        assert "vol. 12, no. 3, pp. 45-67, 2020" in cite

    def test_vancouver_shape(self):
        cite = format_citation(FULL_SOURCE, "vancouver")["citation"]
        assert cite.startswith("Smith JA, Jones B.")
        assert "2020;12(3):45-67" in cite

    def test_unknown_style_uses_apa_layout(self):
        result = format_citation(FULL_SOURCE, "bluebook")
        assert result["success"] is True
        assert "(2020)" in result["citation"]  # APA shape

    def test_never_touches_groq_or_network(self):
        with patch("services.groq_service.requests.post", _no_network), \
             patch("requests.get", _no_network), \
             patch("requests.post", _no_network):
            for style in STYLES:
                assert format_citation(FULL_SOURCE, style)["success"] is True


# ---------------------------------------------------------------------------
# 4. Hostile metadata — total functions, no exceptions
# ---------------------------------------------------------------------------


class TestHostileMetadata:
    @pytest.fixture(autouse=True)
    def force_internal(self, monkeypatch):
        monkeypatch.setenv("CITATION_ENGINE", "internal")

    def test_non_dict_source_is_clean_failure(self):
        for bad in [None, "text", 42, ["list"], {"nested": {}}]:
            result = format_citation(bad, "apa")
            assert result["success"] is False
            assert result["citation"] == ""

    @pytest.mark.parametrize("style", STYLES)
    def test_no_title_no_identifier_fails_cleanly(self, style):
        result = format_citation({"authors": ["A B"], "year": "2020"}, style)
        assert result["success"] is False
        assert "title or identifier" in result["error"]

    def test_authors_as_plain_string(self):
        result = format_citation(
            {"title": "Solo work", "authors": "Plato", "year": "399"}, "apa"
        )
        assert result["success"]
        assert "Plato" in result["citation"]

    def test_authors_list_with_junk_entries_filtered(self):
        source = {
            "title": "Junk authors",
            "authors": [None, 123, {"x": 1}, "", "  ", "Valid Author"],
        }
        result = format_citation(source, "apa")
        assert result["success"]
        # only the real name survives (APA inverts it: family, initials)
        assert "Author, V." in result["citation"]
        assert "123" not in result["citation"]       # numeric junk dropped
        assert "{" not in result["citation"]         # dict junk dropped

    def test_apa_caps_absurd_author_lists(self):
        authors = [f"First{i} Family{i}" for i in range(25)]
        result = format_citation({"title": "Crowd", "authors": authors}, "apa")
        assert result["success"]
        assert "et al." in result["citation"]
        assert "Family24" in result["citation"]   # final author kept (APA rule)
        assert "Family19" not in result["citation"]  # 20th onward omitted

    @pytest.mark.parametrize("style", ["ieee", "vancouver", "mla"])
    def test_other_styles_cap_six_or_three(self, style):
        authors = [f"First{i} Family{i}" for i in range(10)]
        result = format_citation({"title": "Crowd", "authors": authors}, style)
        assert result["success"]
        assert "et al." in result["citation"]
        if style in ("ieee", "vancouver"):
            # first six kept (indexes 0..5), seventh dropped
            assert "Family5" in result["citation"]
            assert "Family6" not in result["citation"]
        if style == "mla":
            # MLA: only the first author survives past three
            assert "Family0" in result["citation"]
            assert "Family1" not in result["citation"]

    @pytest.mark.parametrize("year", [None, "", "forthcoming", "n.d.", "2020-2021", 1997])
    def test_year_forms_never_crash(self, year):
        result = format_citation(
            {"title": "Dated work", "authors": ["A B"], "year": year}, "apa"
        )
        assert result["success"]
        assert "(" in result["citation"]

    def test_html_markup_is_stripped(self):
        evil = "<" + "script>alert(1)</" + "script>"
        result = format_citation(
            {"title": "Markup " + evil, "journal": "J of " + evil}, "apa"
        )
        assert result["success"]
        assert "<" not in result["citation"]
        assert ">" not in result["citation"]

    @pytest.mark.parametrize("doi", [
        "https://doi.org/10.1000/xyz",
        "http://dx.doi.org/10.1000/xyz",
        "doi:10.1000/xyz",
        "DOI: 10.1000/xyz",
    ])
    def test_doi_prefixes_normalize_to_one_url(self, doi):
        result = format_citation({"title": "D", "doi": doi}, "apa")
        assert result["success"]
        assert result["citation"].count("https://doi.org/10.1000/xyz") == 1

    def test_url_only_source_uses_url_as_title(self):
        result = format_citation({"url": "https://example.org/only"}, "apa")
        assert result["success"]
        assert "https://example.org/only" in result["citation"]

    def test_huge_fields_do_not_blow_up(self):
        source = {
            "title": "T" * 10_000,
            "journal": "J" * 10_000,
            "authors": ["A B"] * 50,
        }
        result = format_citation(source, "apa")
        assert result["success"]
        assert len(result["citation"]) < 60_000

    def test_unicode_and_emoji_survive(self):
        source = {"title": "Étude über Daten \u2728", "authors": ["Wei 李"]}
        result = format_citation(source, "apa")
        assert result["success"]
        assert "Étude" in result["citation"]
        assert "李" in result["citation"]


# ---------------------------------------------------------------------------
# 5. Bibliography batching
# ---------------------------------------------------------------------------


class TestBibliography:
    @pytest.fixture(autouse=True)
    def force_internal(self, monkeypatch):
        monkeypatch.setenv("CITATION_ENGINE", "internal")

    def test_all_valid_sources_succeed(self):
        sources = [
            {"title": "Zebra study", "authors": ["Zoe Z"], "year": "2021"},
            {"title": "Alpha study", "authors": ["Ann A"], "year": "2019"},
        ]
        result = format_bibliography(sources, "apa")
        assert result["success"] is True
        assert result["count"] == 2
        assert result["failed"] == []
        # sorted alphabetically by first token
        assert result["citations"][0].startswith("A")

    def test_mixed_failure_is_visible_never_silent(self):
        sources = [
            {"title": "Good one", "authors": ["A B"], "year": "2020"},
            {"authors": ["No Title Author"]},  # no title/url/doi → fails
        ]
        result = format_bibliography(sources, "apa")
        assert result["success"] is False
        assert result["count"] == 2
        assert result["failed"] == ["Unknown title"]
        assert any("Citation generation failed" in c for c in result["citations"])

    def test_non_list_input_returns_empty_shape(self):
        result = format_bibliography("not a list", "apa")
        assert result["success"] is True
        assert result["count"] == 0
        assert result["citations"] == []

    def test_dict_sources_never_crash_the_batch(self):
        result = format_bibliography([None, 42, "x", {"title": "T"}], "apa")
        assert result["count"] == 4
        assert result["success"] is False  # three failures marked


# ---------------------------------------------------------------------------
# 6. LLM engine (CITATION_ENGINE=llm): batched, degrading, quota-aware
# ---------------------------------------------------------------------------


class TestLlmEngine:
    @pytest.fixture(autouse=True)
    def llm_engine(self, monkeypatch):
        monkeypatch.setenv("CITATION_ENGINE", "llm")

    @staticmethod
    def _resp(content):
        return {"success": True, "content": content, "duration_ms": 5, "model": "m"}

    def test_single_citation_uses_llm_when_available(self):
        with patch(
            "services.citation_service._call_groq",
            return_value=self._resp("Smith, J. (2020). Deep learning."),
        ) as call:
            result = CitationService().generate_citation(FULL_SOURCE, "apa")
        assert result["success"] is True
        assert result["engine"] == "llm"
        assert "Smith" in result["citation"]
        assert call.call_count == 1

    def test_llm_failure_degrades_to_local_engine(self):
        with patch(
            "services.citation_service._call_groq",
            return_value={"success": False, "error": "Groq error 400: retired"},
        ):
            result = CitationService().generate_citation(FULL_SOURCE, "apa")
        assert result["success"] is True
        assert result["engine"] == "internal"

    def test_llm_quota_denied_degrades_to_local_engine(self):
        with patch(
            "services.citation_service._call_groq",
            return_value={
                "success": False,
                "error": "Daily AI request limit reached (100/day).",
                "quota_exceeded": True,
            },
        ):
            result = CitationService().generate_citation(FULL_SOURCE, "apa")
        assert result["success"] is True  # quota must never block citations
        assert result["engine"] == "internal"

    def test_llm_empty_or_fenced_output_is_cleaned(self):
        fenced = "```text\nSmith, J. (2020). Cleaned.\n```"
        with patch(
            "services.citation_service._call_groq",
            return_value=self._resp(fenced),
        ):
            result = CitationService().generate_citation(FULL_SOURCE, "apa")
        assert result["success"]
        assert result["citation"].startswith("Smith")

    def test_bibliography_is_ONE_batched_call_not_n(self):
        sources = [{"title": f"Paper {i}", "authors": [f"A{i} B"]} for i in range(5)]
        batch = self._resp('["Ref A", "Ref B", "Ref C", "Ref D", "Ref E"]')
        with patch(
            "services.citation_service._call_groq", return_value=batch
        ) as call:
            result = CitationService().generate_bibliography(sources, "apa")
        assert call.call_count == 1  # the old code called the LLM 5×
        assert result["success"] is True
        assert result["count"] == 5
        assert result["citations"] == ["Ref A", "Ref B", "Ref C", "Ref D", "Ref E"]

    @pytest.mark.parametrize("bad_output", [
        "I could not help with that.",          # no array at all
        '["only-one-entry"]',                    # length mismatch
        '["ok", "", "third"]',                   # empty entry
        '[{"not": "a string"}]',                 # wrong element type
        '[unterminated',                         # broken JSON
    ])
    def test_bad_batch_output_falls_back_to_local(self, bad_output):
        sources = [{"title": f"P{i}", "authors": ["A B"]} for i in range(3)]
        with patch(
            "services.citation_service._call_groq",
            return_value=self._resp(bad_output),
        ):
            result = CitationService().generate_bibliography(sources, "apa")
        assert result["success"] is True
        assert result["count"] == 3
        assert all(c and not c.startswith("[Citation generation failed") for c in result["citations"])

    def test_batched_call_gets_the_whole_payload_in_one_message(self):
        sources = [{"title": f"P{i}"} for i in range(3)]
        with patch(
            "services.citation_service._call_groq",
            return_value=self._resp('["A", "B", "C"]'),
        ) as call:
            CitationService().generate_bibliography(sources, "apa")
        user_prompt = call.call_args.args[1]
        assert '"P0"' in user_prompt and '"P2"' in user_prompt

    def test_non_dict_batch_items_never_reach_the_llm(self):
        with patch("services.citation_service._call_groq") as call:
            result = CitationService().generate_bibliography([None, "x"], "apa")
        call.assert_not_called()
        assert result["count"] == 2  # local engine handled them with markers


# ---------------------------------------------------------------------------
# 7. API contract: citation endpoint works with zero LLM involvement
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCitationApiContract:
    @pytest.fixture(autouse=True)
    def force_offline(self, monkeypatch):
        monkeypatch.setenv("CITATION_ENGINE", "auto")
        monkeypatch.setenv("GROQ_API_KEY", "")

    def test_create_returns_201_with_nonempty_citation(self, auth_client):
        resp = auth_client.post(
            "/api/documents/citations/create/",
            {
                "title": "Attention is all you need",
                "authors": ["Vaswani Ashish", "Shazeer Noam"],
                "year": "2017",
                "journal": "NeurIPS",
                "citation_style": "apa",
            },
            format="json",
        )
        assert resp.status_code == 201, resp.data
        assert resp.data["formatted_citation"]
        assert resp.data["verified"] is True

    @pytest.mark.parametrize("style", STYLES)
    def test_every_style_endpoint_returns_201(self, auth_client, style):
        resp = auth_client.post(
            "/api/documents/citations/create/",
            {"title": f"Paper for {style}", "citation_style": style},
            format="json",
        )
        assert resp.status_code == 201, resp.data
        assert resp.data["formatted_citation"], f"empty citation for {style}"

    def test_hostile_metadata_never_500s(self, auth_client):
        payloads = [
            {"title": "X", "authors": {"a": 1}, "citation_style": "apa"},
            {"title": 12345, "citation_style": "mla"},
            {"title": "X", "authors": [None, 42, ["nested"]], "year": {"y": 1}},
            {"title": "X", "year": "not a year at all", "pages": [1, 2]},
        ]
        for payload in payloads:
            resp = auth_client.post(
                "/api/documents/citations/create/", payload, format="json"
            )
            assert resp.status_code < 500, f"500 on {payload!r}: {resp.data}"

    def test_endpoint_never_calls_the_llm_by_default(self, auth_client):
        with patch("services.citation_service._call_groq") as llm:
            resp = auth_client.post(
                "/api/documents/citations/create/",
                {"title": "Offline by default", "citation_style": "apa"},
                format="json",
            )
        llm.assert_not_called()
        assert resp.status_code == 201
