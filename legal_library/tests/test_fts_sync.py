from django.db import transaction
from django.test import TestCase

from legal_library.models import LegalDocument, LegalSection
from legal_library.services.fts_search import (
    rebuild_fts_index,
    schedule_fts_rebuild,
    search_legal_sections,
)


class FTSIndexRebuildTests(TestCase):
    def setUp(self):
        self.document = LegalDocument.objects.create(
            title="FTS Test Act",
            short_name="FTS Test Act",
            year=2026,
            document_type="ACT",
        )

        # Clear stale index entries from previous tests.
        rebuild_fts_index()

    def create_section(self, section_number, heading, full_text):
        return LegalSection.objects.create(
            document=self.document,
            section_number=section_number,
            heading=heading,
            full_text=full_text,
        )

    def test_rebuild_indexes_existing_sections(self):
        section = self.create_section(
            "FTS-REBUILD-TEST",
            "Rebuild Verification",
            "Unique rebuild verification marker",
        )

        count = rebuild_fts_index()

        results = search_legal_sections("rebuild verification")

        self.assertGreaterEqual(count, 1)
        self.assertTrue(
            any(result[0] == section.id for result in results)
        )

    def test_inserted_section_is_indexed_after_commit(self):
        section = self.create_section(
            "FTS-INSERT-TEST",
            "Insert Synchronization",
            "Unique insert synchronization marker",
        )

        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                schedule_fts_rebuild()

        results = search_legal_sections("insert synchronization")

        self.assertTrue(
            any(result[0] == section.id for result in results)
        )

    def test_deleted_section_is_removed_after_commit(self):
        section = self.create_section(
            "FTS-DELETE-TEST",
            "Delete Synchronization",
            "Unique delete synchronization marker",
        )

        rebuild_fts_index()

        initial_results = search_legal_sections(
            "delete synchronization"
        )
        self.assertTrue(
            any(result[0] == section.id for result in initial_results)
        )

        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                section.delete()
                schedule_fts_rebuild()

        final_results = search_legal_sections(
            "delete synchronization"
        )

        self.assertFalse(
            any(result[0] == section.id for result in final_results)
        )

    def test_rollback_does_not_trigger_fts_rebuild(self):
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            try:
                with transaction.atomic():
                    schedule_fts_rebuild()
                    raise ValueError("Simulated transaction failure")
            except ValueError:
                pass

        self.assertEqual(callbacks, [])
