import hashlib
import re
from django.core.cache import cache
from plagiarism.models import PlagiarismScan

SHINGLE_SIZE = 5
NUM_HASH_FUNCTIONS = 128
FINGERPRINT_TTL = 86400
FINGERPRINT_KEY_PREFIX = "fp"
USER_FINGERPRINTS_KEY = "user_fps"


def _hash_function(value, seed):
    return int(hashlib.sha256(f"{seed}:{value}".encode()).hexdigest(), 16)


def _generate_shingles(text):
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < SHINGLE_SIZE:
        return [" ".join(words)] if words else []
    return [" ".join(words[i:i + SHINGLE_SIZE]) for i in range(len(words) - SHINGLE_SIZE + 1)]


def _compute_minhash(shingles, num_hashes):
    if not shingles:
        return [0] * num_hashes

    signature = []
    for i in range(num_hashes):
        min_hash = float('inf')
        for shingle in shingles:
            h = _hash_function(shingle, i)
            if h < min_hash:
                min_hash = h
        signature.append(min_hash)
    return signature


class DocumentFingerprinter:

    def fingerprint(self, text):
        if not text or not text.strip():
            return []
        shingles = _generate_shingles(text)
        return _compute_minhash(shingles, NUM_HASH_FUNCTIONS)

    def compare(self, sig1, sig2):
        if not sig1 or not sig2 or len(sig1) != len(sig2):
            return 0.0
        matches = sum(1 for a, b in zip(sig1, sig2) if a == b)
        return matches / len(sig1)

    def find_similar(self, query_fingerprint, stored_fingerprints, threshold=0.3):
        results = []
        for scan_id, fp in stored_fingerprints.items():
            similarity = self.compare(query_fingerprint, fp)
            if similarity >= threshold:
                results.append({"scan_id": scan_id, "similarity": similarity})
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results

    def store_fingerprint(self, scan_id, fingerprint, user_id):
        key = f"{FINGERPRINT_KEY_PREFIX}:{user_id}:{scan_id}"
        cache.set(key, fingerprint, FINGERPRINT_TTL)
        user_fps_key = f"{USER_FINGERPRINTS_KEY}:{user_id}"
        stored = cache.get(user_fps_key, {})
        stored[str(scan_id)] = fingerprint
        cache.set(user_fps_key, stored, FINGERPRINT_TTL)

    def _get_user_fingerprints(self, user_id):
        user_fps_key = f"{USER_FINGERPRINTS_KEY}:{user_id}"
        return cache.get(user_fps_key, {})

    def check_self_plagiarism(self, text, user_id, threshold=0.5):
        fp = self.fingerprint(text)
        if not fp:
            return []
        stored = self._get_user_fingerprints(user_id)
        if not stored:
            return []
        results = []
        for scan_id, stored_fp in stored.items():
            similarity = self.compare(fp, stored_fp)
            if similarity >= threshold:
                results.append({
                    "scan_id": int(scan_id),
                    "similarity": round(similarity, 4),
                })
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results
