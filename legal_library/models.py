
from django.db import models


class LegalDocument(models.Model):

    DOCUMENT_TYPES = [
        ("ACT", "Act"),
        ("RULES", "Rules"),
        ("REGULATION", "Regulation"),
    ]

    title = models.CharField(max_length=255)

    short_name = models.CharField(max_length=100)

    year = models.PositiveIntegerField()

    document_type = models.CharField(
        max_length=20,
        choices=DOCUMENT_TYPES
    )

    source_url = models.URLField(blank=True)

    source_publisher = models.CharField(
        max_length=150,
        blank=True
    )

    version_label = models.CharField(
        max_length=100,
        blank=True
    )

    original_file = models.FileField(
        upload_to="legal_documents/",
        blank=True,
        null=True
    )

    checksum = models.CharField(
        max_length=64,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class LegalSection(models.Model):

    document = models.ForeignKey(
        LegalDocument,
        on_delete=models.CASCADE,
        related_name="sections"
    )

    section_number = models.CharField(max_length=30)

    heading = models.CharField(max_length=255)

    full_text = models.TextField()

    # True when the provision has been explicitly omitted.
    is_omitted = models.BooleanField(default=False)

    chapter = models.CharField(
        max_length=100,
        blank=True
    )

    page_start = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    page_end = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["document", "section_number"],
                name="unique_section_per_document"
            )
        ]

    def __str__(self):
        return (
            f"{self.document.short_name} - "
            f"Section {self.section_number}"
        )
