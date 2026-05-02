"""Interface en ligne de commande (Typer)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from sqlmodel import Session

from veille_conseil.downloader import SommaireDownloader, SommaireRef
from veille_conseil.errors import ParseError
from veille_conseil.parser import parse_sommaire_pdf
from veille_conseil.storage import get_engine, init_db, upsert_sommaire

app = typer.Typer(
    name="veille-conseil",
    help="Veille sur les sommaires décisionnels du conseil — Ville de Québec",
    no_args_is_help=True,
)


@app.command("download")
def download_cmd(
    service: Annotated[
        str,
        typer.Option("--service", "-s", help="Code service (ex. AP)"),
    ],
    annee: Annotated[int, typer.Option("--annee", "-a", help="Année du dossier")],
    numero: Annotated[int, typer.Option("--numero", "-n", help="Numéro séquentiel")],
    archive: Annotated[
        Path,
        typer.Option("--archive", "-d", help="Répertoire racine d'archive des PDF"),
    ] = Path("archive_gpd"),
) -> None:
    """Télécharge un sommaire identifié et l'enregistre sous archive/."""
    ref = SommaireRef(code_service=service.upper(), annee=annee, numero=numero)
    with SommaireDownloader(archive_dir=archive) as dl:
        chemin = dl.telecharger(ref)
    if chemin is None:
        typer.secho(
            f"Sommaire introuvable (404) : {ref.identifiant}",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(code=1)
    typer.echo(str(chemin.resolve()))


@app.command("parse")
def parse_cmd(
    pdf: Annotated[
        Path,
        typer.Argument(help="Chemin du PDF", exists=True, readable=True),
    ],
    output: Annotated[
        str,
        typer.Option("--output", "-o", help="Format de sortie (json)"),
    ] = "json",
) -> None:
    """Parse un sommaire local en données structurées."""
    try:
        sommaire = parse_sommaire_pdf(pdf)
    except ParseError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    if output.lower() != "json":
        typer.secho(f"Format non supporté : {output}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=3)

    typer.echo(
        json.dumps(
            sommaire.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False,
        )
    )


@app.command("ingest")
def ingest_cmd(
    service: Annotated[
        str,
        typer.Option("--service", "-s", help="Code service (ex. AP)"),
    ],
    annee: Annotated[int, typer.Option("--annee", "-a", help="Année du dossier")],
    numero: Annotated[int, typer.Option("--numero", "-n", help="Numéro séquentiel")],
    archive: Annotated[
        Path,
        typer.Option("--archive", "-d", help="Répertoire racine d'archive des PDF"),
    ] = Path("archive_gpd"),
    db: Annotated[
        Path,
        typer.Option("--db", help="Fichier SQLite"),
    ] = Path("data/veille.db"),
) -> None:
    """Télécharge un sommaire, le parse et l'enregistre dans SQLite."""
    ref = SommaireRef(code_service=service.upper(), annee=annee, numero=numero)
    with SommaireDownloader(archive_dir=archive) as dl:
        chemin = dl.telecharger(ref)
    if chemin is None:
        typer.secho(
            f"Sommaire introuvable (404) : {ref.identifiant}",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(code=1)

    try:
        sommaire = parse_sommaire_pdf(chemin, pdf_url=ref.url)
    except ParseError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2) from exc

    engine = get_engine(db)
    init_db(engine)
    with Session(engine) as session:
        upsert_sommaire(session, sommaire)
        session.commit()

    typer.echo(sommaire.numero)
