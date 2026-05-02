"""Tests du parseur PDF."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from veille_conseil.downloader import SommaireDownloader
from veille_conseil.errors import ParseError
from veille_conseil.parser import (
    montant_from_text,
    parse_date_flexible,
    parse_entete_gpd,
    parse_numero_components,
    parse_sommaire_pdf,
)

MINIMAL_SOMMAIRE_TEXT = """
IDENTIFICATION

Numéro du dossier : AP2024-245
Date du dossier : 2024-05-10
Unité administrative : Approvisionnements
Instance décisionnelle prévue : Conseil municipal de la Ville de Québec
Date cible : 2024-06-17
Objet : Attribution d'un contrat de services.
Code de classification : 123-45

EXPOSÉ DE LA SITUATION

Texte d'exposé ici.

RECOMMANDATION

Il est recommandé d'approuver.

IMPACTS FINANCIERS

Montant : 125 000,00 $

ANNEXES

- Annexe A

VALIDATION

Signature.
"""


def test_parse_date_flexible_iso_et_fr() -> None:
    assert parse_date_flexible("2024-05-10") == date(2024, 5, 10)
    assert parse_date_flexible("10/06/2024") == date(2024, 6, 10)
    assert parse_date_flexible("15 juin 2024") == date(2024, 6, 15)


def test_parse_numero_components() -> None:
    assert parse_numero_components("Réf. AP2024-245 suite") == (
        "AP2024-245",
        2024,
        "AP",
    )


def test_montant_from_text() -> None:
    assert montant_from_text("Montant : 125 000,00 $") == pytest.approx(125_000.0)
    assert montant_from_text("No 439 sans dollar") is None


def test_parse_entete_fixture_ap2024_245() -> None:
    header = (
        Path(__file__).resolve().parent / "fixtures" / "gpd_header_ap2024_245.txt"
    ).read_text(encoding="utf-8")
    champs = parse_entete_gpd(header)
    assert champs.get("numero_brut") == "AP2024-245"
    assert parse_date_flexible(str(champs.get("date_dossier_raw"))) == date(
        2024,
        5,
        15,
    )
    assert champs.get("code_classification") == "2732240"
    assert champs.get("unite_administrative") == "Approvisionnements"
    assert "réhabilitation" in str(champs.get("objet")).lower()


def test_parse_entete_fixture_gt2024_001() -> None:
    header = (
        Path(__file__).resolve().parent / "fixtures" / "gpd_header_gt2024_001.txt"
    ).read_text(encoding="utf-8")
    champs = parse_entete_gpd(header)
    assert champs.get("numero_brut") == "GT2024-001"
    assert parse_date_flexible(str(champs.get("date_cible_raw"))) == date(
        2024,
        2,
        27,
    )


@pytest.mark.parametrize(
    "rel_pdf",
    [
        "archive_gpd/2024/AP/AP2024-245.pdf",
        "archive_gpd/2024/GT/GT2024-001.pdf",
        "archive_gpd/2024/FN/FN2024-010.pdf",
    ],
)
def test_parse_sommaire_pdf_reel_si_present(rel_pdf: str) -> None:
    racine = Path(__file__).resolve().parents[1]
    chemin = racine / rel_pdf
    if not chemin.is_file():
        pytest.skip("PDF réel absent — exécuter le téléchargeur localement")

    sommaire = parse_sommaire_pdf(chemin)
    assert sommaire.numero == chemin.stem
    assert sommaire.pdf_checksum


@patch("veille_conseil.parser.pdfplumber.open")
def test_parse_sommaire_pdf_mock(mock_open: MagicMock, tmp_path: Path) -> None:
    pdf = tmp_path / "AP2024-245.pdf"
    pdf.write_bytes(b"%PDF")

    mock_page = MagicMock()
    mock_page.extract_text.return_value = MINIMAL_SOMMAIRE_TEXT
    mock_pdf = MagicMock()
    mock_pdf.pages = [mock_page]
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_pdf
    mock_cm.__exit__.return_value = None
    mock_open.return_value = mock_cm

    sommaire = parse_sommaire_pdf(pdf)
    assert sommaire.numero == "AP2024-245"
    assert sommaire.annee == 2024
    assert sommaire.code_service == "AP"
    assert sommaire.date_dossier == date(2024, 5, 10)
    assert sommaire.date_cible == date(2024, 6, 17)
    assert sommaire.montant_dollars == pytest.approx(125_000.0)
    assert "Annexe A" in sommaire.annexes


@patch("veille_conseil.parser.pdfplumber.open")
def test_parse_sommaire_pdf_texte_vide(mock_open: MagicMock, tmp_path: Path) -> None:
    pdf = tmp_path / "AP2024-001.pdf"
    pdf.write_bytes(b"%PDF")
    mock_page = MagicMock()
    mock_page.extract_text.return_value = ""
    mock_pdf = MagicMock()
    mock_pdf.pages = [mock_page]
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_pdf
    mock_cm.__exit__.return_value = None
    mock_open.return_value = mock_cm

    with pytest.raises(ParseError, match="Aucun texte"):
        parse_sommaire_pdf(pdf)


@patch("veille_conseil.parser.pdfplumber.open")
def test_checksum_utilise_downloader(mock_open: MagicMock, tmp_path: Path) -> None:
    pdf = tmp_path / "AP2024-245.pdf"
    pdf.write_bytes(b"hello")

    mock_page = MagicMock()
    mock_page.extract_text.return_value = MINIMAL_SOMMAIRE_TEXT
    mock_pdf = MagicMock()
    mock_pdf.pages = [mock_page]
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_pdf
    mock_cm.__exit__.return_value = None
    mock_open.return_value = mock_cm

    sommaire = parse_sommaire_pdf(pdf)
    assert sommaire.pdf_checksum == SommaireDownloader.checksum(pdf)
