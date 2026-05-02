"""Persistance SQLite via SQLModel."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import JSON, Column
from sqlalchemy.engine import Engine
from sqlmodel import Field, Session, SQLModel, create_engine, select

from veille_conseil.models import Instance, Sommaire


class SommaireRecord(SQLModel, table=True):
    """Ligne normalisée d'un sommaire décisionnel."""

    __tablename__ = "sommaire"

    id: int | None = Field(default=None, primary_key=True)
    numero: str = Field(index=True, unique=True)
    annee: int
    code_service: str
    date_dossier: str | None = None  # sérialisé ISO pour SQLite portable
    unite_administrative: str
    instance_decisionnelle: Instance
    date_cible: str | None = None
    objet: str
    expose_situation: str
    recommandation: str
    impacts_financiers: str
    montant_dollars: float | None = None
    code_classification: str | None = None
    annexes: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    pdf_url: str
    pdf_checksum: str
    extracted_at: str | None = None


def get_engine(db_path: Path) -> Engine:
    """Crée un moteur SQLite pointant vers ``db_path``."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite:///{db_path.resolve().as_posix()}"
    return create_engine(url)


def init_db(engine: Engine) -> None:
    """Crée les tables manquantes."""
    SQLModel.metadata.create_all(engine)


def _sommaire_to_record_payload(sommaire: Sommaire) -> dict[str, object]:
    d = sommaire.model_dump(mode="python")
    d["date_dossier"] = sommaire.date_dossier.isoformat()
    d["date_cible"] = sommaire.date_cible.isoformat() if sommaire.date_cible else None
    d["extracted_at"] = sommaire.extracted_at.isoformat()
    return d


def upsert_sommaire(session: Session, sommaire: Sommaire) -> SommaireRecord:
    """Insère ou met à jour un sommaire identifié par ``numero``."""
    payload = _sommaire_to_record_payload(sommaire)
    existing = session.exec(
        select(SommaireRecord).where(SommaireRecord.numero == sommaire.numero)
    ).first()
    if existing is not None:
        for key, val in payload.items():
            setattr(existing, key, val)
        session.add(existing)
        return existing
    row = SommaireRecord(**payload)
    session.add(row)
    return row


def load_sommaire(session: Session, numero: str) -> SommaireRecord | None:
    """Charge une ligne par identifiant métier."""
    return session.exec(
        select(SommaireRecord).where(SommaireRecord.numero == numero)
    ).first()
