
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from legal_library.services.legal_rag import (
    answer_legal_question,
    answer_question_with_retrieval,
)


class LegalRAGTests(SimpleTestCase):
    """Regression tests for legal answer generation and verification."""

    def setUp(self):
        self.act_name = "Information Technology Act, 2000"

        self.section = SimpleNamespace(
            id=5,
            document_id=1,
            document=SimpleNamespace(
                title=self.act_name
            ),
            section_number="4",
            heading="Legal recognition of electronic records",
            full_text=(
                "Section 4 recognizes electronic records "
                "when they are accessible for subsequent reference."
            ),
        )

        self.sources = [
            {
                "act": self.act_name,
                "section_number": "4",
                "heading": self.section.heading,
                "full_text": self.section.full_text,
            }
        ]

        self.valid_answer = {
            "success": True,
            "answer": (
                "Section 4 of the Information Technology Act, 2000 "
                "recognizes electronic records."
            ),
            "model": "test-model",
        }

        self.valid_citation = {
            "valid": True,
            "cited_citations": [(self.act_name, "4")],
            "verified_citations": [(self.act_name, "4")],
            "unverified_citations": [],
        }

        self.supported_evidence = {
            "success": True,
            "model": "test-model",
            "claims": [
                {
                    "claim": "Section 4 recognizes electronic records.",
                    "status": "SUPPORTED",
                    "cited_sections": [
                        {
                            "act": self.act_name,
                            "section_number": "4",
                        }
                    ],
                    "supporting_sections": [
                        {
                            "act": self.act_name,
                            "section_number": "4",
                        }
                    ],
                    "reason": "Supported by Section 4.",
                }
            ],
        }

    def run_answer_test(
        self,
        answer=None,
        citation=None,
        evidence=None,
        valid_sections=None,
    ):
        """Run answer_legal_question with external services mocked."""

        if answer is None:
            answer = self.valid_answer

        if citation is None:
            citation = self.valid_citation

        if evidence is None:
            evidence = self.supported_evidence

        if valid_sections is None:
            valid_sections = [self.section]

        with (
            patch(
                "legal_library.services.legal_rag.validate_sections",
                return_value=valid_sections,
            ),
            patch(
                "legal_library.services.legal_rag.build_context",
                return_value="Test legal context",
            ),
            patch(
                "legal_library.services.legal_rag.generate_answer",
                return_value=answer,
            ),
            patch(
                "legal_library.services.legal_rag.validate_answer_citations",
                return_value=citation,
            ),
            patch(
                "legal_library.services.legal_rag.verify_claims",
                return_value=evidence,
            ) as verifier,
        ):
            result = answer_legal_question(
                "Test legal question",
                [self.section],
            )

        return result, verifier

    def test_valid_single_section_answer(self):
        """A fully supported answer should be accepted."""

        result, verifier = self.run_answer_test()

        self.assertTrue(result["success"])
        self.assertFalse(result["refused"])
        self.assertEqual(result["refusal_stage"], None)
        self.assertEqual(result["unsupported_claims"], [])
        verifier.assert_called_once()

    def test_missing_citation_is_refused(self):
        """An answer without verifiable citations must be withheld."""

        invalid_citation = {
            "valid": False,
            "cited_citations": [],
            "verified_citations": [],
            "unverified_citations": [],
        }

        result, verifier = self.run_answer_test(
            citation=invalid_citation
        )

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "citation_validation",
        )
        verifier.assert_not_called()

    def test_unverified_citation_is_refused(self):
        """A citation absent from the supplied sources must be refused."""

        invalid_citation = {
            "valid": False,
            "cited_citations": [(self.act_name, "999")],
            "verified_citations": [],
            "unverified_citations": [(self.act_name, "999")],
        }

        result, verifier = self.run_answer_test(
            citation=invalid_citation
        )

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "citation_validation",
        )
        verifier.assert_not_called()

    def test_evidence_verification_failure_is_refused(self):
        """A failed evidence verifier must withhold the answer."""

        failed_evidence = {
            "success": False,
            "error": "Test verification failure",
            "claims": [],
        }

        result, verifier = self.run_answer_test(
            evidence=failed_evidence
        )

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "evidence_verification",
        )
        verifier.assert_called_once()

    def test_unsupported_claim_is_refused(self):
        """An unsupported factual claim must prevent answer acceptance."""

        evidence = {
            "success": True,
            "model": "test-model",
            "claims": [
                self.supported_evidence["claims"][0],
                {
                    "claim": "Section 4 establishes cryptocurrency taxation.",
                    "status": "UNSUPPORTED",
                    "cited_sections": [],
                    "supporting_sections": [],
                    "reason": "Not supported by the supplied source.",
                },
            ],
        }

        result, _ = self.run_answer_test(evidence=evidence)

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "claim_support_validation",
        )
        self.assertEqual(len(result["unsupported_claims"]), 1)
        self.assertEqual(
            result["unsupported_claims"][0]["status"],
            "UNSUPPORTED",
        )

    def test_uncertain_claim_is_refused(self):
        """An uncertain claim must prevent answer acceptance."""

        evidence = {
            "success": True,
            "model": "test-model",
            "claims": [
                self.supported_evidence["claims"][0],
                {
                    "claim": "Section 4 establishes cryptocurrency taxation.",
                    "status": "UNCERTAIN",
                    "cited_sections": [],
                    "supporting_sections": [],
                    "reason": "Not mentioned in the source.",
                },
            ],
        }

        result, _ = self.run_answer_test(evidence=evidence)

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "claim_support_validation",
        )
        self.assertEqual(len(result["unsupported_claims"]), 1)
        self.assertEqual(
            result["unsupported_claims"][0]["status"],
            "UNCERTAIN",
        )

    def test_empty_claim_list_is_refused(self):
        """An empty verification result must never be accepted."""

        evidence = {
            "success": True,
            "model": "test-model",
            "claims": [],
        }

        result, _ = self.run_answer_test(evidence=evidence)

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "claim_support_validation",
        )

    def test_missing_legal_sections_is_refused(self):
        """An answer cannot be generated without valid legal sections."""

        result, verifier = self.run_answer_test(
            valid_sections=[]
        )

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "section_validation",
        )
        verifier.assert_not_called()

    def test_no_keyword_evidence_is_refused(self):
        """Semantic-only matches must not become supporting evidence."""

        with patch(
            "legal_library.services.legal_rag.hybrid_search",
            return_value=[
                {
                    "section": self.section,
                    "score": 0.85,
                    "retrieval_sources": ["semantic"],
                }
            ],
        ):
            with patch(
                "legal_library.services.legal_rag.answer_legal_question"
            ) as answer_mock:
                result = answer_question_with_retrieval(
                    "Test unsupported question"
                )

        self.assertFalse(result["success"])
        self.assertTrue(result["refused"])
        self.assertEqual(
            result["refusal_stage"],
            "keyword_retrieval",
        )
        answer_mock.assert_not_called()

    def test_multiple_keyword_sections_are_passed_to_answer_generation(self):
        second_section = SimpleNamespace(
            id=6,
            document_id=1,
            document=self.section.document,
            section_number="5",
            heading="Legal recognition of digital signatures",
            full_text="Test legal text for Section 5."
        )

        question = "Explain electronic records and digital signatures."

        retrieval_results = [
            {
                "section": self.section,
                "score": 0.95,
                "retrieval_sources": ["keyword", "semantic"]
            },
            {
                "section": second_section,
                "score": 0.85,
                "retrieval_sources": ["keyword"]
            }
        ]

        expected_response = {
            "success": True,
            "refused": False,
            "answer": "Test verified answer.",
            "sources": []
        }

        with (
            patch(
                "legal_library.services.legal_rag.hybrid_search",
                return_value=retrieval_results
            ),
            patch(
                "legal_library.services.legal_rag.answer_legal_question",
                return_value=expected_response
            ) as answer_mock
        ):
            result = answer_question_with_retrieval(question, top_k=5)

        answer_mock.assert_called_once_with(
            question,
            [self.section, second_section]
        )
        self.assertTrue(result["success"])
