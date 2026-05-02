"""Extraction structurée du texte des sommaires décisionnels (pdfplumber).

Heuristiques calibrées sur le gabarit **GPD1101R** tel qu'extrait par pdfplumber
(champs souvent sur une même ligne : « IDENTIFICATION Numéro : … », « Date : … »).
"""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pdfplumber

from veille_conseil.downloader import GPD_BASE_URL, SommaireDownloader, SommaireRef
from veille_conseil.errors import ParseError
from veille_conseil.models import Instance, Sommaire

_FILENAME_NUMERO = re.compile(r"^([A-Z]{2})(\d{4})-(\d+)$", re.IGNORECASE)
_INLINE_NUMERO = re.compile(r"\b([A-Z]{2})(\d{4})-(\d+)\b")

_RE_EXPOSE_HEADER = re.compile(
    r"(?im)^\s*EXPOS(?:É|E)\s+DE\s+LA\s+SITUATION\s*$",
)

_SECTION_MARKERS: list[tuple[str, re.Pattern[str]]] = [
    ("expose", _RE_EXPOSE_HEADER),
    (
        "analyse",
        re.compile(r"(?im)^\s*ANALYSE\s+ET\s+SOLUTIONS\s+ENVISAG(?:É|E)ES\s*$"),
    ),
    ("recommandation", re.compile(r"(?im)^\s*RECOMMANDATION\s*$")),
    (
        "impacts",
        re.compile(r"(?im)^\s*IMPACT(?:\(S\))?\s+FINANCIER(?:\(S\))?\s*$"),
    ),
    ("annexes", re.compile(r"(?im)^\s*ANNEXES\s*$")),
    ("validation", re.compile(r"(?im)^\s*VALIDATION\s*$")),
]

_MOIS_FR: dict[str, int] = {
    "janvier": 1,
    "février": 2,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
    "decembre": 12,
}


def _strip_accents(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def extract_pdf_text(chemin: Path) -> str:
    """Extrait tout le texte lisible du PDF."""
    fragments: list[str] = []
    with pdfplumber.open(chemin) as pdf:
        for page in pdf.pages:
            fragments.append(page.extract_text() or "")
    return "\n".join(fragments).strip()


def parse_ref_from_path(chemin: Path) -> SommaireRef | None:
    """Déduit ``SommaireRef`` depuis le nom de fichier (ex. ``AP2024-245.pdf``)."""
    m = _FILENAME_NUMERO.match(chemin.stem)
    if not m:
        return None
    return SommaireRef(
        code_service=m.group(1).upper(),
        annee=int(m.group(2)),
        numero=int(m.group(3)),
    )


def infer_ref_from_text(text: str) -> SommaireRef | None:
    """Cherche un identifiant type ``AP2024-245`` dans le corps du texte."""
    m = _INLINE_NUMERO.search(text)
    if not m:
        return None
    return SommaireRef(
        code_service=m.group(1).upper(),
        annee=int(m.group(2)),
        numero=int(m.group(3)),
    )


def parse_date_flexible(raw: str) -> date | None:
    """Interprète une date ISO, numérique ou « jour mois français année »."""
    s = raw.strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    parts = s.replace(",", " ").split()
    if len(parts) >= 3:
        try:
            day = int(parts[0])
            month_raw = _strip_accents(parts[1]).lower()
            year = int(parts[2])
            month = _MOIS_FR.get(month_raw)
            if month:
                return date(year, month, day)
        except ValueError:
            return None
    return None


def detect_instance(instance_line: str, contexte: str = "") -> Instance:
    """Associe le libellé d'instance (et le contexte objet) à l'énumération métier."""
    inst_low = instance_line.lower()
    blob = f"{instance_line}\n{contexte}".lower()

    if "comité exécutif" in inst_low or "comite executif" in inst_low:
        return Instance.COMITE_EXECUTIF
    if "conseil d'agglomération" in inst_low or "conseil d'agglomeration" in inst_low:
        return Instance.CONSEIL_AGGLO
    if "conseil d'arrondissement" in inst_low:
        if "charlesbourg" in blob:
            return Instance.ARR_CHARLESBOURG
        if "beauport" in blob:
            return Instance.ARR_BEAUPORT
        if "haute-saint-charles" in blob:
            return Instance.ARR_HAUTE_SAINT_CHARLES
        if "limoilou" in blob:
            return Instance.ARR_LA_CITE_LIMOILOU
        if "les rivières" in blob or "les rivieres" in blob:
            return Instance.ARR_LES_RIVIERES
        if (
            "sainte-foy" in blob
            or "sillery" in blob
            or "cap-rouge" in blob
            or "cap rouge" in blob
        ):
            return Instance.ARR_SAINTE_FOY
        return Instance.NON_DETERMINE
    if "conseil municipal" in inst_low:
        return Instance.CONSEIL_MUNICIPAL
    if "limoilou" in blob and "arrondissement" in blob:
        return Instance.ARR_LA_CITE_LIMOILOU
    if "les rivières" in blob or "les rivieres" in blob:
        return Instance.ARR_LES_RIVIERES
    if "sainte-foy" in blob or "sillery" in blob or "cap-rouge" in blob:
        return Instance.ARR_SAINTE_FOY
    if "charlesbourg" in blob:
        return Instance.ARR_CHARLESBOURG
    if "beauport" in blob:
        return Instance.ARR_BEAUPORT
    if "haute-saint-charles" in blob:
        return Instance.ARR_HAUTE_SAINT_CHARLES
    return Instance.NON_DETERMINE


def _header_cut_index(texte: str) -> int:
    """Index de fin de l'en-tête (tout ce qui précède la section EXPOSÉ)."""
    m = _RE_EXPOSE_HEADER.search(texte)
    if m:
        return m.start()
    return len(texte)


def parse_entete_gpd(header: str) -> dict[str, Any]:
    """Extrait les champs d'identification GPD1101R depuis le texte avant EXPOSÉ."""
    out: dict[str, Any] = {}

    m = re.search(
        r"(?i)IDENTIFICATION\s+Num[eéèêë]ro\s*:\s*([A-Z]{2}\d{4}-\d+)",
        header,
    )
    if not m:
        m = re.search(
            r"(?i)IDENTIFICATION\s+Num\w*ro\s*:\s*([A-Z]{2}\d{4}-\d+)",
            header,
        )
    if m:
        out["numero_brut"] = m.group(1)

    m = re.search(
        r"(?i)(?:^|\n)\s*Date\s*:\s*"
        r"((?:\d{4}-\d{2}-\d{2})|(?:\d{1,2}\s+[^\n:]+\s+\d{4}))",
        header,
    )
    if m:
        out["date_dossier_raw"] = m.group(1).strip()

    m = re.search(
        r"(?i)(?:^|\n)\s*Unit[eéèêë] administrative responsable\s*(.+)\s*$",
        header,
        re.MULTILINE,
    )
    if m:
        out["unite_administrative"] = m.group(1).strip()

    m = re.search(
        r"(?is)Instance\s+d[eéèêë]cisionnelle\s+(.+?)\s+Date\s+cible\s*:",
        header,
    )
    if m:
        out["instance_texte"] = m.group(1).strip()
        tail = header[m.end() :]
        lignes = [ln.strip() for ln in tail.splitlines()]
        date_cible_raw: str | None = None
        for cand in lignes:
            if not cand:
                continue
            low = cand.lower()
            if low == "projet":
                break
            if parse_date_flexible(cand):
                date_cible_raw = cand
                break
        if date_cible_raw:
            out["date_cible_raw"] = date_cible_raw

    m_obj = re.search(
        r"(?is)(?:^|\n)\s*Objet\s*$\s*\n(.*?)(?=^\s*Code\s+de\s+classification\b)",
        header,
        re.MULTILINE,
    )
    if m_obj:
        objet_txt = re.sub(r"[ \t]+\n", "\n", m_obj.group(1).strip())
        objet_txt = re.sub(r"\s+", " ", objet_txt)
        out["objet"] = objet_txt

    m_cc = re.search(
        r"(?is)(?:^|\n)\s*Code\s+de\s+classification\s*(.*)\Z",
        header,
        re.MULTILINE,
    )
    if m_cc:
        reste = m_cc.group(1).strip()
        lignes_cc = [ln.strip() for ln in reste.splitlines() if ln.strip()]
        numero_achat: str | None = None
        for ln in lignes_cc:
            if re.fullmatch(r"\d{4,}", ln):
                numero_achat = ln
                break
        out["code_classification"] = numero_achat

    if "numero_brut" not in out:
        m_legacy = re.search(
            r"(?i)Num[eéè]?ro\s+du\s+dossier\s*:\s*([A-Z]{2}\d{4}-\d+)",
            header,
        )
        if m_legacy:
            out["numero_brut"] = m_legacy.group(1)

    if "date_dossier_raw" not in out:
        m_legacy_d = re.search(
            r"(?i)Date\s+du\s+dossier\s*:\s*(.+)",
            header,
        )
        if m_legacy_d:
            out["date_dossier_raw"] = m_legacy_d.group(1).strip()

    if "date_cible_raw" not in out:
        m_dc = re.search(r"(?i)(?:^|\n)\s*Date\s+cible\s*:\s*([^\n]+)", header)
        if m_dc:
            brut_dc = m_dc.group(1).strip()
            if brut_dc:
                out["date_cible_raw"] = brut_dc

    if "instance_texte" not in out:
        m_inst = re.search(
            r"(?im)^\s*Instance\s+d[eéèêë]cisionnelle\s+"
            r"(?:pr[eéèêë]vue\s*)?:\s*(.+?)\s*$",
            header,
        )
        if m_inst:
            out["instance_texte"] = m_inst.group(1).strip()

    if "objet" not in out:
        m_ob = re.search(r"(?i)(?:^|\n)\s*Objet\s*:\s*(.+)", header)
        if m_ob:
            out["objet"] = re.sub(r"\s+", " ", m_ob.group(1).strip())

    if out.get("code_classification") is None:
        m_cc_lib = re.search(
            r"(?i)Code\s+de\s+classification\s*:\s*([^\n]+)",
            header,
        )
        if m_cc_lib:
            out["code_classification"] = m_cc_lib.group(1).strip()

    return out


def _split_sections(texte: str) -> dict[str, str]:
    """Découpe le texte aux sections principales du formulaire."""
    spans: list[tuple[int, int, str]] = []
    for key, pattern in _SECTION_MARKERS:
        found = pattern.search(texte)
        if found:
            spans.append((found.start(), found.end(), key))
    spans.sort(key=lambda x: x[0])
    seen: set[str] = set()
    ordered: list[tuple[int, int, str]] = []
    for start, end, key in spans:
        if key in seen:
            continue
        seen.add(key)
        ordered.append((start, end, key))
    sections: dict[str, str] = {}
    for i, (_, header_end, key) in enumerate(ordered):
        next_start = ordered[i + 1][0] if i + 1 < len(ordered) else len(texte)
        sections[key] = texte[header_end:next_start].strip()
    return sections


def parse_numero_components(brut: str) -> tuple[str, int, str] | None:
    """Parse ``AP2024-245`` vers ``(numero, annee, code_service)``.

    Conserve les zéros non significatifs du segment final (ex. ``GT2024-001``).
    """
    m = _INLINE_NUMERO.search(brut)
    if not m:
        return None
    code = m.group(1).upper()
    annee = int(m.group(2))
    seq_brut = m.group(3)
    return (f"{code}{annee}-{seq_brut}", annee, code)


def montant_from_text(fragment: str) -> float | None:
    """Montant principal dans un bloc, uniquement si marqué par ``$`` (évite années / No de loi).

    S'il y a plusieurs montants avec ``$``, retient le plus élevé (souvent le total net).
    """
    if not fragment.strip():
        return None
    valeurs: list[float] = []
    for m in re.finditer(
        r"([\d\s\u00a0]+(?:[.,]\d{2})?)\s*\$",
        fragment,
        re.IGNORECASE,
    ):
        parsed = _parse_montant_brut(m.group(1))
        if parsed is not None:
            valeurs.append(parsed)
    for m in re.finditer(
        r"\$\s*([\d\s\u00a0]+(?:[.,]\d{2})?)\b",
        fragment,
        re.IGNORECASE,
    ):
        parsed = _parse_montant_brut(m.group(1))
        if parsed is not None:
            valeurs.append(parsed)
    if not valeurs:
        return None
    return max(valeurs)


def _parse_montant_brut(raw: str) -> float | None:
    s = raw.strip().replace("\u00a0", "").replace(" ", "")
    if not s or not any(c.isdigit() for c in s):
        return None
    if s.count(",") == 1 and s.count(".") == 0:
        whole, frac = s.split(",")
        if len(frac) <= 2 and frac.isdigit():
            s = f"{whole}.{frac}"
        else:
            s = s.replace(",", "")
    elif s.count(".") == 1 and s.count(",") == 0:
        parts = s.split(".")
        if len(parts[-1]) <= 2 and parts[-1].isdigit():
            pass
        else:
            s = s.replace(".", "")
    else:
        s = s.replace(".", "").replace(",", ".")
    try:
        value = float(s)
    except ValueError:
        return None
    if value > 1e12:
        return None
    return value


def _annexes_liste(fragment: str) -> list[str]:
    skip_re = re.compile(r"(?i)^(GPD\d|page\s*:|\s*$)")
    lignes = []
    for ln in fragment.splitlines():
        s = ln.strip(" •\t-—")
        if not s or skip_re.match(s):
            continue
        lignes.append(s)
    return lignes


def parse_sommaire_pdf(
    chemin: Path,
    *,
    pdf_url: str | None = None,
    pdf_checksum: str | None = None,
) -> Sommaire:
    """Parse un PDF de sommaire et renvoie un modèle validé.

    Raises:
        ParseError: Texte vide ou champs minimaux introuvables.
    """
    texte = extract_pdf_text(chemin)
    if not texte:
        raise ParseError(f"Aucun texte extractible : {chemin}")

    header = texte[: _header_cut_index(texte)]
    champs = parse_entete_gpd(header)

    sections = _split_sections(texte)

    ref_path = parse_ref_from_path(chemin)
    ref_text = infer_ref_from_text(texte)
    ref = ref_path or ref_text

    numero_full: str | None = None
    annee: int | None = None
    code_service: str | None = None

    brut = champs.get("numero_brut")
    if isinstance(brut, str):
        parsed = parse_numero_components(brut)
        if parsed:
            numero_full, annee, code_service = parsed

    if numero_full is None and ref is not None:
        numero_full = ref.identifiant
        annee = ref.annee
        code_service = ref.code_service

    if numero_full is None or annee is None or code_service is None:
        raise ParseError("Impossible de déterminer le numéro du sommaire.")

    date_dossier_raw = champs.get("date_dossier_raw")
    date_dossier = (
        parse_date_flexible(str(date_dossier_raw)) if date_dossier_raw else None
    )
    if date_dossier is None:
        raise ParseError("Date du dossier introuvable ou illisible.")

    date_cible_raw = champs.get("date_cible_raw")
    date_cible = parse_date_flexible(str(date_cible_raw)) if date_cible_raw else None

    unite = str(champs.get("unite_administrative") or "").strip() or "Non précisé"
    objet = str(champs.get("objet") or "").strip() or "Non précisé"

    instance_txt = str(champs.get("instance_texte") or "")
    instance = (
        detect_instance(instance_txt, objet) if instance_txt else Instance.NON_DETERMINE
    )

    expose = sections.get("expose", "")
    analyse = sections.get("analyse", "")
    expose_complet = "\n\n".join(p for p in (expose, analyse) if p).strip()

    recommandation = sections.get("recommandation", "").strip()
    impacts = sections.get("impacts", "").strip()
    annexes = _annexes_liste(sections.get("annexes", ""))

    montant = montant_from_text(impacts) or montant_from_text(recommandation)

    code_class = champs.get("code_classification")
    code_classification = str(code_class).strip() if code_class else None

    checksum = pdf_checksum or SommaireDownloader.checksum(chemin)
    url_finale = pdf_url or (f"{GPD_BASE_URL}/{numero_full}.pdf")

    return Sommaire(
        numero=numero_full,
        annee=annee,
        code_service=code_service,
        date_dossier=date_dossier,
        unite_administrative=unite,
        instance_decisionnelle=instance,
        date_cible=date_cible,
        objet=objet,
        expose_situation=expose_complet or "Non précisé",
        recommandation=recommandation or "Non précisé",
        impacts_financiers=impacts or "Non précisé",
        montant_dollars=montant,
        code_classification=code_classification,
        annexes=annexes,
        pdf_url=url_finale,
        pdf_checksum=checksum,
        extracted_at=datetime.now(UTC),
    )
