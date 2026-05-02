"""Tests de persistance SQLite."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from sqlmodel import Session, select

from veille_conseil.models import Instance, Sommaire
from veille_conseil.storage import (
    SommaireRecord,
    get_engine,
    init_db,
    load_sommaire,
    upsert_sommaire,
)


def _exemple_sommaire() -> Sommaire:
    return Sommaire(
        numero="AP2024-245",
        annee=2024,
        code_service="AP",
        date_dossier=date(2024, 5, 10),
        unite_administrative="Approvisionnements",
        instance_decisionnelle=Instance.CONSEIL_MUNICIPAL,
        date_cible=date(2024, 6, 17),
        objet="Objet test",
        expose_situation="Exposé",
        recommandation="Reco",
        impacts_financiers="Néant",
        montant_dollars=None,
        code_classification="X",
        annexes=["A"],
        pdf_url="https://example.invalid/x.pdf",
        pdf_checksum="b" * 64,
        extracted_at=datetime.now(UTC),
    )


def test_upsert_insert_puis_update(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    engine = get_engine(db_path)
    init_db(engine)

    som = _exemple_sommaire()
    with Session(engine) as session:
        upsert_sommaire(session, som)
        session.commit()

    with Session(engine) as session:
        row = load_sommaire(session, "AP2024-245")
        assert row is not None
        assert row.objet == "Objet test"

    som2 = som.model_copy(update={"objet": "Mis à jour"})
    with Session(engine) as session:
        upsert_sommaire(session, som2)
        session.commit()

    with Session(engine) as session:
        rows = session.exec(select(SommaireRecord)).all()
        assert len(rows) == 1
        assert rows[0].objet == "Mis à jour"
