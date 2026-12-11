
import json
from unittest.mock import Mock, patch

from groq import APIConnectionError
from django.test import SimpleTestCase

from legal_library.services.evidence_verifier import (
    normalize_claim,
    is_duplicate_reason,
    deduplicate_claims,
    verify_claims,
)


class ClaimNormalizationTests(SimpleTestCase):

    def test_normalize_claim(self):
        result = normalize_claim("Electronic records are VALID!")
        self.assertEqual(result, "electronic records are valid")

    def test_whitespace_is_normalized(self):
        result = normalize_claim("Electronic   records   are valid")
        self.assertEqual(result, "electronic records are valid")

    def test_punctuation_is_removed(self):
        result = normalize_claim("Section 4, IT Act!")
        self.assertEqual(result, "section 4 it act")


class DuplicateReasonTests(SimpleTestCase):

    def test_duplicate_reason_detected(self):
        self.assertTrue(
            is_duplicate_reason("This claim is repeated.")
        )

    def test_same_information_reason_detected(self):
        self.assertTrue(
            is_duplicate_reason("This contains the same information.")
        )

    def test_normal_reason_not_detected(self):
        self.assertFalse(
            is_duplicate_reason(
                "The supplied legal text does not establish this."
            )
        )


class ClaimDeduplicationTests(SimpleTestCase):

    def make_claim(self, status, reason=""):
        return {
            "claim": "Electronic records are legally recognized.",
            "status": status,
            "cited_sections": [
                {
                    "act": "IT Act",
                    "section_number": "4",
                }
            ] if status == "SUPPORTED" else [],
            "supporting_sections": [
                {
                    "act": "IT Act",
                    "section_number": "4",
                }
            ] if status == "SUPPORTED" else [],
            "reason": reason,
        }

    def test_exact_duplicates_are_removed(self):
        claims = [
            self.make_claim("SUPPORTED"),
            self.make_claim("SUPPORTED"),
        ]

        result = deduplicate_claims(claims)
        self.assertEqual(len(result), 1)

    def test_supported_claim_survives_duplicate_rejection(self):
        claims = [
            self.make_claim("SUPPORTED"),
            self.make_claim(
                "UNSUPPORTED",
                "This claim is repeated."
            ),
        ]

        result = deduplicate_claims(claims)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "SUPPORTED")

    def test_conflicting_results_become_uncertain(self):
        claims = [
            self.make_claim("SUPPORTED"),
            self.make_claim(
                "UNSUPPORTED",
                "The evidence does not support this claim."
            ),
        ]

        result = deduplicate_claims(claims)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "UNCERTAIN")

    def test_uncertain_conflict_is_preserved(self):
        claims = [
            self.make_claim("SUPPORTED"),
            self.make_claim("UNCERTAIN"),
        ]

        result = deduplicate_claims(claims)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "UNCERTAIN")

    def test_different_claims_are_preserved(self):
        claims = [
            self.make_claim("SUPPORTED"),
            {
                "claim": "A different legal proposition.",
                "status": "UNCERTAIN",
                "cited_sections": [],
                "supporting_sections": [],
                "reason": "Insufficient evidence.",
            },
        ]

        result = deduplicate_claims(claims)
        self.assertEqual(len(result), 2)


class VerifyClaimsTests(SimpleTestCase):

    def setUp(self):
        self.answer = (
            "Electronic records are legally recognized "
            "under Section 4 of the IT Act."
        )

        self.sources = [
            {
                "act": "IT Act",
                "section_number": "4",
                "heading": "Legal recognition of electronic records",
                "full_text": (
                    "Where any law requires information "
                    "to be in writing, electronic records "
                    "may satisfy that requirement."
                ),
            }
        ]

        self.valid_claim = {
            "claim": "Electronic records are legally recognized.",
            "status": "SUPPORTED",
            "cited_sections": [
                {
                    "act": "IT Act",
                    "section_number": "4",
                }
            ],
            "supporting_sections": [
                {
                    "act": "IT Act",
                    "section_number": "4",
                }
            ],
            "reason": "Supported by the supplied legal text.",
        }

    def mock_groq_response(self, claims):
        response = Mock()
        response.choices = [
            Mock(
                message=Mock(
                    content=json.dumps({"claims": claims})
                )
            )
        ]
        return response

    def configure_groq(self, mock_groq, claims):
        client = Mock()
        mock_groq.return_value = client

        client.chat.completions.create.return_value = (
            self.mock_groq_response(claims)
        )

        return client

    def test_empty_answer_is_rejected(self):
        result = verify_claims("", self.sources)

        self.assertFalse(result["success"])
        self.assertEqual(result["claims"], [])
        self.assertEqual(result["error"], "Answer is empty.")

    def test_missing_sources_are_rejected(self):
        result = verify_claims(self.answer, [])

        self.assertFalse(result["success"])
        self.assertEqual(
            result["error"],
            "No legal evidence was supplied."
        )

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_valid_supported_claim(self, mock_groq):
        client = self.configure_groq(
            mock_groq,
            [self.valid_claim]
        )

        result = verify_claims(self.answer, self.sources)

        self.assertTrue(result["success"])
        self.assertEqual(len(result["claims"]), 1)
        self.assertEqual(
            result["claims"][0]["status"],
            "SUPPORTED"
        )

        client.chat.completions.create.assert_called_once()

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_unsupported_claim_without_citations(self, mock_groq):
        unsupported_claim = {
            "claim": "The Act establishes cryptocurrency taxation.",
            "status": "UNSUPPORTED",
            "cited_sections": [],
            "supporting_sections": [],
            "reason": "The supplied evidence does not establish this.",
        }

        self.configure_groq(mock_groq, [unsupported_claim])

        result = verify_claims(self.answer, self.sources)

        self.assertTrue(result["success"])
        self.assertEqual(
            result["claims"][0]["status"],
            "UNSUPPORTED"
        )

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_supported_claim_without_citation_is_rejected(self, mock_groq):
        invalid_claim = dict(self.valid_claim)
        invalid_claim["cited_sections"] = []

        self.configure_groq(mock_groq, [invalid_claim])

        result = verify_claims(self.answer, self.sources)

        self.assertFalse(result["success"])
        self.assertIn(
            "no explicitly attached citation",
            result["error"]
        )

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_unknown_source_is_rejected(self, mock_groq):
        invalid_claim = dict(self.valid_claim)
        invalid_claim["supporting_sections"] = [
            {
                "act": "IT Act",
                "section_number": "99",
            }
        ]

        self.configure_groq(mock_groq, [invalid_claim])

        result = verify_claims(self.answer, self.sources)

        self.assertFalse(result["success"])
        self.assertIn("Unknown source", result["error"])

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_citation_must_be_supporting_evidence(self, mock_groq):
        invalid_claim = dict(self.valid_claim)
        invalid_claim["supporting_sections"] = []

        self.configure_groq(mock_groq, [invalid_claim])

        result = verify_claims(self.answer, self.sources)

        self.assertFalse(result["success"])
        self.assertIn(
            "no supporting evidence",
            result["error"]
        )

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_empty_claim_list_is_rejected(self, mock_groq):
        self.configure_groq(mock_groq, [])

        result = verify_claims(self.answer, self.sources)

        self.assertFalse(result["success"])
        self.assertIn(
            "Invalid or empty claims list",
            result["error"]
        )

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_invalid_json_is_rejected(self, mock_groq):
        client = Mock()
        mock_groq.return_value = client

        response = Mock()
        response.choices = [
            Mock(message=Mock(content="This is not valid JSON"))
        ]

        client.chat.completions.create.return_value = response

        result = verify_claims(self.answer, self.sources)

        self.assertFalse(result["success"])
        self.assertEqual(result["claims"], [])

    @patch("legal_library.services.evidence_verifier.Groq")
    def test_groq_connection_error_is_handled(self, mock_groq):
        client = Mock()
        mock_groq.return_value = client

        client.chat.completions.create.side_effect = (
            APIConnectionError(
                message="Groq is unavailable.",
                request=Mock()
            )
        )

        result = verify_claims(self.answer, self.sources)

        self.assertFalse(result["success"])
        self.assertIn("Groq is unavailable", result["error"])
