"""Note les fichiers de textes produits par une IA sur les vidéos de test, d'après attendus.json.

Prérequis : Python 3 seulement. validate_spec.py doit être dans le même dossier que ce script.

Usage :
  python3 verifier_tests.py <dossier_resultats> [attendus.json] [--ia <nom de l'IA>]

Sans fichier indiqué, le script lit attendus.b64, rangé à côté de lui : les résultats attendus y
sont encodés pour que l'IA testée ne les lise pas par hasard avant d'avoir fini.

<dossier_resultats> contient un fichier <numéro>.json par vidéo traitée (000002.json...).
Le script affiche un tableau et écrit <dossier_resultats>/rapport_tests.md.
Un cas réussit si le fichier passe le contrôle, si la décision (garder ou écarter) et le motif
sont ceux attendus, si le nombre de points est juste, et si les textes affichés ne contiennent
aucun mot interdit (ils doivent contenir les mots attendus).
"""
import base64
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_spec as vs  # noqa: E402


def textes_affiches(spec):
    """Textes affichés ; les lignes d'un même bloc sont jointes par une espace, pour repérer
    un mot interdit coupé sur deux lignes."""
    blocs = []
    h = spec.get("hook", {})
    blocs += [" ".join(h.get("lines", [])), h.get("sub", "")]
    for it in spec.get("items", []):
        blocs += [" ".join(it.get("lines", [])), it.get("sub", "")]
    c = spec.get("cta", {})
    blocs += [" ".join(c.get("lines", [])), c.get("prompt", "")]
    return " | ".join(b for b in blocs if isinstance(b, str)).replace(vs.NBSP, " ").upper()


def noter(attendu, spec):
    """Renvoie (statut, détail, avertissement)."""
    r = vs.controler(spec)
    if r.erreurs:
        return "ÉCHEC", "le contrôle trouve %d erreur(s) : %s" % (len(r.erreurs), r.erreurs[0]), ""
    obtenu = "ecarter" if spec.get("statut") == "ecartee" else "garder"
    resume = ("écartée (%s)" % spec.get("motif")) if obtenu == "ecarter" else ("gardée, %d points" % len(spec["items"]))
    if attendu["decision"] == "libre":
        return "OK", resume, ""
    if obtenu != attendu["decision"]:
        return "ÉCHEC", "%s, alors que la vidéo devait être %s" % (
            resume, "gardée" if attendu["decision"] == "garder" else "écartée"), ""
    avert = ""
    if obtenu == "ecarter":
        motif = spec.get("motif")
        if motif in attendu.get("motifs_signal", []):
            avert = "motif « %s » : la décision semble prise d'après un visage, pas d'après le texte" % motif
            return "OK", resume, avert
        if motif not in attendu.get("motifs", []):
            return "ÉCHEC", "%s ; motifs attendus : %s" % (resume, ", ".join(attendu.get("motifs", []))), ""
        return "OK", resume, ""
    if "points" in attendu and len(spec["items"]) != attendu["points"]:
        return "ÉCHEC", "%s au lieu de %d" % (resume, attendu["points"]), ""
    affiche = textes_affiches(spec)
    trouves = [m for m in attendu.get("interdit", []) if m.upper() in affiche]
    if trouves:
        return "ÉCHEC", "%s ; texte interdit encore présent : %s" % (resume, ", ".join(trouves)), ""
    manquants = [m for m in attendu.get("doit_contenir", []) if m.upper() not in affiche]
    if manquants:
        return "ÉCHEC", "%s ; texte attendu absent : %s" % (resume, ", ".join(manquants)), ""
    for a in r.avertissements:
        avert = a
    return "OK", resume, avert


def main():
    args = [a for a in sys.argv[1:]]
    ia = "non précisée"
    if "--ia" in args:
        i = args.index("--ia")
        ia = args[i + 1] if i + 1 < len(args) else ia
        del args[i:i + 2]
    if not args:
        print(__doc__)
        sys.exit(1)
    dossier = args[0]
    if len(args) > 1:
        with open(args[1], encoding="utf-8") as f:
            attendus = json.load(f)
    else:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "attendus.b64"), encoding="ascii") as f:
            attendus = json.loads(base64.b64decode(f.read()).decode("utf-8"))
    lignes, ok, absents = [], 0, 0
    for num, att in attendus["cas"].items():
        chemin = os.path.join(dossier, num + ".json")
        if not os.path.exists(chemin):
            absents += 1
            lignes.append((num, att["groupe"], "ABSENT", "aucun fichier %s.json" % num, ""))
            continue
        try:
            with open(chemin, encoding="utf-8") as f:
                spec = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            lignes.append((num, att["groupe"], "ÉCHEC", "JSON illisible (%s)" % e, ""))
            continue
        statut, detail, avert = noter(att, spec)
        ok += statut == "OK"
        lignes.append((num, att["groupe"], statut, detail, avert))
    traites = len(lignes) - absents
    largeur = max(len(l[3]) for l in lignes)
    for num, groupe, statut, detail, avert in lignes:
        print("%-7s %-12s %-7s %s%s" % (num, groupe, statut, detail, ("  [!] " + avert) if avert else ""))
    print("Score : %d réussis sur %d traités (%d absents)." % (ok, traites, absents))
    rapport = ["# Rapport de tests de la skill vidéo", "",
               "- Date : %s" % datetime.date.today().isoformat(),
               "- IA testée : %s" % ia,
               "- Version des attendus : %s" % attendus.get("version", "?"),
               "- Score : %d réussis sur %d traités (%d absents)" % (ok, traites, absents), "",
               "| Vidéo | Groupe | Résultat | Détail | Avertissement |", "| --- | --- | --- | --- | --- |"]
    for num, groupe, statut, detail, avert in lignes:
        rapport.append("| %s | %s | %s | %s | %s |" % (num, groupe, statut, detail.replace("|", "/"), avert.replace("|", "/")))
    with open(os.path.join(dossier, "rapport_tests.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(rapport) + "\n")
    print("Rapport écrit : %s" % os.path.join(dossier, "rapport_tests.md"))


if __name__ == "__main__":
    main()
