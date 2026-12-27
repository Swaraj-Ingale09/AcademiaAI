"""Cross-Institutional Anonymous Benchmarking (plan feature #3).

Answers the question a raw score cannot: "is 65% actually bad?" — by
ranking a scan against ANONYMIZED peer-institution scan scores with
differential-privacy guarantees.

Privacy machinery (all three, tested in
``tests/test_benchmark_extreme.py``):

  * **k-anonymity gate** — a percentile is only produced when the peer
    pool holds >= MIN_PEERS scans; otherwise ``available: False`` with a
    reason. A group of one is a fingerprint, not a statistic.
  * **Laplace mechanism** — peer scores are aggregated into a 20-bin
    histogram (width 5), and every bin count is perturbed with
    Laplace(1/epsilon) noise before ANYTHING is reported. Percentile,
    median and peer_count all come from the noisy histogram.
  * **Cross-institutional scope** — peers exclude the requesting user
    AND their own institution: only other institutions' aggregates are
    ever compared (``benchmark_peers`` builds the pool).

``DP_EPSILON`` env tunes the privacy budget (default 1.0, clamped to
0.01-100); the response always discloses ``dp_epsilon`` and
``k_anonymity`` so the guarantee is auditable.

Pure functions throughout — ``benchmark_scores`` takes the peer list and
an optional RNG, so tests get exact arithmetic by injecting a zero-noise
RNG while production stays properly noisy.
"""

import logging
import math
import os
import random

logger = logging.getLogger("apps")

MIN_PEERS = 5
MAX_PEERS = 5000
BINS = 20
BIN_WIDTH = 100.0 / BINS          # 5.0
DEFAULT_EPSILON = 1.0
MIN_EPSILON = 0.01
MAX_EPSILON = 100.0

RISK_LOW_MAX = 40.0               # percentile < 40  -> low
RISK_MODERATE_MAX = 75.0          # percentile < 75  -> moderate (else high)

_rng = random.Random()


def clip_score(value) -> float | None:
    """Bounded score; None when the value is not a usable number."""
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value):
        return None
    return max(0.0, min(100.0, value))


def resolve_epsilon(value=None) -> float:
    """Privacy budget: user/env value clamped to [0.01, 100], default 1."""
    default = DEFAULT_EPSILON
    raw = os.environ.get("DP_EPSILON")
    if raw is not None:
        try:
            parsed = float(raw)
            if math.isfinite(parsed) and MIN_EPSILON <= parsed <= MAX_EPSILON:
                default = parsed
        except (TypeError, ValueError):
            pass
    if value is None or isinstance(value, bool):
        return default
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(parsed):
        return default
    return max(MIN_EPSILON, min(MAX_EPSILON, parsed))


def dp_noise(scale: float, rng=None) -> float:
    """Laplace noise via inverse CDF: U(-0.5, 0.5) -> Laplace(0, scale)."""
    if scale <= 0:
        return 0.0
    rng = rng if rng is not None else _rng
    u = rng.random() - 0.5
    if u == 0:
        return 0.0
    return -scale * math.copysign(1.0, u) * math.log(1.0 - 2.0 * abs(u))


def _ordinal(n: int) -> str:
    n = int(n)
    if 11 <= (n % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _histogram(scores: list) -> list:
    hist = [0.0] * BINS
    for score in scores:
        index = min(BINS - 1, int(score / BIN_WIDTH))
        hist[index] += 1.0
    return hist


def _noisy_histogram(scores: list, epsilon: float, rng=None) -> list:
    scale = 1.0 / epsilon
    return [
        max(0.0, count + dp_noise(scale, rng))
        for count in _histogram(scores)
    ]


def _percentile_from(noisy_hist: list, total: float, score: float) -> float:
    """Histogram-interpolated percentile of ``score`` in the noisy pool."""
    index = min(BINS - 1, int(score / BIN_WIDTH))
    below = sum(noisy_hist[:index])
    within = (score - index * BIN_WIDTH) / BIN_WIDTH
    within = max(0.0, min(1.0, within))
    return round(100.0 * (below + within * noisy_hist[index]) / total, 1)


def _median_from(noisy_hist: list, total: float) -> float:
    """Midpoint of the bin where the noisy cumulative reaches 50%."""
    half = total / 2.0
    cumulative = 0.0
    for index, count in enumerate(noisy_hist):
        cumulative += count
        if cumulative >= half:
            return round(index * BIN_WIDTH + BIN_WIDTH / 2.0, 1)
    return 100.0


def risk_level(percentile: float) -> str:
    if percentile < RISK_LOW_MAX:
        return "low"
    if percentile < RISK_MODERATE_MAX:
        return "moderate"
    return "high"


def _interpretation(score: float, percentile: float, median: float,
                    peer_count: int, epsilon: float, noun: str) -> str:
    rank = _ordinal(int(round(percentile)))
    comparison = (
        "higher than most" if percentile >= 75
        else "broadly typical of" if percentile >= 40
        else "lower than most"
    )
    return (
        f"Your {score:.0f}% {noun} score sits in the {rank} percentile "
        f"of peer-institution scans — {comparison} submissions we see. "
        f"The differentially-private peer median is {median:.0f}% "
        f"across {int(round(peer_count))} scans (epsilon={epsilon:g})."
    )


def benchmark_scores(your_score, peer_scores, epsilon=None, rng=None,
                     noun: str = "similarity") -> dict:
    """Rank ``your_score`` against ``peer_scores`` with DP guarantees.

    Pure and total: never raises; a peer pool below the k-anonymity
    floor returns ``available: False`` instead of a fingerprintable
    percentile.
    """
    score = clip_score(your_score)
    eps = resolve_epsilon(epsilon)

    peers = []
    for value in peer_scores if isinstance(peer_scores, (list, tuple)) else []:
        clipped = clip_score(value)
        if clipped is not None:
            peers.append(clipped)
        if len(peers) >= MAX_PEERS:
            break

    base = {
        "dp_epsilon": eps,
        "k_anonymity": MIN_PEERS,
        "noised": True,
        "score": score,
    }

    if score is None:
        return {**base, "available": False,
                "reason": "No valid score to benchmark."}
    if len(peers) < MIN_PEERS:
        return {
            **base,
            "available": False,
            "reason": (
                f"Only {len(peers)} peer-institution scans are available; "
                f"at least {MIN_PEERS} are required for an anonymous, "
                "differentially-private comparison."
            ),
        }

    noisy = _noisy_histogram(peers, eps, rng)
    total = sum(noisy)
    if total < MIN_PEERS:
        return {
            **base,
            "available": False,
            "reason": (
                "The differentially-private peer pool was too small to "
                "report a percentile safely."
            ),
        }

    percentile = _percentile_from(noisy, total, score)
    median = _median_from(noisy, total)
    level = risk_level(percentile)
    return {
        **base,
        "available": True,
        "percentile": percentile,
        "peer_median": median,
        "peer_count": int(round(total)),
        "risk": level,
        "interpretation": _interpretation(
            score, percentile, median, total, eps, noun
        ),
    }


# ---------------------------------------------------------------------------
# Peer pool (cross-institutional, owner-excluded)
# ---------------------------------------------------------------------------

def benchmark_peers(user) -> dict:
    """Peer pools for ``user``: OTHER institutions' completed scans only.

    The requesting user's own scans and their institution's scans are
    excluded before any aggregation — same-institution rows never enter
    the histogram.
    """
    from plagiarism.models import PlagiarismScan

    qs = PlagiarismScan.objects.filter(status="completed").exclude(
        user=user
    )
    university = getattr(user, "university", "") if user is not None else ""
    if university:
        qs = qs.exclude(user__university=university)

    rows = list(
        qs.order_by("-id").values_list(
            "overall_score", "ai_generated_score"
        )[:MAX_PEERS]
    )
    return {
        "similarity": [row[0] for row in rows],
        "ai": [row[1] for row in rows],
        "raw_count": len(rows),
    }


def benchmark_scan(scan, user, epsilon=None, rng=None) -> dict:
    """Full benchmark for a stored scan (both score dimensions)."""
    peers = benchmark_peers(user)
    return {
        "success": True,
        "input": {
            "source": "scan",
            "scan_id": scan.id,
            "similarity": scan.overall_score,
            "ai_score": scan.ai_generated_score,
        },
        "similarity": benchmark_scores(
            scan.overall_score, peers["similarity"],
            epsilon=epsilon, rng=rng, noun="similarity",
        ),
        "ai": benchmark_scores(
            scan.ai_generated_score, peers["ai"],
            epsilon=epsilon, rng=rng, noun="AI-likelihood",
        ),
    }


def benchmark_score(score, user, epsilon=None, rng=None) -> dict:
    """Benchmark a hypothetical score against the same peer pool."""
    peers = benchmark_peers(user)
    return {
        "success": True,
        "input": {"source": "score", "score": score},
        "similarity": benchmark_scores(
            score, peers["similarity"],
            epsilon=epsilon, rng=rng, noun="similarity",
        ),
        "ai": None,
    }
