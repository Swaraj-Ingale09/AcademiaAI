import re
import math
import logging
from collections import Counter

logger = logging.getLogger("apps")


class WritingAnalyzer:
    """
    Comprehensive writing quality analysis: readability, grade level,
    style metrics, and academic writing assessment.
    """

    def analyze(self, text: str) -> dict:
        if not text or len(text.split()) < 10:
            return {
                "readability_score": 0,
                "grade_level": "N/A",
                "flesch_kincaid": 0,
                "coleman_liau": 0,
                "automated_readability": 0,
                "word_count": 0,
                "sentence_count": 0,
                "paragraph_count": 0,
                "avg_words_per_sentence": 0,
                "avg_chars_per_word": 0,
                "passive_voice_pct": 0,
                "adverb_density": 0,
                "vocabulary_richness": 0,
                "sentence_variety": 0,
                "transition_density": 0,
                "issues": [],
                "suggestions": [],
            }

        words = text.split()
        sentences = self._split_sentences(text)
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        word_count = len(words)
        sentence_count = len(sentences)
        paragraph_count = max(len(paragraphs), 1)

        # Syllable counting
        total_syllables = sum(self._count_syllables(w) for w in words)
        avg_syllables = total_syllables / max(word_count, 1)

        # Readability scores
        flesch_kincaid = self._flesch_kincaid_grade(word_count, sentence_count, total_syllables)
        flesch_reading = self._flesch_reading_ease(word_count, sentence_count, total_syllables)
        coleman_liau = self._coleman_liau_index(text, word_count, sentence_count)
        automated_readability = self._automated_readability_index(text, word_count, sentence_count)

        # Vocabulary analysis
        alpha_words = [w.lower() for w in words if w.isalpha()]
        unique_words = len(set(alpha_words))
        vocab_richness = unique_words / max(len(alpha_words), 1)

        # Passive voice
        passive_count = self._count_passive(sentences)
        passive_pct = (passive_count / max(sentence_count, 1)) * 100

        # Adverb density
        adverbs = self._count_adverbs(words)
        adverb_density = (adverbs / max(word_count, 1)) * 100

        # Sentence variety
        sentence_lengths = [len(s.split()) for s in sentences]
        sentence_variety = self._sentence_variety(sentence_lengths)

        # Transition words
        transition_count = self._count_transitions(words)
        transition_density = (transition_count / max(word_count, 1)) * 100

        # Grade level mapping
        grade_level = self._map_to_grade_level(flesch_kincaid)

        # Issues and suggestions
        issues = self._detect_issues(
            flesch_kincaid, passive_pct, adverb_density,
            vocab_richness, sentence_variety, avg_syllables,
            sentence_count, word_count
        )
        suggestions = self._generate_suggestions(issues)

        return {
            "readability_score": round(flesch_reading, 1),
            "grade_level": grade_level,
            "flesch_kincaid": round(flesch_kincaid, 1),
            "coleman_liau": round(coleman_liau, 1),
            "automated_readability": round(automated_readability, 1),
            "word_count": word_count,
            "sentence_count": sentence_count,
            "paragraph_count": paragraph_count,
            "avg_words_per_sentence": round(word_count / max(sentence_count, 1), 1),
            "avg_chars_per_word": round(sum(len(w) for w in alpha_words) / max(len(alpha_words), 1), 1),
            "passive_voice_pct": round(passive_pct, 1),
            "adverb_density": round(adverb_density, 1),
            "vocabulary_richness": round(vocab_richness, 3),
            "sentence_variety": round(sentence_variety, 3),
            "transition_density": round(transition_density, 1),
            "issues": issues,
            "suggestions": suggestions,
        }

    def compare_texts(self, text1: str, text2: str) -> dict:
        """Compare two texts for similarity and structural differences."""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())

        # Jaccard similarity
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        jaccard = len(intersection) / max(len(union), 1)

        # Common phrases (3-grams)
        phrases1 = self._get_ngrams(text1.lower().split(), 3)
        phrases2 = self._get_ngrams(text2.lower().split(), 3)
        phrase_intersection = phrases1.intersection(phrases2)
        phrase_union = phrases1.union(phrases2)
        phrase_similarity = len(phrase_intersection) / max(len(phrase_union), 1)

        # Sentence structure comparison
        sents1 = self._split_sentences(text1)
        sents2 = self._split_sentences(text2)
        len1 = [len(s.split()) for s in sents1]
        len2 = [len(s.split()) for s in sents2]
        struct_sim = self._compare_distributions(len1, len2)

        # Overall similarity
        overall = (jaccard * 30 + phrase_similarity * 50 + struct_sim * 20)

        return {
            "overall_similarity": round(overall * 100, 1),
            "word_overlap": round(jaccard * 100, 1),
            "phrase_overlap": round(phrase_similarity * 100, 1),
            "structural_similarity": round(struct_sim * 100, 1),
            "common_words": len(intersection),
            "unique_to_text1": len(words1 - words2),
            "unique_to_text2": len(words2 - words1),
            "common_phrases": len(phrase_intersection),
            "text1_words": len(text1.split()),
            "text2_words": len(text2.split()),
            "verdict": self._comparison_verdict(overall * 100),
        }

    def _comparison_verdict(self, similarity: float) -> str:
        if similarity > 80:
            return "Very high similarity — likely copied or closely paraphrased"
        elif similarity > 60:
            return "High similarity — significant overlap in content"
        elif similarity > 40:
            return "Moderate similarity — some shared content"
        elif similarity > 20:
            return "Low similarity — minor overlap"
        return "Very low similarity — mostly original content"

    def _compare_distributions(self, dist1: list, dist2: list) -> float:
        if not dist1 or not dist2:
            return 0.0
        m1, m2 = sum(dist1) / len(dist1), sum(dist2) / len(dist2)
        s1 = (sum((x - m1) ** 2 for x in dist1) / len(dist1)) ** 0.5 if len(dist1) > 1 else 0
        s2 = (sum((x - m2) ** 2 for x in dist2) / len(dist2)) ** 0.5 if len(dist2) > 1 else 0
        if s1 + s2 == 0:
            return 1.0 if abs(m1 - m2) < 2 else 0.5
        return max(0, 1 - abs(m1 - m2) / (s1 + s2 + 1))

    def _get_ngrams(self, words: list, n: int) -> set:
        return set(tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1)))

    def _split_sentences(self, text: str) -> list:
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        return [s.strip() for s in sentences if len(s.strip()) > 5]

    def _count_syllables(self, word: str) -> int:
        word = word.lower().strip()
        if not word:
            return 0
        if len(word) <= 3:
            return 1
        vowels = "aeiouy"
        count = 0
        prev_vowel = False
        for char in word:
            is_vowel = char in vowels
            if is_vowel and not prev_vowel:
                count += 1
            prev_vowel = is_vowel
        if word.endswith("e") and count > 1:
            count -= 1
        return max(count, 1)

    def _flesch_kincaid_grade(self, words: int, sentences: int, syllables: int) -> float:
        if sentences == 0 or words == 0:
            return 0.0
        return 0.39 * (words / sentences) + 11.8 * (syllables / words) - 15.59

    def _flesch_reading_ease(self, words: int, sentences: int, syllables: int) -> float:
        if sentences == 0 or words == 0:
            return 0.0
        score = 206.835 - 1.015 * (words / sentences) - 84.6 * (syllables / words)
        return max(0, min(100, score))

    def _coleman_liau_index(self, text: str, words: int, sentences: int) -> float:
        if words == 0 or sentences == 0:
            return 0.0
        letters = sum(1 for c in text if c.isalpha())
        L = (letters / words) * 100
        S = (sentences / words) * 100
        return 0.0588 * L - 0.296 * S - 15.8

    def _automated_readability_index(self, text: str, words: int, sentences: int) -> float:
        if words == 0 or sentences == 0:
            return 0.0
        chars = sum(1 for c in text if c.isalnum())
        return 4.71 * (chars / words) + 0.5 * (words / sentences) - 21.43

    def _map_to_grade_level(self, fk: float) -> str:
        if fk < 1:
            return "Kindergarten"
        elif fk < 6:
            return f"Grade {round(fk)}"
        elif fk < 9:
            return f"Middle School (Grade {round(fk)})"
        elif fk < 13:
            return f"High School (Grade {round(fk)})"
        elif fk < 16:
            return "College"
        else:
            return "Graduate Level"

    def _count_passive(self, sentences: list) -> int:
        pattern = re.compile(r'\b(is|are|was|were|been|being|be)\s+\w+ed\b', re.IGNORECASE)
        return sum(1 for s in sentences if pattern.search(s))

    def _count_adverbs(self, words: list) -> int:
        return sum(1 for w in words if w.lower().endswith("ly"))

    def _sentence_variety(self, lengths: list) -> float:
        if len(lengths) < 2:
            return 0.0
        mean = sum(lengths) / len(lengths)
        if mean == 0:
            return 0.0
        std = math.sqrt(sum((l - mean) ** 2 for l in lengths) / len(lengths))
        return min(std / mean, 2.0)

    def _count_transitions(self, words: list) -> int:
        transitions = {
            "furthermore", "moreover", "additionally", "consequently",
            "therefore", "thus", "however", "nevertheless", "specifically",
            "particularly", "notably", "subsequently", "accordingly",
            "alternatively", "similarly", "likewise", "conversely",
            "meanwhile", "nonetheless", "hence", "ultimately",
        }
        return sum(1 for w in words if w.lower() in transitions)

    def _detect_issues(self, fk, passive, adverb, vocab, variety, avg_syl, sent_count, word_count):
        issues = []
        if fk > 14:
            issues.append({"type": "readability", "severity": "high", "message": "Text is very difficult to read (graduate level)"})
        elif fk > 10:
            issues.append({"type": "readability", "severity": "medium", "message": "Text may be too complex for general audiences"})
        if passive > 20:
            issues.append({"type": "passive_voice", "severity": "medium", "message": f"High passive voice usage ({passive:.0f}%) — prefer active voice"})
        if adverb > 3:
            issues.append({"type": "adverbs", "severity": "low", "message": f"Excessive adverb usage ({adverb:.1f}%) — use stronger verbs"})
        if vocab > 0.95:
            issues.append({"type": "vocabulary", "severity": "low", "message": "Very high vocabulary diversity — may feel unnatural"})
        if sent_count > 0 and word_count / sent_count > 30:
            issues.append({"type": "sentence_length", "severity": "medium", "message": "Average sentence length is very high — consider breaking into shorter sentences"})
        if variety < 0.3 and sent_count > 5:
            issues.append({"type": "variety", "severity": "medium", "message": "Low sentence length variety — text feels monotonous"})
        return issues

    def _generate_suggestions(self, issues):
        suggestions = []
        for issue in issues:
            if issue["type"] == "readability":
                suggestions.append("Use shorter sentences and simpler vocabulary to improve readability")
            elif issue["type"] == "passive_voice":
                suggestions.append("Convert passive constructions to active voice (e.g., 'The study was conducted' → 'We conducted the study')")
            elif issue["type"] == "adverbs":
                suggestions.append("Replace adverbs with stronger verbs (e.g., 'quickly ran' → 'sprinted')")
            elif issue["type"] == "sentence_length":
                suggestions.append("Break long sentences into 2-3 shorter ones for clarity")
            elif issue["type"] == "variety":
                suggestions.append("Vary sentence lengths — mix short punchy sentences with longer explanatory ones")
        return suggestions
