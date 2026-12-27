"""Extreme-condition tests for the Autonomous Citation Graph Builder
(ultimate-feature-enhancement-plan #2).

Contracts locked here:
  1. ``extract_claims`` is deterministic and total: assertion-marker
     sentences are preferred; when fewer than 3 markers exist the
     extraction RELAXES to all qualifying declarative sentences (an empty
     graph would be useless); questions/headings/short sentences are
     excluded; hostile input never raises.
  2. Linking via ``CITATION_GRAPH_ENGINE`` (default ``auto``): the LLM's
     edges are validated against REAL ids — hallucinated ids, boolean
     ids, bogus relations and out-of-range confidences are dropped/
     clamped; ANY LLM failure (quota, exception, unparseable JSON, zero
     usable links) degrades to the deterministic token-overlap heuristic
     so ``build_graph`` ALWAYS returns ``success: True`` with edges or
     gaps. ``heuristic`` mode never touches the LLM; garbage env values
     resolve to ``auto``.
  3. Gaps and stats are computed from the FINAL edges — identical for
     both engines: no_sources, capped uncited_claim alerts + summary,
     contradiction alerts, topic_imbalance (≥3 claims about a topic with
     ≤1 supporting source).
  4. References are formatted through the Phase-A offline citation
     engines (``format_bibliography``) in the requested style.
  5. Endpoint: ≥30 words, ≤100K chars, JSON-object body only; citations
     are owner-scoped (foreign ids silently excluded — no existence
     leak); foreign scan_id is a 404 identical to a missing scan;
     incomplete scans 400; the endpoint never fails because the LLM did.
"""

import json
import pytest
from unittest.mock import patch

from services.citation_graph import (
    MAX_CLAIMS,
    MAX_SOURCES,
    _heuristic_links,
    _validate_links,
    build_gaps,
    build_graph,
    compute_stats,
    engine,
    extract_claims,
    normalize_sources,
)

MARKER_TEXT = (
    "Deep learning models demonstrate remarkable performance on image "
    "classification benchmarks. "
    "Neural networks improve accuracy when trained on larger datasets. "
    "Regularization techniques therefore reduce overfitting in production "
    "systems. "
    "The experiments also show that dropout layers increase generalization "
    "significantly. "
    "Training stability improves with careful learning rate scheduling."
)

GOOD_SOURCE = {
    "title": "Deep learning models for image classification",
    "snippet": "Neural networks and classification benchmarks with "
               "regularization techniques.",
    "url": "https://example.org/paper",
    "year": 2021,
    "authors": ["Ada Lovelace"],
}


def claims(n=3):
    return [{"id": f"c{i}", "text": f"Claim number {i} about topic alpha."}
            for i in range(n)]


def sources(n=2):
    return [{"id": f"s{i}", "title": f"Source {i} title",
             "snippet": "snippet", "url": "", "year": None,
             "authors": [], "journal": ""} for i in range(n)]


def llm_links_ok(links):
    return {"success": True, "content": json.dumps({"links": links}),
            "duration_ms": 5, "model": "m"}


@pytest.fixture
def llm():
    with patch("services.groq_service._call_groq") as m:
        yield m


# ---------------------------------------------------------------------------
# 1. extract_claims
# ---------------------------------------------------------------------------

class TestExtractClaims:
    def test_marker_sentences_become_claims(self):
        out = extract_claims(MARKER_TEXT)
        assert len(out) == 5
        assert out[0]["id"] == "c0"
        assert "demonstrate" in out[0]["text"]

    def test_ids_are_sequential(self):
        out = extract_claims(MARKER_TEXT)
        assert [c["id"] for c in out] == [f"c{i}" for i in range(len(out))]

    @pytest.mark.parametrize("text,expect", [
        ("", []),
        ("   \n\t ", []),
        (None, []),
        (42, []),
        (["a sentence that is long enough here."], []),
        ({"text": "x"}, []),
    ])
    def test_hostile_input_returns_empty_never_raises(self, text, expect):
        assert extract_claims(text) == expect

    def test_questions_are_not_claims(self):
        text = ("Is deep learning better than classical methods for this "
                "task and why do researchers believe that to be true?")
        assert extract_claims(text) == []

    @pytest.mark.parametrize("heading", [
        "# Chapter One Introduction And Background Material",
        "- A bullet point that is definitely long enough to pass",
        "* Another bullet point with plenty of words in it",
    ])
    def test_headings_and_bullets_excluded(self, heading):
        text = (
            "Researchers demonstrate that models improve with scale. "
            "Evidence also shows that data quality matters greatly. "
            "Results therefore indicate a clear and measurable trend. "
            f"{heading}"
        )
        texts = [c["text"] for c in extract_claims(text)]
        assert heading not in texts

    def test_short_sentences_excluded(self):
        text = (
            "Models demonstrate that scale improves results clearly. "
            "Evidence shows quality matters. "          # 5 words -> out
            "Studies therefore confirm the general trend. "
            "Results indicate measurable benefits across tasks. "
            "The data proves the hypothesis beyond doubt. "
        )
        for c in extract_claims(text):
            assert len(c["text"].split()) >= 8

    def test_relaxation_when_few_marker_claims(self):
        # Only ONE marker sentence (>=8 words); the rest are plain.
        text = (
            "The results clearly demonstrate a clear advantage overall. "
            "Cats sleep for sixteen hours on an average day. "
            "Birds migrate south during the cold winter months. "
            "Rivers carve deep valleys through solid rock over time. "
            "Volcanoes emit gases when pressure builds underground rapidly. "
        )
        out = extract_claims(text)
        assert len(out) >= 4  # relaxed: plain sentences included too
        assert "demonstrate" in out[0]["text"]  # markers still come first

    def test_no_markers_at_all_still_yields_claims(self):
        text = (
            "Cats sleep for sixteen hours on an average day. "
            "Birds migrate south during the cold winter months. "
            "Rivers carve deep valleys through solid rock over time. "
            "Volcanoes emit gases when pressure builds underground rapidly. "
        )
        out = extract_claims(text)
        assert len(out) == 4

    def test_claims_capped_at_limit(self):
        text = " ".join(
            f"Sentence {i} demonstrates that models improve with scale."
            for i in range(60)
        )
        out = extract_claims(text, limit=7)
        assert len(out) == 7
        assert len(extract_claims(text)) <= MAX_CLAIMS

    def test_overlong_sentence_truncated(self):
        text = ("Models demonstrate the following evidence at length: "
                + "x" * 2_000 + " end.")
        out = extract_claims(text)
        assert out, "sentence should qualify as a claim"
        assert all(len(c["text"]) <= 500 for c in out)

    def test_deterministic(self):
        assert extract_claims(MARKER_TEXT) == extract_claims(MARKER_TEXT)


# ---------------------------------------------------------------------------
# 2. normalize_sources
# ---------------------------------------------------------------------------

class TestNormalizeSources:
    def test_happy_path_assigns_ids(self):
        out = normalize_sources([GOOD_SOURCE, dict(GOOD_SOURCE, title="B")])
        assert [s["id"] for s in out] == ["s0", "s1"]
        assert out[0]["year"] == 2021
        assert out[0]["authors"] == ["Ada Lovelace"]

    @pytest.mark.parametrize("raw", [
        None, "x", 42, {"title": "not a list"},
    ])
    def test_non_list_returns_empty(self, raw):
        assert normalize_sources(raw) == []

    def test_junk_entries_skipped_ids_stay_sequential(self):
        out = normalize_sources([
            None, 7, {"no_title": 1}, {"title": "   "}, GOOD_SOURCE,
        ])
        assert [s["id"] for s in out] == ["s0"]
        assert out[0]["title"] == "Deep learning models for image classification"

    @pytest.mark.parametrize("bad_field,expect", [
        ({"snippet": {"nested": 1}}, ""),
        ({"url": ["x"]}, ""),
        ({"authors": "not-a-list"}, []),
        ({"year": True}, None),
        ({"year": [2020]}, None),
        ({"journal": 123}, ""),
    ])
    def test_hostile_fields_coerced(self, bad_field, expect):
        out = normalize_sources([dict(GOOD_SOURCE, **bad_field)])
        field = list(bad_field)[0]
        assert out[0][field] == expect

    def test_non_string_authors_filtered(self):
        out = normalize_sources([dict(GOOD_SOURCE,
                                      authors=["Ada", 7, None, ["x"]])])
        assert out[0]["authors"] == ["Ada"]

    def test_capped_at_max_sources(self):
        raw = [dict(GOOD_SOURCE, title=f"T{i}") for i in range(30)]
        assert len(normalize_sources(raw)) == MAX_SOURCES

    def test_long_fields_truncated(self):
        out = normalize_sources([dict(GOOD_SOURCE,
                                      title="T" * 9_000,
                                      snippet="S" * 9_000)])
        assert len(out[0]["title"]) <= 300
        assert len(out[0]["snippet"]) <= 500


# ---------------------------------------------------------------------------
# 3. Heuristic linking
# ---------------------------------------------------------------------------

class TestHeuristicLinks:
    def test_overlapping_claim_and_source_linked(self):
        cs = extract_claims(MARKER_TEXT)[:1]
        ss = normalize_sources([GOOD_SOURCE])
        links = _heuristic_links(cs, ss)
        assert len(links) == 1
        assert links[0]["relation"] == "supports"
        assert 0.25 <= links[0]["confidence"] <= 0.95

    def test_unrelated_produce_no_edges(self):
        cs = [{"id": "c0", "text": "Quantum entanglement speeds up "
                                   "teleportation protocols dramatically."}]
        ss = normalize_sources([dict(GOOD_SOURCE,
                                     title="Crochet patterns for blankets",
                                     snippet="yarn knitting hooks")])
        assert _heuristic_links(cs, ss) == []

    def test_max_two_links_per_claim(self):
        cs = extract_claims(MARKER_TEXT)[:1]
        ss = normalize_sources([dict(GOOD_SOURCE, title=f"Deep learning "
                                                        f"models {i}")
                                for i in range(5)])
        links = _heuristic_links(cs, ss)
        assert len(links) <= 2

    def test_deterministic_ordering(self):
        cs = extract_claims(MARKER_TEXT)[:2]
        ss = normalize_sources([GOOD_SOURCE, dict(GOOD_SOURCE, title="B")])
        first = _heuristic_links(cs, ss)
        second = _heuristic_links(cs, ss)
        assert first == second

    def test_empty_tokens_no_edges(self):
        assert _heuristic_links([{"id": "c0", "text": "the and of a"}],
                                sources(1)) == []
        assert _heuristic_links(claims(1),
                                [{"id": "s0", "title": "", "snippet": "",
                                  "url": "", "year": None, "authors": [],
                                  "journal": ""}]) == []

    def test_never_produces_contradicts(self):
        # Documented limitation: the overlap heuristic cannot detect
        # contradiction — only the LLM pass can.
        cs = extract_claims(MARKER_TEXT)
        ss = normalize_sources([GOOD_SOURCE])
        links = _heuristic_links(cs, ss)
        assert links
        assert all(l["relation"] == "supports" for l in links)


# ---------------------------------------------------------------------------
# 4. LLM link validation
# ---------------------------------------------------------------------------

class TestValidateLinks:
    @pytest.fixture
    def ctx(self):
        return claims(3), sources(2)

    def test_valid_links_pass(self, ctx):
        cs, ss = ctx
        raw = {"links": [
            {"claim_id": "c0", "source_id": "s1",
             "relation": "supports", "confidence": 0.87},
        ]}
        out = _validate_links(raw, cs, ss)
        assert out == [{"claim_id": "c0", "source_id": "s1",
                        "relation": "supports", "confidence": 0.87}]

    @pytest.mark.parametrize("confidence,expected", [
        (1.5, 1.0), (-0.2, 0.0), ("0.8", 0.8), (None, 0.5),
        ("junk", 0.5), (True, 1.0), (float("nan"), 0.5),
    ])
    def test_confidence_clamped_or_defaulted(self, ctx, confidence, expected):
        cs, ss = ctx
        raw = {"links": [{"claim_id": "c0", "source_id": "s0",
                          "relation": "supports",
                          "confidence": confidence}]}
        out = _validate_links(raw, cs, ss)
        assert out[0]["confidence"] == expected

    @pytest.mark.parametrize("bad_claim", [
        "c99", None, 0, True, ["c0"], {"id": "c0"},
    ])
    def test_bad_claim_ids_dropped(self, ctx, bad_claim):
        cs, ss = ctx
        raw = {"links": [{"claim_id": bad_claim, "source_id": "s0",
                          "relation": "supports", "confidence": 0.9}]}
        assert _validate_links(raw, cs, ss) == []

    @pytest.mark.parametrize("bad_source", ["s99", None, True, 0])
    def test_bad_source_ids_dropped(self, ctx, bad_source):
        cs, ss = ctx
        raw = {"links": [{"claim_id": "c0", "source_id": bad_source,
                          "relation": "supports", "confidence": 0.9}]}
        assert _validate_links(raw, cs, ss) == []

    @pytest.mark.parametrize("relation", [
        "refutes", "SUPPORTS", "maybe", None, 42, ["supports"],
    ])
    def test_relations_lowercased_or_dropped(self, ctx, relation):
        cs, ss = ctx
        raw = {"links": [{"claim_id": "c0", "source_id": "s0",
                          "relation": relation, "confidence": 0.9}]}
        out = _validate_links(raw, cs, ss)
        if isinstance(relation, str):
            if relation.lower() in ("supports", "contradicts"):
                assert out[0]["relation"] == relation.lower()
                return
        assert out == []

    @pytest.mark.parametrize("raw", [
        None, [], "x", 42,
        {"edges": []},                       # wrong key
        {"links": "not-a-list"},
    ])
    def test_structurally_unusable_returns_none(self, ctx, raw):
        cs, ss = ctx
        assert _validate_links(raw, cs, ss) is None

    def test_junk_only_links_return_empty_list_not_none(self, ctx):
        # Valid structure, zero usable entries -> [] (caller then prefers
        # the heuristic), distinct from structural garbage -> None.
        cs, ss = ctx
        assert _validate_links({"links": [None, 7, "x"]}, cs, ss) == []

    def test_duplicate_pairs_keep_max_confidence(self, ctx):
        cs, ss = ctx
        raw = {"links": [
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.4},
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ]}
        out = _validate_links(raw, cs, ss)
        assert len(out) == 1 and out[0]["confidence"] == 0.9

    def test_hostile_link_entries_never_raise(self, ctx):
        cs, ss = ctx
        raw = {"links": [None, 42, "x", [], {"claim_id": "c0"}]}
        assert _validate_links(raw, cs, ss) == []


# ---------------------------------------------------------------------------
# 5. Gaps + stats
# ---------------------------------------------------------------------------

class TestGaps:
    def test_no_sources_gap(self):
        gaps = build_gaps(claims(3), [], [])
        assert gaps[0]["type"] == "no_sources"

    def test_uncited_claims_listed(self):
        gaps = build_gaps(claims(3), sources(1), [])
        types = [g["type"] for g in gaps]
        assert types.count("uncited_claim") == 3
        assert "no_sources" not in types  # sources exist

    def test_cited_claims_not_flagged(self):
        links = [{"claim_id": "c0", "source_id": "s0",
                  "relation": "supports", "confidence": 0.9}]
        gaps = build_gaps(claims(3), sources(1), links)
        uncited_ids = [g.get("claim_id") for g in gaps
                       if g["type"] == "uncited_claim"]
        assert "c0" not in uncited_ids
        assert len(uncited_ids) == 2

    def test_uncited_gaps_capped_with_summary(self):
        gaps = build_gaps(claims(25), sources(1), [])
        uncited = [g for g in gaps if g["type"] == "uncited_claim"]
        assert len(uncited) == 11  # 10 per-claim + 1 summary
        assert "additional claims" in uncited[-1]["message"]

    def test_contradiction_gap(self):
        links = [{"claim_id": "c1", "source_id": "s0",
                  "relation": "contradicts", "confidence": 0.7}]
        gaps = build_gaps(claims(3), sources(1), links)
        contra = [g for g in gaps if g["type"] == "contradiction"]
        assert len(contra) == 1
        assert contra[0]["claim_id"] == "c1"
        assert contra[0]["source_id"] == "s0"

    def test_topic_imbalance_fires_with_three_claims_one_source(self):
        # 4 claims all about "neural" (shared token), one source only.
        cs = [
            {"id": "c0", "text": "Neural networks improve accuracy widely."},
            {"id": "c1", "text": "Neural networks reduce error rates."},
            {"id": "c2", "text": "Neural networks enable transfer learning."},
            {"id": "c3", "text": "Cats sleep sixteen hours each day."},
        ]
        links = [{"claim_id": "c0", "source_id": "s0",
                  "relation": "supports", "confidence": 0.9}]
        gaps = build_gaps(cs, sources(1), links)
        imbalances = [g for g in gaps if g["type"] == "topic_imbalance"]
        assert len(imbalances) == 1
        # Topic = the corpus-frequent shared token (tie-break decides
        # between equally frequent "neural"/"networks").
        assert imbalances[0]["topic"] in ("neural", "networks")
        assert imbalances[0]["count"] == 3

    def test_topic_imbalance_quiet_with_two_covering_sources(self):
        cs = [
            {"id": "c0", "text": "Neural networks improve accuracy widely."},
            {"id": "c1", "text": "Neural networks reduce error rates."},
            {"id": "c2", "text": "Neural networks enable transfer learning."},
        ]
        links = [
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
            {"claim_id": "c2", "source_id": "s1",
             "relation": "supports", "confidence": 0.9},
        ]
        gaps = build_gaps(cs, sources(2), links)
        assert not [g for g in gaps if g["type"] == "topic_imbalance"]

    def test_gaps_deterministic(self):
        cs, ss, links = claims(5), sources(1), []
        assert build_gaps(cs, ss, links) == build_gaps(cs, ss, links)


class TestStats:
    def test_coverage_math(self):
        cs, ss = claims(4), sources(1)
        links = [
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
            {"claim_id": "c1", "source_id": "s0",
             "relation": "contradicts", "confidence": 0.5},
        ]
        stats = compute_stats(cs, ss, links)
        assert stats["claim_count"] == 4
        assert stats["cited_claims"] == 1
        assert stats["uncited_claims"] == 3
        assert stats["contradicted_claims"] == 1
        assert stats["support_edges"] == 1
        assert stats["contradiction_edges"] == 1
        assert stats["coverage_pct"] == 25.0

    def test_cited_plus_uncited_always_equals_total(self):
        stats = compute_stats(claims(7), sources(2),
                              [{"claim_id": "c2", "source_id": "s0",
                                "relation": "supports", "confidence": 1.0}])
        assert stats["cited_claims"] + stats["uncited_claims"] == 7

    def test_empty_claims_full_coverage(self):
        stats = compute_stats([], [], [])
        assert stats["coverage_pct"] == 100.0
        assert stats["claim_count"] == 0


# ---------------------------------------------------------------------------
# 6. build_graph orchestrator
# ---------------------------------------------------------------------------

class TestBuildGraphEngine:
    def test_llm_success_uses_model_edges(self, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "contradicts", "confidence": 0.66},
        ])
        result = build_graph(MARKER_TEXT, [GOOD_SOURCE])
        assert result["success"] is True
        assert result["engine"] == "llm"
        assert "llm_error" not in result
        assert result["edges"][0]["relation"] == "contradicts"
        assert result["stats"]["contradiction_edges"] == 1
        llm.assert_called_once()

    @pytest.mark.parametrize("failure", [
        {"success": False,
         "error": "Daily AI request limit reached (100/day).",
         "quota_exceeded": True},
        {"success": False, "error": "timeout"},
        None,
        {"success": True, "content": "I will not output JSON."},
        {"success": True, "content": '{"edges": [{"claim_id": "c0"}]}'},
        {"success": True, "content": '{"links": []}'},
    ])
    def test_every_llm_failure_degrades_to_heuristic(self, llm, failure):
        llm.return_value = failure
        result = build_graph(MARKER_TEXT, [GOOD_SOURCE])
        assert result["success"] is True
        assert result["engine"] == "heuristic"
        assert isinstance(result["llm_error"], str)
        # heuristic still produced supports edges from token overlap
        assert any(e["relation"] == "supports" for e in result["edges"])

    def test_llm_exception_degrades_to_heuristic(self, llm):
        llm.side_effect = ConnectionError("boom")
        result = build_graph(MARKER_TEXT, [GOOD_SOURCE])
        assert result["success"] is True
        assert result["engine"] == "heuristic"
        assert "boom" in result["llm_error"]

    @pytest.mark.parametrize("value", ["heuristic", "HEURID", "auto", ""])
    def test_engine_env_resolution(self, value, monkeypatch):
        monkeypatch.setenv("CITATION_GRAPH_ENGINE", value)
        assert engine() == ("heuristic" if value.lower() == "heuristic"
                            else "auto")

    def test_heuristic_mode_never_calls_llm(self, monkeypatch, llm):
        monkeypatch.setenv("CITATION_GRAPH_ENGINE", "heuristic")
        result = build_graph(MARKER_TEXT, [GOOD_SOURCE])
        llm.assert_not_called()
        assert result["engine"] == "heuristic"

    @pytest.mark.parametrize("text,sources_", [
        ("", [GOOD_SOURCE]),          # no claims -> skip LLM
        (MARKER_TEXT, []),            # no sources -> skip LLM
        (MARKER_TEXT, [{"title": ""}]),  # unusable source -> skip LLM
    ])
    def test_llm_skipped_without_full_input(self, llm, text, sources_):
        result = build_graph(text, sources_)
        llm.assert_not_called()
        assert result["success"] is True
        assert result["engine"] == "heuristic"

    def test_graph_shape_locked(self, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        result = build_graph(MARKER_TEXT, [GOOD_SOURCE], style="ieee")
        for key in ("success", "engine", "nodes", "edges", "gaps",
                    "stats", "references_markdown"):
            assert key in result
        assert set(result["nodes"]) == {"claims", "sources"}
        claim_ids = {c["id"] for c in result["nodes"]["claims"]}
        source_ids = {s["id"] for s in result["nodes"]["sources"]}
        for edge in result["edges"]:
            assert edge["claim_id"] in claim_ids
            assert edge["source_id"] in source_ids
            assert edge["relation"] in ("supports", "contradicts")
            assert 0.0 <= edge["confidence"] <= 1.0
        assert result["references_markdown"]  # IEEE list generated

    def test_references_use_requested_style(self, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        apa = build_graph(MARKER_TEXT, [GOOD_SOURCE], style="apa")
        ieee = build_graph(MARKER_TEXT, [GOOD_SOURCE], style="ieee")
        assert apa["references_markdown"]
        assert ieee["references_markdown"]
        assert apa["references_markdown"] != ieee["references_markdown"]

    def test_invalid_style_falls_back_to_apa(self, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        bogus = build_graph(MARKER_TEXT, [GOOD_SOURCE], style="mla9")
        apa = build_graph(MARKER_TEXT, [GOOD_SOURCE], style="apa")
        assert bogus["references_markdown"] == apa["references_markdown"]

    def test_no_sources_yields_empty_references_and_no_sources_gap(
        self, llm
    ):
        result = build_graph(MARKER_TEXT, [])
        llm.assert_not_called()
        assert result["references_markdown"] == ""
        assert any(g["type"] == "no_sources" for g in result["gaps"])

    def test_hostile_sources_never_raise(self, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        result = build_graph(MARKER_TEXT, [
            None, 42, {"title": ""}, {"title": "Valid", "url": None},
        ])
        assert result["success"] is True
        assert len(result["nodes"]["sources"]) == 1


# ---------------------------------------------------------------------------
# 7. Endpoint contract (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestCitationGraphEndpoint:
    URL = "/api/documents/citation-graph/"

    @staticmethod
    def make_citation(user, **overrides):
        from documents.models import Citation
        defaults = dict(title="Deep learning models for image "
                              "classification",
                        authors=["Ada Lovelace"], year="2021",
                        journal="JMLR", url="https://example.org/p")
        defaults.update(overrides)
        return Citation.objects.create(user=user, **defaults)

    @staticmethod
    def make_scan(user, **overrides):
        from plagiarism.models import PlagiarismScan, PlagiarismMatch
        defaults = dict(document_name="essay.docx",
                        original_text="body", overall_score=42.0,
                        ai_generated_score=10.0, word_count=600,
                        sentence_count=30, status="completed")
        defaults.update(overrides)
        scan = PlagiarismScan.objects.create(user=user, **defaults)
        match = PlagiarismMatch.objects.create(
            scan=scan,
            matched_text="Neural networks improve accuracy in benchmarks.",
            source_url="https://example.org/m",
            source_title="Neural network benchmarks survey",
            similarity_score=88.0, match_type="exact",
            position_start=0, position_end=45,
        )
        return scan, match

    def test_owner_gets_full_graph(self, auth_client, user, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        citation = self.make_citation(user)
        resp = auth_client.post(
            self.URL,
            {"text": MARKER_TEXT, "citation_ids": [citation.id]},
            format="json",
        )
        assert resp.status_code == 200, resp.data
        assert resp.data["success"] is True
        assert resp.data["engine"] == "llm"
        assert len(resp.data["nodes"]["claims"]) >= 3
        assert resp.data["stats"]["claim_count"] >= 3
        assert len(resp.data["nodes"]["sources"]) == 1

    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.post(self.URL, {"text": MARKER_TEXT},
                               format="json")
        assert resp.status_code in (401, 403)

    @pytest.mark.parametrize("body", [
        [1, 2, 3], "just a string", 42, None,
    ])
    def test_non_object_body_400(self, auth_client, body, llm):
        resp = auth_client.post(self.URL, body, format="json")
        assert resp.status_code == 400
        llm.assert_not_called()

    @pytest.mark.parametrize("text", [None, 123, ["a"], {"t": 1}, True])
    def test_non_string_text_400(self, auth_client, text, llm):
        resp = auth_client.post(self.URL, {"text": text}, format="json")
        assert resp.status_code == 400
        llm.assert_not_called()

    def test_too_short_text_400(self, auth_client, llm):
        resp = auth_client.post(self.URL, {"text": "Only a few words here."},
                                format="json")
        assert resp.status_code == 400
        assert "30 words" in resp.data["error"]
        llm.assert_not_called()

    def test_too_long_text_400(self, auth_client, llm):
        resp = auth_client.post(self.URL,
                                {"text": "word " * 30_000}, format="json")
        assert resp.status_code == 400
        llm.assert_not_called()

    def test_citations_appear_as_source_nodes(self, auth_client, user, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        citation = self.make_citation(user)
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "citation_ids": [citation.id]},
            format="json",
        )
        assert resp.status_code == 200, resp.data
        titles = [s["title"] for s in resp.data["nodes"]["sources"]]
        assert any("Deep learning models" in t for t in titles)
        assert resp.data["references_markdown"]

    def test_foreign_citation_ids_silently_excluded(
        self, auth_client, second_user, llm
    ):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        foreign = self.make_citation(
            second_user, title="Someone elses private source"
        )
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "citation_ids": [foreign.id]},
            format="json",
        )
        # Owner-scoped: no leak — graph simply has no sources.
        assert resp.status_code == 200
        assert resp.data["nodes"]["sources"] == []
        assert any(g["type"] == "no_sources" for g in resp.data["gaps"])

    @pytest.mark.parametrize("bad_ids", ["x", [True, "7", None], 5])
    def test_bad_citation_ids_400_or_filtered(
        self, auth_client, bad_ids, llm
    ):
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "citation_ids": bad_ids},
            format="json",
        )
        if isinstance(bad_ids, list):
            assert resp.status_code == 200  # junk entries filtered
        else:
            assert resp.status_code == 400
        llm.assert_not_called()

    def test_scan_matches_become_sources(self, auth_client, user, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        scan, _ = self.make_scan(user)
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "scan_id": scan.id},
            format="json",
        )
        assert resp.status_code == 200, resp.data
        titles = [s["title"] for s in resp.data["nodes"]["sources"]]
        assert "Neural network benchmarks survey" in titles

    def test_foreign_scan_is_404_identical_to_missing(
        self, auth_client, second_user, llm
    ):
        foreign_scan, _ = self.make_scan(second_user)
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "scan_id": foreign_scan.id},
            format="json",
        )
        missing = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "scan_id": 999_999},
            format="json",
        )
        assert resp.status_code == 404
        assert resp.data == missing.data
        llm.assert_not_called()

    @pytest.mark.parametrize("bad_scan", ["x", [1], True, 3.14])
    def test_bad_scan_id_400(self, auth_client, bad_scan, llm):
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "scan_id": bad_scan},
            format="json",
        )
        assert resp.status_code == 400
        llm.assert_not_called()

    @pytest.mark.parametrize("bad_status", ["pending", "processing",
                                            "failed"])
    def test_incomplete_scan_400(self, auth_client, user, bad_status, llm):
        scan, _ = self.make_scan(user, status=bad_status)
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "scan_id": scan.id},
            format="json",
        )
        assert resp.status_code == 400
        llm.assert_not_called()

    def test_llm_quota_never_fails_endpoint(self, auth_client, user, llm):
        llm.return_value = {"success": False,
                            "error": "Daily AI request limit reached (100/day).",
                            "quota_exceeded": True}
        # A source is required for the LLM pass to even be attempted.
        citation = self.make_citation(user)
        resp = auth_client.post(
            self.URL, {"text": MARKER_TEXT, "citation_ids": [citation.id]},
            format="json",
        )
        assert resp.status_code == 200
        assert resp.data["engine"] == "heuristic"
        assert isinstance(resp.data["llm_error"], str)
        assert "limit" in resp.data["llm_error"].lower()

    def test_combined_sources_capped_at_max(self, auth_client, user, llm):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        scan, _ = self.make_scan(user)
        for i in range(15):
            self.make_citation(user, title=f"Stored source number {i} here")
        citation_ids = list(
            user.citations.values_list("id", flat=True)
        )
        resp = auth_client.post(
            self.URL,
            {"text": MARKER_TEXT, "scan_id": scan.id,
             "citation_ids": citation_ids},
            format="json",
        )
        assert resp.status_code == 200, resp.data
        assert len(resp.data["nodes"]["sources"]) <= MAX_SOURCES

    def test_stats_and_gaps_consistent_in_response(
        self, auth_client, user, llm
    ):
        llm.return_value = llm_links_ok([
            {"claim_id": "c0", "source_id": "s0",
             "relation": "supports", "confidence": 0.9},
        ])
        citation = self.make_citation(user)
        resp = auth_client.post(
            self.URL,
            {"text": MARKER_TEXT, "citation_ids": [citation.id]},
            format="json",
        )
        stats = resp.data["stats"]
        assert stats["cited_claims"] + stats["uncited_claims"] == \
            stats["claim_count"]
        # c0 cited via LLM edge; every other claim flagged uncited
        uncited_gap_ids = [g.get("claim_id") for g in resp.data["gaps"]
                           if g["type"] == "uncited_claim"]
        for gap_id in uncited_gap_ids:
            if gap_id is not None:
                assert gap_id != "c0"
