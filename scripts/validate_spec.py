"""Contrôle le fichier de textes écrit par l'IA avant le rendu, et le complète si on le demande.

Version 0.2 (27 décembre 2026) : promesses sous-entendues, nombre annoncé dans l'accroche,
champ changes limité aux corrections réelles.

Prérequis : Python 3 seulement (aucune bibliothèque à installer).

Usage :
  python3 validate_spec.py <fichier.json>                      contrôle seulement
  python3 validate_spec.py <fichier.json> --completer <sortie>  contrôle, puis ajoute la carte
                                                                finale et écrit <sortie>, prête
                                                                pour render.py

Code de sortie : 0 si le fichier est valide (ou si la vidéo est écartée avec un motif connu),
1 s'il y a au moins une erreur. Chaque erreur dit quoi corriger. Les avertissements ne bloquent pas.

Deux formes acceptées :
  1. Vidéo gardée : label, label_plural, hook, items, cta, changes.
  2. Vidéo écartée : {"statut": "ecartee", "motif": "<motif>", "detail": "<une phrase>"}.

La carte finale (card), la palette (theme) et le rythme (pace) ne viennent jamais de l'IA :
ils sont ajoutés par les scripts.
"""
import json
import re
import sys

ICONES = {"target", "bars", "book", "heart", "mail", "pen", "growth", "copy", "code", "star"}
MOTIFS = {"pas_une_liste", "celebrite", "citation_attribuee", "autre_langue", "texte_illisible",
          "sante", "politique_religion", "marque", "liste_trop_longue", "autre"}
INTERDITS_IA = {"card", "theme", "pace", "item_seconds"}
CARTE = {"kicker": "LINK IN BIO", "line": "Tools to start your online income", "domain": "xyz75.com",
         "mention": "Ad"}
MAX_CAR_LIGNE = 16
MAX_MOTS_SOUS_LIGNE_POINT = 8
MAX_MOTS_SOUS_TITRE = 10

PROMESSES = [
    (r"[$€£]\s?\d", "montant d'argent"),
    (r"\b\d[\d,. ]*\s?(k|K)?\s?(dollars?|euros?|usd|eur|bucks)\b", "montant d'argent"),
    (r"\b\d[\d,.]*\s?(k|K)\b", "montant abrégé (10k...)"),
    (r"\b(per|a|/)\s?(month|week|day|year)\b.*\b(income|earn|make|pay)", "revenu par période"),
    (r"\b(income|earn|make|pay)\w*\b.*\b(per|/)\s?(month|week|day|year)\b", "revenu par période"),
    (r"\bget rich\b|\brich quick\b", "promesse de richesse"),
    (r"\bmillionaire|\bbillionaire", "promesse de richesse"),
    (r"\bguarantee", "garantie"),
    (r"\bquit your (job|9|nine)", "quitter son emploi"),
    (r"\bin \d+ (days|weeks|months)\b", "délai de résultat"),
    (r"\b\d+\s?%\s?(return|profit|gain|roi)\b", "pourcentage de gain"),
    (r"\bwhile you sleep\b|\bin your sleep\b|\bon autopilot\b", "revenu passif sous-entendu"),
    (r"\balways (pay|pays|paid|hire|hires|earn|earns|make|makes|win|wins|work|works)\b", "garantie absolue"),
    (r"\bnever (fail|fails|lose|loses)\b|\b100 ?% (sure|success|guaranteed)", "garantie absolue"),
    (r"\b(easy|fast|quick|free) money\b|\bmoney fast\b", "argent facile"),
    (r"\bovernight\b", "résultat immédiat"),
    (r"\b(fire|quit) your boss\b|\bbe your own boss\b", "quitter son emploi"),
]
AVERTIR = [
    (r"\bfinancial freedom\b", "« financial freedom » : vérifie que ce n'est pas une promesse"),
    (r"\bpassive income\b", "« passive income » : vérifie qu'il n'est pas présenté comme garanti"),
    (r"\bget paid\b|\bpays? well\b", "argent mis en avant : vérifie que ce n'est pas une promesse"),
]
CHANGES_BRUIT = r"watermark|filigrane|end screen|écran de fin|thanks for watching|xyz75|abc75|outro"
NOMBRES = {"three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7,
           "eight": 8, "nine": 9, "ten": 10, "8": 8, "9": 9, "10": 10}
SANTE = [r"\bcures?\b", r"\bheals?\b", r"\bdetox\b", r"\btreats? (anxiety|depression|disease)"]
NBSP = "\u00a0"


class Rapport:
    def __init__(self):
        self.erreurs, self.avertissements = [], []

    def err(self, ou, msg):
        self.erreurs.append("%s : %s" % (ou, msg))

    def avert(self, ou, msg):
        self.avertissements.append("%s : %s" % (ou, msg))


def textes(spec):
    """Tous les textes qui seront affichés, avec leur emplacement."""
    out = []
    h = spec.get("hook", {})
    out += [("hook.lines", l) for l in h.get("lines", [])] + [("hook.sub", h.get("sub", ""))]
    for i, it in enumerate(spec.get("items", []), start=1):
        out += [("items[%d].lines" % i, l) for l in it.get("lines", [])]
        out += [("items[%d].sub" % i, it.get("sub", ""))]
    c = spec.get("cta", {})
    out += [("cta.lines", l) for l in c.get("lines", [])] + [("cta.prompt", c.get("prompt", ""))]
    return [(o, t) for o, t in out if isinstance(t, str)]


def controler_lignes(r, ou, bloc, max_lignes, hl_obligatoire=True):
    lignes = bloc.get("lines")
    if not isinstance(lignes, list) or not 1 <= len(lignes) <= max_lignes:
        r.err(ou + ".lines", "liste de 1 à %d lignes attendue" % max_lignes)
        return
    for l in lignes:
        if not isinstance(l, str) or not l.strip():
            r.err(ou + ".lines", "ligne vide ou qui n'est pas du texte")
            continue
        if l != l.upper():
            r.err(ou + ".lines", "« %s » doit être en MAJUSCULES" % l)
        if len(l) > MAX_CAR_LIGNE:
            r.err(ou + ".lines", "« %s » fait %d caractères, %d au plus : raccourcis ou coupe en deux lignes"
                  % (l, len(l), MAX_CAR_LIGNE))
    hl = bloc.get("hl", [])
    if not isinstance(hl, list):
        r.err(ou + ".hl", "liste attendue")
        return
    if hl_obligatoire and not hl:
        r.avert(ou + ".hl", "aucun mot surligné")
    mots = {m for l in lignes if isinstance(l, str) for m in l.split(" ")}
    for m in hl:
        if m not in mots:
            conseil = ""
            if " " in m:
                conseil = " ; pour surligner plusieurs mots ensemble, relie-les par une espace insécable (\\u00a0) dans hl ET dans la ligne"
            r.err(ou + ".hl", "« %s » ne correspond à aucun mot des lignes%s" % (m, conseil))


def controler_sous_ligne(r, ou, texte, max_mots):
    if not isinstance(texte, str) or not texte.strip():
        r.err(ou, "phrase attendue")
        return
    n = len(texte.split())
    if n > max_mots:
        r.err(ou, "« %s » fait %d mots, %d au plus" % (texte, n, max_mots))


def controler(spec):
    r = Rapport()
    if not isinstance(spec, dict):
        r.err("fichier", "un objet JSON est attendu")
        return r
    if spec.get("statut") == "ecartee":
        if spec.get("motif") not in MOTIFS:
            r.err("motif", "motif inconnu ; motifs possibles : " + ", ".join(sorted(MOTIFS)))
        if not str(spec.get("detail", "")).strip():
            r.err("detail", "une phrase qui explique l'écart est attendue")
        return r
    for cle in sorted(INTERDITS_IA & set(spec)):
        r.err(cle, "ne l'écris pas : ce champ est ajouté par les scripts")
    for cle in ("label", "label_plural"):
        v = spec.get(cle)
        if not isinstance(v, str) or not v.strip() or v != v.upper() or len(v) > 14:
            r.err(cle, "un mot en MAJUSCULES de 14 caractères au plus est attendu")
    h = spec.get("hook")
    if not isinstance(h, dict):
        r.err("hook", "objet attendu avec lines, hl, sub")
    else:
        controler_lignes(r, "hook", h, 3)
        controler_sous_ligne(r, "hook.sub", h.get("sub"), MAX_MOTS_SOUS_TITRE)
    items = spec.get("items")
    if not isinstance(items, list) or not 3 <= len(items) <= 7:
        r.err("items", "de 3 à 7 points attendus (sinon, écarte la vidéo avec le motif pas_une_liste ou liste_trop_longue)")
        items = items if isinstance(items, list) else []
    for i, it in enumerate(items, start=1):
        ou = "items[%d]" % i
        if not isinstance(it, dict):
            r.err(ou, "objet attendu avec lines, hl, sub, icon")
            continue
        controler_lignes(r, ou, it, 2)
        controler_sous_ligne(r, ou + ".sub", it.get("sub"), MAX_MOTS_SOUS_LIGNE_POINT)
        if it.get("icon") not in ICONES:
            r.err(ou + ".icon", "icône inconnue ; icônes possibles : " + ", ".join(sorted(ICONES)))
    c = spec.get("cta")
    if not isinstance(c, dict):
        r.err("cta", "objet attendu avec lines, hl, prompt")
    else:
        controler_lignes(r, "cta", c, 3)
        controler_sous_ligne(r, "cta.prompt", c.get("prompt"), 6)
    ch = spec.get("changes")
    if not isinstance(ch, list) or not all(isinstance(x, str) for x in ch):
        r.err("changes", "liste des corrections faites attendue, par exemple [\"DEISGN -> DESIGN\"] (liste vide si aucune)")
    for ou, t in textes(spec):
        bas = t.replace(NBSP, " ").lower()
        for motif, nom in PROMESSES:
            if re.search(motif, bas):
                r.err(ou, "promesse de revenu (%s) dans « %s » : reformule sans chiffre ni promesse" % (nom, t))
                break
        for motif in SANTE:
            if re.search(motif, bas):
                r.err(ou, "promesse de santé dans « %s » : retire-la" % t)
                break
        for motif, msg in AVERTIR:
            if re.search(motif, bas):
                r.avert(ou, msg)
    if isinstance(ch, list):
        for x in ch:
            if isinstance(x, str) and re.search(CHANGES_BRUIT, x.lower()):
                r.err("changes", "« %s » : n'y note que les corrections de texte et les retraits de promesse, pas les éléments seulement ignorés" % x)
    if isinstance(h, dict) and isinstance(items, list) and items:
        mots = " ".join(l for l in h.get("lines", []) if isinstance(l, str)).replace(NBSP, " ").lower().split()
        annonces = [NOMBRES[m.strip(".,!?")] for m in mots if m.strip(".,!?") in NOMBRES]
        if annonces and annonces[0] != len(items):
            r.err("hook.lines", "l'accroche annonce %d points mais items en contient %d" % (annonces[0], len(items)))
    return r


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    chemin = sys.argv[1]
    try:
        with open(chemin, encoding="utf-8") as f:
            spec = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print("ERREUR fichier : JSON illisible (%s)" % e)
        sys.exit(1)
    r = controler(spec)
    for a in r.avertissements:
        print("AVERTISSEMENT " + a)
    for e in r.erreurs:
        print("ERREUR " + e)
    if r.erreurs:
        print("Résultat : %d erreur(s). Corrige le fichier puis relance le contrôle." % len(r.erreurs))
        sys.exit(1)
    if spec.get("statut") == "ecartee":
        print("Résultat : vidéo écartée, motif « %s »." % spec["motif"])
        sys.exit(0)
    print("Résultat : fichier valide (%d points)." % len(spec["items"]))
    if "--completer" in sys.argv:
        i = sys.argv.index("--completer")
        if i + 1 >= len(sys.argv):
            sys.exit("Indique le fichier de sortie après --completer.")
        sortie = sys.argv[i + 1]
        complet = dict(spec)
        complet["card"] = dict(CARTE)
        with open(sortie, "w", encoding="utf-8") as f:
            json.dump(complet, f, ensure_ascii=False, indent=2)
        print("Fichier complété, prêt pour render.py : %s" % sortie)


if __name__ == "__main__":
    main()
