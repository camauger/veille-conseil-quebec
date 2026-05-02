"""Tests du téléchargeur GPD (HTTP mocké)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from veille_conseil.downloader import (
    GPD_BASE_URL,
    SommaireDownloader,
    SommaireRef,
)


def test_sommaire_ref_identifiant_et_url() -> None:
    ref = SommaireRef(code_service="AP", annee=2024, numero=245)
    assert ref.identifiant == "AP2024-245"
    assert ref.url == f"{GPD_BASE_URL}/AP2024-245.pdf"


def test_checksum_sha256(tmp_path: Path) -> None:
    fichier = tmp_path / "donnees.bin"
    fichier.write_bytes(b"abc")
    assert len(SommaireDownloader.checksum(fichier)) == 64


def test_telecharger_404(tmp_path: Path) -> None:
    ref = SommaireRef(code_service="AP", annee=2024, numero=999)

    def handle(request: httpx.Request) -> httpx.Response:
        assert ref.url in str(request.url)
        return httpx.Response(404)

    transport = httpx.MockTransport(handle)
    client = httpx.Client(transport=transport)
    with SommaireDownloader(
        tmp_path / "arch",
        http_client=client,
        rate_limit_seconds=0.0,
    ) as dl:
        assert dl.telecharger(ref) is None


def test_telecharger_pdf_ecrit_fichier(tmp_path: Path) -> None:
    ref = SommaireRef(code_service="AP", annee=2024, numero=1)
    payload = b"%PDF-1.4 test"

    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=payload,
            headers={"content-type": "application/pdf"},
        )

    transport = httpx.MockTransport(handle)
    client = httpx.Client(transport=transport)
    archive = tmp_path / "arch"
    with SommaireDownloader(
        archive,
        http_client=client,
        rate_limit_seconds=0.0,
    ) as dl:
        chemin = dl.telecharger(ref)
        assert chemin is not None
        assert chemin.read_bytes() == payload
        assert dl.deja_telecharge(ref)


def test_reponse_non_pdf(tmp_path: Path) -> None:
    ref = SommaireRef(code_service="AP", annee=2024, numero=2)

    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"<html/>",
            headers={"content-type": "text/html"},
        )

    transport = httpx.MockTransport(handle)
    client = httpx.Client(transport=transport)
    with (
        SommaireDownloader(
            tmp_path / "arch",
            http_client=client,
            rate_limit_seconds=0.0,
        ) as dl,
        pytest.raises(ValueError, match="non-PDF"),
    ):
        dl.telecharger(ref)
