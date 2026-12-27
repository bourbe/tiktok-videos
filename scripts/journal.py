"""Lit et écrit le journal des vidéos traitées (journal.csv), commun à toutes les IA.

Bibliothèque standard de Python seulement : se lance avec n'importe quel python3, sans installation.

Colonnes (version 1.0) :
  numero, dossier, statut, motif, date, executant, buffer_post_id, tiktok_url, note, version
Un journal plus ancien, sans la colonne version, est accepté ; la colonne est ajoutée à la première écriture.

Commandes :
  python3 journal.py prochaine  --journal J --liste BUSINESS_01=liste1.txt [--liste BUSINESS_02=liste2.txt]
      Numéro suivant à traiter : le plus petit numéro du premier dossier absent du journal, puis du
      suivant. Chaque fichier de liste contient un nom de fichier par ligne (par exemple 000123.mp4).
      Affiche « NNNNNN DOSSIER ». Code 5 s'il ne reste aucune vidéo.
  python3 journal.py ajouter    --journal J --numero N --dossier D --statut S --executant E
                                [--motif M] [--buffer-id B] [--tiktok-url U] [--note T] [--version V] [--date AAAA-MM-JJ]
      Ajoute une ligne. Code 3 si le numéro est déjà dans le journal (rien n'est écrit).
  python3 journal.py maj        --journal J --numero N --statut publiee [--tiktok-url U]
      Passe une ligne « programmee » en « publiee ». Code 6 si la ligne n'existe pas ou n'est pas programmée.
  python3 journal.py programmees --journal J
      Liste les lignes « programmee » : « NNNNNN identifiant_buffer », une par ligne.
  python3 journal.py compter    --journal J --date AAAA-MM-JJ [--executant E]
      Nombre de lignes de ce jour (et de cet exécutant).
  python3 journal.py verifier   --journal J
      Contrôle le format. Affiche « ok » ou la liste des erreurs (code 1).
"""
import argparse
import csv
import datetime
import io
import os
import re
import sys

COLONNES = ["numero", "dossier", "statut", "motif", "date", "executant",
            "buffer_post_id", "tiktok_url", "note", "version"]
COLONNES_ANCIENNES = COLONNES[:-1]
STATUTS = {"publiee", "programmee", "brouillon", "ecartee", "a_revoir", "erreur"}
# Motifs d'écart : ceux de validate_spec.py, plus « sans_son » (aucune musique de remplacement trouvée).
MOTIFS = {"pas_une_liste", "celebrite", "citation_attribuee", "autre_langue", "texte_illisible",
          "sante", "politique_religion", "marque", "liste_trop_longue", "autre", "sans_son"}
RX_NUMERO = re.compile(r"^\d{6}$")
RX_FICHIER = re.compile(r"^(\d{6})\.mp4$", re.I)
RX_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ErreurJournal(Exception):
    pass


def lire(chemin):
    """Renvoie (colonnes, lignes) ; lignes = liste de dictionnaires. Journal absent = journal vide."""
    if not os.path.exists(chemin):
        return list(COLONNES), []
    with open(chemin, encoding="utf-8", newline="") as f:
        texte = f.read()
    if not texte.strip():
        return list(COLONNES), []
    lecteur = csv.DictReader(io.StringIO(texte))
    colonnes = lecteur.fieldnames or []
    if colonnes not in (COLONNES, COLONNES_ANCIENNES):
        raise ErreurJournal("en-tête inattendu : %s" % ",".join(colonnes))
    lignes = []
    for brute in lecteur:
        lignes.append({c: (brute.get(c) or "") for c in COLONNES})
    return colonnes, lignes


def ecrire(chemin, lignes):
    """Écrit toujours au format 1.0 (10 colonnes), fins de ligne Unix."""
    tampon = io.StringIO()
    w = csv.DictWriter(tampon, fieldnames=COLONNES, lineterminator="\n")
    w.writeheader()
    for l in lignes:
        w.writerow({c: l.get(c, "") for c in COLONNES})
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(tampon.getvalue())
    os.replace(tmp, chemin)


def numeros(lignes):
    return {l["numero"] for l in lignes}


def prochaine(lignes, listes):
    """listes : [(dossier, [noms de fichiers])] dans l'ordre de traitement."""
    deja = numeros(lignes)
    for dossier, noms in listes:
        candidats = sorted({m.group(1) for n in noms for m in [RX_FICHIER.match(n.strip())] if m})
        for num in candidats:
            if num not in deja:
                return num, dossier
    return None


def ajouter(lignes, champs):
    num = champs["numero"]
    if not RX_NUMERO.match(num):
        raise ErreurJournal("numéro invalide : %r (6 chiffres attendus)" % num)
    if num in numeros(lignes):
        raise ErreurJournal("numéro déjà dans le journal : %s" % num)
    if champs["statut"] not in STATUTS:
        raise ErreurJournal("statut inconnu : %r ; statuts possibles : %s" % (champs["statut"], ", ".join(sorted(STATUTS))))
    if champs["statut"] == "ecartee":
        if champs.get("motif") not in MOTIFS:
            raise ErreurJournal("motif d'écart requis ; motifs possibles : %s" % ", ".join(sorted(MOTIFS)))
    elif champs.get("motif"):
        raise ErreurJournal("un motif n'est attendu que pour le statut ecartee")
    if not RX_DATE.match(champs.get("date", "")):
        raise ErreurJournal("date invalide : %r (AAAA-MM-JJ attendu)" % champs.get("date"))
    if not champs.get("executant"):
        raise ErreurJournal("exécutant manquant (muse ou claude)")
    lignes.append({c: champs.get(c, "") or "" for c in COLONNES})
    return lignes


def maj_publiee(lignes, num, url=""):
    for l in lignes:
        if l["numero"] == num:
            if l["statut"] != "programmee":
                raise ErreurJournal("la ligne %s a le statut %s, pas programmee" % (num, l["statut"]))
            l["statut"] = "publiee"
            if url:
                l["tiktok_url"] = url
            return lignes
    raise ErreurJournal("numéro absent du journal : %s" % num)


def verifier(colonnes, lignes):
    erreurs = []
    if colonnes not in (COLONNES, COLONNES_ANCIENNES):
        erreurs.append("en-tête inattendu")
    vus = set()
    for k, l in enumerate(lignes, 2):
        if not RX_NUMERO.match(l["numero"]):
            erreurs.append("ligne %d : numéro invalide %r" % (k, l["numero"]))
        if l["numero"] in vus:
            erreurs.append("ligne %d : numéro en double %s" % (k, l["numero"]))
        vus.add(l["numero"])
        if l["statut"] not in STATUTS:
            erreurs.append("ligne %d : statut inconnu %r" % (k, l["statut"]))
        if l["statut"] == "ecartee" and l["motif"] not in MOTIFS:
            erreurs.append("ligne %d : motif d'écart inconnu %r" % (k, l["motif"]))
        if l["date"] and not RX_DATE.match(l["date"]):
            erreurs.append("ligne %d : date invalide %r" % (k, l["date"]))
    return erreurs


def _listes(valeurs):
    res = []
    for v in valeurs:
        if "=" not in v:
            raise ErreurJournal("--liste attend DOSSIER=fichier.txt, reçu %r" % v)
        dossier, fichier = v.split("=", 1)
        with open(fichier, encoding="utf-8") as f:
            res.append((dossier, f.read().splitlines()))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description="Journal des vidéos traitées")
    sous = ap.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("prochaine"); p.add_argument("--journal", required=True); p.add_argument("--liste", action="append", required=True)
    p = sous.add_parser("ajouter")
    p.add_argument("--journal", required=True); p.add_argument("--numero", required=True); p.add_argument("--dossier", required=True)
    p.add_argument("--statut", required=True); p.add_argument("--executant", required=True); p.add_argument("--motif", default="")
    p.add_argument("--buffer-id", default=""); p.add_argument("--tiktok-url", default=""); p.add_argument("--note", default="")
    p.add_argument("--version", default=""); p.add_argument("--date", default="")
    p = sous.add_parser("maj"); p.add_argument("--journal", required=True); p.add_argument("--numero", required=True)
    p.add_argument("--statut", required=True, choices=["publiee"]); p.add_argument("--tiktok-url", default="")
    p = sous.add_parser("programmees"); p.add_argument("--journal", required=True)
    p = sous.add_parser("compter"); p.add_argument("--journal", required=True); p.add_argument("--date", required=True); p.add_argument("--executant", default="")
    p = sous.add_parser("verifier"); p.add_argument("--journal", required=True)
    a = ap.parse_args(argv)
    try:
        colonnes, lignes = lire(a.journal)
        if a.commande == "prochaine":
            r = prochaine(lignes, _listes(a.liste))
            if r is None:
                print("aucune vidéo à traiter")
                return 5
            print("%s %s" % r)
        elif a.commande == "ajouter":
            champs = {"numero": a.numero, "dossier": a.dossier, "statut": a.statut, "motif": a.motif,
                      "date": a.date or datetime.date.today().isoformat(), "executant": a.executant,
                      "buffer_post_id": a.buffer_id, "tiktok_url": a.tiktok_url, "note": a.note, "version": a.version}
            try:
                ajouter(lignes, champs)
            except ErreurJournal as e:
                print("REFUS : %s" % e)
                return 3 if "déjà dans le journal" in str(e) else 2
            ecrire(a.journal, lignes)
            print("ligne ajoutée : %s %s" % (a.numero, a.statut))
        elif a.commande == "maj":
            try:
                maj_publiee(lignes, a.numero, a.tiktok_url)
            except ErreurJournal as e:
                print("REFUS : %s" % e)
                return 6
            ecrire(a.journal, lignes)
            print("ligne mise à jour : %s publiee" % a.numero)
        elif a.commande == "programmees":
            for l in lignes:
                if l["statut"] == "programmee":
                    print("%s %s" % (l["numero"], l["buffer_post_id"]))
        elif a.commande == "compter":
            n = sum(1 for l in lignes if l["date"] == a.date and (not a.executant or l["executant"] == a.executant))
            print(n)
        elif a.commande == "verifier":
            erreurs = verifier(colonnes, lignes)
            if erreurs:
                for e in erreurs:
                    print("ERREUR " + e)
                return 1
            print("ok (%d lignes)" % len(lignes))
    except ErreurJournal as e:
        print("ERREUR " + str(e))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
