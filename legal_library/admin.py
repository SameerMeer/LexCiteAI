
from django.contrib import admin

from .models import LegalDocument, LegalSection
from .services.fts_search import schedule_fts_rebuild


@admin.register(LegalDocument)
class LegalDocumentAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "short_name",
        "year",
        "document_type",
    )

    search_fields = (
        "title",
        "short_name",
    )

    list_filter = (
        "document_type",
        "year",
    )

    class LegalSectionInline(admin.TabularInline):
        model = LegalSection
        extra = 0

    inlines = [LegalSectionInline]

    def save_related(self, request, form, formsets, change):
        super().save_related(
            request,
            form,
            formsets,
            change
        )

        # Covers section additions and edits through the inline.
        schedule_fts_rebuild()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)

        # Document deletion also deletes its sections.
        schedule_fts_rebuild()

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)

        schedule_fts_rebuild()


@admin.register(LegalSection)
class LegalSectionAdmin(admin.ModelAdmin):

    list_display = (
        "section_number",
        "heading",
        "document",
    )

    search_fields = (
        "section_number",
        "heading",
        "full_text",
    )

    list_filter = ("document",)

    def save_model(self, request, obj, form, change):
        super().save_model(
            request,
            obj,
            form,
            change
        )

        schedule_fts_rebuild()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)

        schedule_fts_rebuild()

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)

        schedule_fts_rebuild()
