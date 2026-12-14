import unittest

from backend.routes.scraper import (
    _contact_detail_kind,
    _normalize_requested_details,
    _site_contact_values,
)
from backend.scraper.extractor import (
    extract_contacts_from_text,
    extract_social_links_from_text,
)


class ContactExtractionTests(unittest.TestCase):
    def test_contact_detail_aliases(self):
        self.assertEqual(_contact_detail_kind("Contact email"), "email")
        self.assertEqual(_contact_detail_kind("Phone number"), "phone")
        self.assertEqual(_contact_detail_kind("Social media links"), "social")
        self.assertIsNone(_contact_detail_kind("Return policy"))

    def test_combined_and_duplicate_labels_become_separate_fields(self):
        self.assertEqual(
            _normalize_requested_details(
                [
                    "email",
                    "phone-number and social media links name",
                    "extract email",
                    "phone number and social media links",
                ]
            ),
            ["email", "phone number", "social media links"],
        )

    def test_phone_extraction_ignores_number_tables(self):
        text = (
            "Phone numbers: +92 304 1115855, +92) 320 9996474\n"
            "Size chart: 1 (19) 42 (19) 43, 5 10.5 45 39 40 41 4"
        )
        self.assertEqual(
            extract_contacts_from_text(text)[1],
            ["+92 304 1115855"],
        )

    def test_social_links_are_extracted_as_links(self):
        self.assertEqual(
            extract_social_links_from_text(
                "Social media links: https://instagram.com/example, "
                "https://example.com/about"
            ),
            ["https://instagram.com/example"],
        )

    def test_site_contacts_are_collected_from_all_chunks(self):
        class FakeQuery:
            def filter(self, *_args):
                return self

            def all(self):
                return [
                    ("Email: support@example.com",),
                    ("Phone numbers: +1 (202) 555-0123",),
                ]

        class FakeDB:
            def query(self, _column):
                return FakeQuery()

        self.assertEqual(
            _site_contact_values(FakeDB(), 1),
            {
                "email": "support@example.com",
                "phone": "+1 (202) 555-0123",
                "social": None,
            },
        )


if __name__ == "__main__":
    unittest.main()
