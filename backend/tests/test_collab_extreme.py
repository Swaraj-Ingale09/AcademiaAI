"""Extreme-condition tests for the Real-Time Collaboration integrity
engine (ultimate-feature-enhancement-plan #6).

Contracts locked here:
  1. The engine is total: empty documents, hostile unicode, None/junk
     contributions and non-list inputs never raise and never emit
     NaN/Inf. An EMPTY session reports engine "empty" with zero scores
     and NO early warning (a brand-new session must not flash red).
  2. Contribution shares are word-weighted, rounded to 1 decimal, sorted
     descending, and sum to ~100; an empty document yields [].
  3. Conflict detection flags pairwise duplication (>= 60% identical
     wording, >= 10 words each) and is bounded: <= 12 users compared,
     <= 400 words sampled per contributor (C(12,2) = 66 pairs max).
  4. Citation suggestions only fire on empirical claims lacking BOTH an
     in-text citation ((Author, Year) / [12]) and quotation marks; cap
     5; sentence truncated to 160 chars.
  5. Risk indicators are deterministic functions of explicit inputs
     (ai/similarity thresholds 50/70 and 60/80, missing citations at
     >= 100 words, uneven share >= 80% with 2+ contributors, single
     author at >= 200 words).
  6. Endpoints: authenticated + email-verified on ALL four routes;
     JSON-object bodies only; title <= 200 chars; contribution 1..20,000
     chars and <= 500 edits and <= 200,000 total chars (exact
     boundaries); membership required to READ (non-member 404
     byte-identical to missing); contributing requires membership OR
     the join code (wrong code == missing session, 404); join codes are
     6-char [A-Z0-9] and unique; per-user session cap 100.
  7. Everything is offline: no LLM call, no network socket — snapshots
     are safe to poll every 5s (payload carries the ``polling``
     descriptor). Deterministic: two consecutive snapshots are equal.
"""

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from unittest.mock import patch
from rest_framework.test import APIClient

from services.collab import (
    POLLING,
    SINGLE_AUTHOR_MIN_WORDS,
    analyze,
    citation_suggestions,
    contribution_shares,
    document_text,
    pairwise_conflicts,
    risk_indicators,
    shared_integrity,
    validate_contribution,
    word_count,
)

BASE = "/api/plagiarism/collab"
CREATE_URL = f"{BASE}/sessions/"
LIST_URL = f"{BASE}/sessions/list/"


def snapshot_url(session_id):
    return f"{BASE}/sessions/{session_id}/"


def contribute_url(session_id):
    return f"{BASE}/sessions/{session_id}/contribute/"


# 15 words (>= the 10-word conflict floor).
IDENTICAL_TEXT = (
    "The methodology section explains every step of the procedure in "
    "identical detail for both collaborators."
)
TEXT_A = (
    "Yesterday our group met in the library to divide the remaining "
    "chapters between us."
)
TEXT_B = (
    "I will handle the methods section while you revise the discussion "
    "tomorrow morning."
)

CLAIM_SENTENCE = (
    "Research shows that students who outline before writing produce "
    "clearer essays."
)

# 109 words (>= the 100-word missing-citation floor), one uncited claim.
CLAIM_TEXT = " ".join([
    "Writing an academic essay takes planning and patience from every "
    "student involved in the project.",
    "Most people begin by gathering sources and reading them carefully.",
    CLAIM_SENTENCE,
    "The outline then becomes a map for the whole paper.",
    "Each section follows from the one before it without gaps.",
    "Writers revise their paragraphs until the argument reads smoothly.",
    "Peer reviewers often point out weak transitions between ideas.",
    "Revision is therefore a normal part of the writing process.",
    "A final proofread catches spelling mistakes and awkward phrasing.",
    "Students who skip this step usually regret it later.",
])


def make_contribution(user_id, text):
    return SimpleNamespace(user_id=user_id, text=text)


def make_session(session_id=1):
    return SimpleNamespace(
        id=session_id,
        title="Joint essay",
        join_code="AB12CD",
        created_by_id=7,
        created_at=datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
    )


@pytest.fixture
def session(auth_client):
    resp = auth_client.post(CREATE_URL, {"title": "Joint essay"},
                            format="json")
    assert resp.status_code == 200, resp.data
    return resp.data["session"]


@pytest.fixture
def other_client(db, second_user):
    """A SEPARATE APIClient authenticated as second_user."""
    client = APIClient()
    client.force_authenticate(user=second_user)
    return client


@pytest.fixture
def interloper_client(db, premium_user):
    client = APIClient()
    client.force_authenticate(user=premium_user)
    return client


# ---------------------------------------------------------------------------
# 1. word counting
# ---------------------------------------------------------------------------

class TestWordCount:
    @pytest.mark.parametrize("text,expected", [
        ("", 0), (None, 0), (42, 0), ("   \n\t ", 0),
        ("one", 1), ("one two three", 3),
        ("  spaced   out \n words ", 3),
        ("\U0001F600 \U0001F680 \U0001F680", 3),
        ("uno dos tres", 3),
    ])
    def test_counts(self, text, expected):
        assert word_count(text) == expected

    def test_rtl_text_counted(self):
        assert word_count("\u0647\u0630\u0627 \u0646\u0635 \u0639\u0631\u0628\u064a") == 3


# ---------------------------------------------------------------------------
# 2. document assembly
# ---------------------------------------------------------------------------

class TestDocumentText:
    def test_empty_list(self):
        assert document_text([]) == ""

    def test_non_list_input(self):
        assert document_text(None) == ""
        assert document_text("junk") == ""
        assert document_text(42) == ""

    def test_joins_in_order(self):
        contributions = [
            make_contribution(1, "First section."),
            make_contribution(2, "Second section."),
        ]
        assert document_text(contributions) == "First section.\n\nSecond section."

    def test_skips_missing_and_non_string_text(self):
        contributions = [
            make_contribution(1, "Kept."),
            SimpleNamespace(user_id=2),
            SimpleNamespace(user_id=3, text=None),
            make_contribution(4, ""),
        ]
        assert document_text(contributions) == "Kept."


# ---------------------------------------------------------------------------
# 3. contribution shares
# ---------------------------------------------------------------------------

class TestContributionShares:
    def test_empty(self):
        assert contribution_shares([]) == []

    def test_non_list_input(self):
        assert contribution_shares(None) == []
        assert contribution_shares("junk") == []

    def test_single_contributor_full_share(self):
        shares = contribution_shares([make_contribution(1, TEXT_A)])
        assert shares == [{
            "user_id": 1, "words": 14, "percent": 100.0,
        }]

    def test_word_weighted_split(self):
        shares = contribution_shares([
            make_contribution(1, TEXT_A),        # 14 words
            make_contribution(2, IDENTICAL_TEXT),  # 15 words
        ])
        assert shares[0]["user_id"] == 2
        assert shares[0]["percent"] == 51.7
        assert shares[1]["user_id"] == 1
        assert shares[1]["percent"] == 48.3
        assert round(sum(s["percent"] for s in shares), 1) == 100.0

    def test_same_user_accumulates(self):
        shares = contribution_shares([
            make_contribution(1, TEXT_A),
            make_contribution(1, TEXT_B),
        ])
        assert len(shares) == 1
        assert shares[0]["words"] == 14 + 13
        assert shares[0]["percent"] == 100.0

    def test_zero_words_all_zero_percent(self):
        shares = contribution_shares([
            make_contribution(1, ""), make_contribution(2, None),
        ])
        assert shares
        assert all(s["percent"] == 0.0 for s in shares)

    def test_hostile_contribution_objects(self):
        shares = contribution_shares([
            None, 42, SimpleNamespace(), object(),
        ])
        assert isinstance(shares, list)

    def test_sorted_descending(self):
        shares = contribution_shares([
            make_contribution(1, "one two"),
            make_contribution(2, "a b c d e f g h"),
            make_contribution(3, "x y z"),
        ])
        percents = [s["percent"] for s in shares]
        assert percents == sorted(percents, reverse=True)


# ---------------------------------------------------------------------------
# 4. conflict detection
# ---------------------------------------------------------------------------

class TestPairwiseConflicts:
    def test_empty_and_hostile(self):
        assert pairwise_conflicts({}) == []
        assert pairwise_conflicts(None) == []
        assert pairwise_conflicts("junk") == []

    def test_identical_text_conflicts(self):
        conflicts = pairwise_conflicts({
            1: IDENTICAL_TEXT, 2: IDENTICAL_TEXT,
        })
        assert len(conflicts) == 1
        conflict = conflicts[0]
        assert conflict["user_a"] == 1
        assert conflict["user_b"] == 2
        assert conflict["overlap"] == 100.0
        assert "duplicated" in conflict["reason"]

    def test_distinct_text_no_conflict(self):
        assert pairwise_conflicts({1: TEXT_A, 2: TEXT_B}) == []

    def test_below_word_floor_ignored(self):
        short = "one two three four five"   # 5 < 10 words
        assert pairwise_conflicts({1: short, 2: short}) == []

    def test_one_side_too_short_ignored(self):
        assert pairwise_conflicts({
            1: IDENTICAL_TEXT, 2: "just five words here",
        }) == []

    def test_capped_at_twelve_users(self):
        same = IDENTICAL_TEXT
        conflicts = pairwise_conflicts({i: same for i in range(1, 16)})
        assert len(conflicts) == 66          # C(12, 2)

    def test_conflicts_sorted_by_overlap_desc(self):
        conflicts = pairwise_conflicts({
            1: IDENTICAL_TEXT,
            2: IDENTICAL_TEXT,
            3: TEXT_A,
            4: TEXT_A,
        })
        overlaps = [c["overlap"] for c in conflicts]
        assert overlaps == sorted(overlaps, reverse=True)

    def test_hostile_values_filtered(self):
        assert pairwise_conflicts({1: None, 2: 42, 3: ["x"]}) == []

    def test_deterministic(self):
        data = {1: IDENTICAL_TEXT, 2: IDENTICAL_TEXT, 3: TEXT_A}
        assert pairwise_conflicts(data) == pairwise_conflicts(data)


# ---------------------------------------------------------------------------
# 5. citation suggestions
# ---------------------------------------------------------------------------

class TestCitationSuggestions:
    def test_fixture_is_long_enough_for_citation_floor(self):
        # The missing-citation indicator needs >= 100 words.
        assert word_count(CLAIM_TEXT) >= 100

    def test_uncited_claim_suggested(self):
        suggestions = citation_suggestions(CLAIM_TEXT)
        assert len(suggestions) == 1
        assert "Research shows" in suggestions[0]["sentence"]
        assert "citation" in suggestions[0]["reason"]

    def test_cited_claim_skipped(self):
        text = CLAIM_TEXT.replace(
            "clearer essays.", "clearer essays (Smith, 2020)."
        )
        assert citation_suggestions(text) == []

    def test_numeric_citation_skipped(self):
        text = CLAIM_TEXT.replace("clearer essays.", "clearer essays [12].")
        assert citation_suggestions(text) == []

    def test_quoted_claim_skipped(self):
        text = CLAIM_TEXT.replace(
            CLAIM_SENTENCE, f'He argued: "{CLAIM_SENTENCE}"'
        )
        assert citation_suggestions(text) == []

    def test_no_claims_no_suggestions(self):
        assert citation_suggestions(TEXT_A) == []

    @pytest.mark.parametrize("text", [None, "", "   ", 42, [], {}])
    def test_hostile_input(self, text):
        assert citation_suggestions(text) == []

    def test_capped_at_five(self):
        text = " ".join([CLAIM_SENTENCE] * 9)
        assert len(citation_suggestions(text)) == 5

    def test_long_sentence_truncated(self):
        long_claim = "Research shows " + "extremely verbose words " * 20 + "results."
        suggestions = citation_suggestions(long_claim)
        assert suggestions
        assert len(suggestions[0]["sentence"]) <= 163   # 160 + "..."

    def test_deterministic(self):
        assert citation_suggestions(CLAIM_TEXT) == citation_suggestions(CLAIM_TEXT)


# ---------------------------------------------------------------------------
# 6. risk indicators
# ---------------------------------------------------------------------------

class TestRiskIndicators:
    def _indicators(self, **overrides):
        base = dict(ai_score=0.0, similarity_risk=0.0, text=TEXT_A,
                    shares=[{"user_id": 1, "words": 14, "percent": 100.0}])
        base.update(overrides)
        return risk_indicators(**base)

    def test_all_clear_empty(self):
        assert self._indicators() == []

    @pytest.mark.parametrize("score,level", [
        (75.0, "high"), (70.0, "high"),
        (55.0, "elevated"), (50.0, "elevated"),
        (49.9, None), (0.0, None),
    ])
    def test_ai_thresholds(self, score, level):
        indicators = self._indicators(ai_score=score)
        hit = [i for i in indicators if i["indicator"] == "ai_likelihood"]
        if level is None:
            assert hit == []
        else:
            assert hit and hit[0]["level"] == level

    @pytest.mark.parametrize("score,level", [
        (85.0, "high"), (80.0, "high"),
        (65.0, "elevated"), (60.0, "elevated"),
        (59.9, None), (0.0, None),
    ])
    def test_similarity_thresholds(self, score, level):
        indicators = self._indicators(similarity_risk=score)
        hit = [i for i in indicators if i["indicator"] == "similarity_risk"]
        if level is None:
            assert hit == []
        else:
            assert hit and hit[0]["level"] == level

    def test_missing_citations_at_hundred_words(self):
        indicators = self._indicators(text=CLAIM_TEXT)
        hit = [i for i in indicators
               if i["indicator"] == "missing_citations"]
        assert hit and hit[0]["level"] == "elevated"

    def test_citations_present_no_indicator(self):
        text = CLAIM_TEXT.replace(
            "clearer essays.", "clearer essays (Smith, 2020)."
        )
        indicators = self._indicators(text=text)
        assert [i for i in indicators
                if i["indicator"] == "missing_citations"] == []

    def test_short_text_no_citation_indicator(self):
        indicators = self._indicators(text=TEXT_A)   # 14 < 100 words
        assert [i for i in indicators
                if i["indicator"] == "missing_citations"] == []

    def test_uneven_contribution(self):
        indicators = self._indicators(shares=[
            {"user_id": 1, "words": 90, "percent": 90.0},
            {"user_id": 2, "words": 10, "percent": 10.0},
        ])
        hit = [i for i in indicators
               if i["indicator"] == "uneven_contribution"]
        assert hit and hit[0]["level"] == "info"
        assert "90%" in hit[0]["note"]

    def test_even_contribution_no_indicator(self):
        indicators = self._indicators(shares=[
            {"user_id": 1, "words": 50, "percent": 50.0},
            {"user_id": 2, "words": 50, "percent": 50.0},
        ])
        assert [i for i in indicators
                if i["indicator"] == "uneven_contribution"] == []

    def test_single_author_at_two_hundred_words(self):
        text = " ".join(["sentence with several words in it."] * 40)  # 240
        assert word_count(text) >= SINGLE_AUTHOR_MIN_WORDS
        indicators = self._indicators(
            text=text,
            shares=[{"user_id": 1, "words": word_count(text),
                     "percent": 100.0}],
        )
        hit = [i for i in indicators if i["indicator"] == "single_author"]
        assert hit and hit[0]["level"] == "info"

    def test_single_author_short_doc_no_indicator(self):
        indicators = self._indicators(
            shares=[{"user_id": 1, "words": 14, "percent": 100.0}]
        )
        assert [i for i in indicators
                if i["indicator"] == "single_author"] == []

    @pytest.mark.parametrize("kwargs", [
        dict(ai_score=float("nan")),
        dict(ai_score=float("inf")),
        dict(similarity_risk=float("nan"), text=None),
        dict(text=None, shares=None),
        dict(shares="junk"),
    ])
    def test_hostile_inputs_never_raise(self, kwargs):
        base = dict(ai_score=0.0, similarity_risk=0.0, text=TEXT_A,
                    shares=[])
        base.update(kwargs)
        result = risk_indicators(**base)
        assert isinstance(result, list)

    def test_deterministic(self):
        assert self._indicators(ai_score=80.0) == self._indicators(ai_score=80.0)


# ---------------------------------------------------------------------------
# 7. shared integrity (offline PIA)
# ---------------------------------------------------------------------------

class TestSharedIntegrity:
    def test_empty_document_reports_empty_engine(self):
        result = shared_integrity("")
        assert result == {
            "engine": "empty",
            "word_count": 0,
            "similarity_risk": 0.0,
            "ai_score": 0.0,
            "early_warning": False,
            "warning_reasons": [],
        }

    @pytest.mark.parametrize("text", [None, "", "   ", [], {}])
    def test_hostile_input_is_empty_engine(self, text):
        result = shared_integrity(text)
        assert result["engine"] == "empty"
        assert result["early_warning"] is False

    def test_normal_text_heuristic_bounded(self):
        result = shared_integrity(CLAIM_TEXT)
        assert result["engine"] == "heuristic"
        assert result["word_count"] == word_count(CLAIM_TEXT)
        assert 0.0 <= result["similarity_risk"] <= 100.0
        assert 0.0 <= result["ai_score"] <= 100.0
        assert isinstance(result["early_warning"], bool)
        assert isinstance(result["warning_reasons"], list)

    def test_deterministic(self):
        assert shared_integrity(CLAIM_TEXT) == shared_integrity(CLAIM_TEXT)

    @pytest.mark.parametrize("text", [
        "\U0001F600 " * 60,
        "plain words with no punctuation at all " * 5,
    ])
    def test_hostile_text_never_raises(self, text):
        result = shared_integrity(text)
        assert 0.0 <= result["similarity_risk"] <= 100.0
        assert 0.0 <= result["ai_score"] <= 100.0


# ---------------------------------------------------------------------------
# 8. analyze() — full snapshot shape
# ---------------------------------------------------------------------------

class TestAnalyze:
    TOP_KEYS = {
        "success", "session", "contributors", "integrity", "conflicts",
        "risk_indicators", "citation_suggestions", "polling",
    }
    SESSION_KEYS = {
        "id", "title", "join_code", "created_by", "created_at",
        "updated_at", "contribution_count",
    }
    INTEGRITY_KEYS = {
        "engine", "word_count", "similarity_risk", "ai_score",
        "early_warning", "warning_reasons",
    }

    def test_empty_session_shape(self):
        result = analyze(make_session(), [], lambda uid: f"u{uid}")
        assert set(result) == self.TOP_KEYS
        assert set(result["session"]) == self.SESSION_KEYS
        assert set(result["integrity"]) == self.INTEGRITY_KEYS
        assert result["success"] is True
        assert result["session"]["contribution_count"] == 0
        assert result["contributors"] == []
        assert result["conflicts"] == []
        assert result["risk_indicators"] == []
        assert result["citation_suggestions"] == []
        assert result["integrity"]["engine"] == "empty"
        assert result["polling"] == POLLING

    def test_contributors_get_usernames(self):
        contributions = [
            make_contribution(1, TEXT_A),    # 14 words
            make_contribution(2, TEXT_B),    # 13 words
        ]
        result = analyze(make_session(), contributions,
                         lambda uid: f"user-{uid}")
        assert [c["username"] for c in result["contributors"]] == [
            "user-1", "user-2"      # 14 words before 13
        ]
        assert set(result["contributors"][0]) == {
            "user_id", "words", "percent", "username",
        }

    def test_conflicts_get_usernames(self):
        contributions = [
            make_contribution(1, IDENTICAL_TEXT),
            make_contribution(2, IDENTICAL_TEXT),
        ]
        result = analyze(make_session(), contributions,
                         lambda uid: f"name-{uid}")
        assert len(result["conflicts"]) == 1
        assert result["conflicts"][0]["user_a_name"] == "name-1"
        assert result["conflicts"][0]["user_b_name"] == "name-2"
        assert set(result["conflicts"][0]) == {
            "user_a", "user_b", "overlap", "reason",
            "user_a_name", "user_b_name",
        }

    def test_hostile_contributions_never_raise(self):
        result = analyze(
            make_session(),
            [None, 42, SimpleNamespace(), SimpleNamespace(text=None)],
            lambda uid: "x",
        )
        assert result["success"] is True
        assert result["integrity"]["engine"] == "empty"

    def test_non_list_contributions(self):
        result = analyze(make_session(), None, lambda uid: "x")
        assert result["session"]["contribution_count"] == 0

    def test_deterministic(self):
        contributions = [make_contribution(1, CLAIM_TEXT)]
        first = analyze(make_session(), contributions, lambda uid: "u")
        second = analyze(make_session(), contributions, lambda uid: "u")
        assert first == second

    def test_json_serialisable(self):
        result = analyze(make_session(),
                         [make_contribution(1, CLAIM_TEXT)],
                         lambda uid: "u")
        payload = json.dumps(result)
        assert json.loads(payload)["success"] is True

    def test_polling_descriptor_locked(self):
        result = analyze(make_session(), [], lambda uid: "u")
        assert set(result["polling"]) == {"transport", "interval_ms", "note"}
        assert result["polling"]["transport"] == "rest"
        assert result["polling"]["interval_ms"] == 5000
        assert "WebSocket" in result["polling"]["note"]


# ---------------------------------------------------------------------------
# 9. validate_contribution guards
# ---------------------------------------------------------------------------

class TestValidateContribution:
    def _validate(self, text, **overrides):
        base = dict(total_chars=0, contribution_count=0,
                    max_chars=20_000, max_total_chars=200_000,
                    max_contributions=500)
        base.update(overrides)
        return validate_contribution(text, **base)

    @pytest.mark.parametrize("text", [None, 42, [], {}, True, b"x"])
    def test_non_string_rejected(self, text):
        assert self._validate(text) == "text must be a string."

    def test_empty_text_rejected(self):
        assert "at least 1 word" in self._validate("")

    def test_whitespace_only_rejected(self):
        assert "at least 1 word" in self._validate("   \n\t ")

    def test_single_word_accepted(self):
        assert self._validate("hello") is None

    def test_exact_max_chars_accepted(self):
        assert self._validate("x" * 20_000) is None

    def test_one_char_over_max_rejected(self):
        error = self._validate("x" * 20_001)
        assert "20,001" not in error          # message shows the limit
        assert "20,000" in error

    def test_contribution_cap(self):
        error = self._validate("hello", contribution_count=500)
        assert "already has 500 contributions" in error

    def test_one_below_contribution_cap(self):
        assert self._validate("hello", contribution_count=499) is None

    def test_total_cap_exact_boundary(self):
        assert self._validate("x" * 100, total_chars=199_900) is None
        error = self._validate("x" * 101, total_chars=199_900)
        assert "capped at" in error

    def test_min_words_override(self):
        error = validate_contribution(
            "one two", total_chars=0, contribution_count=0,
            max_chars=100, max_total_chars=100, max_contributions=5,
            min_words=3,
        )
        assert "at least 3 words" in error


# ---------------------------------------------------------------------------
# 10. models (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestModels:
    def test_contribution_ordering_by_sequence(self, user):
        from plagiarism.collab_models import (
            CollabContribution, CollabSession,
        )
        session = CollabSession.objects.create(
            title="t", created_by=user, join_code="ORDER01"
        )
        for seq in (2, 0, 1):
            CollabContribution.objects.create(
                session=session, user=user, text=f"section {seq}",
                word_count=2, sequence=seq,
            )
        assert [c.sequence for c in session.contributions.all()] == [0, 1, 2]

    def test_join_code_unique(self, user, second_user):
        from django.db import transaction
        from plagiarism.collab_models import CollabSession
        CollabSession.objects.create(
            title="a", created_by=user, join_code="DUP0001"
        )
        with transaction.atomic():
            with pytest.raises(Exception):
                CollabSession.objects.create(
                    title="b", created_by=second_user, join_code="DUP0001"
                )

    def test_str_representations(self, user):
        from plagiarism.collab_models import (
            CollabContribution, CollabSession,
        )
        session = CollabSession.objects.create(
            title="Joint essay", created_by=user, join_code="STR0001"
        )
        contribution = CollabContribution.objects.create(
            session=session, user=user, text="words here",
            word_count=2, sequence=0,
        )
        assert "Joint essay" in str(session)
        assert "STR0001" in str(session)
        assert "user" in str(contribution)


# ---------------------------------------------------------------------------
# 11. create endpoint
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestCreateEndpoint:
    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.post(CREATE_URL, {"title": "t"}, format="json")
        assert resp.status_code in (401, 403)

    def test_unverified_email_rejected(self, api_client, db):
        from django.contrib.auth import get_user_model
        unverified = get_user_model().objects.create_user(
            email="unverified-collab@test.com", username="unverified-c",
            password="testpass123", email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        resp = api_client.post(CREATE_URL, {"title": "t"}, format="json")
        assert resp.status_code == 403
        assert "verify" in str(resp.data).lower()

    @pytest.mark.parametrize("body", [[1, 2], "string", 42, True])
    def test_non_object_body_400(self, auth_client, body):
        # NOTE: a ``None`` body arrives as an empty (valid) JSON object
        # — that is the default-title case below, not a malformed body.
        resp = auth_client.post(CREATE_URL, body, format="json")
        assert resp.status_code == 400

    @pytest.mark.parametrize("title", [42, None, ["x"], {"t": 1}, True])
    def test_non_string_title_400(self, auth_client, title):
        resp = auth_client.post(CREATE_URL, {"title": title}, format="json")
        assert resp.status_code == 400
        assert "title must be a string" in resp.data["error"]

    def test_title_at_limit_accepted(self, auth_client):
        resp = auth_client.post(CREATE_URL, {"title": "x" * 200},
                                format="json")
        assert resp.status_code == 200, resp.data
        assert resp.data["session"]["title"] == "x" * 200

    def test_title_over_limit_rejected(self, auth_client):
        resp = auth_client.post(CREATE_URL, {"title": "x" * 201},
                                format="json")
        assert resp.status_code == 400
        assert "200" in resp.data["error"]

    @pytest.mark.parametrize("body", [{}, {"title": ""}, {"title": "   "}])
    def test_missing_or_blank_title_defaults(self, auth_client, body):
        resp = auth_client.post(CREATE_URL, body, format="json")
        assert resp.status_code == 200
        assert resp.data["session"]["title"] == "Untitled collaboration"

    def test_happy_path_contract(self, auth_client, user):
        resp = auth_client.post(CREATE_URL, {"title": "Joint essay"},
                                format="json")
        assert resp.status_code == 200, resp.data
        data = resp.data
        assert set(data) == {"success", "session", "polling"}
        assert data["success"] is True
        assert set(data["session"]) == {
            "id", "title", "join_code", "created_by", "created_at",
            "updated_at", "contribution_count",
        }
        assert data["session"]["title"] == "Joint essay"
        assert data["session"]["created_by"] == user.id
        assert data["session"]["contribution_count"] == 0
        assert data["polling"]["transport"] == "rest"

    def test_join_code_format_and_owner(self, auth_client, user):
        resp = auth_client.post(CREATE_URL, {"title": "t"}, format="json")
        code = resp.data["session"]["join_code"]
        assert re.fullmatch(r"[A-Z0-9]{6}", code)
        assert resp.data["session"]["created_by"] == user.id

    def test_join_codes_unique_across_sessions(self, auth_client):
        codes = set()
        for _ in range(5):
            resp = auth_client.post(CREATE_URL, {"title": "t"},
                                    format="json")
            assert resp.status_code == 200
            codes.add(resp.data["session"]["join_code"])
        assert len(codes) == 5

    def test_session_cap_enforced(self, auth_client, user):
        from plagiarism.collab_models import CollabSession
        for i in range(100):
            CollabSession.objects.create(
                title=f"s{i}", created_by=user, join_code=f"CAP{i:04d}"
            )
        resp = auth_client.post(CREATE_URL, {"title": "one more"},
                                format="json")
        assert resp.status_code == 400
        assert "100" in resp.data["error"]

    def test_response_json_serialisable(self, auth_client):
        resp = auth_client.post(CREATE_URL, {"title": "t"}, format="json")
        payload = json.dumps(resp.json())
        assert json.loads(payload)["success"] is True

    def test_never_calls_the_llm(self, auth_client):
        with patch("services.groq_service._call_groq") as llm:
            resp = auth_client.post(CREATE_URL, {"title": "t"},
                                    format="json")
        assert resp.status_code == 200
        llm.assert_not_called()

    def test_never_touches_the_network(self, auth_client):
        import requests.sessions
        with patch.object(
            requests.sessions.Session, "request",
            side_effect=AssertionError("offline only"),
        ):
            resp = auth_client.post(CREATE_URL, {"title": "t"},
                                    format="json")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# 12. list endpoint
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestListEndpoint:
    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.get(LIST_URL)
        assert resp.status_code in (401, 403)

    def test_empty_list(self, auth_client):
        resp = auth_client.get(LIST_URL)
        assert resp.status_code == 200
        assert resp.data == {"success": True, "sessions": []}

    def test_lists_only_my_sessions(self, auth_client, other_client):
        auth_client.post(CREATE_URL, {"title": "mine"}, format="json")
        other_client.post(CREATE_URL, {"title": "theirs"}, format="json")
        resp = auth_client.get(LIST_URL)
        assert resp.status_code == 200
        titles = [s["title"] for s in resp.data["sessions"]]
        assert titles == ["mine"]

    def test_session_shape(self, auth_client, user):
        auth_client.post(CREATE_URL, {"title": "t"}, format="json")
        resp = auth_client.get(LIST_URL)
        entry = resp.data["sessions"][0]
        assert set(entry) == {
            "id", "title", "join_code", "created_by", "created_at",
            "updated_at", "contribution_count",
        }
        assert entry["created_by"] == user.id
        assert entry["contribution_count"] == 0

    def test_contribution_count_reflected(self, auth_client, session):
        auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        resp = auth_client.get(LIST_URL)
        assert resp.data["sessions"][0]["contribution_count"] == 1

    def test_never_calls_the_llm(self, auth_client):
        with patch("services.groq_service._call_groq") as llm:
            assert auth_client.get(LIST_URL).status_code == 200
        llm.assert_not_called()


# ---------------------------------------------------------------------------
# 13. snapshot endpoint
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestSnapshotEndpoint:
    def test_unauthenticated_rejected(self, session):
        # Fresh client: the shared api_client is force-authenticated by
        # the ``session`` fixture.
        resp = APIClient().get(snapshot_url(session["id"]))
        assert resp.status_code in (401, 403)

    def test_unverified_email_rejected(self, api_client, session, db):
        from django.contrib.auth import get_user_model
        unverified = get_user_model().objects.create_user(
            email="unverified-snap@test.com", username="unverified-s",
            password="testpass123", email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        resp = api_client.get(snapshot_url(session["id"]))
        assert resp.status_code == 403

    def test_missing_session_404(self, auth_client):
        resp = auth_client.get(snapshot_url(999_999))
        assert resp.status_code == 404
        assert resp.data == {"error": "Session not found"}

    def test_non_member_404_identical_to_missing(
        self, auth_client, interloper_client, session
    ):
        missing = auth_client.get(snapshot_url(999_999))
        foreign = interloper_client.get(snapshot_url(session["id"]))
        assert foreign.status_code == 404
        assert foreign.data == missing.data

    def test_fresh_session_empty_contract(self, auth_client, session):
        resp = auth_client.get(snapshot_url(session["id"]))
        assert resp.status_code == 200, resp.data
        data = resp.data
        assert set(data) == {
            "success", "session", "contributors", "integrity", "conflicts",
            "risk_indicators", "citation_suggestions", "polling",
        }
        assert data["session"]["title"] == "Joint essay"
        assert data["session"]["contribution_count"] == 0
        assert data["contributors"] == []
        assert data["conflicts"] == []
        assert data["integrity"]["engine"] == "empty"
        assert data["integrity"]["early_warning"] is False
        assert data["risk_indicators"] == []
        assert data["citation_suggestions"] == []

    def test_member_contributor_can_read(
        self, auth_client, session, other_client
    ):
        other_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_B, "join_code": session["join_code"]},
            format="json",
        )
        resp = auth_client.get(snapshot_url(session["id"]))
        assert resp.status_code == 200
        assert resp.data["session"]["contribution_count"] == 1

    def test_deterministic_consecutive_snapshots(
        self, auth_client, session
    ):
        auth_client.post(
            contribute_url(session["id"]), {"text": CLAIM_TEXT},
            format="json",
        )
        first = auth_client.get(snapshot_url(session["id"]))
        second = auth_client.get(snapshot_url(session["id"]))
        assert first.data == second.data

    def test_response_json_serialisable(self, auth_client, session):
        auth_client.post(
            contribute_url(session["id"]), {"text": CLAIM_TEXT},
            format="json",
        )
        resp = auth_client.get(snapshot_url(session["id"]))
        payload = json.dumps(resp.json())
        assert json.loads(payload)["success"] is True

    def test_never_calls_the_llm(self, auth_client, session):
        with patch("services.groq_service._call_groq") as llm:
            resp = auth_client.get(snapshot_url(session["id"]))
        assert resp.status_code == 200
        llm.assert_not_called()

    def test_never_touches_the_network(self, auth_client, session):
        import requests.sessions
        with patch.object(
            requests.sessions.Session, "request",
            side_effect=AssertionError("offline only"),
        ):
            resp = auth_client.get(snapshot_url(session["id"]))
        assert resp.status_code == 200

    def test_throttle_scope_is_collab_poll(self):
        from plagiarism.collab_views import CollabSessionSnapshotView
        assert CollabSessionSnapshotView.throttle_scope == "collab_poll"


# ---------------------------------------------------------------------------
# 14. contribute endpoint
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestContributeEndpoint:
    def test_unauthenticated_rejected(self, session):
        resp = APIClient().post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        assert resp.status_code in (401, 403)

    @pytest.mark.parametrize("body", [[1, 2], "string", 42, None, True])
    def test_non_object_body_400(self, auth_client, session, body):
        resp = auth_client.post(
            contribute_url(session["id"]), body, format="json"
        )
        assert resp.status_code == 400

    @pytest.mark.parametrize("text", [None, 123, ["a"], {"t": 1}, True])
    def test_non_string_text_400(self, auth_client, session, text):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": text}, format="json"
        )
        assert resp.status_code == 400
        assert "text must be a string" in resp.data["error"]

    @pytest.mark.parametrize("text", ["", "   \n\t"])
    def test_empty_text_400(self, auth_client, session, text):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": text}, format="json"
        )
        assert resp.status_code == 400
        assert "at least 1 word" in resp.data["error"]

    def test_single_word_accepted(self, auth_client, session):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": "hello"}, format="json"
        )
        assert resp.status_code == 200, resp.data

    def test_exact_max_chars_accepted(self, auth_client, session):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": "word " * 4000},
            format="json",
        )   # exactly 20,000 characters
        assert resp.status_code == 200, resp.data

    def test_one_char_over_max_rejected(self, auth_client, session):
        resp = auth_client.post(
            contribute_url(session["id"]),
            {"text": "word " * 4000 + "x"}, format="json",
        )   # 20,001 characters
        assert resp.status_code == 400
        assert "20,000" in resp.data["error"]

    def test_missing_session_404(self, auth_client):
        resp = auth_client.post(
            contribute_url(999_999), {"text": TEXT_A}, format="json"
        )
        assert resp.status_code == 404
        assert resp.data == {"error": "Session not found"}

    def test_non_member_without_code_404(
        self, auth_client, interloper_client, session
    ):
        missing = auth_client.post(
            contribute_url(999_999), {"text": TEXT_A}, format="json"
        )
        resp = interloper_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        assert resp.status_code == 404
        assert resp.data == missing.data

    @pytest.mark.parametrize("code", ["WRONG1", "", 12345, None, ["AB12CD"]])
    def test_wrong_code_404_identical_to_missing(
        self, auth_client, interloper_client, session, code
    ):
        missing = auth_client.post(
            contribute_url(999_999), {"text": TEXT_A}, format="json"
        )
        resp = interloper_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_A, "join_code": code}, format="json",
        )
        assert resp.status_code == 404
        assert resp.data == missing.data

    def test_join_with_correct_code(self, auth_client, session,
                                    other_client):
        resp = other_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_B, "join_code": session["join_code"]},
            format="json",
        )
        assert resp.status_code == 200, resp.data
        assert resp.data["session"]["contribution_count"] == 1

    def test_join_code_case_insensitive(self, auth_client, session,
                                        other_client):
        resp = other_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_B,
             "join_code": session["join_code"].lower()},
            format="json",
        )
        assert resp.status_code == 200, resp.data

    def test_member_does_not_need_code(self, auth_client, session):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        assert resp.status_code == 200

    def test_happy_path_contract(self, auth_client, user, session):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        assert resp.status_code == 200, resp.data
        data = resp.data
        assert set(data) == {
            "success", "session", "contributors", "integrity", "conflicts",
            "risk_indicators", "citation_suggestions", "polling",
        }
        assert data["session"]["contribution_count"] == 1
        assert len(data["contributors"]) == 1
        entry = data["contributors"][0]
        assert entry["user_id"] == user.id
        assert entry["username"] == "testuser"
        assert entry["words"] == 14
        assert entry["percent"] == 100.0
        assert data["integrity"]["word_count"] == 14
        assert data["integrity"]["engine"] == "heuristic"

    def test_sequence_accumulates(self, auth_client, session):
        auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_B}, format="json"
        )
        assert resp.data["session"]["contribution_count"] == 2
        assert resp.data["integrity"]["word_count"] == 14 + 13

    def test_updated_at_advances(self, auth_client, session):
        before = auth_client.get(
            snapshot_url(session["id"])
        ).data["session"]["updated_at"]
        auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        after = auth_client.get(
            snapshot_url(session["id"])
        ).data["session"]["updated_at"]
        assert after >= before

    def test_contribution_cap_via_monkeypatch(
        self, auth_client, session, monkeypatch
    ):
        monkeypatch.setattr("plagiarism.collab_views.MAX_CONTRIBUTIONS", 1)
        first = auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        assert first.status_code == 200
        second = auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_B}, format="json"
        )
        assert second.status_code == 400
        assert "already has 1 contribution" in second.data["error"]

    def test_total_chars_cap_via_monkeypatch(
        self, auth_client, session, monkeypatch
    ):
        monkeypatch.setattr("plagiarism.collab_views.MAX_TOTAL_CHARS", 50)
        first = auth_client.post(
            contribute_url(session["id"]), {"text": "x" * 40}, format="json"
        )
        assert first.status_code == 200
        second = auth_client.post(
            contribute_url(session["id"]), {"text": "y" * 40}, format="json"
        )
        assert second.status_code == 400
        assert "capped at" in second.data["error"]

    def test_total_chars_exact_boundary(self, auth_client, session):
        # 10 x 20,000 = 200,000 exactly -> allowed; the 11th -> 400.
        for i in range(10):
            resp = auth_client.post(
                contribute_url(session["id"]), {"text": "word " * 4000},
                format="json",
            )
            assert resp.status_code == 200, (i, resp.data)
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": "word " * 4000},
            format="json",
        )
        assert resp.status_code == 400
        assert "200,000" in resp.data["error"]

    def test_never_calls_the_llm(self, auth_client, session):
        with patch("services.groq_service._call_groq") as llm:
            resp = auth_client.post(
                contribute_url(session["id"]), {"text": CLAIM_TEXT},
                format="json",
            )
        assert resp.status_code == 200
        llm.assert_not_called()

    def test_never_touches_the_network(self, auth_client, session):
        import requests.sessions
        with patch.object(
            requests.sessions.Session, "request",
            side_effect=AssertionError("offline only"),
        ):
            resp = auth_client.post(
                contribute_url(session["id"]), {"text": CLAIM_TEXT},
                format="json",
            )
        assert resp.status_code == 200

    def test_throttle_scope_is_collab(self):
        from plagiarism.collab_views import (
            CollabContributeView, CollabSessionCreateView,
        )
        assert CollabContributeView.throttle_scope == "collab"
        assert CollabSessionCreateView.throttle_scope == "collab"

    def test_list_throttle_scope(self):
        from plagiarism.collab_views import CollabSessionListView
        assert CollabSessionListView.throttle_scope == "collab_poll"


# ---------------------------------------------------------------------------
# 15. end-to-end collaboration flows (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestCollabFlows:
    def test_two_authors_contribute_and_split(
        self, auth_client, other_client, session
    ):
        auth_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_A}, format="json",
        )
        resp = other_client.post(
            contribute_url(session["id"]),
            {"text": IDENTICAL_TEXT, "join_code": session["join_code"]},
            format="json",
        )
        contributors = resp.data["contributors"]
        assert len(contributors) == 2
        names = {c["username"] for c in contributors}
        assert names == {"testuser", "seconduser"}
        total = round(sum(c["percent"] for c in contributors), 1)
        assert total == 100.0
        assert resp.data["session"]["contribution_count"] == 2

    def test_duplicated_sections_flagged_as_conflict(
        self, auth_client, other_client, session
    ):
        auth_client.post(
            contribute_url(session["id"]),
            {"text": IDENTICAL_TEXT}, format="json",
        )
        resp = other_client.post(
            contribute_url(session["id"]),
            {"text": IDENTICAL_TEXT, "join_code": session["join_code"]},
            format="json",
        )
        conflicts = resp.data["conflicts"]
        assert len(conflicts) == 1
        assert conflicts[0]["overlap"] == 100.0
        assert conflicts[0]["user_a_name"] == "testuser"
        assert conflicts[0]["user_b_name"] == "seconduser"
        assert conflicts[0]["user_a"] < conflicts[0]["user_b"]

    def test_independent_sections_no_conflict(
        self, auth_client, other_client, session
    ):
        auth_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        resp = other_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_B, "join_code": session["join_code"]},
            format="json",
        )
        assert resp.data["conflicts"] == []

    def test_claim_text_surfaces_citations_and_missing_flag(
        self, auth_client, session
    ):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": CLAIM_TEXT},
            format="json",
        )
        assert resp.status_code == 200
        suggestions = resp.data["citation_suggestions"]
        assert suggestions and "Research shows" in suggestions[0]["sentence"]
        indicators = {i["indicator"] for i in resp.data["risk_indicators"]}
        assert "missing_citations" in indicators
        integrity = resp.data["integrity"]
        assert integrity["word_count"] == word_count(CLAIM_TEXT)
        assert 0 <= integrity["similarity_risk"] <= 100
        assert 0 <= integrity["ai_score"] <= 100
        assert isinstance(integrity["early_warning"], bool)

    def test_empty_session_has_no_false_alarm(self, auth_client, session):
        resp = auth_client.get(snapshot_url(session["id"]))
        assert resp.data["integrity"]["early_warning"] is False
        assert resp.data["risk_indicators"] == []
        assert resp.data["citation_suggestions"] == []

    def test_joined_member_keeps_access_without_code(
        self, auth_client, other_client, session
    ):
        other_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_B, "join_code": session["join_code"]},
            format="json",
        )
        # Once a member, reading no longer needs the code.
        assert other_client.get(
            snapshot_url(session["id"])
        ).status_code == 200
        # ...and neither does contributing again.
        resp = other_client.post(
            contribute_url(session["id"]), {"text": TEXT_A}, format="json"
        )
        assert resp.status_code == 200

    def test_session_survives_round_trip(
        self, auth_client, other_client, session
    ):
        auth_client.post(
            contribute_url(session["id"]), {"text": CLAIM_TEXT},
            format="json",
        )
        other_client.post(
            contribute_url(session["id"]),
            {"text": TEXT_B, "join_code": session["join_code"]},
            format="json",
        )
        snap = auth_client.get(snapshot_url(session["id"])).data
        assert snap["session"]["contribution_count"] == 2
        assert len(snap["contributors"]) == 2
        assert snap["integrity"]["word_count"] == (
            word_count(CLAIM_TEXT) + word_count(TEXT_B)
        )

    @pytest.mark.parametrize("text", [
        "\U0001F600 " * 30,
        "\u0647\u0630\u0627 \u0646\u0635 \u0639\u0631\u0628\u064a "
        "\u0643\u0627\u0641\u064a \u0644\u0627\u062e\u062a\u0628\u0627\u0631 " * 3,
    ])
    def test_hostile_contribution_200_never_500(
        self, auth_client, session, text
    ):
        resp = auth_client.post(
            contribute_url(session["id"]), {"text": text}, format="json"
        )
        assert resp.status_code == 200, resp.data
        follow = auth_client.get(snapshot_url(session["id"]))
        assert follow.status_code == 200
        payload = json.dumps(follow.json())
        assert json.loads(payload)["success"] is True
