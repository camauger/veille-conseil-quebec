"""Schémas Pydantic pour sommaires, résolutions et classification (évolution sprint 1–2)."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Instance(str, Enum):
    """Instance décisionnelle visée par le dossier."""

    NON_DETERMINE = "ND"
    CONSEIL_MUNICIPAL = "CV"
    COMITE_EXECUTIF = "CE"
    CONSEIL_AGGLO = "CA"
    ARR_LA_CITE_LIMOILOU = "A1"
    ARR_LES_RIVIERES = "A2"
    ARR_SAINTE_FOY = "A3"
    ARR_CHARLESBOURG = "A4"
    ARR_BEAUPORT = "A5"
    ARR_HAUTE_SAINT_CHARLES = "A6"


class Sommaire(BaseModel):
    """Sommaire décisionnel parsé depuis un PDF GPD1101R."""

    model_config = ConfigDict(str_strip_whitespace=True)

    numero: str = Field(description="Ex. AP2024-245")
    annee: int
    code_service: str = Field(description="Ex. AP, GT")
    date_dossier: date
    unite_administrative: str
    instance_decisionnelle: Instance
    date_cible: date | None
    objet: str
    expose_situation: str
    recommandation: str
    impacts_financiers: str
    montant_dollars: float | None = None
    code_classification: str | None = None
    annexes: list[str] = Field(default_factory=list)
    pdf_url: str
    pdf_checksum: str
    extracted_at: datetime


class Resolution(BaseModel):
    """Résolution adoptée, jointe à un sommaire."""

    model_config = ConfigDict(str_strip_whitespace=True)

    numero: str
    sommaire_numero: str
    date_adoption: date
    instance: Instance
    statut: str
    vote: str | None = None
    dissidents: list[str] = Field(default_factory=list)


class Intervenant(BaseModel):
    """Signataire ou approbateur."""

    model_config = ConfigDict(str_strip_whitespace=True)

    sommaire_numero: str
    nom: str
    role: str
    service: str | None = None
    decision: str
    date_signature: date


class Theme(str, Enum):
    """Thèmes pour la classification (sprint 2)."""

    LOGEMENT = "logement"
    MOBILITE = "mobilite"
    CLIMAT_ENVIRONNEMENT = "climat"
    FISCALITE = "fiscalite"
    GOUVERNANCE_TRANSPARENCE = "gouvernance"
    SECURITE_PUBLIQUE = "securite"
    SERVICES_PUBLICS = "services"
    URBANISME_AMENAGEMENT = "urbanisme"
    CULTURE_LOISIRS = "culture"
    EQUITE_INCLUSION = "equite"


class Classification(BaseModel):
    """Classification thématique d'un sommaire."""

    sommaire_numero: str
    theme: Theme
    confiance: float = Field(ge=0.0, le=1.0)
    methode: str
