"""Predictive Integrity Analytics (PIA) — plan feature #1.

Predicts, BEFORE a scan runs, how a piece of text will score:

  * ``predicted_similarity`` — expected plagiarism-overlap score (0-100).
  * ``predicted_ai``         — expected AI-likelihood score (0-100).

Two engines, selected by evidence (``model`` in the response):

  * ``heuristic`` (cold start) — a deterministic function of extracted
    features (citation density, quote density, burstiness, vocabulary
    richness, AI-phrase density) plus the offline ``AIDetector`` signal.
    Never touches the network, LLM quota, or randomness: the same text
    always yields the same prediction.
  * ``trained`` (>= MIN_TRAINING_SCANS of the user's own completed scans)
    — two scikit-learn ``LinearRegression`` models (similarity target and
    AI target) fit on feature vectors extracted from those scans' stored
    texts. If sklearn is unavailable or fitting fails for ANY reason, the
    engine silently degrades to ``heuristic``.

Percentile: for the trained engine, the prediction is ranked against
peer scores — same-university ``overall_score`` values when the user has
a university and at least 3 such scans exist, otherwise global. Only
scores are compared (never other users' text).

Everything in this module is bounded and total: hostile input (emoji,
RTL, no punctuation, absurd feature values) never raises and always
produces finite numbers clipped to 0-100.
"""

import logging
import math
import re

logger = logging.getLogger("apps")

MIN_WORDS = 20
MAX_CHARS = 100_000
MIN_TRAINING_SCANS = 10
MIN_UNIVERSITY_POOL = 3
MAX_TRAINING_ROWS = 400
MAX_PERCENTILE_POOL = 1000

SIM_WARNING_THRESHOLD = 60.0
AI_WARNING_THRESHOLD = 70.0

WORD_RE = re.compile(r"[A-Za-z0-9'\u2019]+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n{2,}")
CITATION_PAREN_RE = re.compile(r"\([^()]{0,120}?(?:19|20)\d{2}[a-z]?\)")
CITATION_BRACKET_RE = re.compile(r"\[\s*\d{1,3}(?:\s*[-,]\s*\d{1,3})*\s*\]")
QUOTE_RE = re.compile(r'["\u201c][^"\u201d]{10,}["\u201d]')
PUNCT_RE = re.compile(r"[?!;:]")

# Stock phrases that read as AI-generated prose (lowercase matching).
AI_PHRASES = (
    "delve", "tapestry", "landscape of", "moreover", "furthermore",
    "in conclusion", "it is important to note", "plays a crucial role",
    "in today's world", "a testament to", "unlock the potential",
    "navigate the complexities", "ever-evolving", "paradigm shift",
    "cutting-edge", "shed light on", "multifaceted", "pivotal",
    "comprehensive analysis", "realm of", "leverages", "in the realm",
)

# Feature names in vector order (locked — the model depends on it).
MODEL_FEATURES = (
    "log_word_count",
    "log_sentence_count",
    "avg_sentence_length",
    "sentence_length_std",
    "vocab_richness",
    "citations_per_100w",
    "quote_fraction",
    "ai_phrase_density",
    "punctuation_rate",
    "log_paragraph_count",
)

try:  # pragma: no cover - exercised by whichever branch exists
    from sklearn.linear_model import LinearRegression
    _sklearn_available = True
except Exception:  # pragma: no cover
    LinearRegression = None
    _sklearn_available = False


def _clip(value, low: float = 0.0, high: float = 100.0) -> float:
    """Bounded float conversion: NaN/inf/hostile -> low bound."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return low
    if not math.isfinite(value):
        return low
    return max(low, min(high, value))


# ---------------------------------------------------------------------------
# Feature extraction (deterministic, offline)
# ---------------------------------------------------------------------------

def extract_features(text: str) -> dict:
    """Bounded, total feature extraction. Never raises."""
    if not isinstance(text, str) or not text.strip():
        text = ""
    words = WORD_RE.findall(text)
    word_count = len(words) if words else len(text.split())
    lower = text.lower()

    sentences = [
        re.sub(r"\s+", " ", s).strip()
        for s in SENTENCE_RE.split(text)
        if s and s.strip()
    ]
    if not sentences and text.strip():
        sentences = [text.strip()]
    sentence_count = len(sentences)
    sent_lengths = [len(WORD_RE.findall(s)) for s in sentences]

    if len(sent_lengths) <= 1:
        length_std = 0.0
    else:
        mean = sum(sent_lengths) / len(sent_lengths)
        length_std = math.sqrt(
            sum((n - mean) ** 2 for n in sent_lengths) / len(sent_lengths)
        )

    citations = (
        len(CITATION_PAREN_RE.findall(text))
        + len(CITATION_BRACKET_RE.findall(text))
    )
    quoted_chars = sum(len(m) for m in QUOTE_RE.findall(text))
    ai_hits = sum(lower.count(p) for p in AI_PHRASES)
    punct = len(PUNCT_RE.findall(text))
    paragraphs = len([p for p in text.split("\n\n") if p.strip()]) or (
        1 if text.strip() else 0
    )

    denom = max(1, word_count)
    return {
        "word_count": word_count,
        "sentence_count": sentence_count,
        "avg_sentence_length": round(word_count / max(1, sentence_count), 3),
        "sentence_length_std": round(length_std, 3),
        "vocab_richness": round(len({w.lower() for w in words}) / denom, 4),
        "citations_per_100w": round(citations / denom * 100.0, 4),
        "quote_fraction": round(quoted_chars / max(1, len(text)), 4),
        "ai_phrase_density": round(ai_hits / denom * 100.0, 4),
        "punctuation_rate": round(punct / denom * 100.0, 4),
        "paragraph_count": paragraphs,
    }


def feature_vector(features: dict) -> list:
    """Fixed-length model vector from ``extract_features`` output."""
    return [
        math.log1p(max(0.0, features["word_count"])),
        math.log1p(max(0.0, features["sentence_count"])),
        features["avg_sentence_length"],
        features["sentence_length_std"],
        features["vocab_richness"],
        features["citations_per_100w"],
        features["quote_fraction"],
        features["ai_phrase_density"],
        features["punctuation_rate"],
        math.log1p(max(0.0, features["paragraph_count"])),
    ]


# ---------------------------------------------------------------------------
# Deterministic heuristic predictors (cold start)
# ---------------------------------------------------------------------------

def similarity_heuristic(features: dict) -> float:
    """Expected similarity 0-100 from features alone.

    Monotonic contracts (locked by tests): more citations -> lower,
    more quoted text -> higher burstiness -> lower. Uniform, uncredited,
    AI-flavoured prose scores highest.
    """
    sim = 50.0
    # Attribution: each 100 words of citations removes up to 25 points.
    sim -= min(25.0, features["citations_per_100w"] * 6.0)
    # Quoted material is legitimately borrowed: up to 12 points off.
    sim -= min(12.0, features["quote_fraction"] * 120.0)
    # Burstiness: uniform sentences look templated (+15), varied ones
    # look human (-10); linear in between.
    std = features["sentence_length_std"]
    if std <= 3.0:
        sim += 15.0
    elif std >= 12.0:
        sim -= 10.0
    else:
        sim += 15.0 - (std - 3.0) * (25.0 / 9.0)
    # Repetitive vocabulary raises risk.
    if features["vocab_richness"] < 0.40:
        sim += 10.0
    # AI-flavoured prose correlates with unattributed templated text.
    sim += min(8.0, features["ai_phrase_density"] * 2.0)
    return _clip(sim)


def _ai_heuristic(features: dict) -> float:
    """Fallback AI signal when the detector itself fails."""
    score = 20.0
    score += min(55.0, features["ai_phrase_density"] * 7.0)
    std = features["sentence_length_std"]
    if std <= 3.0:
        score += 18.0
    elif std >= 10.0:
        score -= 12.0
    if features["vocab_richness"] < 0.45:
        score += 12.0
    return _clip(score)


def ai_signal(text: str) -> float:
    """Offline AI-likelihood 0-100 (AIDetector, heuristic on failure)."""
    try:
        from ml.ai_detector import AIDetector
        result = AIDetector().detect(text)
        return _clip(result.get("overall_score", 0.0))
    except Exception as e:  # noqa: BLE001 - never let the signal crash PIA
        logger.info(f"PIA AI signal degraded to heuristic: {e}")
        return _ai_heuristic(extract_features(text))


# ---------------------------------------------------------------------------
# Factors + recommendations (human-readable drivers)
# ---------------------------------------------------------------------------

def build_factors(features: dict) -> list:
    """Risk factors sorted by severity (highest first), 0-100 each."""
    factors = [
        {
            "factor": "citation_density",
            "value": features["citations_per_100w"],
            "risk": int(round(_clip(80 - features["citations_per_100w"] * 18,
                                    5, 95))),
            "note": "In-text citations per 100 words — low density means "
                    "borrowed ideas are likely unattributed.",
        },
        {
            "factor": "quote_attribution",
            "value": features["quote_fraction"],
            "risk": int(round(_clip(70 - features["quote_fraction"] * 300,
                                    5, 95))),
            "note": "Share of text inside quotation marks — verbatim "
                    "borrowing should be visible as quotes with citations.",
        },
        {
            "factor": "burstiness",
            "value": features["sentence_length_std"],
            "risk": int(round(_clip(85 - features["sentence_length_std"] * 7,
                                    5, 95))),
            "note": "Sentence-length variation — uniform sentences read as "
                    "templated or machine-generated.",
        },
        {
            "factor": "vocabulary_richness",
            "value": features["vocab_richness"],
            "risk": int(round(_clip((0.65 - features["vocab_richness"]) * 180
                                    + 30, 5, 95))),
            "note": "Unique-word ratio — low richness suggests repetition "
                    "or lifted phrasing.",
        },
        {
            "factor": "ai_phrase_density",
            "value": features["ai_phrase_density"],
            "risk": int(round(_clip(30 + features["ai_phrase_density"] * 14,
                                    5, 95))),
            "note": "Stock AI-style phrases per 100 words (moreover, "
                    "tapestry, paradigm shift, ...).",
        },
        {
            "factor": "sentence_length",
            "value": features["avg_sentence_length"],
            "risk": int(round(_clip(abs(features["avg_sentence_length"] - 22)
                                    * 2.2 + 20, 5, 95))),
            "note": "Average words per sentence — very short or very long "
                    "averages both signal generated or stitched prose.",
        },
    ]
    factors.sort(key=lambda f: -f["risk"])
    return factors


def build_recommendations(features: dict) -> list:
    """Actionable advice for every factor at risk >= ADVICE_MIN_RISK."""
    advice = {
        "citation_density": (
            f"Add in-text citations for borrowed ideas — you average "
            f"{features['citations_per_100w']:.1f} citations per 100 words; "
            "aim for one per borrowed claim."
        ),
        "quote_attribution": (
            "Put verbatim wording in quotation marks with a page number, "
            "or paraphrase it in your own sentence structure."
        ),
        "burstiness": (
            "Vary your sentence length — mix short statements with longer "
            "explanations so the prose stops reading as templated."
        ),
        "vocabulary_richness": (
            "Broaden your wording: the same words repeat too often, which "
            "reads as lifted or machine-generated phrasing."
        ),
        "ai_phrase_density": (
            "Rewrite stock AI phrases (moreover, tapestry, paradigm "
            "shift, crucial role) in your own voice."
        ),
        "sentence_length": (
            "Balance sentence length: split run-ons and combine clipped "
            "fragments so paragraphs flow naturally."
        ),
    }
    recs = [
        advice[f["factor"]]
        for f in build_factors(features)
        if f["risk"] >= 55 and f["factor"] in advice
    ][:5]
    if not recs:
        recs = [
            "No urgent integrity issues detected — keep attributing every "
            "borrowed idea as you write."
        ]
    return recs


# ---------------------------------------------------------------------------
# Training (user's own scan history)
# ---------------------------------------------------------------------------

def training_rows(user):
    """The user's own usable completed scans (privacy: never others')."""
    if user is None:
        return []
    from plagiarism.models import PlagiarismScan
    rows = PlagiarismScan.objects.filter(
        user=user, status="completed"
    ).order_by("-id")[:MAX_TRAINING_ROWS]
    return [
        r for r in rows
        if isinstance(r.original_text, str)
        and len(r.original_text.split()) >= MIN_WORDS
        and r.overall_score is not None
        and r.ai_generated_score is not None
    ]


def fit_predict(rows: list, features: dict):
    """Train both regressions on the user's history and predict.

    Returns ``(similarity, ai, confidence, r2)`` or ``None`` when the
    data or sklearn cannot support training — the caller then degrades
    to the heuristic engine.
    """
    if not _sklearn_available or len(rows) < MIN_TRAINING_SCANS:
        return None
    X, y_sim, y_ai = [], [], []
    for row in rows:
        feats = extract_features(row.original_text)
        X.append(feature_vector(feats))
        y_sim.append(_clip(row.overall_score))
        y_ai.append(_clip(row.ai_generated_score))
    if len(X) < MIN_TRAINING_SCANS:
        return None
    try:
        sim_model = LinearRegression().fit(X, y_sim)
        ai_model = LinearRegression().fit(X, y_ai)
        pred_sim = _clip(sim_model.predict([feature_vector(features)])[0])
        pred_ai = _clip(ai_model.predict([feature_vector(features)])[0])
        try:
            r2 = float(sim_model.score(X, y_sim))
        except Exception:  # noqa: BLE001 - degenerate targets
            r2 = 0.0
        if not math.isfinite(r2):
            r2 = 0.0
        confidence = round(_clip(0.4 + 0.55 * r2, 0.4, 0.95), 2)
        return pred_sim, pred_ai, confidence, r2
    except Exception as e:  # noqa: BLE001 - any fit failure -> heuristic
        logger.info(f"PIA training failed, using heuristic: {e}")
        return None


def _percentile_of(values: list, prediction: float):
    """Rank of prediction among values as 0-100 (None when empty)."""
    if not values:
        return None
    at_or_below = sum(1 for v in values if v <= prediction)
    return int(round(100.0 * at_or_below / len(values)))


def percentile_pool(user):
    """Peer scores to rank against: same-university when possible
    (>= MIN_UNIVERSITY_POOL scans), otherwise global. Scores only."""
    from plagiarism.models import PlagiarismScan
    qs = PlagiarismScan.objects.filter(status="completed")
    university = getattr(user, "university", "") if user is not None else ""
    if university:
        uni = list(
            qs.filter(user__university=university)
            .values_list("overall_score", flat=True)[:MAX_PERCENTILE_POOL]
        )
        if len(uni) >= MIN_UNIVERSITY_POOL:
            return uni
    return list(qs.values_list("overall_score", flat=True)[
        :MAX_PERCENTILE_POOL
    ])


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def predict(text: str, user=None) -> dict:
    """Full PIA prediction. Always succeeds; never raises."""
    features = extract_features(text)
    rows = training_rows(user)

    prediction = None
    if len(rows) >= MIN_TRAINING_SCANS:
        prediction = fit_predict(rows, features)

    warning_reasons = []

    if prediction is not None:
        pred_sim, pred_ai, confidence, _ = prediction
        model = "trained"
        percentile = _percentile_of(percentile_pool(user), pred_sim)
    else:
        pred_sim = similarity_heuristic(features)
        pred_ai = ai_signal(text)
        confidence = round(0.2 + min(0.3, features["word_count"] / 1000.0), 2)
        percentile = None
        model = "heuristic"

    if pred_sim >= SIM_WARNING_THRESHOLD:
        warning_reasons.append(
            f"Predicted similarity {pred_sim:.0f}% is at or above the "
            f"{SIM_WARNING_THRESHOLD:.0f}% early-warning threshold."
        )
    if pred_ai >= AI_WARNING_THRESHOLD:
        warning_reasons.append(
            f"Predicted AI-likelihood {pred_ai:.0f}% is at or above the "
            f"{AI_WARNING_THRESHOLD:.0f}% early-warning threshold."
        )

    return {
        "success": True,
        "model": model,
        "predicted_similarity": round(float(pred_sim), 1),
        "predicted_ai": round(float(pred_ai), 1),
        "percentile": percentile,
        "confidence": float(confidence),
        "training_scans": len(rows),
        "factors": build_factors(features),
        "recommendations": build_recommendations(features),
        "early_warning": bool(warning_reasons),
        "warning_reasons": warning_reasons,
        "word_count": features["word_count"],
    }
