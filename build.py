"""Construit data.json, la base du Radar des modèles IA, à partir de plusieurs sources.

Usage :
  python3 -I build.py all_ai_models.csv notable_ai_models.csv models.json openrouter.json \
      sorties.json alias.json labos.json data.json AAAA-MM-JJ

Sources (une seule ligne par modèle, dans cet ordre de priorité) :
  1. Epoch AI, fichier complet « all_ai_models » (CC BY 4.0) : base et historique.
  2. sorties.json : annonces officielles retenues par la tâche du vendredi.
  3. models.dev (MIT) : modèles disponibles dès leur sortie, labos suivis seulement.
  OpenRouter ne crée aucune ligne : il sert seulement à savoir si un modèle est utilisable par le public.

Critère d'entrée d'un modèle Epoch, toutes années confondues :
  - il passe la sélection Domain ET Task de Hugo (DOMAINES, TACHES ci-dessous) ;
  - et il remplit au moins une de ces trois conditions :
  - il vient d'un labo suivi (labos.json) ;
  - il est utilisable par le public (présent sur models.dev ou OpenRouter) ;
  - Epoch le classe « notable ».
Sont exclues les versions retravaillées par un autre labo à partir d'un modèle existant
(champ « Base model » d'Epoch), sauf si Epoch les classe notables.

Pays et fournisseur : la première valeur est le fournisseur principal ; le radar ne filtre que sur elle.
Format d'une ligne : [nom, fournisseurs, date, pays, modalités, accès, frontier, paramètres,
calcul, lien, source] avec source = "e" (Epoch), "o" (annonce officielle), "m" (models.dev).
"""
import csv, json, math, re, sys

csv.field_size_limit(10**9)
if len(sys.argv) != 10:
    # Ancien appel (avant la v23 : build.py notable.csv frontier.csv data.json D) : on ne touche à rien.
    sys.exit("build.py attend 9 arguments depuis la v23 : data.json n'a pas été modifié. "
             "Les consignes de la tâche du vendredi sont à mettre à jour (doc claude/consignes-tache-vendredi.md du projet).")
(all_p, notable_p, md_p, or_p, sorties_p, alias_p, labos_p, out, updated) = sys.argv[1:10]

# Sélection de Hugo dans le fichier complet d'Epoch (v23.1) : un modèle entre si AU MOINS un de ses
# domaines ET AU MOINS une de ses tâches sont dans ces listes. Un champ encore vide chez Epoch ne l'écarte pas.
DOMAINES = {"audio", "cybersecurity", "image generation", "language", "multimodal", "other", "recommendation",
            "robotics", "search", "speech", "video", "vision",
            # v25.4 : domaines où Epoch range aussi des modèles qui produisent (preuves, véhicules autonomes).
            "mathematics", "driving"}
TACHES = {t.lower() for t in [
    "Action recognition", "Agentic tasks", "Agentic workflows", "Audio classification", "Audio generation",
    "Audio question answering", "Checkers", "Click-through rate prediction", "Cloud monitoring / analysis",
    "Code autocompletion", "Code edit prediction", "Code generation", "Coding", "Constrained text output",
    "Crop Mapping / Segmentation", "Data analytics", "Digit recognition", "Document classification",
    "Document representation", "Financial management", "Image captioning", "Image classification",
    "Image clustering", "Image completion", "Image editing", "Image embedding", "Image generation",
    "Image representation", "Image segmentation", "Image super-resolution", "Image Understanding",
    "Image-to-image", "Image-to-video", "Instruction interpretation", "Language generation", "Language modeling",
    "Language modeling/generation", "Language Structure Modeling", "Multi-class classification",
    "Multimodal understanding", "Music generation", "Neural architecture Search - NAS",
    "Neural architecture search for computer vision", "Numerical simulation", "Part-of-speech tagging",
    "Proof generation", "Proof verification", "Proof writing", "Quantitative reasoning", "Reasoning",
    "Robotic manipulation", "Search", "Semantic embedding", "Semantic search", "Semantic segmentation",
    "Software vulnerability discovery and exploitation", "Speech", "Speech completion",
    "Speech recognition (ASR)", "Speech synthesis", "Speech-to-speech", "Speech-to-text", "System control",
    "Table tasks", "Text autocompletion", "Text classification", "Text summarization", "Text-to-image",
    "Text-to-speech (TTS)", "Text-to-video", "Tool use", "Transcription", "Translation", "Video",
    "Video classification", "Video compression", "Video description", "Video editing", "Video generation",
    "Video understanding", "Video-to-image", "Video-to-video", "Virus-host association prediction",
    "Voice identification", "Word sense disambiguation", "Zero-shot image classification",
    # Ajoutées à la demande de Hugo (27/11/2026) : tâches génératives absentes de sa première liste.
    "Chat", "Question answering", "Visual question answering", "Character recognition (OCR)",
    "Retrieval-augmented generation"]}
# v25.4 : tâches ajoutées à la sélection avec la règle « un contenu ou une action ».
TACHES |= {t.lower() for t in ["Automated theorem proving", "Mathematical reasoning", "Geometry", "Self-driving car"]}

def valeurs(s):
    return [x.strip().lower() for x in (s or "").split(",") if x.strip()]

# Règle du radar (v25.4, choix de Hugo) : un modèle entre s'il PRODUIT LUI-MÊME
#  - un contenu : texte, code, image, vidéo, son, voix, musique ou 3D (la transcription d'un vocal compte) ;
#  - ou une action : clic ou commande sur un ordinateur (agents), mouvement d'un robot ou d'un véhicule.
# Restent dehors les modèles qui ne rendent qu'une étiquette, une note, une suite de nombres (embeddings)
# ou un passage surligné. Parmi ses tâches Epoch, au moins une doit figurer ici. Un grand modèle qui sait
# aussi classer des images reste. Les étiquettes d'Epoch ne suffisent pas toujours : voir EXCLUS et AJOUTS.
TACHES_GEN = {t.lower() for t in [
    # Contenus
    "Audio generation", "Audio question answering", "Chat", "Code autocompletion", "Code edit prediction",
    "Code generation", "Coding", "Constrained text output", "Image captioning", "Image completion", "Image editing",
    "Image generation", "Image super-resolution", "Image-to-image", "Image-to-video", "Language generation",
    "Language modeling", "Language modeling/generation", "Music generation", "Proof generation", "Proof writing",
    "Automated theorem proving", "Mathematical reasoning", "Geometry", "Quantitative reasoning", "Reasoning",
    "Question answering", "Visual question answering", "Retrieval-augmented generation", "Speech",
    "Speech completion", "Speech synthesis", "Speech-to-speech", "Text autocompletion", "Text summarization",
    "Text-to-image", "Text-to-speech (TTS)", "Text-to-video", "Translation", "Video", "Video description",
    "Video editing", "Video generation", "Video-to-image", "Video-to-video",
    # Transcription d'un vocal en texte. L'OCR seule n'y est pas : chez Epoch elle couvre surtout des lecteurs
    # de caractères isolés (1955-2012), qui donnent une étiquette ; les OCR récents passent par d'autres tâches.
    "Speech recognition (ASR)", "Speech-to-text", "Transcription",
    # Actions
    "Agentic tasks", "Agentic workflows", "Instruction interpretation", "Tool use", "System control",
    "Robotic manipulation", "Self-driving car"]}
# Modèles qui ne produisent rien malgré une tâche retenue (étiquettes Epoch trompeuses) : nom -> raison.
EXCLUS = {}
for raison, noms in {
    "surligne la réponse dans un texte, sans l'écrire": ["The Attentive Reader", "BIDAF", "Mnemonic Reader",
        "PhraseCond", "Reading Twice for NLU", "S-Norm", "DCN+", "MemoReader", "DensePhrases", "Fusion in Encoder",
        "Neuro-Symbolic Concept Learner", "Differentiable neural computer"],
    "encodeur : comprend ou étiquette le texte, n'en produit pas": ["BERT-Large", "DistilBERT", "Megatron-BERT",
        "RoBERTa Large", "XLM-RoBERTa", "XLMR-XXL", "ALBERT", "ALBERT-xxlarge", "ELECTRA", "DeBERTa", "LUKE", "MT-DNN",
        "ELMo", "Transformer ELMo", "Vega v2", "XY-LENTXL", "gte-modernbert", "ONE-PEACE",
        "Deep Multitask NLP Network", "Named Entity Recognition model"],
    "représentation des mots ou des sons, sans transcription ni contenu": ["Paragraph Vector",
        "Character-enriched word2vec", "Hopfield Networks (2020)", "HuBERT", "data2vec (speech)", "W2v-BERT",
        "OmniVec", "Masked Autoencoders ViT-H"],
    "relie images et textes (CLIP) : rend des nombres, pas un contenu": ["CLIP (ViT L/14@336px)", "CLIP (ResNet-50)",
        "MobileCLIP-B (LT)"],
    "reconnaît une voix ou un son sans transcrire": ["LTE speaker verification system",
        "Speaker-independent vowel classification"],
    "méthode d'apprentissage ou estimation, pas un modèle qui agit": ["AlphaX-1", "Heuristic Reinforcement Learning", "Q-learning",
        "Deep Deterministic Policy Gradients", "Zero-shot Monocular Scene Flow (ZeroMSF)"],
    "embeddings ou reclassement : rend des nombres, pas un contenu": ["text-embedding-ada-002",
        "text-embedding-3-large", "text-embedding-3-small", "Cohere Embed", "Cohere Embed 4", "Codestral Embed",
        "Contriever", "Rerank 3.5"],
}.items():
    EXCLUS |= {n: raison for n in noms}
# Garde-fou pour les futurs modèles (Epoch et models.dev) : embeddings, reclassement, filtres de modération.
NOM_EXCLU = re.compile(r"(^|[\s(-])embed(\b|-)|embedding-|rerank|\bguard\b|moderation|safety-classifier", re.I)
# Modèles qui produisent bien un contenu ou une action, mais rangés par Epoch hors de la sélection
# (domaine Games ou 3D modeling, tâche vide ou trop vague). Ils doivent quand même passer la portée.
AJOUTS = {"TrOCR", "SIMA 2", "Stable Point Aware 3D (SPAR3D)", "ProlificDreamer", "CICERO", "GameNGen", "Diamond"}
assert TACHES_GEN <= TACHES

def selection_epoch(r):
    # Un champ vide ne compte pas contre le modèle : Epoch remplit Domain et Task en retard
    # (GPT-5.2, o3-pro, sorties fraîches). Un champ rempli doit, lui, être dans la sélection.
    nom = r.get("Model") or ""
    if nom in EXCLUS or NOM_EXCLU.search(nom):
        return False
    if nom in AJOUTS:
        return True
    d, t = valeurs(r.get("Domain")), valeurs(r.get("Task"))
    return ((not d or any(x in DOMAINES for x in d))
            and (not t or any(x in TACHES_GEN for x in t)))
C = {"United States of America":"US","China":"CN","France":"FR","United Kingdom":"GB","South Korea":"KR","Canada":"CA","Germany":"DE","Australia":"AU","Hong Kong":"HK","Israel":"IL","Singapore":"SG","Japan":"JP","Switzerland":"CH","Finland":"FI","United Arab Emirates":"AE","India":"IN","Austria":"AT","Belgium":"BE","Netherlands":"NL","Saudi Arabia":"SA","Taiwan":"TW","Norway":"NO","Russia":"RU","Spain":"ES","Sweden":"SE","Italy":"IT","Brazil":"BR","Denmark":"DK","Poland":"PL","Ireland":"IE","Vietnam":"VN","Turkey":"TR","Indonesia":"ID","Czech Republic":"CZ","Portugal":"PT"}
A = {"API access":"api","Hosted access (no API)":"hosted","Limited access":"limited","Open weights (unrestricted)":"open","Open weights (restricted use)":"open-r","Open weights (non-commercial)":"open-nc","Unreleased":"unrel"}
# Variantes de models.dev qui doublonnent un modèle déjà listé (alias « latest », instantanés datés).
VARIANTE = re.compile(r"\(latest\)|-latest$|\b(19|20)\d{2}(\d{2})?\b$|\b\d{2}\.\d{2}\b|\b\d{4}$|\b\d{2}-\d{2}$|\(\d{4}-\d{2}-\d{2}\)"
                      r"|highspeed|ultraspeed|\(fast\)|custom tools", re.I)
# models.dev seulement : filtres de modération et de classement de résultats, hors sélection de Hugo.
NON_GEN = re.compile(r"rerank|guard|safety|moderation|embed", re.I)
# models.dev ne sert qu'à la fraîcheur : il n'ajoute que les sorties à partir de cette date.
# L'historique reste celui d'Epoch (sinon doublons d'écriture : « Claude Sonnet 3.7 » / « Claude 3.7 Sonnet »).
MD_DEPUIS = "2026-10-01"

def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())

def load_csv(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def load_json(p, defaut):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        print(f"Attention : {p} illisible, source ignorée")
        return defaut

def mod(r):
    d, t, s = r.get("Domain") or "", r.get("Task") or "", ""
    # v25.4 : R = agit (robot, véhicule, ordinateur), D = 3D. Un robot n'est « Texte » que si une tâche le dit.
    nom = r.get("Model") or ""
    robot = bool(re.search(r"robotic manipulation|self-driving", t, re.I))
    agit = robot or bool(re.search(r"system control", t, re.I)) or nom == "SIMA 2"
    texte = re.search(r"language|chat|question answering|translation|summar|theorem|mathematical reasoning|"
                      r"geometry|proof", t, re.I)
    # Légende, description ou transcription : du texte, sauf si le modèle produit déjà autre chose (une image…).
    texte_seul = re.search(r"captioning|video description|speech recognition|speech-to-text|transcription", t, re.I)
    if texte or ("Language" in d and not robot) or nom in ("CICERO", "TrOCR"): s += "T"
    if re.search(r"code|coding", t, re.I): s += "C"
    if "Image generation" in d or re.search(r"image generation|text-to-image|image-to-image|image editing|image completion|super-resolution", t, re.I): s += "I"
    if re.search(r"video generation|text-to-video|image-to-video|video-to-video", t, re.I): s += "V"
    if re.search(r"Audio|Speech", d) and re.search(r"generation|synthesis|tts|text-to-speech", t, re.I): s += "A"
    if re.search(r"Vision|Multimodal", d): s += "M"
    if re.search(r"\b3d\b", t, re.I) and not agit or nom.startswith("Genie "): s += "D"
    if agit: s += "R"
    if texte_seul and "T" not in s and not re.search(r"[CIVAR]", s): s = "T" + s
    return s or "T"

def num(v):
    try:
        x = float(v)
        return 0 if not math.isfinite(x) or x == 0 else float(f"{x:.2g}")
    except (TypeError, ValueError):
        return 0

def premier(s):
    return (s or "").split(",")[0].strip()

# ---------- Données d'appui ----------
labos = load_json(labos_p, {"labos": []})["labos"]
LAB_EPOCH = {n: l for l in labos for n in l["epoch"]}
LAB_NOM = {norm(l["nom"]): l for l in labos} | {norm(n): l for l in labos for n in l["epoch"]}
def labo_prefixe(id_, cle):
    p = id_.split("/")[0].lstrip("~")
    return next((l for l in labos if p in l[cle]), None)

alias = load_json(alias_p, {"alias": {}}).get("alias", {})

md_raw = load_json(md_p, {})
md = [v for v in (md_raw.values() if isinstance(md_raw, dict) else md_raw) if isinstance(v, dict) and v.get("name")]
orr = load_json(or_p, {"data": []}).get("data", [])

def cles(nom, four=""):
    """Toutes les écritures possibles d'un nom, pour retrouver un modèle d'une source à l'autre."""
    n = norm(nom)
    out = {n, norm(re.sub(r"\([^)]*\)", "", nom))}
    # « Preview » n'est pas retiré : chez Epoch, la préversion et la version finale sont deux sorties.
    out |= {re.sub(r"(instruct|it|chat)+$", "", x) for x in list(out)}
    f = norm((four or "").split()[0]) if four else ""
    if f:
        out |= {x[len(f):] for x in list(out) if x.startswith(f) and len(x) > len(f)}
    for a in alias.get(nom, []):
        out.add(norm(a))
    out.discard("")
    return out

PUBLIC = set()
for m in md:
    PUBLIC |= cles(m["name"])
for m in orr:
    nom = m.get("name", "").split(": ", 1)[-1]
    PUBLIC |= cles(nom)

# ---------- 1. Epoch ----------
recs = load_csv(all_p)
notables = {r["Model"] for r in load_csv(notable_p)}
org_de = {r["Model"]: premier(r.get("Organization")) for r in recs}
EPOCH_CLES = set()  # tout ce qu'Epoch connaît, même hors radar : une autre source ne le rajoute pas
for r in recs:
    EPOCH_CLES |= cles(r["Model"], premier(r.get("Organization")))

rows, vus = [], set()
compte = {"labo": 0, "public": 0, "notable": 0, "derive": 0}
for r in recs:
    date = (r.get("Publication date") or "")[:10]
    org1 = premier(r.get("Organization"))
    if not date or not selection_epoch(r):
        continue
    notable = r["Model"] in notables or bool((r.get("Notability criteria") or "").strip())
    labo = org1 in LAB_EPOCH
    public = bool(cles(r["Model"], org1) & PUBLIC)
    if not (labo or public or notable):
        continue
    base = (r.get("Base model") or "").strip()
    if base and not notable and org_de.get(base) and org_de[base] != org1:
        compte["derive"] += 1
        continue
    compte["notable" if notable else "labo" if labo else "public"] += 1
    cty = []
    for c in (r.get("Country (of organization)") or "").split(","):
        c = C.get(c.strip(), c.strip())
        if c and c not in cty:
            cty.append(c)
    if not cty and labo:
        cty = [LAB_EPOCH[org1]["pays"]]
    p = num(r.get("Parameters"))
    m = re.search(r'https?://[^\s,;"<>]+', r.get("Link") or "")
    link = re.sub(r'[).,;]+$', '', m.group(0)) if m else ""
    rows.append([r["Model"], r.get("Organization") or "", date, ",".join(cty), mod(r),
                 A.get(r.get("Model accessibility") or "", "?"), 1 if r.get("Frontier model") == "True" else 0,
                 int(p) if p else 0, num(r.get("Training compute (FLOP)")), link, "e"])
    vus |= cles(r["Model"], org1)
n_epoch = len(rows)

# Accès connu par models.dev (utile pour les lignes qui ne viennent pas d'Epoch).
ACCES_MD = {}
for m in md:
    for k in cles(m["name"]):
        ACCES_MD.setdefault(k, "open" if m.get("open_weights") else "api")

def mods_md(m):
    mo = m.get("modalities") or {}
    out_, in_ = mo.get("output") or [], mo.get("input") or []
    s = ""
    if "text" in out_: s += "T"
    if re.search(r"code|coder|codestral|devstral", m["name"] + " " + (m.get("family") or ""), re.I): s += "C"
    if "image" in out_: s += "I"
    if "video" in out_: s += "V"
    if "audio" in out_: s += "A"
    if "image" in in_ and "T" in s: s += "M"
    return s or "T"

# ---------- 2. Annonces officielles retenues le vendredi ----------
n_off = 0
for s in load_json(sorties_p, {"sorties": []}).get("sorties", []):
    k = cles(s["nom"], s.get("fournisseur", ""))
    if k & (vus | EPOCH_CLES) or not s.get("date"):
        continue
    lab = LAB_NOM.get(norm(s.get("fournisseur"))) or LAB_NOM.get(norm(premier(s.get("fournisseur"))))
    acc = next((ACCES_MD[x] for x in k if x in ACCES_MD), "?")
    rows.append([s["nom"], s.get("fournisseur", ""), s["date"], lab["pays"] if lab else "",
                 s.get("modalites") or "T", acc, 0, 0, 0, s.get("lien", ""), "o"])
    vus |= k
    n_off += 1

# ---------- 3. models.dev (labos suivis seulement) ----------
def lien_md(m, lab):
    """Lien d'un modèle models.dev (v24), du plus précis au plus général :
    annonce officielle, puis page des poids sur Hugging Face si elle porte bien
    le nom du modèle, puis page officielle des modèles du labo (labos.json)."""
    for l in m.get("links") or []:
        u = (l or {}).get("url", "")
        if (l.get("type") == "announcement") and u.startswith("https://"):
            return u
    n = norm(m["name"])
    for w in m.get("weights") or []:
        u = (w or {}).get("url", "")
        if u.startswith("https://huggingface.co/") and n and n in norm(u.rstrip("/").rsplit("/", 1)[-1]):
            return u
    return lab.get("page", "")

n_md = 0
for m in sorted(md, key=lambda x: x.get("release_date") or ""):
    lab = labo_prefixe(m.get("id", ""), "md")
    date = (m.get("release_date") or "")
    if (not lab or len(date) < 10 or date < MD_DEPUIS or NON_GEN.search(m["name"])
            or VARIANTE.search(m["name"]) or VARIANTE.search(m.get("id", ""))):
        continue
    k = cles(m["name"], lab["nom"])
    if k & (vus | EPOCH_CLES):
        continue
    rows.append([m["name"], lab["nom"], date[:10], lab["pays"], mods_md(m),
                 "open" if m.get("open_weights") else "api", 0, 0, 0, lien_md(m, lab), "m"])
    vus |= k
    n_md += 1

rows.sort(key=lambda x: x[2], reverse=True)
json.dump({"updated": updated,
           "source": "Epoch AI — AI Models (CC BY 4.0) ; annonces officielles des labos ; models.dev (MIT)",
           "rows": rows},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(rows)} modèles écrits dans {out} : {n_epoch} Epoch "
      f"(notables {compte['notable']}, labos suivis {compte['labo']}, utilisables par le public {compte['public']}, "
      f"{compte['derive']} dérivés écartés), {n_off} annonces officielles, {n_md} models.dev")
