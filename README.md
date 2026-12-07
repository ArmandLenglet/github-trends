# ⭐ GitHub Trends

Petit dashboard web (Flask) qui interroge l'API de recherche GitHub **toutes les 3 heures** et affiche dans un tableau :

- 🆕 les **nouveaux repos** (créés dans les dernières 24 h)
- 🏆 les repos **« full étoiles »** (plus de 50 000 ⭐)

Filtre, tri par colonne, bouton de rafraîchissement manuel, export CSV et Markdown. Les données sont stockées dans SQLite.

## Démarrage rapide

```bash
git clone https://github.com/ArmandLenglet/github-trends.git
cd github-trends
docker compose up -d --build
```

Puis ouvrir <http://localhost:8120>.

## Configuration (variables d'environnement)

| Variable | Défaut | Rôle |
|---|---|---|
| `INTERVAL_HOURS` | `3` | fréquence de collecte |
| `NEW_WINDOW_HOURS` | `24` | fenêtre « nouveau repo » |
| `NB_RESULTS` | `50` | repos par catégorie (max 100) |
| `MIN_STARS_TOP` | `50000` | seuil « full étoiles » |
| `GITHUB_TOKEN` | *(vide)* | optionnel, relève la limite de l'API (10 → 30 req/min) |
| `DATA_DIR` | `/data` | dossier de la base SQLite |

## Routes

- `/` : interface web
- `/api/repos` : données en JSON
- `/api/refresh` (POST) : lance une collecte
- `/export.csv` et `/export.md` : exports

## Sécurité

L'interface n'a pas d'authentification. Si vous l'exposez sur Internet, placez-la derrière un reverse proxy avec authentification.

## Licence

MIT
