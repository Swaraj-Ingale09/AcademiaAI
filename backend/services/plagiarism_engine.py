import time
import re
import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from django.core.cache import cache

logger = logging.getLogger("apps")

MAX_SENTENCES_TO_SCAN = 8
SCAN_TIMEOUT_SECONDS = 20
MAX_FAILURES_BEFORE_ABORT = 2
CACHE_TTL = 3600  # 1 hour
WORKER_COUNT = 4


class PlagiarismEngine:
    """
    Production plagiarism detection engine with parallel API calls,
    Redis caching, multi-method similarity scoring, and graceful degradation.
    """

    def __init__(self):
        self.search_engines = []
        self._init_search_engines()

    def _init_search_engines(self):
        from services.semantic_scholar import SemanticScholarEngine
        from services.citation_service import CrossRefEngine, OpenAlexEngine
        from services.core_engine import CoreEngine

        scholar = SemanticScholarEngine()
        crossref = CrossRefEngine()
        openalex = OpenAlexEngine()
        core = CoreEngine()

        self.search_engines.append(scholar)
        # DEBUG: this runs on every PlagiarismEngine() construction (every
        # scan) — at INFO it logged "ENABLED" hundreds of times a day.
        logger.debug("Semantic Scholar engine: ENABLED")

        if core.enabled:
            self.search_engines.append(core)
            logger.debug("CORE.ac.uk engine: ENABLED")
        else:
            logger.debug("CORE.ac.uk engine: DISABLED (no CORE_API_KEY)")

        if crossref.enabled:
            self.search_engines.append(crossref)
            logger.debug("CrossRef engine: ENABLED")
        else:
            logger.debug("CrossRef engine: DISABLED (no API key)")

        if openalex.enabled:
            self.search_engines.append(openalex)
            logger.debug("OpenAlex engine: ENABLED")
        else:
            logger.debug("OpenAlex engine: DISABLED")

    def _get_cache_key(self, sentence: str) -> str:
        h = hashlib.md5(sentence.lower().strip().encode()).hexdigest()
        return f"plag_search:{h}"

    def scan(self, text: str, user=None) -> dict:
        """Run plagiarism scan with parallel search and caching."""
        start_time = time.time()

        sentences = self._split_sentences(text)
        word_count = len(text.split())
        sentence_count = len(sentences)

        if not self.search_engines:
            logger.warning("No search engines available")
            return {
                "overall_score": 0.0,
                "word_count": word_count,
                "sentence_count": sentence_count,
                "matches": [],
                "sources_searched": 0,
                "scan_duration_ms": 0,
            }

        sentences_to_scan = sentences[:MAX_SENTENCES_TO_SCAN]
        logger.info(f"Scanning {len(sentences_to_scan)}/{len(sentences)} sentences with {len(self.search_engines)} engines")

        all_matches = []
        sources_searched = 0

        # Parallel search across engines
        with ThreadPoolExecutor(max_workers=WORKER_COUNT) as executor:
            futures = {}
            for sentence in sentences_to_scan:
                for engine in self.search_engines:
                    cache_key = self._get_cache_key(f"{sentence}:{engine.__class__.__name__}")
                    cached = cache.get(cache_key)
                    if cached is not None:
                        if cached:
                            for r in cached:
                                r["engine"] = engine.__class__.__name__
                            all_matches.extend(cached)
                        continue
                    future = executor.submit(self._safe_search, engine, sentence)
                    futures[future] = (sentence, engine)

            for future in as_completed(futures, timeout=SCAN_TIMEOUT_SECONDS):
                sentence, engine = futures[future]
                try:
                    results = future.result(timeout=5)
                    cache_key = self._get_cache_key(f"{sentence}:{engine.__class__.__name__}")
                    cache.set(cache_key, results, CACHE_TTL)
                    sources_searched += 1

                    if results:
                        for result in results:
                            snippet = result.get("snippet", result.get("source_snippet", ""))
                            similarity = self._compute_similarity(sentence, snippet)
                            if similarity > 25:
                                all_matches.append({
                                    "matched_text": sentence,
                                    "source_url": result.get("url", ""),
                                    "source_title": result.get("title", ""),
                                    "source_snippet": snippet,
                                    "similarity_score": similarity,
                                    "match_type": self._classify_match(similarity),
                                    "position_start": text.find(sentence),
                                    "position_end": text.find(sentence) + len(sentence),
                                    "confidence": self._compute_confidence(similarity),
                                    "engine": result.get("engine", engine.__class__.__name__),
                                })
                except Exception as e:
                    logger.warning(f"Search failed: {e}")

        # Also run structural fingerprint comparison
        fingerprint_matches = self._fingerprint_analysis(text, sentences_to_scan)
        all_matches.extend(fingerprint_matches)

        deduplicated = self._deduplicate_matches(all_matches)
        overall_score = self._calculate_overall_score(deduplicated, word_count)
        duration_ms = int((time.time() - start_time) * 1000)

        return {
            "overall_score": overall_score,
            "word_count": word_count,
            "sentence_count": sentence_count,
            "matches": deduplicated,
            "sources_searched": sources_searched,
            "scan_duration_ms": duration_ms,
        }

    def _safe_search(self, engine, sentence):
        """Search with error handling."""
        try:
            return engine.search(sentence[:200])
        except Exception as e:
            logger.warning(f"Engine {engine.__class__.__name__} error: {e}")
            return []

    def _split_sentences(self, text: str) -> list:
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        return [s.strip() for s in sentences if len(s.strip()) > 15]

    def _compute_similarity(self, text1: str, text2: str) -> float:
        """Weighted average of 4 similarity methods."""
        if not text1 or not text2:
            return 0.0

        cosine = self._cosine_similarity(text1, text2)
        jaccard = self._jaccard_similarity(text1, text2)
        ngram = self._ngram_similarity(text1, text2)
        token_sort = self._token_sort_ratio(text1, text2)

        # Weight: cosine most important, token sort catches rearrangements.
        # Each component is already a 0-100 percentage and the weights sum to
        # 100, so the weighted sum must be scaled back down. Without the /100
        # this returned 0-10000, which made _classify_match() report every
        # single match as "exact" with maximum confidence.
        weighted = cosine * 35 + jaccard * 25 + ngram * 20 + token_sort * 20
        return round(max(0.0, min(100.0, weighted / 100.0)), 2)

    def _cosine_similarity(self, text1: str, text2: str) -> float:
        try:
            vectorizer = TfidfVectorizer(stop_words="english", max_features=5000)
            tfidf_matrix = vectorizer.fit_transform([text1, text2])
            sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])
            return float(sim[0][0]) * 100
        except Exception:
            return 0.0

    def _jaccard_similarity(self, text1: str, text2: str) -> float:
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        if not words1 or not words2:
            return 0.0
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        return (len(intersection) / len(union)) * 100

    def _ngram_similarity(self, text1: str, text2: str, n: int = 3) -> float:
        words1 = text1.lower().split()
        words2 = text2.lower().split()
        if len(words1) < n or len(words2) < n:
            return 0.0
        ngrams1 = set(tuple(words1[i:i + n]) for i in range(len(words1) - n + 1))
        ngrams2 = set(tuple(words2[i:i + n]) for i in range(len(words2) - n + 1))
        if not ngrams1 or not ngrams2:
            return 0.0
        intersection = ngrams1.intersection(ngrams2)
        union = ngrams1.union(ngrams2)
        return (len(intersection) / len(union)) * 100

    def _token_sort_ratio(self, text1: str, text2: str) -> float:
        """Compare sorted words — catches paraphrased content with rearranged words."""
        sorted1 = " ".join(sorted(text1.lower().split()))
        sorted2 = " ".join(sorted(text2.lower().split()))
        return self._sequence_matcher(sorted1, sorted2)

    def _sequence_matcher(self, s1: str, s2: str) -> float:
        """Simple longest common subsequence ratio."""
        if not s1 or not s2:
            return 0.0
        m, n = len(s1), len(s2)
        if m > 500 or n > 500:
            # Truncate for performance. Re-measure after slicing: forcing
            # m, n = 500, 500 when only ONE side was long left the shorter
            # string under-length, and s2[j - 1] then raised IndexError.
            s1, s2 = s1[:500], s2[:500]
            m, n = len(s1), len(s2)
        prev = [0] * (n + 1)
        for i in range(1, m + 1):
            curr = [0] * (n + 1)
            for j in range(1, n + 1):
                if s1[i - 1] == s2[j - 1]:
                    curr[j] = prev[j - 1] + 1
                else:
                    curr[j] = max(prev[j], curr[j - 1])
            prev = curr
        lcs_len = prev[n]
        return (2.0 * lcs_len / (m + n)) * 100

    def _classify_match(self, similarity: float) -> str:
        if similarity > 80:
            return "exact"
        elif similarity > 60:
            return "paraphrased"
        elif similarity > 40:
            return "structural"
        else:
            return "partial"

    def _compute_confidence(self, similarity: float) -> float:
        if similarity > 85:
            return 0.95
        elif similarity > 70:
            return 0.85
        elif similarity > 50:
            return 0.70
        else:
            return 0.55

    def _fingerprint_analysis(self, text: str, sentences: list) -> list:
        """Detect structural plagiarism via sentence pattern fingerprinting."""
        matches = []
        if len(sentences) < 3:
            return matches

        # Build sentence length + word start pattern fingerprint
        patterns = []
        for s in sentences:
            words = s.split()
            if len(words) < 3:
                continue
            pattern = f"{len(words)}_{words[0].lower()[:3]}_{words[-1].lower()[:3]}"
            patterns.append(pattern)

        # Check for suspiciously uniform patterns (AI-like structure)
        if len(patterns) > 5:
            unique_patterns = len(set(patterns))
            uniformity = 1 - (unique_patterns / len(patterns))
            if uniformity > 0.7:
                # Very uniform structure — possible AI or copied content
                avg_len = sum(len(s.split()) for s in sentences) / len(sentences)
                matches.append({
                    "matched_text": sentences[0][:200] + "...",
                    "source_url": "",
                    "source_title": "Structural analysis",
                    "source_snippet": f"Document shows highly uniform sentence structure (uniformity: {uniformity:.0%}, avg words/sentence: {avg_len:.0f})",
                    "similarity_score": min(uniformity * 60, 75),
                    "match_type": "structural",
                    "position_start": 0,
                    "position_end": len(sentences[0]),
                    "confidence": 0.6,
                    "engine": "FingerprintEngine",
                })

        return matches

    def _deduplicate_matches(self, matches: list) -> list:
        seen = set()
        unique = []
        for match in sorted(matches, key=lambda x: x["similarity_score"], reverse=True):
            key = (match["source_url"], match["matched_text"][:50])
            if key not in seen:
                seen.add(key)
                unique.append(match)
        return unique[:50]

    def _calculate_overall_score(self, matches: list, word_count: int) -> float:
        if word_count == 0 or not matches:
            return 0.0
        matched_words = sum(len(m["matched_text"].split()) for m in matches)
        return round(min((matched_words / word_count) * 100, 100), 2)
