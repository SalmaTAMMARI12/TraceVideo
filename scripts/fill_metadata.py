"""Remplit les lieux et les dates de manifest_wm.csv à partir de la liste INFOS.

1. Voir les titres et les liens des vidéos à compléter :
       uv run python scripts/fill_metadata.py --liste
2. Compléter INFOS ci-dessous, puis enregistrer ce fichier.
3. Écrire les valeurs dans le CSV (et dans la base avec --db) :
       uv run python scripts/fill_metadata.py --db

Règles :
- lieu : en français, avec le pays. Exemple : "Valence, Espagne"
- dates : AAAA-MM-JJ. Exemple : "2022-10-14"
- verifie : True seulement si la valeur a été contrôlée sur la page
- information inconnue : laisser "" (une case vide n'efface jamais le CSV)
"""

import argparse
import csv
import datetime as dt
import re
import shutil
from pathlib import Path

MANIFEST = Path("data/metadata/manifest_wm.csv")

INFOS = {
    # Azraq flooding May 2023
    # -> description : filmée le 30 mai 2023 (le champ Date dit 2024, c'est faux)
    "wm_145695913.webm": {
        "lieu": "Azraq, Jordanie",
        "date_evenement": "2023-05-30",
        "date_publication": "2024-02-22",
        "verifie": True,
    },
    # Flood 10101
    # -> jour de l'inondation non précisé
    "wm_130813385.webm": {
        "lieu": "Ofankor, Ghana",
        "date_evenement": "",
        "date_publication": "2023-04-17",
        "verifie": True,
    },
    # Flood in Gurama Quarter
    "wm_140092063.webm": {
        "lieu": "Gurama, Gombe, Nigeria",
        "date_evenement": "2023-11-03",
        "date_publication": "2023-11-04",
        "verifie": True,
    },
    # The River Arun in flood at the north of Nuthurst, West Sussex, England, 25 March
    "wm_92586855.mpg": {
        "lieu": "Nuthurst, Angleterre",
        "date_evenement": "2020-03-25",
        "date_publication": "2020-07-25",
        "verifie": True,
    },
    # Downburst Piracicaba 2025
    "wm_175457574.webm": {
        "lieu": "Piracicaba, Brésil",
        "date_evenement": "2025-09-22",
        "date_publication": "2025-09-23",
        "verifie": True,
    },
    # Feb 2011 Storm Moves Across the U.S
    # -> animation satellite, début de la tempête
    "wm_13033479.ogv": {
        "lieu": "États-Unis",
        "date_evenement": "2011-01-31",
        "date_publication": "2011-02-05",
        "verifie": True,
    },
    # July 2012 solar storm by STEREO A composite animation
    # -> éruption solaire : pas de lieu
    "wm_194350049.webm": {
        "lieu": "",
        "date_evenement": "2012-07-23",
        "date_publication": "2026-06-22",
        "verifie": True,
    },
    # North Phoenix Dust Storm 08-08-2025 - Wikimedia(1)
    "wm_197194798.webm": {
        "lieu": "Phoenix, États-Unis",
        "date_evenement": "2025-08-08",
        "date_publication": "2026-08-10",
        "verifie": True,
    },
    # 2024 Kashmar earthquake 10
    "wm_149537675.webm": {
        "lieu": "Kashmar, Iran",
        "date_evenement": "2024-06-18",
        "date_publication": "2024-06-19",
        "verifie": True,
    },
    # 2024 Kashmar earthquake 12
    "wm_149537677.webm": {
        "lieu": "Kashmar, Iran",
        "date_evenement": "2024-06-18",
        "date_publication": "2024-06-19",
        "verifie": True,
    },
    # 2024 Kashmar earthquake 18
    "wm_149537692.webm": {
        "lieu": "Kashmar, Iran",
        "date_evenement": "2024-06-18",
        "date_publication": "2024-06-19",
        "verifie": True,
    },
    # 2024 Kashmar earthquake 7
    "wm_149537667.webm": {
        "lieu": "Kashmar, Iran",
        "date_evenement": "2024-06-18",
        "date_publication": "2024-06-19",
        "verifie": True,
    },
    # Earthquake in Basirhat, West Bengal
    "wm_163016880.webm": {
        "lieu": "Basirhat, Inde",
        "date_evenement": "2025-03-28",
        "date_publication": "2025-03-31",
        "verifie": True,
    },
    # Kurzerklärt - So entstehen Erdbeben
    # -> vidéo explicative : pas de lieu
    "wm_134320598.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2023-07-12",
        "verifie": False,
    },
    # Plant shaking after earthquake
    # -> séisme de Levin ; lieu exact du tournage non précisé
    "wm_154060598.mpg": {
        "lieu": "Nouvelle-Zélande",
        "date_evenement": "2020-05-25",
        "date_publication": "2024-10-19",
        "verifie": False,
    },
    # About Immersion Weekend-10698293
    # -> date Vimeo supposée
    "wm_191996630.webm": {
        "lieu": "Davis, États-Unis",
        "date_evenement": "",
        "date_publication": "2010-04-05",
        "verifie": False,
    },
    # Entrevista a Lele Iturrioz
    # -> lieu du tournage non précisé (Mexique probable)
    "wm_147974889.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2024-05-02",
        "verifie": False,
    },
    # Entrevista a Sara Cansino
    # -> lieu du tournage non précisé (Mexique probable)
    "wm_147972121.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2024-05-02",
        "verifie": False,
    },
    # Entrevista a un compañero
    # -> lieu d'après les coordonnées GPS
    "wm_149221888.webm": {
        "lieu": "Lima, Pérou",
        "date_evenement": "2024-05-31",
        "date_publication": "2024-06-10",
        "verifie": True,
    },
    # Entrevista a un estudiante
    # -> lieu d'après les coordonnées GPS
    "wm_149221886.webm": {
        "lieu": "Lima, Pérou",
        "date_evenement": "2024-05-31",
        "date_publication": "2024-06-10",
        "verifie": True,
    },
    # Entrevista a una no miembro de la comunidad- opinion
    # -> jour du tournage incertain
    "wm_134004888.webm": {
        "lieu": "Lima, Pérou",
        "date_evenement": "",
        "date_publication": "2023-07-06",
        "verifie": True,
    },
    # Entrevista da Mestre Talita Luna Tema Mestrado 09.11.26 CC BY-SA 4.0
    # -> lieu non précisé
    "wm_203073701.webm": {
        "lieu": "",
        "date_evenement": "2026-11-09",
        "date_publication": "2026-11-10",
        "verifie": True,
    },
    # Interview with law researcher Jaan Ginter
    "wm_112976371.webm": {
        "lieu": "Estonie",
        "date_evenement": "2018-07-26",
        "date_publication": "2021-12-01",
        "verifie": True,
    },
    # Kara Fern - Interview, The
    # -> film d'animation : pas de lieu
    "wm_82808773.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2011-12-15",
        "verifie": False,
    },
    # Krikalyov Interview Tourist
    # -> date ambiguë sur la page : 03.07.2007
    "wm_5059700.ogv": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2008-10-24",
        "verifie": False,
    },
    # RWICINTERVIEW4
    "wm_135703836.webm": {
        "lieu": "Onitsha, Nigeria",
        "date_evenement": "2023-07-08",
        "date_publication": "2023-08-08",
        "verifie": True,
    },
    # Reggie Bibbs Wiki Interview 112307
    "wm_3201554.ogv": {
        "lieu": "États-Unis",
        "date_evenement": "2007-11-23",
        "date_publication": "2007-12-09",
        "verifie": True,
    },
    # Reggie Bibbs Wikinews Interview (part 2 of 3)
    "wm_3215125.ogv": {
        "lieu": "États-Unis",
        "date_evenement": "2007-11-23",
        "date_publication": "2007-12-12",
        "verifie": True,
    },
    # Rocío Hernández Video
    # -> lieu du tournage non précisé (Mexique probable)
    "wm_147973574.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2024-05-02",
        "verifie": False,
    },
    # Rwicinterview3
    "wm_135703831.webm": {
        "lieu": "Onitsha, Nigeria",
        "date_evenement": "2023-07-08",
        "date_publication": "2023-08-08",
        "verifie": True,
    },
    # Samantha Vidal Video
    # -> lieu du tournage non précisé (Mexique probable)
    "wm_147975508.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2024-05-02",
        "verifie": False,
    },
    # TUF 18 Finale Media Day with Raquel Pennington
    # -> date YouTube supposée, lieu non précisé
    "wm_83022279.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2014-05-26",
        "verifie": False,
    },
    # The Journey-6835700
    # -> date de mise en ligne d'origine
    "wm_191971942.webm": {
        "lieu": "Virginie-Occidentale, États-Unis",
        "date_evenement": "",
        "date_publication": "2009-09-30",
        "verifie": True,
    },
    # Video de Dennise Frech
    # -> lieu du tournage non précisé (Mexique probable)
    "wm_147970774.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2024-05-02",
        "verifie": False,
    },
    # Video of the Yaoundé strategy salon 01
    "wm_81512617.webm": {
        "lieu": "Yaoundé, Cameroun",
        "date_evenement": "2019-06-08",
        "date_publication": "2019-08-21",
        "verifie": True,
    },
    # Aerial Football - Don't Touch the Ground - Play and Africa
    "wm_77366733.webm": {
        "lieu": "Enugu, Nigeria",
        "date_evenement": "2019-02-26",
        "date_publication": "2019-03-16",
        "verifie": True,
    },
    # Football Tennis
    # -> date YouTube supposée, lieu non précisé
    "wm_40494053.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2014-06-14",
        "verifie": False,
    },
    # Football supporters
    # -> supporters espagnols, mais lieu non précisé
    "wm_146439651.webm": {
        "lieu": "",
        "date_evenement": "2011-06-06",
        "date_publication": "2024-03-16",
        "verifie": False,
    },
    # Future Footballers, Without been able to afford a Football to Play - Play and Af
    "wm_77366743.webm": {
        "lieu": "Enugu, Nigeria",
        "date_evenement": "2019-02-26",
        "date_publication": "2019-03-16",
        "verifie": True,
    },
    # Ghana Football Association
    # -> lieu non précisé (Ghana probable)
    "wm_196481497.webm": {
        "lieu": "",
        "date_evenement": "",
        "date_publication": "2026-07-30",
        "verifie": False,
    },
    # Girls football training
    # -> pays d'après une catégorie seulement
    "wm_77353630.webm": {
        "lieu": "Soudan",
        "date_evenement": "",
        "date_publication": "2019-03-15",
        "verifie": False,
    },
    # Latvia-Gibraltar football 2026-03-31
    "wm_187696520.webm": {
        "lieu": "Riga, Lettonie",
        "date_evenement": "2026-03-31",
        "date_publication": "2026-04-02",
        "verifie": True,
    },
    # RoboCupSoccer Robot Football at 2009 German Open
    # -> Hannover Messe
    "wm_6732080.ogv": {
        "lieu": "Hanovre, Allemagne",
        "date_evenement": "2009-04-23",
        "date_publication": "2009-05-08",
        "verifie": True,
    },
}

COLONNES = {
    "lieu": "location",
    "date_evenement": "event_date",
    "date_publication": "publication_date",
}


def controler(infos):
    """Retourne la liste des erreurs de saisie."""
    erreurs = []
    for nom, info in infos.items():
        for cle in ("date_evenement", "date_publication"):
            valeur = info[cle].strip()
            if not valeur:
                continue
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valeur):
                    raise ValueError
                if dt.date.fromisoformat(valeur) > dt.date.today():
                    erreurs.append(f"{nom} : {cle} est dans le futur ({valeur})")
            except ValueError:
                erreurs.append(
                    f"{nom} : {cle} = {valeur!r}, écrire AAAA-MM-JJ (ex. 2022-10-14)"
                )
        debut, fin = info["date_evenement"].strip(), info["date_publication"].strip()
        if debut and fin and debut > fin:
            erreurs.append(f"{nom} : l'événement est après la publication")
        if info["verifie"] and not any(info[c].strip() for c in COLONNES):
            erreurs.append(f"{nom} : verifie = True mais aucune information")
    return erreurs


def lire():
    with open(MANIFEST, newline="", encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        lignes, champs = list(lecteur), lecteur.fieldnames or []
    if not {"file", "metadata_status", *COLONNES.values()} <= set(champs):
        raise SystemExit(f"Colonnes inattendues dans {MANIFEST} : {champs}")
    return lignes, champs


def remplir(lignes):
    modifiees = []
    for ligne in lignes:
        info = INFOS.get(ligne["file"])
        if not info:
            continue
        valeurs = {
            colonne: info[cle].strip()
            for cle, colonne in COLONNES.items()
            if info[cle].strip()
        }
        if valeurs:
            ligne.update(valeurs)
            ligne["metadata_status"] = "verified" if info["verifie"] else "declared"
            modifiees.append(ligne)
    return modifiees


def mettre_a_jour_base(lignes):
    """Met à jour les vidéos déjà ingérées ; les autres le seront par ingest."""
    from tracevideo.db import connect

    total = 0
    with connect() as db:
        for ligne in lignes:
            if ligne.get("source_url"):
                total += db.execute(
                    "UPDATE videos SET location=%s, event_date=%s, "
                    "publication_date=%s, metadata_status=%s WHERE source_url=%s",
                    (
                        *(ligne[c] or None for c in COLONNES.values()),
                        ligne["metadata_status"],
                        ligne["source_url"],
                    ),
                ).rowcount
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--liste", action="store_true", help="afficher sans modifier")
    parser.add_argument("--db", action="store_true", help="mettre aussi la base à jour")
    args = parser.parse_args()
    lignes, champs = lire()

    if args.liste:
        for ligne in lignes:
            print(f"{ligne['file']}\n  {ligne['title']}\n  {ligne['source_url']}")
        return

    erreurs = controler(INFOS)
    if erreurs:
        print("Rien n'a été modifié. À corriger dans INFOS :")
        raise SystemExit("\n".join(f"  - {e}" for e in erreurs))

    modifiees = remplir(lignes)
    shutil.copy2(MANIFEST, MANIFEST.with_suffix(".backup.csv"))
    with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, champs)
        writer.writeheader()
        writer.writerows(lignes)

    noms = {ligne["file"] for ligne in lignes}
    print(f"{len(modifiees)} vidéos complétées sur {len(lignes)} dans le CSV.")
    if manquantes := sorted(set(INFOS) - noms):
        print("Dans INFOS mais absentes du CSV :", ", ".join(manquantes))
    if oubliees := sorted(noms - set(INFOS)):
        print("Dans le CSV mais absentes de INFOS :", ", ".join(oubliees))
    if args.db:
        print(f"{mettre_a_jour_base(modifiees)} vidéos mises à jour dans la base.")


if __name__ == "__main__":
    main()
