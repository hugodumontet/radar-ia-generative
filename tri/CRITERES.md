# Critères du bloc « Sorties de la semaine »

Lus par Claude chaque vendredi, au moment de trier `candidats.json` produit par `collect.py`. Ils se modifient ici, sans toucher à la tâche planifiée.

## Un modèle est retenu si

1. C'est un **nouveau modèle qui produit lui-même un contenu ou une action** (règle du radar depuis la v25.4) : texte, code, image, vidéo, son, voix, musique, 3D, transcription d'un vocal, ou action d'un agent sur un ordinateur, d'un robot ou d'un véhicule. Ou une **nouvelle version** présentée par le labo comme un modèle à part entière (ex. « Introducing GPT-6 Cyber », « Images 2.6 »).
2. Sa **première annonce officielle publique** tombe dans la semaine (du vendredi précédent au jeudi inclus). Vérifier la date : les dépôts Hugging Face sont souvent créés en privé bien avant, et certains articles parlent d'un modèle sorti plus tôt.
3. Il a une **preuve officielle** : page d'annonce du labo, ou dépôt sur le compte Hugging Face officiel du labo. Un article de presse seul ne prouve rien : il sert à repérer, puis on cherche la page officielle (souvent citée dans l'article).
4. **Labo inconnu** (absent de `labos.json` et aucune ligne avec ce fournisseur dans `data.json`) : il faut en plus qu'au moins **2 médias différents** de `sources.json` en parlent.

## Un élément est écarté s'il s'agit de

- un modèle déjà sorti (déjà chez Epoch, ou annoncé une semaine précédente) : article produit, témoignage client, mise à jour, nouveau nom commercial ;
- la seule publication des poids d'un modèle déjà annoncé ;
- une variante technique (version compressée, quantifiée, distillée de recherche), un outil de sécurité ou de filtrage (modération, « guard »), un modèle d'embedding, de reclassement (rerank), de classement ou de prévision ;
- un modèle qui ne rend qu'une étiquette, une note ou une suite de nombres, ou un modèle scientifique hors des contenus ci-dessus (protéines, molécules, matériaux, prévision météo, lecture de caractères isolés…) ;
- tout ce qui n'est pas une sortie : levée de fonds, étude, partenariat, nomination, incident.

En cas de doute, écarter et noter la raison : mieux vaut un bloc court et sûr qu'un bloc long et discutable.

## Champs à remplir dans `sorties.json`

- `nom` : nom officiel tel que le labo l'écrit, précédé du nom du labo seulement si c'est ainsi qu'Epoch nomme ses modèles (ex. « Tencent Hy4 »).
- `fournisseur` : nom du labo tel qu'Epoch l'écrit quand il existe déjà dans `data.json`.
- `date` : date de la première annonce officielle (AAAA-MM-JJ).
- `modalites` : codes du radar (T texte, C code, I image, V vidéo, A audio, D 3D, R actions : agent, robot ou véhicule, M comprend les images : gardé dans les données, plus affiché depuis la v25.4), seulement ce que l'annonce affirme.
- `lien` : page officielle (jamais un article de presse).
- `reperes` : articles de presse qui en parlent (source + lien), facultatif.
- `publication` : date de la publication du vendredi.

Ne rien inventer : un champ non confirmé par la page officielle est laissé de côté.

## Alias

Si le nom chez Epoch risque d'être différent (ex. « ChatGPT Images 2.6 » au lieu de « Images 2.6 »), ajouter les variantes dans `alias.json`. Ne jamais rapprocher deux modèles différents (« Hy4 » n'est pas « Hy4 preview »).

## Sources de repérage structurées

- **OpenRouter (catalogue)** : sa date est celle de l'ajout chez OpenRouter, pas la sortie. Un candidat OpenRouter ne compte que si l'annonce officielle du labo est trouvée et datée dans la période (sinon : ancien modèle ajouté tardivement, comme « Pixtral Large 2502 »).
- **models.dev** n'est pas trié ici : `build.py` l'ajoute directement au catalogue pour les labos de `labos.json`, à partir du 01/10/2026. Inutile de recopier ses modèles dans `sorties.json`, sauf pour ajouter le lien officiel.
