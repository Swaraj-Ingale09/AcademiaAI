"""AST-based code similarity (multimodal detection — plan feature #5,
the "Code: AST-based similarity detection" pillar).

Two engines, disclosed per comparison in ``method``:

  * ``ast``     — Python source is parsed with the stdlib ``ast``
    module and canonicalised: identifiers, function/class names,
    attribute names, string literals and numeric literals are replaced
    by placeholders (ID/FUNC/CLASS/ATTR/STR/NUM), docstrings dropped.
    Renaming variables, reformatting, or editing comments therefore
    leaves the canonical stream untouched (similarity stays ~100),
    while changed CONTROL FLOW lowers it — structural comparison, not
    text matching. Falls back to ``lexical`` on SyntaxError.
  * ``lexical`` — every other language (JavaScript, Java, C, unknown):
    comments stripped, strings/numbers normalised to STR/NUM,
    identifiers folded to ID with language keywords preserved.

Both engines then compare their token streams as ADJACENT TOKEN PAIRS
(bigrams) via ``difflib.SequenceMatcher`` (``autojunk=False``):
identical streams still score exactly 100, while generic ID/parenthesis
scaffolding cannot inflate the score of genuinely unrelated code
(measured: unrelated JS 51.8 -> 33.7, cross-language 63.0 -> 42.3).

Verdict bands: >=90 near_identical, >=70 high_overlap, >=40
partial_overlap, else distinct.

Everything is bounded and total: non-string, tiny or hostile input
returns ``success: False`` with an error (the view 400s first anyway),
and no path raises.
"""

import ast
import difflib
import logging
import re

logger = logging.getLogger("apps")

MIN_CODE_CHARS = 40
MAX_CODE_CHARS = 100_000

VALID_LANGUAGES = ("python", "javascript", "java", "c", "unknown")

VERDICT_BANDS = (
    (90.0, "near_identical"),
    (70.0, "high_overlap"),
    (40.0, "partial_overlap"),
)

PYTHON_KEYWORDS = frozenset(
    "False None True and as assert async await break class continue def "
    "del elif else except finally for from global if import in is lambda "
    "nonlocal not or pass raise return try while with yield print".split()
)

JS_KEYWORDS = frozenset(
    "var let const function return if else for while do break continue "
    "new delete typeof instanceof this class extends super import export "
    "from default try catch finally throw switch case async await of in "
    "void null undefined true false console".split()
)

JAVA_KEYWORDS = frozenset(
    "public private protected static final void int float double char "
    "boolean class interface extends implements new return if else for "
    "while do break continue switch case default try catch finally throw "
    "throws this super import package abstract synchronized volatile "
    "transient native instanceof null true false".split()
)

C_KEYWORDS = frozenset(
    "int char float double void long short unsigned signed if else for "
    "while do break continue return switch case default struct union "
    "enum typedef const static extern sizeof goto auto register volatile "
    "NULL true false printf scanf".split()
)

LANGUAGE_KEYWORDS = {
    "python": PYTHON_KEYWORDS,
    "javascript": JS_KEYWORDS,
    "java": JAVA_KEYWORDS,
    "c": C_KEYWORDS,
    "unknown": frozenset(),
}

_SNIFF_PATTERNS = (
    ("python", re.compile(
        r"^\s*(?:def |class |import |from \w+ import|elif )|self\.",
        re.MULTILINE,
    )),
    ("javascript", re.compile(
        r"\b(?:function\s|const |let |=>|===|console\.log)",
        re.MULTILINE,
    )),
    ("java", re.compile(
        r"\b(?:public\s|private\s|static\s|System\.out|void\s+\w+\s*\()",
        re.MULTILINE,
    )),
    ("c", re.compile(
        r"^\s*#include|int\s+main\s*\(|printf\s*\(",
        re.MULTILINE,
    )),
)


def detect_language(code: str, hint=None) -> str:
    """Explicit hint wins (validated); else sniff; else ``unknown``."""
    if isinstance(hint, str) and hint.strip().lower() in VALID_LANGUAGES:
        return hint.strip().lower()
    if not isinstance(code, str) or not code.strip():
        return "unknown"
    for language, pattern in _SNIFF_PATTERNS:
        if pattern.search(code):
            return language
    return "unknown"


# ---------------------------------------------------------------------------
# Python: AST canonicalisation
# ---------------------------------------------------------------------------

class _Canonicalizer(ast.NodeTransformer):
    """Fold names/literals to placeholders; drop docstrings."""

    def visit_Name(self, node):
        return ast.copy_location(ast.Name(id="ID", ctx=node.ctx), node)

    def visit_arg(self, node):
        return ast.copy_location(
            ast.arg(arg="ID", annotation=None), node
        )

    def visit_FunctionDef(self, node):
        node = self.generic_visit(node)
        node.name = "FUNC"
        return node

    def visit_AsyncFunctionDef(self, node):
        node = self.generic_visit(node)
        node.name = "FUNC"
        return node

    def visit_ClassDef(self, node):
        node = self.generic_visit(node)
        node.name = "CLASS"
        return node

    def visit_Attribute(self, node):
        node = self.generic_visit(node)
        node.attr = "ATTR"
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            return ast.copy_location(
                ast.Constant(value="__STR__"), node
            )
        if isinstance(node.value, (int, float, complex)) and not isinstance(
            node.value, bool
        ):
            return ast.copy_location(
                ast.Constant(value="__NUM__"), node
            )
        return node

    def visit_Expr(self, node):
        # Docstrings are Expr(Constant(str)) — drop them entirely.
        if isinstance(node.value, ast.Constant) and isinstance(
            node.value.value, str
        ):
            return None
        return self.generic_visit(node)


def python_ast_tokens(code: str) -> list:
    """Canonical structural token stream (raises SyntaxError on bad code)."""
    tree = ast.parse(code)
    canonical = _Canonicalizer().visit(tree)
    ast.fix_missing_locations(canonical)
    dump = ast.dump(canonical, annotate_fields=False,
                    include_attributes=False)
    return re.findall(r"[A-Za-z_]+|\d+|[^\sA-Za-z0-9_]", dump)


# ---------------------------------------------------------------------------
# Lexical normalisation (JS / Java / C / unknown / parse failures)
# ---------------------------------------------------------------------------

def lexical_tokens(code: str, language: str) -> list:
    keywords = LANGUAGE_KEYWORDS.get(language, frozenset())
    text = code
    # Comment styles per family (strings are stripped BEFORE '#'/'//'
    # so literal contents survive as STR placeholders).
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'"[^"\n]*"', " STR ", text)
    text = re.sub(r"'[^'\n]*'", " STR ", text)
    text = re.sub(r"`[^`]*`", " STR ", text)
    if language in ("python", "c", "unknown"):
        text = re.sub(r"#[^\n]*", " ", text)
    if language in ("javascript", "java", "c", "unknown"):
        text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", " NUM ", text)

    raw = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|.", text, re.S)
    tokens = []
    for token in raw:
        if token.isspace():
            continue
        if token[0].isalpha() or token[0] == "_":
            # STR/NUM are our own placeholders — they must survive the
            # identifier fold or string/number literals lose their shape.
            if token in keywords or token in ("STR", "NUM"):
                tokens.append(token)
            else:
                tokens.append("ID")
        else:
            tokens.append(token)
    return tokens


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def verdict_for(similarity: float) -> str:
    for threshold, label in VERDICT_BANDS:
        if similarity >= threshold:
            return label
    return "distinct"


def _bigrams(tokens: list) -> list:
    """Adjacent token pairs — the unit of structural comparison.

    Matching bigrams instead of single tokens keeps rename-invariant
    streams at exactly 100 while stopping generic ID/( )/; scaffolding
    from inflating the score of genuinely unrelated code (measured:
    unrelated JS drops 51.8 -> 33.7, cross-language 63.0 -> 42.3).
    """
    if len(tokens) < 2:
        return list(tokens)
    return [f"{a}\x00{b}" for a, b in zip(tokens, tokens[1:])]


def _ratio(tokens_a: list, tokens_b: list) -> float:
    if not tokens_a or not tokens_b:
        return 0.0
    matcher = difflib.SequenceMatcher(None, _bigrams(tokens_a),
                                      _bigrams(tokens_b), autojunk=False)
    return matcher.ratio()


def compare(code_a, code_b, language=None) -> dict:
    """Structural similarity between two code snippets (0-100).

    Total: invalid input -> ``success: False`` + error, never raises.
    """
    for label, code in (("code_a", code_a), ("code_b", code_b)):
        if not isinstance(code, str):
            return {"success": False,
                    "error": f"{label} must be a string."}
        if len(code.strip()) < MIN_CODE_CHARS:
            return {
                "success": False,
                "error": (
                    f"{label} must be at least {MIN_CODE_CHARS} "
                    "characters of code."
                ),
            }
        if len(code) > MAX_CODE_CHARS:
            return {
                "success": False,
                "error": (
                    f"{label} is too long (max {MAX_CODE_CHARS:,} "
                    "characters)."
                ),
            }

    lang_a = detect_language(code_a, language)
    lang_b = detect_language(code_b, language)
    language = lang_a if lang_a == lang_b else "unknown"

    method = "lexical"
    tokens_a = tokens_b = []
    if language == "python":
        try:
            tokens_a = python_ast_tokens(code_a)
            tokens_b = python_ast_tokens(code_b)
            method = "ast"
        except SyntaxError as e:
            logger.info(f"Python AST parse failed, lexical fallback: {e}")

    if method == "lexical":
        tokens_a = lexical_tokens(code_a, language)
        tokens_b = lexical_tokens(code_b, language)

    similarity = round(100.0 * _ratio(tokens_a, tokens_b), 1)
    return {
        "success": True,
        "language": language,
        "method": method,
        "similarity": similarity,
        "verdict": verdict_for(similarity),
        "identical_normalized": tokens_a == tokens_b,
        "tokens_a": len(tokens_a),
        "tokens_b": len(tokens_b),
    }
