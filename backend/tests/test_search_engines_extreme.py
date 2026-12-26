"""Extreme-condition tests for the plagiarism scanner's search engines.

Production findings these pin down (Dec 2026 audit):
  * Semantic Scholar was used UNAUTHENTICATED — the free tier shares one
    global IP pool, so scans randomly 429'd; the free API key was never
    wired in (``x-api-key`` appeared nowhere in the codebase).
  * The circuit breaker could NEVER trip on network outages: the
    ``except RequestException: return []`` path skipped the failure
    counter entirely, so every scan kept hammering a dead endpoint.
  * A ``None`` authors list or dict abstract from the API crashed the
    whole result set (TypeError swallowed as an empty search).
  * CORE.ac.uk (~300M open-access papers) was a promised engine that
    simply didn't exist.

Contracts locked here:
  1. The API key is read at CALL time and sent as ``x-api-key`` on every
     Semantic Scholar endpoint; absent/blank key = anonymous requests.
  2. The circuit breaker trips after 3 consecutive network failures,
     serves [] with zero HTTP while open, and self-heals after the reset
     window.
  3. CORE stays fully disabled (zero HTTP) without ``CORE_API_KEY``, and
     with a key emits Bearer-auth requests parsed into EXACTLY the shared
     result shape the similarity scorer consumes.
  4. Hostile/degraded upstream payloads (None fields, non-dict items,
     malformed JSON, 429 storms) never raise out of ``search()``.
"""

import time
import pytest
import requests
from unittest.mock import patch

from services.semantic_scholar import SemanticScholarEngine
from services.core_engine import CoreEngine, CORE_API_URL

SS_URL_FRAGMENT = "/paper/search"


class FakeResp:
    def __init__(self, status_code=200, payload=None, malformed=False):
        self.status_code = status_code
        self._payload = payload
        self._malformed = malformed

    def json(self):
        if self._malformed:
            raise ValueError("no json")
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"{self.status_code}")


SS_GOOD = {
    "data": [
        {
            "title": "Deep learning survey",
            "abstract": "A survey of deep learning methods. " * 30,
            "url": "https://semanticscholar.org/paper/1",
            "year": 2021,
            "authors": [{"name": "Ada Lovelace"}, {"name": "Alan Turing"}],
            "citationCount": 42,
        }
    ]
}

CORE_GOOD = {
    "results": [
        {
            "title": "Open access deep learning",
            "abstract": "Abstract text from CORE. " * 20,
            "downloadUrl": "https://core.ac.uk/download/1.pdf",
            "yearPublished": 2019,
            "authors": ["Grace Hopper", "Edsger Dijkstra"],
            "citationCount": 7,
        }
    ],
    "totalHits": 1,
}


# ---------------------------------------------------------------------------
# Semantic Scholar — API key wiring
# ---------------------------------------------------------------------------


class TestSemanticScholarApiKey:
    def test_no_key_sends_no_auth_header(self, monkeypatch):
        monkeypatch.delenv("SEMANTIC_SCHOLAR_API_KEY", raising=False)
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)) as get:
            engine.search("some sentence to scan here")
        headers = get.call_args.kwargs.get("headers") or {}
        assert "x-api-key" not in headers

    def test_key_sent_as_x_api_key_header(self, monkeypatch):
        monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "ss_test_key_123")
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)) as get:
            engine.search("some sentence to scan here")
        assert get.call_args.kwargs["headers"] == {"x-api-key": "ss_test_key_123"}

    def test_key_is_read_at_call_time_not_construction(self, monkeypatch):
        monkeypatch.delenv("SEMANTIC_SCHOLAR_API_KEY", raising=False)
        engine = SemanticScholarEngine()  # built BEFORE the key exists
        monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "late_key")
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)) as get:
            engine.search("some sentence to scan here")
        assert get.call_args.kwargs["headers"]["x-api-key"] == "late_key"

    def test_blank_key_treated_as_absent(self, monkeypatch):
        monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "   ")
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)) as get:
            engine.search("some sentence to scan here")
        assert "x-api-key" not in (get.call_args.kwargs.get("headers") or {})

    def test_get_paper_and_title_search_send_the_key(self, monkeypatch):
        monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "ss_key")
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload={"title": "x"})) as get:
            engine.get_paper("CorpusId:123")
            engine.search_by_title("A title worth looking up")
        assert get.call_count == 2
        for call in get.call_args_list:
            assert call.kwargs["headers"] == {"x-api-key": "ss_key"}


# ---------------------------------------------------------------------------
# Semantic Scholar — parsing, retries, circuit breaker
# ---------------------------------------------------------------------------


class TestSemanticScholarBehaviour:
    def test_happy_path_returns_shared_result_shape(self, monkeypatch):
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)):
            results = engine.search("a sentence long enough to scan")
        assert len(results) == 1
        r = results[0]
        assert r["title"] == "Deep learning survey"
        assert r["source_snippet"].startswith("A survey")
        assert r["url"].startswith("https://")
        assert r["year"] == 2021
        assert r["authors"] == ["Ada Lovelace", "Alan Turing"]
        assert r["citation_count"] == 42

    @pytest.mark.parametrize("payload", [
        {"data": None},                 # null list
        {"data": "not a list"},         # wrong type
        {"data": [None, 42, "x"]},      # non-dict papers
        {"wrong": []},                  # missing key
        [],                             # root is a list
    ])
    def test_hostile_payloads_never_raise(self, payload):
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=payload)):
            assert engine.search("a sentence long enough to scan") == []

    def test_paper_with_null_fields_parses_to_safe_defaults(self):
        hostile = {"data": [{"title": None, "abstract": {"nested": 1},
                             "authors": None, "citationCount": "lots"}]}
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=hostile)):
            results = engine.search("a sentence long enough to scan")
        assert len(results) == 1
        assert results[0]["authors"] == []
        assert results[0]["citation_count"] == 0
        assert isinstance(results[0]["source_snippet"], str)

    def test_malformed_json_returns_empty_not_raise(self):
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(malformed=True)):
            assert engine.search("a sentence long enough to scan") == []

    def test_query_is_truncated_to_150_chars(self):
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)) as get:
            engine.search("q" * 500)
        assert len(get.call_args.kwargs["params"]["query"]) == 150

    def test_429_storm_retries_then_returns_empty(self, monkeypatch):
        sleeps = []
        monkeypatch.setattr("services.semantic_scholar.time.sleep",
                            sleeps.append)
        engine = SemanticScholarEngine()
        engine.min_interval = 0  # isolate the 429 waits
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(status_code=429)) as get:
            assert engine.search("a sentence long enough to scan") == []
        assert get.call_count == 3          # max_retries
        assert sleeps == [5, 10, 15]        # 5*(attempt+1)

    def test_network_error_returns_empty(self):
        engine = SemanticScholarEngine()
        with patch("services.semantic_scholar.requests.get",
                   side_effect=requests.exceptions.ConnectionError("dns down")):
            assert engine.search("a sentence long enough to scan") == []

    def test_success_resets_failure_counter(self):
        engine = SemanticScholarEngine()
        engine.consecutive_failures = 2
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)):
            engine.search("a sentence long enough to scan")
        assert engine.consecutive_failures == 0
        assert engine.disabled is False


class TestSemanticScholarCircuitBreaker:
    """The breaker previously never tripped on network outages."""

    def _fail_once(self, engine):
        with patch("services.semantic_scholar.requests.get",
                   side_effect=requests.exceptions.ConnectionError("down")):
            engine.search("a sentence long enough to scan")

    def test_three_consecutive_network_failures_open_the_breaker(self):
        engine = SemanticScholarEngine()
        engine.min_interval = 0
        for _ in range(3):
            self._fail_once(engine)
        assert engine.disabled is True
        assert engine.consecutive_failures >= 3

    def test_open_breaker_makes_zero_http_calls(self):
        engine = SemanticScholarEngine()
        engine.disabled = True
        engine.disabled_at = time.time()  # just opened
        with patch("services.semantic_scholar.requests.get") as get:
            assert engine.search("a sentence long enough to scan") == []
        get.assert_not_called()

    def test_breaker_self_heals_after_reset_window(self):
        engine = SemanticScholarEngine()
        engine.disabled = True
        engine.disabled_at = time.time() - (engine.circuit_breaker_reset_seconds + 1)
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)) as get:
            results = engine.search("a sentence long enough to scan")
        assert get.call_count == 1
        assert engine.disabled is False
        assert engine.consecutive_failures == 0
        assert len(results) == 1

    def test_success_before_third_failure_keeps_breaker_closed(self):
        engine = SemanticScholarEngine()
        engine.min_interval = 0
        self._fail_once(engine)
        self._fail_once(engine)
        with patch("services.semantic_scholar.requests.get",
                   return_value=FakeResp(payload=SS_GOOD)):
            engine.search("a sentence long enough to scan")
        assert engine.disabled is False
        assert engine.consecutive_failures == 0
        self._fail_once(engine)  # only ONE new failure counted
        assert engine.consecutive_failures == 1


# ---------------------------------------------------------------------------
# CORE.ac.uk — disabled without key, Bearer-auth with key, shared shape
# ---------------------------------------------------------------------------


class TestCoreEngineDisabled:
    @pytest.mark.parametrize("value", [None, "", "   "])
    def test_no_key_means_disabled_and_zero_http(self, monkeypatch, value):
        if value is None:
            monkeypatch.delenv("CORE_API_KEY", raising=False)
        else:
            monkeypatch.setenv("CORE_API_KEY", value)
        engine = CoreEngine()
        assert engine.enabled is False
        with patch("services.core_engine.requests.get") as get:
            assert engine.search("a sentence long enough to scan") == []
        get.assert_not_called()

    def test_key_read_at_call_time(self, monkeypatch):
        monkeypatch.delenv("CORE_API_KEY", raising=False)
        engine = CoreEngine()
        monkeypatch.setenv("CORE_API_KEY", "core_late_key")
        assert engine.enabled is True


class TestCoreEngineEnabled:
    @pytest.fixture(autouse=True)
    def core_key(self, monkeypatch):
        monkeypatch.setenv("CORE_API_KEY", "core_test_key")
        sleeps = []
        monkeypatch.setattr("services.core_engine.time.sleep", sleeps.append)
        return sleeps

    def test_bearer_auth_and_correct_endpoint(self):
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(payload=CORE_GOOD)) as get:
            engine.search("a sentence long enough to scan")
        kwargs = get.call_args.kwargs
        assert get.call_args.args[0] == CORE_API_URL
        assert kwargs["headers"] == {"Authorization": "Bearer core_test_key"}
        assert kwargs["params"]["q"] == "a sentence long enough to scan"
        assert kwargs["params"]["limit"] == 3

    def test_result_matches_shared_shape_for_similarity_scorer(self):
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(payload=CORE_GOOD)):
            results = engine.search("a sentence long enough to scan")
        assert len(results) == 1
        r = results[0]
        assert r["title"] == "Open access deep learning"
        assert r["source_snippet"].startswith("Abstract text from CORE")
        assert r["url"] == "https://core.ac.uk/download/1.pdf"
        assert r["year"] == 2019
        assert r["authors"] == ["Grace Hopper", "Edsger Dijkstra"]
        assert r["citation_count"] == 7

    def test_abstract_falls_back_to_description_field(self):
        payload = {"results": [{"title": "T", "description": "Desc here"}]}
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(payload=payload)):
            results = engine.search("a sentence long enough to scan")
        assert results[0]["source_snippet"] == "Desc here"

    @pytest.mark.parametrize("payload", [
        {"results": None},
        {"results": "nope"},
        {"results": [None, 7, {"title": ""}, {"title": None}]},  # all junk
        {"totally": "wrong"},
        "a string root",
    ])
    def test_hostile_payloads_never_raise(self, payload):
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(payload=payload)):
            assert engine.search("a sentence long enough to scan") == []

    @pytest.mark.parametrize("status", [401, 403, 500, 503])
    def test_auth_and_server_errors_return_empty(self, status):
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(status_code=status)) as get:
            assert engine.search("a sentence long enough to scan") == []
        assert get.call_count == 1  # no blind retries on 401/5xx

    def test_429_retries_with_backoff_then_gives_up(self, core_key):
        engine = CoreEngine()
        engine.min_interval = 0  # isolate the 429 waits from rate limiting
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(status_code=429)) as get:
            assert engine.search("a sentence long enough to scan") == []
        assert get.call_count == engine.max_retries
        assert core_key == [2, 4]  # 2*(attempt+1)

    def test_malformed_json_returns_empty(self):
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(malformed=True)):
            assert engine.search("a sentence long enough to scan") == []

    def test_network_error_returns_empty(self):
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   side_effect=requests.exceptions.ConnectionError("refused")):
            assert engine.search("a sentence long enough to scan") == []

    def test_query_truncated_and_limit_capped(self):
        engine = CoreEngine()
        with patch("services.core_engine.requests.get",
                   return_value=FakeResp(payload=CORE_GOOD)) as get:
            engine.search("z" * 900, limit=50)
        assert len(get.call_args.kwargs["params"]["q"]) == 200
        assert get.call_args.kwargs["params"]["limit"] == 3


# ---------------------------------------------------------------------------
# Plagiarism engine wiring
# ---------------------------------------------------------------------------


class TestPlagiarismEngineWiring:
    def test_core_engine_registered_when_key_present(self, monkeypatch):
        monkeypatch.setenv("CORE_API_KEY", "core_test_key")
        from services.plagiarism_engine import PlagiarismEngine
        engine = PlagiarismEngine()
        names = [e.__class__.__name__ for e in engine.search_engines]
        assert "CoreEngine" in names
        assert "SemanticScholarEngine" in names

    def test_core_engine_absent_without_key(self, monkeypatch):
        monkeypatch.delenv("CORE_API_KEY", raising=False)
        from services.plagiarism_engine import PlagiarismEngine
        engine = PlagiarismEngine()
        names = [e.__class__.__name__ for e in engine.search_engines]
        assert "CoreEngine" not in names

    def test_registered_engines_all_expose_the_search_contract(self, monkeypatch):
        monkeypatch.setenv("CORE_API_KEY", "core_test_key")
        from services.plagiarism_engine import PlagiarismEngine
        engine = PlagiarismEngine()
        for eng in engine.search_engines:
            assert callable(getattr(eng, "search", None))
            # _safe_search calls search(sentence[:200]) with no limit arg
            with patch.object(type(eng), "search", return_value=[]) as s:
                assert engine._safe_search(eng, "x" * 500) == []
                s.assert_called_once_with("x" * 200)
