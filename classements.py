"""Classements par usage du Radar des modèles IA.

Lit le jeu de données officiel d'Arena (LMArena) sur Hugging Face
(lmarena-ai/leaderboard-dataset, licence CC BY 4.0) via l'API JSON de
Hugging Face, sans dépendance externe, et écrit classements.json.

Usage : python3 -I classements.py classements.json

Règles :
- seule la publication Arena la plus récente de chaque usage est gardée ;
- un modèle doit avoir au moins MIN_VOTES votes (sinon le classement est du bruit) ;
- un seul modèle par labo : son meilleur (les réglages High, Max… et les autres versions sont écartés) ;
- 6 catégories, 1 à 3 classements chacune, top 3 par classement (voir USAGES).
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

DATASET = "lmarena-ai/leaderboard-dataset"
API = "https://datasets-server.huggingface.co/filter"
MIN_VOTES = 1000
TOP = 3   # top 3 par classement

# v25.2 : 6 catégories (ce que l'on veut faire), chacune avec 1 à 3 classements Arena, top 3 chacun.
# Seuls les classements présents dans les données publiques d'Arena (CC BY 4.0) sont possibles :
# image-to-webdev n'y est pas (site arena.ai seulement, dont les conditions interdisent la collecte automatique).
# La liste reste plate (« usages ») pour que prix.py et la tâche du jeudi la lisent comme avant.
USAGES = [
    {"id": "texte", "groupe": "texte", "label": "Texte", "config": "text", "categorie": "overall",
     "description": "Rédiger, reformuler, répondre à des questions : tous usages confondus."},
    {"id": "images", "groupe": "images", "label": "Créer une image", "config": "text_to_image", "categorie": "overall",
     "description": "Créer une image à partir d'un texte : visuels, produits, illustrations."},
    {"id": "retouche", "groupe": "images", "label": "Retouche d'image", "config": "image_edit", "categorie": "overall",
     "description": "Modifier une image existante à partir d'une consigne."},
    {"id": "video", "groupe": "video", "label": "Depuis un texte", "config": "text_to_video", "categorie": "overall",
     "description": "Créer une courte vidéo à partir d'un texte."},
    {"id": "animer", "groupe": "video", "label": "Animer une image", "config": "image_to_video", "categorie": "overall",
     "description": "Transformer une image fixe en vidéo."},
    {"id": "montage", "groupe": "video", "label": "Montage vidéo", "config": "video_edit", "categorie": "overall",
     "description": "Modifier une vidéo existante à partir d'une consigne."},
    {"id": "sites", "groupe": "code", "label": "Code", "config": "webdev", "categorie": "overall",
     "description": "Créer un site ou une appli web complète à partir d'une demande."},
    {"id": "documents", "groupe": "documents", "label": "Documents", "config": "document", "categorie": "overall",
     "description": "Analyser, résumer un document ou y chercher une information."},
    {"id": "recherche", "groupe": "recherche", "label": "Recherche", "config": "search", "categorie": "overall",
     "description": "Chercher sur internet et faire de la veille, avec des sources."},
]

REGLAGES = r"\s*\((?:high|max|xhigh|medium|low|minimal|search|thinking|\d{3,4}p)\)\s*$"


# Noms qu'Arena écrit autrement que le labo (à compléter au besoin).
NOMS = {"gemini-omni-flash": "Gemini Omni Flash", "kling-4.0-20261103": "Kling 4.0"}


def nom_de_base(nom):
    base = re.sub(REGLAGES, "", nom, flags=re.I).strip()
    return NOMS.get(base, base)


def lire(config, where, offset):
    q = urllib.parse.urlencode({
        "dataset": DATASET, "config": config, "split": "latest",
        "where": where, "orderby": '"rating" DESC', "offset": offset, "length": 100,
    })
    return appel(f"{API}?{q}")


def appel(url):
    # Le service de Hugging Face renvoie parfois des erreurs passagères (504) : on réessaie.
    for essai in range(5):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return json.load(r)
        except Exception:
            if essai == 4:
                raise
            time.sleep(10 * (essai + 1))


def classement(u):
    n = TOP
    # Date de la publication Arena la plus récente pour cet usage (1 ligne suffit).
    where = f"\"category\"='{u['categorie']}'"
    q = urllib.parse.urlencode({"dataset": DATASET, "config": u["config"], "split": "latest", "where": where,
                                "orderby": '"leaderboard_publish_date" DESC', "offset": 0, "length": 1})
    date = appel(f"{API}?{q}")["rows"][0]["row"]["leaderboard_publish_date"]
    where += f" AND \"leaderboard_publish_date\"='{date}'"
    # Nombre de modèles classés ce jour-là dans cette catégorie (tous, même sous le seuil de votes).
    nb_modeles = lire(u["config"], where, 0).get("num_rows_total", 0)
    where += f" AND \"vote_count\">={MIN_VOTES}"
    # Les lignes arrivent triées par score : on s'arrête dès que le top est complet.
    lignes, offset = [], 0
    while True:
        page = lire(u["config"], where, offset)
        lignes += [x["row"] for x in page["rows"]]
        offset += 100
        if len({x["organization"] for x in lignes}) >= n or offset >= page.get("num_rows_total", 0) or offset >= 1000:
            break
    vus, top = set(), []
    for x in sorted(lignes, key=lambda x: -x["rating"]):
        if x["leaderboard_publish_date"] != date or (x["vote_count"] or 0) < MIN_VOTES:
            continue
        # v25.2 : un seul modèle par labo (son meilleur), pour voir le marché et pas 4 versions d'une même famille.
        base = nom_de_base(x["model_name"])
        if x["organization"] in vus:
            continue
        vus.add(x["organization"])
        top.append({
            "rang": len(top) + 1,
            "nom": base,
            "reglage": x["model_name"] if x["model_name"] != base else "",
            "labo": x["organization"],
            "score": round(x["rating"]),
            "marge": round((x["rating_upper"] - x["rating_lower"]) / 2),
            "votes": int(x["vote_count"]),
            "licence": x["license"],
        })
        if len(top) == n:
            break
    return date, nb_modeles, top


def main(sortie):
    res = {
        "maj": time.strftime("%Y-%m-%d"),
        "source": {"nom": "Arena (LMArena)", "licence": "CC BY 4.0",
                   "lien": f"https://huggingface.co/datasets/{DATASET}",
                   "min_votes": MIN_VOTES},
        "usages": [],
    }
    for u in USAGES:
        date, nb, top = classement(u)
        res["usages"].append({k: u[k] for k in ("id", "groupe", "label", "description")}
                             | {"date_arena": date, "nb_modeles": nb, "modeles": top})
        print(u["label"], date, f"({nb} modèles)", "·", ", ".join(m["nom"] for m in top))
    # Un classement avec moins de 3 modèles est retiré (Arena trop peu fourni), sauf s'il est seul dans sa catégorie.
    seuls = {g for g in {u["groupe"] for u in res["usages"]} if sum(u["groupe"] == g for u in res["usages"]) == 1}
    vides = [u["label"] for u in res["usages"] if len(u["modeles"]) < 3 and u["groupe"] not in seuls]
    if vides:
        print("Classements retirés (moins de 3 modèles) :", ", ".join(vides))
    res["usages"] = [u for u in res["usages"] if len(u["modeles"]) >= 3 or u["groupe"] in seuls]
    if any(len(u["modeles"]) < 3 for u in res["usages"]):
        raise SystemExit("Moins de 3 modèles pour une catégorie : fichier non écrit.")
    with open(sortie, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
