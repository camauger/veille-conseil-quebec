"""Téléchargement des sommaires décisionnels du GPD (gpddocs.ville.quebec.qc.ca).

Politesse : délai minimal entre requêtes, User-Agent identifiable, retry possible
via la couche HTTP (à étendre).
"""

from __future__ import annotations

import hashlib
import os
import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType

import httpx

GPD_BASE_URL = "https://gpddocs.ville.quebec.qc.ca/gpdblob"
RATE_LIMIT_SECONDS = 1.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BACKOFF = 2.0

_CONTACT_PLACEHOLDER = "non configuré (définir VEILLE_CONSEIL_CONTACT)"


def _contact_pour_user_agent() -> str:
    """Valeur de contact pour le User-Agent (placeholder si variable absente ou vide)."""
    brut = os.environ.get("VEILLE_CONSEIL_CONTACT", "").strip()
    return brut if brut else _CONTACT_PLACEHOLDER


def _default_user_agent() -> str:
    """Construit un User-Agent avec contact issue de l'environnement si défini."""
    contact = _contact_pour_user_agent()
    return f"VeilleConseilQuebec/0.1 (projet civique; contact: {contact})"


def _avertir_si_contact_manquant() -> None:
    """Émet un avertissement si aucun contact réel n'est configuré (téléchargeur HTTP réel)."""
    if os.environ.get("VEILLE_CONSEIL_CONTACT", "").strip():
        return
    warnings.warn(
        "VEILLE_CONSEIL_CONTACT n'est pas défini ou est vide. "
        "Définissez une coordonnée (ex. courriel) pour un User-Agent conforme aux bonnes pratiques "
        "du projet (voir README et .env.example).",
        UserWarning,
        stacklevel=3,
    )


@dataclass(frozen=True)
class SommaireRef:
    """Référence à un sommaire décisionnel par code service, année et numéro.

    Attributes:
        code_service: Code à deux lettres (AP, GT, CE, etc.).
        annee: Année du dossier (ex. 2024).
        numero: Numéro séquentiel dans l'année (ex. 245).
    """

    code_service: str
    annee: int
    numero: int

    @property
    def identifiant(self) -> str:
        """Identifiant complet du sommaire (ex. ``AP2024-245``)."""
        return f"{self.code_service}{self.annee}-{self.numero:03d}"

    @property
    def url(self) -> str:
        """URL publique du PDF."""
        return f"{GPD_BASE_URL}/{self.identifiant}.pdf"


class SommaireDownloader:
    """Télécharge et archive les sommaires sous ``archive_dir/année/code/fichier.pdf``."""

    def __init__(
        self,
        archive_dir: Path,
        *,
        timeout: float = 30.0,
        user_agent: str | None = None,
        http_client: httpx.Client | None = None,
        rate_limit_seconds: float = RATE_LIMIT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_backoff: float = DEFAULT_RETRY_BACKOFF,
    ) -> None:
        self.archive_dir = archive_dir
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self._rate_limit_seconds = rate_limit_seconds
        self._max_retries = max(1, max_retries)
        self._retry_backoff = retry_backoff
        self._owns_client = http_client is None
        if http_client is not None:
            self._client = http_client
        else:
            if user_agent is None:
                _avertir_si_contact_manquant()
            ua = user_agent or _default_user_agent()
            self._client = httpx.Client(
                timeout=timeout,
                headers={"User-Agent": ua},
                follow_redirects=True,
            )

    def chemin_local(self, ref: SommaireRef) -> Path:
        """Chemin local prévu pour le PDF du sommaire."""
        rel = Path(str(ref.annee)) / ref.code_service / f"{ref.identifiant}.pdf"
        return self.archive_dir / rel

    def deja_telecharge(self, ref: SommaireRef) -> bool:
        """Indique si le fichier existe déjà dans l'archive."""
        return self.chemin_local(ref).is_file()

    def telecharger(self, ref: SommaireRef) -> Path | None:
        """Télécharge le sommaire ou réutilise le fichier local.

        Returns:
            Chemin du PDF si succès, ``None`` si HTTP 404 (sommaire absent).

        Raises:
            httpx.HTTPError: Autre erreur HTTP.
            ValueError: Réponse dont le type MIME n'est pas PDF.
        """
        if self.deja_telecharge(ref):
            return self.chemin_local(ref)

        response: httpx.Response | None = None
        for attempt in range(self._max_retries):
            time.sleep(self._rate_limit_seconds)
            try:
                response = self._client.get(ref.url)
            except httpx.RequestError:
                if attempt == self._max_retries - 1:
                    raise
                time.sleep(self._retry_backoff**attempt)
                continue

            if response.status_code == 404:
                return None
            if response.status_code in (429, 502, 503, 504):
                if attempt == self._max_retries - 1:
                    response.raise_for_status()
                time.sleep(self._retry_backoff**attempt)
                continue

            response.raise_for_status()
            break

        assert response is not None

        content_type = response.headers.get("content-type", "").lower()
        if "application/pdf" not in content_type:
            raise ValueError(
                f"Réponse non-PDF pour {ref.identifiant} : "
                f"{response.headers.get('content-type')}"
            )

        cible = self.chemin_local(ref)
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(response.content)
        return cible

    @staticmethod
    def checksum(chemin: Path) -> str:
        """Empreinte SHA-256 du fichier."""
        h = hashlib.sha256()
        with chemin.open("rb") as f:
            for bloc in iter(lambda: f.read(8192), b""):
                h.update(bloc)
        return h.hexdigest()

    def __enter__(self) -> SommaireDownloader:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._owns_client:
            self._client.close()
