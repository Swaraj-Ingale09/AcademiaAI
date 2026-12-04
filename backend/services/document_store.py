import hashlib
import re
from django.core.cache import cache
from services.fingerprint import DocumentFingerprinter

DOCUMENT_TTL = 86400
DOCUMENT_KEY_PREFIX = "doc"
USER_DOCUMENTS_KEY = "user_docs"
MAX_EXCERPT_LENGTH = 500


def _generate_shingles(text, n=3):
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < n:
        return [" ".join(words)] if words else []
    return [" ".join(words[i:i + n]) for i in range(len(words) - n + 1)]


def _hash_shingles(shingles):
    if not shingles:
        return 0
    h = hashlib.md5()
    for s in shingles:
        h.update(s.encode())
    return int(h.hexdigest(), 16)


class DocumentStore:

    def __init__(self):
        self.fingerprinter = DocumentFingerprinter()

    def store_document(self, scan_id, text, user_id, metadata=None):
        excerpt = text[:MAX_EXCERPT_LENGTH] if text else ""
        words = re.findall(r'\b\w+\b', text.lower()) if text else []
        word_count = len(words)
        shingles = _generate_shingles(text)
        shingle_hash = _hash_shingles(shingles)

        doc_data = {
            "scan_id": scan_id,
            "user_id": user_id,
            "excerpt": excerpt,
            "word_count": word_count,
            "shingle_hash": shingle_hash,
            "metadata": metadata or {},
            "fingerprint": self.fingerprinter.fingerprint(text),
        }

        doc_key = f"{DOCUMENT_KEY_PREFIX}:{scan_id}"
        cache.set(doc_key, doc_data, DOCUMENT_TTL)

        user_docs_key = f"{USER_DOCUMENTS_KEY}:{user_id}"
        user_docs = cache.get(user_docs_key, [])
        if scan_id not in user_docs:
            user_docs.append(scan_id)
        cache.set(user_docs_key, user_docs, DOCUMENT_TTL)

        return doc_data

    def _get_document(self, scan_id):
        doc_key = f"{DOCUMENT_KEY_PREFIX}:{scan_id}"
        return cache.get(doc_key)

    def _shingle_similarity(self, text1, text2):
        shingles1 = set(_generate_shingles(text1))
        shingles2 = set(_generate_shingles(text2))
        if not shingles1 or not shingles2:
            return 0.0
        intersection = shingles1 & shingles2
        union = shingles1 | shingles2
        return len(intersection) / len(union) if union else 0.0

    def search_similar(self, text, limit=10):
        if not text or not text.strip():
            return []

        fp = self.fingerprinter.fingerprint(text)
        all_docs_key = "all_doc_ids"
        all_doc_ids = cache.get(all_docs_key, [])

        results = []
        for scan_id in all_doc_ids:
            doc = self._get_document(scan_id)
            if not doc:
                continue
            fp_sim = self.fingerprinter.compare(fp, doc.get("fingerprint", []))
            shingle_sim = self._shingle_similarity(text, doc.get("excerpt", ""))
            combined = 0.6 * fp_sim + 0.4 * shingle_sim
            if combined > 0.0:
                results.append({
                    "scan_id": doc["scan_id"],
                    "user_id": doc["user_id"],
                    "similarity": round(combined, 4),
                    "excerpt": doc["excerpt"],
                    "word_count": doc["word_count"],
                })
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:limit]

    def register_doc_id(self, scan_id):
        all_docs_key = "all_doc_ids"
        all_doc_ids = cache.get(all_docs_key, [])
        if scan_id not in all_doc_ids:
            all_doc_ids.append(scan_id)
            cache.set(all_docs_key, all_doc_ids, DOCUMENT_TTL)

    def get_user_documents(self, user_id, limit=50):
        user_docs_key = f"{USER_DOCUMENTS_KEY}:{user_id}"
        scan_ids = cache.get(user_docs_key, [])
        recent_ids = scan_ids[-limit:]
        documents = []
        for scan_id in reversed(recent_ids):
            doc = self._get_document(scan_id)
            if doc:
                documents.append({
                    "scan_id": doc["scan_id"],
                    "excerpt": doc["excerpt"],
                    "word_count": doc["word_count"],
                    "metadata": doc.get("metadata", {}),
                })
        return documents[:limit]
