
from django.urls import path
from . import views

urlpatterns = [
    path("", views.document_list, name="document_list"),

    path("ask/", views.ask_legal_question, name="ask_legal_question"),

    path(
        "<int:document_id>/",
        views.document_detail,
        name="document_detail"
    ),

    path(
        "<int:document_id>/sections/<int:section_id>/",
        views.section_detail,
        name="section_detail"
    ),
]
