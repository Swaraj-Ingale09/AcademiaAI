import re
import math
import logging
from collections import Counter

logger = logging.getLogger("apps")

try:
    from ml.ml_detector import MLAIDetector
    _ml_detector_instance = MLAIDetector()
    _ml_available = True
except Exception:
    _ml_available = False
    _ml_detector_instance = None


class AIDetector:
    AI_PHRASES = [
        "furthermore", "moreover", "in conclusion", "it is important to note",
        "as mentioned", "in summary", "it should be noted", "according to",
        "in the context of", "it is worth", "this paper aims", "in this regard",
        "it is well known", "as we know", "in recent years", "has emerged as",
        "play a crucial role", "shed light on", "comprehensive understanding",
        "numerous studies", "aforementioned", "delve into", "landscape",
        "paradigm", "multifaceted", "tapestry", "leverage", "utilize",
        "it goes without saying", "needless to say", "at the end of the day",
        "in today's world", "rapidly evolving", "cutting-edge", "game-changer",
        "it is undeniable", "without a doubt", "undeniably",
        "profound implications", "significant potential", "remarkable precision",
        "demonstrated significant", "enhanced", "facilitates",
        "strategic business outcomes", "operational efficiency",
        "decision-making processes", "unstructured data sources",
        "integration of", "utilization of", "implementation of",
        "notably", "consequently", "significantly", "subsequently",
        "pivotal", "instrumental", "paramount", "indispensable",
        "encompasses", "necessitates", "exacerbate", "amplify",
        "holistic approach", "robust framework", "streamline",
        "synergy", "optimization", "scalable", "innovative",
        "it is worth noting", "as a result", "in addition",
        "to illustrate", "for instance", "specifically",
        "the ability to", "the process of", "the role of",
        "plays a vital", "plays a key", "of great importance",
        "a comprehensive", "a thorough", "an in-depth",
        "emerging trends", "evolving landscape", "rapid advancement",
        "in order to", "it is essential", "this is because",
        "as a result of", "in light of", "with regard to",
        "it can be argued", "it is evident", "it is clear that",
        "this suggests", "this indicates", "this demonstrates",
        "one of the key", "one of the most", "an important aspect",
        "a key factor", "a major challenge", "a significant issue",
        "plays an important role", "has become increasingly",
        "in the modern era", "in contemporary society",
    ]

    FORMAL_MARKERS = [
        "furthermore", "moreover", "consequently", "subsequently",
        "nevertheless", "notwithstanding", "aforementioned",
        "comprehensive", "facilitate", "implement", "utilize",
        "leverage", "streamline", "optimize", "enhance",
        "significant", "substantial", "considerable", "subsequent",
        "therefore", "thus", "hence", "accordingly",
        "necessitate", "demonstrate", "establish", "constitute",
        "hypothesis", "methodology", "empirical", "theoretical",
        "paradigm", "framework", "implications", "notwithstanding",
    ]

    TRANSITION_WORDS = [
        "furthermore", "moreover", "additionally", "consequently",
        "therefore", "thus", "hence", "however", "nevertheless",
        "specifically", "particularly", "notably", "significantly",
        "subsequently", "accordingly", "ultimately", "essentially",
        "inherently", "predominantly", "substantially",
        "likewise", "similarly", "conversely", "alternatively",
        "meanwhile", "nevertheless", "nonetheless",
    ]

    def detect(self, text: str) -> dict:
        if not text or len(text.split()) < 20:
            return {
                "is_ai": False,
                "confidence": 0.0,
                "overall_score": 0.0,
                "paragraph_scores": [],
                "sentence_scores": [],
                "metrics": {},
            }

        if _ml_available and _ml_detector_instance is not None:
            try:
                ml_result = _ml_detector_instance.predict(text)
                metrics = self._compute_metrics(text)
                paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
                paragraph_scores = [self._score_paragraph(p) for p in paragraphs[:20]]
                sentences = self._split_sentences(text)
                sentence_scores = [
                    {"text": s[:100], "score": self._score_sentence(s)}
                    for s in sentences[:50]
                ]
                return {
                    "is_ai": ml_result["is_ai"],
                    "confidence": ml_result["confidence"],
                    "overall_score": ml_result["overall_score"],
                    "paragraph_scores": paragraph_scores,
                    "sentence_scores": sentence_scores,
                    "metrics": metrics,
                }
            except Exception:
                logger.warning("ML detector failed, falling back to rule-based", exc_info=True)

        metrics = self._compute_metrics(text)
        overall_score = self._compute_ai_score(metrics)

        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        paragraph_scores = [self._score_paragraph(p) for p in paragraphs[:20]]

        sentences = self._split_sentences(text)
        sentence_scores = [
            {"text": s[:100], "score": self._score_sentence(s)}
            for s in sentences[:50]
        ]

        return {
            "is_ai": overall_score >= 50,
            "confidence": self._compute_confidence(overall_score),
            "overall_score": round(overall_score, 2),
            "paragraph_scores": paragraph_scores,
            "sentence_scores": sentence_scores,
            "metrics": metrics,
        }

    def _compute_metrics(self, text: str) -> dict:
        words = text.split()
        sentences = self._split_sentences(text)

        return {
            "word_count": len(words),
            "sentence_count": len(sentences),
            "vocab_richness": self._vocab_richness(words),
            "avg_word_length": self._avg_word_length(words),
            "avg_sentence_length": self._avg_sentence_length(sentences),
            "sentence_length_variance": self._sentence_length_variance(sentences),
            "burstiness": self._burstiness(sentences),
            "transition_entropy": self._transition_entropy(text),
            "punctuation_ratio": self._punctuation_ratio(text),
            "ai_phrase_count": self._ai_phrase_count(text),
            "ai_phrase_density": self._ai_phrase_density(text, words),
            "type_token_ratio": self._type_token_ratio(words),
            "hapax_legomena_ratio": self._hapax_legomena(words),
            "yule_k_measure": self._yule_k_measure(words),
            "avg_sentence_complexity": self._sentence_complexity(sentences),
            "passive_voice_ratio": self._passive_voice_ratio(sentences),
            "repeated_starters": self._repeated_starters(sentences),
            "formality_score": self._formality_score(words),
            "connective_density": self._connective_density(words),
            "paragraph_uniformity": self._paragraph_uniformity(text),
            "vocabulary_diversity": self._vocabulary_diversity(words),
            "sentence_rhythm": self._sentence_rhythm(sentences),
            "redundancy_score": self._redundancy_score(text),
        }

    def _vocab_richness(self, words: list) -> float:
        if not words:
            return 0.0
        unique = set(w.lower() for w in words if w.isalpha())
        alpha_words = [w for w in words if w.isalpha()]
        return len(unique) / max(len(alpha_words), 1)

    def _avg_word_length(self, words: list) -> float:
        alpha_words = [w for w in words if w.isalpha()]
        if not alpha_words:
            return 0.0
        return sum(len(w) for w in alpha_words) / len(alpha_words)

    def _avg_sentence_length(self, sentences: list) -> float:
        if not sentences:
            return 0.0
        return sum(len(s.split()) for s in sentences) / len(sentences)

    def _sentence_length_variance(self, sentences: list) -> float:
        if len(sentences) < 2:
            return 0.0
        lengths = [len(s.split()) for s in sentences]
        mean = sum(lengths) / len(lengths)
        return sum((l - mean) ** 2 for l in lengths) / len(lengths)

    def _burstiness(self, sentences: list) -> float:
        if len(sentences) < 2:
            return 0.0
        lengths = [len(s.split()) for s in sentences]
        mean = sum(lengths) / len(lengths)
        if mean == 0:
            return 0.0
        std = math.sqrt(sum((l - mean) ** 2 for l in lengths) / len(lengths))
        return std / mean

    def _transition_entropy(self, text: str) -> float:
        words = text.lower().split()
        if len(words) < 10:
            return 0.0
        bigrams = [(words[i], words[i + 1]) for i in range(len(words) - 1)]
        bigram_counts = Counter(bigrams)
        total = len(bigrams)
        entropy = 0.0
        for count in bigram_counts.values():
            p = count / total
            if p > 0:
                entropy -= p * math.log2(p)
        return entropy

    def _punctuation_ratio(self, text: str) -> float:
        if not text:
            return 0.0
        punct = sum(1 for c in text if c in ".,;:!?-()[]{}")
        return punct / len(text)

    def _ai_phrase_count(self, text: str) -> int:
        text_lower = text.lower()
        return sum(1 for phrase in self.AI_PHRASES if phrase in text_lower)

    def _ai_phrase_density(self, text: str, words: list) -> float:
        count = self._ai_phrase_count(text)
        return count / max(len(words), 1) * 1000

    def _type_token_ratio(self, words: list) -> float:
        if not words:
            return 0.0
        alpha_words = [w.lower() for w in words if w.isalpha()]
        if len(alpha_words) < 50:
            return len(set(alpha_words)) / max(len(alpha_words), 1)
        window_size = 50
        ttrs = []
        for i in range(0, len(alpha_words) - window_size + 1, window_size // 2):
            window = alpha_words[i:i + window_size]
            ttrs.append(len(set(window)) / len(window))
        return sum(ttrs) / len(ttrs) if ttrs else 0.0

    def _hapax_legomena(self, words: list) -> float:
        counts = Counter(w.lower() for w in words if w.isalpha())
        if not counts:
            return 0.0
        hapax = sum(1 for c in counts.values() if c == 1)
        return hapax / len(counts)

    def _yule_k_measure(self, words: list) -> float:
        counts = Counter(w.lower() for w in words if w.isalpha())
        n = sum(counts.values())
        if n <= 1:
            return 0.0
        M2 = sum(c * (c - 1) for c in counts.values())
        if M2 == 0:
            return 0.0
        return 10000 * (M2 - n) / (n * n)

    def _sentence_complexity(self, sentences: list) -> float:
        if not sentences:
            return 0.0
        complexities = []
        for s in sentences:
            clause_markers = s.count(",") + s.count(";") + s.count(":")
            complexities.append(clause_markers + 1)
        return sum(complexities) / len(complexities)

    def _passive_voice_ratio(self, sentences: list) -> float:
        if not sentences:
            return 0.0
        passive_patterns = re.compile(
            r'\b(is|are|was|were|been|being|be)\s+\w+ed\b', re.IGNORECASE
        )
        passive_count = sum(1 for s in sentences if passive_patterns.search(s))
        return passive_count / len(sentences)

    def _repeated_starters(self, sentences: list) -> float:
        if len(sentences) < 3:
            return 0.0
        starters = [s.split()[0].lower() for s in sentences if s.split()]
        counts = Counter(starters)
        max_count = max(counts.values()) if counts else 0
        return max_count / len(sentences)

    def _formality_score(self, words: list) -> float:
        if not words:
            return 0.0
        lower_words = [w.lower() for w in words if w.isalpha()]
        if not lower_words:
            return 0.0
        formal_count = sum(1 for w in lower_words if w in self.FORMAL_MARKERS)
        return formal_count / len(lower_words)

    def _connective_density(self, words: list) -> float:
        if not words:
            return 0.0
        lower_words = [w.lower() for w in words if w.isalpha()]
        if not lower_words:
            return 0.0
        conn_count = sum(1 for w in lower_words if w in self.TRANSITION_WORDS)
        return conn_count / len(lower_words)

    def _paragraph_uniformity(self, text: str) -> float:
        """AI text tends to have very uniform paragraph lengths."""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        if len(paragraphs) < 3:
            return 0.0
        lengths = [len(p.split()) for p in paragraphs]
        mean = sum(lengths) / len(lengths)
        if mean == 0:
            return 0.0
        std = math.sqrt(sum((l - mean) ** 2 for l in lengths) / len(lengths))
        cv = std / mean  # coefficient of variation
        # Low CV = very uniform = more AI-like
        return max(0, 1 - cv)

    def _vocabulary_diversity(self, words: list) -> float:
        """Measure vocabulary diversity using Guiraud's index."""
        alpha_words = [w.lower() for w in words if w.isalpha()]
        if not alpha_words:
            return 0.0
        unique = len(set(alpha_words))
        total = len(alpha_words)
        return unique / math.sqrt(total) if total > 0 else 0.0

    def _sentence_rhythm(self, sentences: list) -> float:
        """AI text often has monotonous rhythm — measure sentence length patterns."""
        if len(sentences) < 4:
            return 0.0
        lengths = [len(s.split()) for s in sentences]
        # Check autocorrelation — AI text has low autocorrelation in sentence lengths
        mean = sum(lengths) / len(lengths)
        var = sum((l - mean) ** 2 for l in lengths) / len(lengths)
        if var == 0:
            return 1.0  # perfectly uniform = very AI-like
        autocorr = 0
        for i in range(len(lengths) - 1):
            autocorr += (lengths[i] - mean) * (lengths[i + 1] - mean)
        autocorr /= (var * (len(lengths) - 1))
        # Low autocorrelation = less rhythmic variation = more AI-like
        return max(0, 1 - abs(autocorr))

    def _redundancy_score(self, text: str) -> float:
        """AI text often repeats similar phrases. Measure redundancy."""
        sentences = self._split_sentences(text)
        if len(sentences) < 3:
            return 0.0
        # Check for repeated word sequences
        trigrams = []
        words = text.lower().split()
        for i in range(len(words) - 2):
            trigrams.append(tuple(words[i:i + 3]))
        if not trigrams:
            return 0.0
        counts = Counter(trigrams)
        repeated = sum(1 for c in counts.values() if c > 1)
        return repeated / len(trigrams)

    def _compute_ai_score(self, metrics: dict) -> float:
        score = 0.0

        # Vocabulary richness (AI tends to be rich but uniform)
        vr = metrics["vocab_richness"]
        if vr > 0.92:
            score += 12
        elif vr > 0.85:
            score += 6

        # AI phrase usage (strongest signal)
        apc = metrics["ai_phrase_count"]
        if apc >= 8:
            score += 25
        elif apc >= 5:
            score += 18
        elif apc >= 3:
            score += 12
        elif apc >= 1:
            score += 4

        # Burstiness (AI text is less bursty — more uniform)
        b = metrics["burstiness"]
        if b < 0.15:
            score += 20
        elif b < 0.3:
            score += 12
        elif b < 0.5:
            score += 4

        # Average word length (AI uses longer, more formal words)
        awl = metrics["avg_word_length"]
        if awl > 6.0:
            score += 7
        elif awl > 5.5:
            score += 3

        # Sentence length variance (AI is more uniform)
        slv = metrics["sentence_length_variance"]
        if slv < 20:
            score += 10
        elif slv < 50:
            score += 5

        # Transition entropy (AI has lower entropy — more predictable)
        te = metrics["transition_entropy"]
        if te < 4.0:
            score += 8
        elif te < 5.0:
            score += 4

        # Passive voice (AI uses more passive)
        pv = metrics["passive_voice_ratio"]
        if pv > 0.3:
            score += 7
        elif pv > 0.15:
            score += 3

        # Repeated starters (AI repeats sentence openers)
        rs = metrics["repeated_starters"]
        if rs > 0.35:
            score += 7
        elif rs > 0.25:
            score += 3

        # Type-token ratio
        ttr = metrics["type_token_ratio"]
        if ttr > 0.88:
            score += 4

        # Formality
        fs = metrics.get("formality_score", 0)
        if fs > 0.03:
            score += 8
        elif fs > 0.015:
            score += 4

        # Connective density
        cd = metrics.get("connective_density", 0)
        if cd > 0.025:
            score += 7
        elif cd > 0.012:
            score += 3

        # Paragraph uniformity (AI paragraphs are very similar in length)
        pu = metrics.get("paragraph_uniformity", 0)
        if pu > 0.7:
            score += 6
        elif pu > 0.5:
            score += 3

        # Sentence rhythm (AI has monotonous rhythm)
        sr = metrics.get("sentence_rhythm", 0)
        if sr > 0.7:
            score += 5
        elif sr > 0.5:
            score += 2

        # Redundancy (AI repeats phrases)
        rd = metrics.get("redundancy_score", 0)
        if rd > 0.15:
            score += 5
        elif rd > 0.08:
            score += 2

        return min(score, 100)

    def _compute_confidence(self, score: float) -> float:
        if score > 80 or score < 20:
            return 0.9
        elif score > 70 or score < 30:
            return 0.75
        else:
            return 0.6

    def _score_paragraph(self, paragraph: str) -> dict:
        metrics = self._compute_metrics(paragraph)
        score = self._compute_ai_score(metrics)
        return {
            "text": paragraph[:200],
            "score": round(score, 2),
            "word_count": len(paragraph.split()),
        }

    def _score_sentence(self, sentence: str) -> float:
        words = sentence.split()
        if len(words) < 5:
            return 0.0
        score = 0.0
        text_lower = sentence.lower()
        for phrase in self.AI_PHRASES:
            if phrase in text_lower:
                score += 12
        if len(words) > 25:
            score += 8
        avg_len = sum(len(w) for w in words) / len(words)
        if avg_len > 6:
            score += 8
        # Check for formal/academic words
        formal_count = sum(1 for w in words if w.lower() in self.FORMAL_MARKERS)
        if formal_count > 2:
            score += 10
        return min(score, 100)

    def _split_sentences(self, text: str) -> list:
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        return [s.strip() for s in sentences if len(s.strip()) > 10]
