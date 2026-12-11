from django.test import SimpleTestCase

from legal_library.services.citation_validator import (
    extract_citations,
    normalize_act_name,
    validate_answer_citations,
)


class CitationExtractionTests(SimpleTestCase):

    def test_act_name_followed_by_section(self):
        answer = "Information Technology Act, 2000, Section 4"

        result = extract_citations(answer)

        self.assertEqual(
            result,
            [("Information Technology Act, 2000", "4")]
        )

    def test_section_followed_by_act_name(self):
        answer = "Section 4 of the IT Act, 2000"

        result = extract_citations(answer)

        self.assertEqual(
            result,
            [("IT Act, 2000", "4")]
        )

    def test_multiple_sections_with_and(self):
        answer = "IT Act under Sections 4 and 5"

        result = extract_citations(answer)

        self.assertEqual(
            result,
            [("IT Act", "4"), ("IT Act", "5")]
        )

    def test_multiple_sections_with_commas(self):
        answer = "IT Act, Sections 4, 5 and 6"

        result = extract_citations(answer)

        self.assertEqual(
            result,
            [
                ("IT Act", "4"),
                ("IT Act", "5"),
                ("IT Act", "6"),
            ]
        )

    def test_descriptive_sentence_with_citation(self):
        answer = (
            "The Information Technology Act recognizes "
            "electronic records under Sections 4 and 5."
        )

        result = extract_citations(answer)

        self.assertEqual(
            result,
            [
                ("Information Technology Act", "4"),
                ("Information Technology Act", "5"),
            ]
        )

    def test_dpdp_rules_citation(self):
        answer = "Rule 6 of the DPDP Rules, 2025"

        result = extract_citations(answer)

        self.assertEqual(
            result,
            [("DPDP Rules, 2025", "6")]
        )

    def test_alphanumeric_section_number(self):
        answer = "IT Act, Section 3A"

        result = extract_citations(answer)

        self.assertEqual(
            result,
            [("IT Act", "3A")]
        )

    def test_duplicate_citations_are_not_repeated(self):
        answer = (
            "IT Act, Section 4. "
            "Section 4 of the IT Act also applies."
        )

        result = extract_citations(answer)

        self.assertEqual(len(result), 1)

    def test_unrecognized_text_returns_empty_list(self):
        answer = "Electronic records are legally recognized."

        result = extract_citations(answer)

        self.assertEqual(result, [])


class ActNameNormalizationTests(SimpleTestCase):

    def test_it_act_abbreviation(self):
        self.assertEqual(
            normalize_act_name("IT Act, 2000"),
            "itact"
        )

    def test_full_it_act_name(self):
        self.assertEqual(
            normalize_act_name("Information Technology Act, 2000"),
            "itact"
        )

    def test_dpdp_act_abbreviation(self):
        self.assertEqual(
            normalize_act_name("DPDP Act, 2023"),
            "dpdpact"
        )

    def test_dpdp_rules_full_name(self):
        self.assertEqual(
            normalize_act_name(
                "Digital Personal Data Protection Rules, 2025"
            ),
            "dpdprules"
        )


class CitationValidationTests(SimpleTestCase):

    def setUp(self):
        self.sources = [
            {
                "act": "IT Act",
                "section_number": "4",
            },
            {
                "act": "IT Act",
                "section_number": "5",
            },
            {
                "act": "DPDP Act",
                "section_number": "6",
            },
        ]

    def test_valid_citations(self):
        answer = "IT Act, Sections 4 and 5."

        result = validate_answer_citations(
            answer,
            self.sources
        )

        self.assertTrue(result["valid"])
        self.assertEqual(len(result["verified_citations"]), 2)
        self.assertEqual(result["unverified_citations"], [])

    def test_unverified_section_is_rejected(self):
        answer = "IT Act, Section 99."

        result = validate_answer_citations(
            answer,
            self.sources
        )

        self.assertFalse(result["valid"])
        self.assertEqual(
            result["unverified_citations"],
            [("IT Act", "99")]
        )

    def test_mixed_valid_and_invalid_citations(self):
        answer = "IT Act, Sections 4 and 99."

        result = validate_answer_citations(
            answer,
            self.sources
        )

        self.assertFalse(result["valid"])
        self.assertEqual(len(result["verified_citations"]), 1)
        self.assertEqual(len(result["unverified_citations"]), 1)

    def test_answer_without_citations_is_invalid(self):
        answer = "Electronic records are legally recognized."

        result = validate_answer_citations(
            answer,
            self.sources
        )

        self.assertFalse(result["valid"])
        self.assertEqual(result["cited_citations"], [])