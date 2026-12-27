"""Extreme-condition tests for AST-based code similarity (multimodal
detection — plan feature #5, the code pillar).

Contracts locked here:
  1. Python comparisons use the CANONICAL AST: renamed variables,
     renamed functions, reformatted whitespace, edited comments and
     changed string/number literals all keep similarity at ~100, while
     genuinely different control flow scores low. Syntax errors degrade
     to the lexical engine (``method: "lexical"``), never an exception.
  2. JS/Java/C comparisons use normalised token streams: comments
     stripped, strings/numbers folded to STR/NUM, identifiers to ID,
     keywords preserved — renamed variants score >= 90, unrelated code
     scores low.
  3. ``detect_language`` honours a valid hint, sniffs otherwise, and
     returns ``unknown`` for prose/non-string input.
  4. Guards: non-string / < MIN_CODE_CHARS / > MAX_CODE_CHARS input
     returns ``success: False`` + error (never raises); verdict bands
     are locked (90/70/40); results are deterministic.
  5. Endpoint: authenticated + email-verified; JSON-object body;
     both codes required strings >= 40 chars, <= 100,000; invalid
     language hint falls back to sniffing; syntax errors still 200;
     offline (no LLM, no network).
"""

import json

import pytest
from unittest.mock import patch

from services.code_similarity import (
    MAX_CODE_CHARS,
    MIN_CODE_CHARS,
    compare,
    detect_language,
    lexical_tokens,
    python_ast_tokens,
    verdict_for,
)

URL = "/api/plagiarism/code-similarity/"

PY_A = '''def calculate_average(scores):
    """Compute the mean of a score list."""
    total = sum(scores)
    return total / len(scores) if scores else 0.0
'''

# Renamed function/params/vars + different docstring -> identical AST.
PY_B = '''def compute_mean(values):
    """Find the arithmetic mean of the given numbers."""
    accumulator = sum(values)
    return accumulator / len(values) if values else 0.0
'''

# Same structure, different comments/whitespace -> identical AST.
PY_REFORMATTED = '''

def calculate_average( scores ) :

    # totals are computed inline here
    total = sum( scores )
    return total / len( scores ) if scores else 0.0   # zero guard

'''

# Different control flow entirely.
PY_DIFF = '''def quicksort(items):
    if len(items) <= 1:
        return items
    pivot = items[len(items) // 2]
    left = [x for x in items if x < pivot]
    right = [x for x in items if x > pivot]
    return quicksort(left) + [pivot] + quicksort(right)
'''

# Literal-only difference (AST folds strings to STR).
PY_LIT_1 = '''def tag_value(x):
    name = "alpha_thing"
    return name + str(x)
'''

PY_LIT_2 = '''def tag_value(x):
    name = "beta_other_thing"
    return name + str(x)
'''

PY_SYNTAX_ERROR = '''def broken(:)
    pass  # this function is not valid python code at all
'''

JS_A = '''function addNumbers(first, second) {
  const result = first + second;
  console.log("the sum is", result);
  return result;
}'''

JS_B = '''function sumValues(alpha, beta) {
  const gamma = alpha + beta;
  console.log("total value is", gamma);
  return gamma;
}'''

JS_DIFF = '''async function fetchUserData(url) {
  const response = await fetch(url);
  if (response.ok) {
    const data = await response.json();
    return data.items.map(item => item.id);
  }
  throw new Error("request failed");
}'''

JAVA_A = '''public class Calculator {
    public int multiply(int a, int b) {
        int product = a * b;
        return product;
    }
}'''

JAVA_B = '''public class Multiplier {
    public int times(int x, int y) {
        int outcome = x * y;
        return outcome;
    }
}'''

C_A = '''#include <stdio.h>
int main(void) {
    int counter = 0;
    printf("count values\\n", counter);
    return 0;
}'''

C_B = '''#include <stdio.h>
int main(void) {
    int index = 0;
    printf("show items\\n", index);
    return 0;
}'''

PROSE = ("The quick brown fox jumps over the lazy dog while the "
         "engineer reviews a lengthy requirements specification.")


# ---------------------------------------------------------------------------
# 1. Language detection
# ---------------------------------------------------------------------------

class TestDetectLanguage:
    def test_sniffs_python(self):
        assert detect_language(PY_A) == "python"

    def test_sniffs_javascript(self):
        assert detect_language(JS_A) == "javascript"

    def test_sniffs_java(self):
        assert detect_language(JAVA_A) == "java"

    def test_sniffs_c(self):
        assert detect_language(C_A) == "c"

    @pytest.mark.parametrize("text", [PROSE, "", "   ", None, 42])
    def test_unknown_or_non_string(self, text):
        assert detect_language(text) == "unknown"

    def test_valid_hint_wins(self):
        assert detect_language(PY_A, hint="javascript") == "javascript"

    @pytest.mark.parametrize("hint", ["Bogus", "", 42, None, ["python"]])
    def test_bad_hint_falls_back_to_sniff(self, hint):
        assert detect_language(PY_A, hint=hint) == "python"

    def test_hint_case_insensitive(self):
        assert detect_language(JS_A, hint="JavaScript") == "javascript"


# ---------------------------------------------------------------------------
# 2. Python AST canonicalisation
# ---------------------------------------------------------------------------

class TestPythonAST:
    def test_identical_code_perfect_score(self):
        result = compare(PY_A, PY_A)
        assert result["similarity"] == 100.0
        assert result["method"] == "ast"
        assert result["identical_normalized"] is True

    def test_renamed_variables_score_perfect(self):
        result = compare(PY_A, PY_B)
        assert result["method"] == "ast"
        assert result["similarity"] == 100.0
        assert result["verdict"] == "near_identical"

    def test_reformatting_and_comments_ignored(self):
        result = compare(PY_A, PY_REFORMATTED)
        assert result["method"] == "ast"
        assert result["similarity"] == 100.0

    def test_string_literals_folded(self):
        result = compare(PY_LIT_1, PY_LIT_2)
        assert result["method"] == "ast"
        assert result["similarity"] == 100.0

    def test_different_logic_scores_low(self):
        result = compare(PY_A, PY_DIFF)
        assert result["method"] == "ast"
        assert result["similarity"] < 50
        assert result["verdict"] in ("distinct", "partial_overlap")

    def test_syntax_error_falls_back_to_lexical(self):
        result = compare(PY_SYNTAX_ERROR, PY_A)
        assert result["success"] is True
        assert result["method"] == "lexical"
        assert 0.0 <= result["similarity"] <= 100.0

    def test_docstrings_excluded_from_tokens(self):
        # Two functions differing ONLY in docstring -> identical dumps.
        a = 'def f(x):\n    """first docstring here"""\n    return x + 1\n'
        b = 'def f(x):\n    """totally different words"""\n    return x + 1\n'
        assert python_ast_tokens(a) == python_ast_tokens(b)

    def test_tokens_are_structural_not_textual(self):
        tokens = python_ast_tokens(PY_B)
        assert "ID" in tokens          # names folded
        assert "FUNC" in tokens        # function name folded
        assert "compute_mean" not in tokens

    @pytest.mark.parametrize("code", [None, 42, [], "def f(:"])
    def test_ast_tokens_total(self, code):
        if code == "def f(:":
            with pytest.raises(SyntaxError):
                python_ast_tokens(code)
        else:
            with pytest.raises(SyntaxError):
                python_ast_tokens(code if isinstance(code, str)
                                  else "def f(: pass")


# ---------------------------------------------------------------------------
# 3. Lexical engine (JS / Java / C)
# ---------------------------------------------------------------------------

class TestLexicalEngine:
    def test_js_renamed_variant_near_identical(self):
        result = compare(JS_A, JS_B)
        assert result["method"] == "lexical"
        assert result["language"] == "javascript"
        assert result["similarity"] >= 90
        assert result["verdict"] == "near_identical"

    def test_js_unrelated_code_distinct(self):
        result = compare(JS_A, JS_DIFF)
        assert result["similarity"] < 50

    def test_java_renamed_variant_near_identical(self):
        result = compare(JAVA_A, JAVA_B)
        assert result["method"] == "lexical"
        assert result["language"] == "java"
        assert result["similarity"] >= 90

    def test_c_renamed_variant_near_identical(self):
        result = compare(C_A, C_B)
        assert result["method"] == "lexical"
        assert result["language"] == "c"
        assert result["similarity"] >= 90

    def test_cross_language_comparison_is_low(self):
        result = compare(PY_A, JS_A)
        assert result["language"] == "unknown"
        assert result["similarity"] < 50

    def test_js_comments_stripped(self):
        with_comment = "// helper adds two numbers\n" + JS_A
        result = compare(JS_A, with_comment)
        assert result["similarity"] >= 90

    def test_identifiers_folded_to_id(self):
        tokens = lexical_tokens(JS_A, "javascript")
        assert "addNumbers" not in tokens
        assert "result" not in tokens
        assert "ID" in tokens
        assert "function" in tokens       # keyword preserved
        assert "const" in tokens

    def test_strings_and_numbers_folded(self):
        tokens = lexical_tokens(
            'let a = "hello"; let b = 12345;', "javascript"
        )
        assert "STR" in tokens
        assert "NUM" in tokens
        assert "hello" not in tokens
        assert "12345" not in tokens

    @pytest.mark.parametrize("code", ["", "x" * 5000])
    def test_lexical_total_on_hostile(self, code):
        tokens = lexical_tokens(code, "unknown")
        assert isinstance(tokens, list)


# ---------------------------------------------------------------------------
# 4. compare() contract
# ---------------------------------------------------------------------------

class TestCompareContract:
    @pytest.mark.parametrize("bad_a,bad_b,label", [
        (None, PY_A, "code_a"),
        (42, PY_A, "code_a"),
        (PY_A, None, "code_b"),
        (PY_A, ["x"], "code_b"),
        ("short", PY_A, "code_a"),
        (PY_A, "tiny", "code_b"),
    ])
    def test_invalid_input_returns_error(self, bad_a, bad_b, label):
        result = compare(bad_a, bad_b)
        assert result["success"] is False
        assert label in result["error"]

    def test_minimum_length_error_mentions_threshold(self):
        result = compare("x" * (MIN_CODE_CHARS - 1), PY_A)
        assert str(MIN_CODE_CHARS) in result["error"]

    def test_oversized_input_rejected(self):
        huge = "x" * (MAX_CODE_CHARS + 1)
        result = compare(huge, PY_A)
        assert result["success"] is False
        assert "too long" in result["error"]

    @pytest.mark.parametrize("threshold,label", [
        (90.0, "near_identical"), (89.9, "high_overlap"),
        (70.0, "high_overlap"), (69.9, "partial_overlap"),
        (40.0, "partial_overlap"), (39.9, "distinct"),
        (0.0, "distinct"),
    ])
    def test_verdict_bands_locked(self, threshold, label):
        assert verdict_for(threshold) == label

    def test_response_keys_locked(self):
        result = compare(PY_A, PY_B)
        assert set(result) == {
            "success", "language", "method", "similarity", "verdict",
            "identical_normalized", "tokens_a", "tokens_b",
        }

    def test_similarity_always_bounded(self):
        for pair in [(PY_A, PY_DIFF), (JS_A, JS_DIFF),
                     (PY_SYNTAX_ERROR, PY_A), (PROSE[:0] or PY_A, PY_A)]:
            result = compare(*pair)
            assert 0.0 <= result["similarity"] <= 100.0

    def test_deterministic(self):
        assert compare(PY_A, PY_B) == compare(PY_A, PY_B)

    def test_verdict_matches_score(self):
        result = compare(JS_A, JS_DIFF)
        assert result["verdict"] == verdict_for(result["similarity"])

    def test_identical_normalized_flag(self):
        assert compare(JS_A, JS_B)["identical_normalized"] is True
        assert compare(PY_A, PY_DIFF)["identical_normalized"] is False

    @pytest.mark.parametrize("hint", ["python", "javascript", "java",
                                      "c", "unknown", "bogus", None])
    def test_language_hint_never_raises(self, hint):
        result = compare(PY_A, PY_B, language=hint)
        assert result["success"] is True
        assert result["language"] in (
            "python", "javascript", "java", "c", "unknown"
        )


# ---------------------------------------------------------------------------
# 5. Endpoint contract (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestCodeSimilarityEndpoint:
    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.post(URL, {"code_a": PY_A, "code_b": PY_B},
                               format="json")
        assert resp.status_code in (401, 403)

    def test_unverified_email_rejected(self, api_client, db):
        from django.contrib.auth import get_user_model
        unverified = get_user_model().objects.create_user(
            email="unverified4@test.com", username="unverified4",
            password="testpass123", email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        resp = api_client.post(URL, {"code_a": PY_A, "code_b": PY_B},
                               format="json")
        assert resp.status_code == 403
        assert "verify" in str(resp.data).lower()

    @pytest.mark.parametrize("body", [[1, 2], "string", 42, None])
    def test_non_object_body_400(self, auth_client, body):
        resp = auth_client.post(URL, body, format="json")
        assert resp.status_code == 400

    @pytest.mark.parametrize("missing", [
        {"code_b": PY_A},                 # code_a absent
        {"code_a": PY_A},                 # code_b absent
        {"code_a": None, "code_b": PY_A},
        {"code_a": PY_A, "code_b": 42},
        {"code_a": PY_A, "code_b": ["x"]},
    ])
    def test_missing_or_non_string_codes_400(self, auth_client, missing):
        resp = auth_client.post(URL, missing, format="json")
        assert resp.status_code == 400
        assert "must be a string" in resp.data["error"]

    @pytest.mark.parametrize("short_code", ["", "x" * 10, "a b c"])
    def test_too_short_code_400(self, auth_client, short_code):
        resp = auth_client.post(
            URL, {"code_a": short_code, "code_b": PY_A}, format="json"
        )
        assert resp.status_code == 400
        assert str(MIN_CODE_CHARS) in resp.data["error"]

    def test_too_long_code_400(self, auth_client):
        resp = auth_client.post(
            URL,
            {"code_a": "x" * (MAX_CODE_CHARS + 1), "code_b": PY_A},
            format="json",
        )
        assert resp.status_code == 400
        assert "100,000" in resp.data["error"]

    def test_python_renamed_pair_ast(self, auth_client):
        resp = auth_client.post(
            URL, {"code_a": PY_A, "code_b": PY_B}, format="json"
        )
        assert resp.status_code == 200, resp.data
        data = resp.data
        assert set(data) == {
            "success", "language", "method", "similarity", "verdict",
            "identical_normalized", "tokens_a", "tokens_b",
        }
        assert data["success"] is True
        assert data["language"] == "python"
        assert data["method"] == "ast"
        assert data["similarity"] >= 90
        assert data["verdict"] == "near_identical"

    def test_syntax_error_still_200(self, auth_client):
        resp = auth_client.post(
            URL, {"code_a": PY_SYNTAX_ERROR, "code_b": PY_A},
            format="json",
        )
        assert resp.status_code == 200, resp.data
        assert resp.data["method"] == "lexical"
        assert 0 <= resp.data["similarity"] <= 100

    def test_invalid_language_hint_sniffs(self, auth_client):
        resp = auth_client.post(
            URL, {"code_a": PY_A, "code_b": PY_B,
                  "language": "rust"}, format="json",
        )
        assert resp.status_code == 200
        assert resp.data["language"] == "python"

    def test_language_hint_forces_engine(self, auth_client):
        # Hint says python, but JS never parses -> lexical fallback.
        resp = auth_client.post(
            URL, {"code_a": JS_A, "code_b": JS_B,
                  "language": "python"}, format="json",
        )
        assert resp.status_code == 200
        assert resp.data["language"] == "python"
        assert resp.data["method"] == "lexical"

    def test_js_pair_through_endpoint(self, auth_client):
        resp = auth_client.post(
            URL, {"code_a": JS_A, "code_b": JS_B}, format="json"
        )
        assert resp.status_code == 200, resp.data
        assert resp.data["language"] == "javascript"
        assert resp.data["similarity"] >= 90

    def test_never_calls_the_llm(self, auth_client):
        with patch("services.groq_service._call_groq") as llm:
            resp = auth_client.post(
                URL, {"code_a": PY_A, "code_b": PY_B}, format="json"
            )
        assert resp.status_code == 200
        llm.assert_not_called()

    def test_never_touches_the_network(self, auth_client):
        import requests.sessions

        with patch.object(
            requests.sessions.Session, "request",
            side_effect=AssertionError("offline only"),
        ):
            resp = auth_client.post(
                URL, {"code_a": PY_A, "code_b": PY_B}, format="json"
            )
        assert resp.status_code == 200

    def test_response_json_serialisable(self, auth_client):
        resp = auth_client.post(
            URL, {"code_a": PY_A, "code_b": PY_B}, format="json"
        )
        payload = json.dumps(resp.json())
        assert json.loads(payload)["success"] is True

    def test_deterministic_endpoint(self, auth_client):
        first = auth_client.post(
            URL, {"code_a": PY_A, "code_b": PY_B}, format="json"
        )
        second = auth_client.post(
            URL, {"code_a": PY_A, "code_b": PY_B}, format="json"
        )
        assert first.data == second.data

    def test_throttle_scope_is_code_similarity(self):
        from plagiarism.code_views import CodeSimilarityView
        assert CodeSimilarityView.throttle_scope == "code_similarity"
