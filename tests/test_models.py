"""Tests légers des schémas Pydantic."""

from __future__ import annotations

from datetime import UTC, date, datetime

from veille_conseil.models import Classification, Instance, Sommaire, Theme


def test_sommaire_modele_minimal() -> None:
    s = Sommaire(
        numero="AP2024-245",
        annee=2024,
        code_service="AP",
        date_dossier=date(2024, 6, 1),
        unite_administrative="Approvisionnements",
        instance_decisionnelle=Instance.CONSEIL_MUNICIPAL,
        date_cible=None,
        objet="Objet test",
        expose_situation="Exposé",
        recommandation="Recommandation",
        impacts_financiers="Néant",
        pdf_url="https://example.invalid/x.pdf",
        pdf_checksum="a" * 64,
        extracted_at=datetime.now(UTC),
    )
    assert s.numero == "AP2024-245"


def test_classification_confiance_bornee() -> None:
    c = Classification(
        sommaire_numero="AP2024-245",
        theme=Theme.LOGEMENT,
        confiance=0.5,
        methode="mots-cles",
    )
    assert c.theme == Theme.LOGEMENT
