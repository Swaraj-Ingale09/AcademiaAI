import os
import re
import math
import logging
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger("apps")

MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_PATH = MODEL_DIR / "ai_detector_model.pkl"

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

FEATURE_NAMES = [
    "perplexity", "burstiness", "vocab_richness", "avg_word_length",
    "avg_sentence_length", "sentence_length_variance", "transition_entropy",
    "punctuation_ratio", "ai_phrase_count", "ai_phrase_density",
    "type_token_ratio", "hapax_legomena", "yule_k_measure",
    "passive_voice_ratio", "repeated_starters", "formality_score",
    "connective_density", "paragraph_uniformity", "vocabulary_diversity",
    "sentence_rhythm",
]


class MLAIDetector:
    def __init__(self):
        self.model = None
        self.scaler = None
        self.is_trained = False
        self._load_or_train()

    def _split_sentences(self, text):
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        return [s.strip() for s in sentences if len(s.strip()) > 10]

    def extract_features(self, text):
        words = text.split()
        sentences = self._split_sentences(text)
        alpha_words = [w for w in words if w.isalpha()]
        lower_words = [w.lower() for w in alpha_words]

        unique_words = set(lower_words)
        word_count = len(alpha_words)
        sentence_count = len(sentences)

        vocab_richness = len(unique_words) / max(word_count, 1)

        avg_word_length = sum(len(w) for w in alpha_words) / max(word_count, 1)

        sentence_lengths = [len(s.split()) for s in sentences]
        avg_sentence_length = sum(sentence_lengths) / max(sentence_count, 1)

        if sentence_count >= 2:
            mean_sl = avg_sentence_length
            sentence_length_variance = sum((sl - mean_sl) ** 2 for sl in sentence_lengths) / sentence_count
        else:
            sentence_length_variance = 0.0

        if sentence_count >= 2:
            std = math.sqrt(sum((sl - avg_sentence_length) ** 2 for sl in sentence_lengths) / sentence_count)
            burstiness = std / max(avg_sentence_length, 1)
        else:
            burstiness = 0.0

        bigrams = [(lower_words[i], lower_words[i + 1]) for i in range(len(lower_words) - 1)]
        if bigrams:
            bigram_counts = Counter(bigrams)
            total_bigrams = len(bigrams)
            transition_entropy = -sum(
                (c / total_bigrams) * math.log2(c / total_bigrams)
                for c in bigram_counts.values()
                if c / total_bigrams > 0
            )
        else:
            transition_entropy = 0.0

        punct_count = sum(1 for c in text if c in ".,;:!?-()[]{}")
        punctuation_ratio = punct_count / max(len(text), 1)

        text_lower = text.lower()
        ai_phrase_count = sum(1 for phrase in AI_PHRASES if phrase in text_lower)
        ai_phrase_density = ai_phrase_count / max(word_count, 1) * 1000

        if word_count < 50:
            type_token_ratio = len(unique_words) / max(word_count, 1)
        else:
            window_size = 50
            ttrs = []
            for i in range(0, word_count - window_size + 1, window_size // 2):
                window = lower_words[i:i + window_size]
                ttrs.append(len(set(window)) / window_size)
            type_token_ratio = sum(ttrs) / len(ttrs) if ttrs else 0.0

        word_counts = Counter(lower_words)
        hapax_count = sum(1 for c in word_counts.values() if c == 1)
        hapax_legomena = hapax_count / max(len(word_counts), 1)

        n = sum(word_counts.values())
        if n > 1:
            M2 = sum(c * (c - 1) for c in word_counts.values())
            yule_k_measure = 10000 * (M2 - n) / (n * n) if M2 > 0 else 0.0
        else:
            yule_k_measure = 0.0

        passive_pattern = re.compile(r'\b(is|are|was|were|been|being|be)\s+\w+ed\b', re.IGNORECASE)
        passive_count = sum(1 for s in sentences if passive_pattern.search(s))
        passive_voice_ratio = passive_count / max(sentence_count, 1)

        if sentence_count >= 3:
            starters = [s.split()[0].lower() for s in sentences if s.split()]
            starter_counts = Counter(starters)
            max_starter_count = max(starter_counts.values()) if starter_counts else 0
            repeated_starters = max_starter_count / sentence_count
        else:
            repeated_starters = 0.0

        formal_count = sum(1 for w in lower_words if w in FORMAL_MARKERS)
        formality_score = formal_count / max(word_count, 1)

        connective_count = sum(1 for w in lower_words if w in TRANSITION_WORDS)
        connective_density = connective_count / max(word_count, 1)

        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        if len(paragraphs) >= 3:
            p_lengths = [len(p.split()) for p in paragraphs]
            p_mean = sum(p_lengths) / len(p_lengths)
            if p_mean > 0:
                p_std = math.sqrt(sum((pl - p_mean) ** 2 for pl in p_lengths) / len(p_lengths))
                cv = p_std / p_mean
                paragraph_uniformity = max(0, 1 - cv)
            else:
                paragraph_uniformity = 0.0
        else:
            paragraph_uniformity = 0.0

        vocabulary_diversity = len(unique_words) / math.sqrt(max(word_count, 1))

        if sentence_count >= 4:
            mean_sl = avg_sentence_length
            var = sum((sl - mean_sl) ** 2 for sl in sentence_lengths) / sentence_count
            if var == 0:
                sentence_rhythm = 1.0
            else:
                autocorr = sum(
                    (sentence_lengths[i] - mean_sl) * (sentence_lengths[i + 1] - mean_sl)
                    for i in range(len(sentence_lengths) - 1)
                )
                autocorr /= (var * (len(sentence_lengths) - 1))
                sentence_rhythm = max(0, 1 - abs(autocorr))
        else:
            sentence_rhythm = 0.0

        perplexity = transition_entropy

        features = [
            perplexity, burstiness, vocab_richness, avg_word_length,
            avg_sentence_length, sentence_length_variance, transition_entropy,
            punctuation_ratio, ai_phrase_count, ai_phrase_density,
            type_token_ratio, hapax_legomena, yule_k_measure,
            passive_voice_ratio, repeated_starters, formality_score,
            connective_density, paragraph_uniformity, vocabulary_diversity,
            sentence_rhythm,
        ]

        return np.array(features, dtype=np.float64)

    def _generate_synthetic_training_data(self):
        ai_features = []
        human_features = []

        for i in range(500):
            base_features = [
                np.random.uniform(3.0, 5.5),
                np.random.uniform(0.05, 0.25),
                np.random.uniform(0.80, 0.95),
                np.random.uniform(5.0, 7.0),
                np.random.uniform(15.0, 35.0),
                np.random.uniform(5.0, 40.0),
                np.random.uniform(3.0, 5.5),
                np.random.uniform(0.03, 0.08),
                np.random.randint(5, 20),
                np.random.uniform(5.0, 25.0),
                np.random.uniform(0.75, 0.95),
                np.random.uniform(0.5, 0.85),
                np.random.uniform(50.0, 300.0),
                np.random.uniform(0.15, 0.50),
                np.random.uniform(0.15, 0.45),
                np.random.uniform(0.015, 0.06),
                np.random.uniform(0.01, 0.04),
                np.random.uniform(0.4, 0.85),
                np.random.uniform(5.0, 20.0),
                np.random.uniform(0.3, 0.85),
            ]
            ai_features.append(base_features)

        for i in range(500):
            base_features = [
                np.random.uniform(5.0, 8.0),
                np.random.uniform(0.2, 0.8),
                np.random.uniform(0.4, 0.85),
                np.random.uniform(4.0, 5.5),
                np.random.uniform(8.0, 25.0),
                np.random.uniform(30.0, 200.0),
                np.random.uniform(5.0, 8.0),
                np.random.uniform(0.02, 0.06),
                np.random.randint(0, 5),
                np.random.uniform(0.0, 8.0),
                np.random.uniform(0.3, 0.80),
                np.random.uniform(0.2, 0.70),
                np.random.uniform(100.0, 500.0),
                np.random.uniform(0.0, 0.20),
                np.random.uniform(0.0, 0.20),
                np.random.uniform(0.0, 0.02),
                np.random.uniform(0.0, 0.012),
                np.random.uniform(0.0, 0.4),
                np.random.uniform(1.0, 10.0),
                np.random.uniform(0.0, 0.4),
            ]
            human_features.append(base_features)

        X = np.array(ai_features + human_features, dtype=np.float64)
        y = np.array([1] * 500 + [0] * 500, dtype=np.int64)

        indices = np.random.permutation(len(X))
        return X[indices], y[indices]

    def train(self):
        X, y = self._generate_synthetic_training_data()
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        self.model = RandomForestClassifier(
            n_estimators=100,
            max_depth=15,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1,
        )
        self.model.fit(X_scaled, y)
        self.is_trained = True

        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": self.model, "scaler": self.scaler}, MODEL_PATH)
        logger.info("ML AI detector model trained and saved to %s", MODEL_PATH)

    def _load_or_train(self):
        if MODEL_PATH.exists():
            try:
                data = joblib.load(MODEL_PATH)
                self.model = data["model"]
                self.scaler = data["scaler"]
                self.is_trained = True
                logger.info("ML AI detector model loaded from %s", MODEL_PATH)
                return
            except Exception:
                logger.warning("Failed to load model, retraining")
        self.train()

    def predict(self, text):
        if not text or len(text.split()) < 20:
            return {
                "is_ai": False,
                "confidence": 0.0,
                "overall_score": 0.0,
                "features": {},
            }

        features = self.extract_features(text)

        if self.is_trained and self.model is not None and self.scaler is not None:
            features_scaled = self.scaler.transform(features.reshape(1, -1))
            ml_prediction = self.model.predict_proba(features_scaled)[0]
            ml_ai_confidence = ml_prediction[1]
            ml_score = ml_ai_confidence * 100
        else:
            ml_score = self._fallback_score(features)
            ml_ai_confidence = ml_score / 100

        fallback_score = self._fallback_score(features)
        overall_score = 0.6 * ml_score + 0.4 * fallback_score

        confidence = self._compute_confidence(overall_score)

        feature_dict = {}
        for i, name in enumerate(FEATURE_NAMES):
            feature_dict[name] = round(float(features[i]), 4)

        return {
            "is_ai": overall_score >= 50,
            "confidence": confidence,
            "overall_score": round(overall_score, 2),
            "features": feature_dict,
        }

    def _fallback_score(self, features):
        score = 0.0

        perplexity = features[0]
        burstiness = features[1]
        vocab_richness = features[2]
        avg_word_length = features[3]
        sentence_length_variance = features[5]
        transition_entropy = features[6]
        ai_phrase_count = features[8]
        type_token_ratio = features[10]
        passive_voice_ratio = features[13]
        repeated_starters = features[14]
        formality_score = features[15]
        connective_density = features[16]
        paragraph_uniformity = features[17]
        sentence_rhythm = features[19]

        if vocab_richness > 0.92:
            score += 12
        elif vocab_richness > 0.85:
            score += 6

        if ai_phrase_count >= 8:
            score += 25
        elif ai_phrase_count >= 5:
            score += 18
        elif ai_phrase_count >= 3:
            score += 12
        elif ai_phrase_count >= 1:
            score += 4

        if burstiness < 0.15:
            score += 20
        elif burstiness < 0.3:
            score += 12
        elif burstiness < 0.5:
            score += 4

        if avg_word_length > 6.0:
            score += 7
        elif avg_word_length > 5.5:
            score += 3

        if sentence_length_variance < 20:
            score += 10
        elif sentence_length_variance < 50:
            score += 5

        if transition_entropy < 4.0:
            score += 8
        elif transition_entropy < 5.0:
            score += 4

        if passive_voice_ratio > 0.3:
            score += 7
        elif passive_voice_ratio > 0.15:
            score += 3

        if repeated_starters > 0.35:
            score += 7
        elif repeated_starters > 0.25:
            score += 3

        if type_token_ratio > 0.88:
            score += 4

        if formality_score > 0.03:
            score += 8
        elif formality_score > 0.015:
            score += 4

        if connective_density > 0.025:
            score += 7
        elif connective_density > 0.012:
            score += 3

        if paragraph_uniformity > 0.7:
            score += 6
        elif paragraph_uniformity > 0.5:
            score += 3

        if sentence_rhythm > 0.7:
            score += 5
        elif sentence_rhythm > 0.5:
            score += 2

        return min(score, 100)

    def _compute_confidence(self, score):
        if score > 80 or score < 20:
            return 0.9
        elif score > 70 or score < 30:
            return 0.75
        return 0.6
