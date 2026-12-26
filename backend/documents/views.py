import re
import logging
from django.db import transaction
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Document, StandardsCheck, Citation
from .serializers import (
    DocumentSerializer,
    StandardsCheckSerializer,
    StandardsCheckRequestSerializer,
    GenerateDocumentSerializer,
    CitationSerializer,
    CitationCreateSerializer,
)
from services.citation_service import CitationService
from core.permissions import IsEmailVerified

logger = logging.getLogger("apps")

# The checkers in StandardsCheckView only exist for these nine styles —
# anything else silently fell through to the IEEE checker.
ALLOWED_STANDARDS = {
    "ieee", "apa", "mla", "chicago", "harvard",
    "vancouver", "nature", "elsevier", "springer",
}
MAX_STANDARDS_PER_REQUEST = 10
MAX_TEXT_LENGTH = 500_000  # same ceiling as the scan endpoint


class DocumentListCreateView(generics.ListCreateAPIView):
    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        doc = serializer.save(user=self.request.user)
        content = doc.content
        text = content.get("text", "")
        doc.word_count = len(text.split()) if text else 0
        doc.save(update_fields=["word_count"])


class DocumentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user)


class StandardsCheckView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        document_id = request.data.get("document_id")
        text = request.data.get("text", "")
        standards = request.data.get("standards", [])
        single_standard = request.data.get("standard")

        if single_standard and not standards:
            standards = [single_standard]

        # Handle comma-separated string: "apa,ieee" -> ["apa", "ieee"]
        if isinstance(standards, str):
            standards = [s.strip() for s in standards.split(",") if s.strip()]
        elif isinstance(standards, (list, tuple)):
            # Hostile payloads (dict/int/None elements) used to reach the
            # checkers below and 500.
            standards = [s.strip() for s in standards if isinstance(s, str) and s.strip()]
        else:
            standards = []

        if not standards:
            return Response({"error": "At least one standard is required"}, status=status.HTTP_400_BAD_REQUEST)
        if len(standards) > MAX_STANDARDS_PER_REQUEST:
            return Response(
                {"error": f"At most {MAX_STANDARDS_PER_REQUEST} standards per request"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        standards = [s.lower() for s in standards]
        unknown = sorted({s for s in standards if s not in ALLOWED_STANDARDS})
        if unknown:
            return Response(
                {"error": f"Unknown standard(s): {', '.join(unknown)}. "
                          f"Supported: {', '.join(sorted(ALLOWED_STANDARDS))}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if document_id is not None and document_id != "":
            # Non-integer ids (strings/lists) used to raise ValueError → 500.
            try:
                document_id = int(document_id)
            except (TypeError, ValueError):
                return Response({"error": "document_id must be an integer"}, status=status.HTTP_400_BAD_REQUEST)
            try:
                document = Document.objects.get(id=document_id, user=request.user)
                # Keep the FULL content dict (title/abstract/references/sections)
                # so the structural checkers below actually have data to inspect.
                content = document.content if isinstance(document.content, dict) else {}
                text = content.get("text", "") or ""
            except Document.DoesNotExist:
                return Response({"error": "Document not found"}, status=status.HTTP_404_NOT_FOUND)
        elif not text:
            return Response({"error": "Either document_id or text is required"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            # Raw-text submission: only the body is knowable, so build a minimal
            # content dict instead of discarding a loaded document's metadata.
            content = {"text": text}

        if not isinstance(text, str):
            return Response({"error": "text must be a string"}, status=status.HTTP_400_BAD_REQUEST)
        if len(text) > MAX_TEXT_LENGTH:
            return Response(
                {"error": f"Text too long. Maximum is {MAX_TEXT_LENGTH:,} characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        results = []
        for standard in standards:
            issues = self._check_format(text, standard, content)
            score = self._calculate_score(issues, standard)
            passed = score >= 80
            results.append({
                "standard": standard,
                "compliant": passed,
                "score": score,
                "issues": issues,
            })

        return Response({"results": results})

    def _calculate_score(self, issues, standard):
        if not issues:
            return 100.0
        penalties = {"title": 5, "abstract": 8, "structure": 15, "references": 10,
                     "citation": 8, "formatting": 5, "paragraph": 3}
        total_penalty = sum(penalties.get(i.get("type", ""), 5) for i in issues)
        return max(0, round(100 - total_penalty, 1))

    def _check_format(self, text, standard, content):
        issues = []
        checkers = {
            "ieee": self._check_ieee,
            "apa": self._check_apa,
            "mla": self._check_mla,
            "chicago": self._check_chicago,
            "harvard": self._check_harvard,
            "vancouver": self._check_vancouver,
            "nature": self._check_nature,
            "elsevier": self._check_elsevier,
            "springer": self._check_springer,
        }
        checker = checkers.get(standard, self._check_ieee)
        issues.extend(checker(text, content))
        return issues

    def _check_ieee(self, text, content):
        issues = []
        title = content.get("title", "")
        if title and title == title.upper() and len(title) > 15:
            issues.append({"type": "title", "line": 1, "message": "Title should be in title case, not ALL CAPS", "suggestion": title.title()})

        abstract = content.get("abstract", "")
        if abstract and len(abstract.split()) > 250:
            issues.append({"type": "abstract", "line": 2, "message": f"IEEE abstract should be max 250 words. Found {len(abstract.split())}", "suggestion": "Condense to under 250 words"})

        references = content.get("references", [])
        if not references:
            issues.append({"type": "references", "line": -1, "message": "No references found. IEEE requires numbered references.", "suggestion": "Add [1], [2], [3] format references"})

        required = ["I.", "INTRODUCTION", "II.", "METHOD", "III.", "RESULT", "IV.", "CONCLUSION"]
        text_upper = text.upper()
        for i in range(0, len(required), 2):
            if required[i] not in text and required[i + 1] not in text_upper:
                issues.append({"type": "structure", "line": -1, "message": f"Missing section: {required[i]} {required[i+1]}", "suggestion": f"Add section {required[i]} {required[i+1]}"})

        paragraphs = text.split("\n\n")
        for i, para in enumerate(paragraphs):
            if para.strip() and len(para.strip().split()) > 200:
                issues.append({"type": "paragraph", "line": i + 1, "message": "Paragraph too long for IEEE format", "suggestion": "Break into shorter paragraphs (max 150-200 words)"})
        return issues

    def _check_apa(self, text, content):
        issues = []
        abstract = content.get("abstract", "")
        if abstract and len(abstract.split()) > 250:
            issues.append({"type": "abstract", "line": 2, "message": "APA abstract should be max 250 words", "suggestion": "Condense to under 250 words"})

        references = content.get("references", [])
        for ref in references:
            if not re.search(r'\(\d{4}\)', str(ref)):
                issues.append({"type": "citation", "line": -1, "message": f"APA reference missing year: {str(ref)[:50]}", "suggestion": "APA requires (Year) in references"})

        if text and not re.search(r'^(Abstract|ABSTRACT)', text[:500], re.IGNORECASE):
            issues.append({"type": "structure", "line": 1, "message": "APA papers should start with 'Abstract' heading", "suggestion": "Add 'Abstract' as first heading"})
        return issues

    def _check_mla(self, text, content):
        issues = []
        if "Works Cited" not in text and "WORKS CITED" not in text.upper():
            issues.append({"type": "references", "line": -1, "message": "MLA requires 'Works Cited' section", "suggestion": "Add 'Works Cited' as final section"})

        # Indentation can only be judged when the submission actually carries
        # indentation. Flagging every unindented plain-text paragraph would be a
        # guaranteed false positive.
        paragraphs = [p for p in text.split("\n\n") if p.strip()]
        indented = [p for p in paragraphs if p.startswith("    ") or p.startswith("\t")]
        if indented and len(indented) < len(paragraphs) - 1:
            for i, para in enumerate(paragraphs):
                if i == 0 or para.startswith("    ") or para.startswith("\t"):
                    continue
                issues.append({
                    "type": "formatting",
                    "line": i + 1,
                    "message": "MLA paragraphs should be indented",
                    "suggestion": "Indent first line by 0.5 inch",
                })
        return issues

    def _check_chicago(self, text, content):
        issues = []
        if "Bibliography" not in text and "BIBLIOGRAPHY" not in text.upper():
            issues.append({"type": "references", "line": -1, "message": "Chicago style requires Bibliography section", "suggestion": "Add 'Bibliography' section"})
        return issues

    def _check_harvard(self, text, content):
        issues = []
        references = content.get("references", [])
        for ref in references:
            if not re.search(r'\(\d{4}\)', str(ref)):
                issues.append({"type": "citation", "line": -1, "message": f"Harvard reference missing year: {str(ref)[:50]}", "suggestion": "Harvard requires (Year) in author-date format"})
        return issues

    def _check_vancouver(self, text, content):
        issues = []
        refs = content.get("references", [])
        if refs:
            numbered = any(re.search(r'\[\d+\]', str(r)) for r in refs)
            if not numbered:
                issues.append({"type": "references", "line": -1, "message": "Vancouver requires numbered references [1], [2]", "suggestion": "Number all references sequentially"})
        return issues

    def _check_nature(self, text, content):
        issues = []
        abstract = content.get("abstract", "")
        if abstract and len(abstract.split()) > 150:
            issues.append({"type": "abstract", "line": 2, "message": "Nature abstract should be max 150 words", "suggestion": "Condense to under 150 words"})
        return issues

    def _check_elsevier(self, text, content):
        issues = []
        abstract = content.get("abstract", "")
        if abstract and len(abstract.split()) > 300:
            issues.append({"type": "abstract", "line": 2, "message": "Elsevier abstract should be max 300 words", "suggestion": "Condense to under 300 words"})
        return issues

    def _check_springer(self, text, content):
        issues = []
        abstract = content.get("abstract", "")
        if abstract and len(abstract.split()) > 200:
            issues.append({"type": "abstract", "line": 2, "message": "Springer abstract should be max 200 words", "suggestion": "Condense to under 200 words"})
        return issues


class GenerateDocumentView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = GenerateDocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        standard = data["format_standard"]

        sections = self._generate_sections(data, standard)

        document = Document.objects.create(
            user=request.user,
            title=data["title"],
            doc_type=data["doc_type"],
            format_standard=standard,
            content={
                "title": data["title"],
                "sections": sections,
                "keywords": data.get("keywords", []),
                "references": data.get("references", []),
                "abstract": "",
                "text": self._sections_to_text(sections),
            },
        )

        return Response(DocumentSerializer(document).data, status=status.HTTP_201_CREATED)

    def _generate_sections(self, data, standard):
        topic = data["topic"]
        doc_type = data["doc_type"]

        if doc_type == "proposal":
            return [
                {"number": "1", "title": "Problem Statement", "content": f"[Define the problem in {topic}]"},
                {"number": "2", "title": "Objectives", "content": f"[Objectives for {topic}]"},
                {"number": "3", "title": "Methodology", "content": f"[Planned methodology for {topic}]"},
                {"number": "4", "title": "Expected Outcomes", "content": "[Expected results]"},
                {"number": "5", "title": "Timeline", "content": "[Project timeline]"},
            ]

        templates = {
            "ieee": [
                {"number": "I", "title": "INTRODUCTION", "content": f"[Introduction to {topic}]"},
                {"number": "II", "title": "RELATED WORK", "content": f"[Literature review related to {topic}]"},
                {"number": "III", "title": "PROPOSED METHOD", "content": f"[Methodology for {topic}]"},
                {"number": "IV", "title": "RESULTS AND DISCUSSION", "content": "[Results will be displayed here]"},
                {"number": "V", "title": "CONCLUSION", "content": f"[Conclusion for {topic}]"},
            ],
            "apa": [
                {"number": "", "title": "Introduction", "content": f"[Introduction to {topic}]"},
                {"number": "", "title": "Literature Review", "content": f"[Literature review for {topic}]"},
                {"number": "", "title": "Methodology", "content": f"[Methodology for {topic}]"},
                {"number": "", "title": "Results", "content": "[Results will be displayed here]"},
                {"number": "", "title": "Discussion", "content": "[Discussion of results]"},
                {"number": "", "title": "Conclusion", "content": f"[Conclusion for {topic}]"},
            ],
            "mla": [
                {"number": "", "title": "", "content": f"[Introduction to {topic}]"},
                {"number": "", "title": "", "content": f"[Body paragraphs about {topic}]"},
                {"number": "", "title": "", "content": "[Analysis and evidence]"},
                {"number": "", "title": "", "content": f"[Conclusion for {topic}]"},
            ],
        }
        return templates.get(standard, templates["ieee"])

    def _sections_to_text(self, sections):
        text = ""
        for section in sections:
            num = section["number"]
            title = section["title"]
            header = f"{num}. {title}" if num else title
            text += f"{header}\n{section['content']}\n\n"
        return text


class CitationCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        style = data.get("citation_style", "apa")
        doi = data.get("doi", "")

        # Ownership check before any work: document_id is client-supplied, and
        # creating a citation against someone else's document (or a nonexistent
        # id → IntegrityError 500) must not be possible.
        document_id = data.get("document_id")
        if document_id is not None:
            if not Document.objects.filter(id=document_id, user=request.user).exists():
                return Response(
                    {"error": "Document not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )

        # Auto-fetch metadata from CrossRef if DOI provided but title missing
        if doi and not data.get("title"):
            try:
                from services.crossref import CrossRefService
                crossref = CrossRefService()
                meta = crossref.lookup_doi(doi)
                if meta.get("verified"):
                    data["title"] = meta.get("title", "")
                    data["authors"] = meta.get("authors", [])
                    data["year"] = meta.get("year", "")
                    data["journal"] = meta.get("journal", "")
                    data["volume"] = meta.get("volume", "")
                    data["issue"] = meta.get("issue", "")
                    data["pages"] = meta.get("pages", "")
                    data["publisher"] = meta.get("publisher", "")
                    if not data.get("url"):
                        data["url"] = meta.get("url", "")
            except Exception as e:
                logger.warning(f"CrossRef DOI lookup failed for {doi}: {e}")

        citation_service = CitationService()

        source = {
            "title": data.get("title", ""),
            "authors": data.get("authors", []),
            "year": data.get("year", ""),
            "journal": data.get("journal", ""),
            "volume": data.get("volume", ""),
            "issue": data.get("issue", ""),
            "pages": data.get("pages", ""),
            "doi": data.get("doi", ""),
            "url": data.get("url", ""),
            "publisher": data.get("publisher", ""),
        }

        result = citation_service.generate_citation(source, style)

        with transaction.atomic():
            citation = Citation.objects.create(
                user=request.user,
                document_id=data.get("document_id"),
                doi=data.get("doi", ""),
                title=data.get("title", ""),
                authors=data.get("authors", []),
                year=data.get("year", ""),
                journal=data.get("journal", ""),
                volume=data.get("volume", ""),
                issue=data.get("issue", ""),
                pages=data.get("pages", ""),
                url=data.get("url", ""),
                publisher=data.get("publisher", ""),
                citation_style=style,
                formatted_citation=result.get("citation", ""),
                verified=result.get("success", False),
            )

        return Response(CitationSerializer(citation).data, status=status.HTTP_201_CREATED)


class CitationListView(generics.ListAPIView):
    serializer_class = CitationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = Citation.objects.filter(user=self.request.user)
        style = self.request.query_params.get("style")
        if style:
            queryset = queryset.filter(citation_style=style)
        document_id = self.request.query_params.get("document_id")
        if document_id:
            queryset = queryset.filter(document_id=document_id)
        return queryset


class CitationVerifyView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        doi = request.data.get("doi", "")
        if not doi:
            return Response({"error": "DOI is required"}, status=status.HTTP_400_BAD_REQUEST)

        from services.crossref import CrossRefService
        service = CrossRefService()
        result = service.verify_citation({"doi": doi})

        return Response(result)


class CitationSearchView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        query = request.query_params.get("q", "")
        source = request.query_params.get("source", "crossref")

        if not query:
            return Response({"error": "Query is required"}, status=status.HTTP_400_BAD_REQUEST)

        if source == "crossref":
            from services.crossref import CrossRefService
            service = CrossRefService()
            results = service.search(query)
        elif source == "openalex":
            from services.openalex import OpenAlexService
            service = OpenAlexService()
            results = service.search(query)
        elif source == "semantic_scholar":
            from services.semantic_scholar import SemanticScholarEngine
            engine = SemanticScholarEngine()
            results = engine.search(query)
        else:
            return Response({"error": "Invalid source"}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"results": results, "source": source, "count": len(results)})
