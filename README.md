# Site Start Academia

Site vitrine de Start Academia (anciennement Start Academy), organisme de formation immobilier et IA certifié Qualiopi.
Objectif unique de conversion : réserver un appel découverte.

- Production : https://start-academia.vercel.app (domaine final prévu : https://www.start-academia.fr)
- Hébergement : Vercel, projet `start-academia`
- Technique : HTML, CSS et JavaScript simples, sans framework. Les pages sont générées par les scripts Python de `outils/` (bibliothèque standard uniquement) et commitées : Vercel ne fait aucun build

## Arborescence

| Chemin | Rôle |
|---|---|
| `index.html` | Accueil (vidéo défilante, paperboard, A en 3D, outils, résultats, FAQ) |
| `formations/` | Catalogue des formations (généré depuis QualiOF, voir plus bas) |
| `formation-ia-immobilier/`, `formation-chatgpt-immobilier/`, `formation-ia-nice/` | Pages SEO (générées) |
| `financement-formation-immobilier/` | Page financement + simulateur AGEFICE / OPCO EP (générée) |
| `formation-loi-alur/`, `coaching-pour-directeur-dagence-immobiliere-dans-le-06/`, `mentions-legales/`, `404.html` | Pages secondaires (générées) |
| `styles.css` | Feuille de style unique (charte : #2F44CE, #6988EE, #B9CDFF, #FE5500) |
| `voyage.js` | Vidéo du bateau pilotée par le défilement (choix 1080 carré / 1920 / 2560 selon l'écran) |
| `simulateur.js` | Simulateur de financement. **Barèmes, taux et années dans `CONFIG` en tête de fichier**, à mettre à jour chaque année (rien n'est reconduit automatiquement) |
| `paperboard.js`, `logo3d.js`, `logo3d-geo.js`, `logo.js`, `fin.js`, `demo.js`, `mur.js` | Animations de l'accueil (`mur.js` : défilement du mur de logos) |
| `img/`, `documents/` | Images, vidéos, PDF (CGV, règlement intérieur, charte handicap, certificat Qualiopi valable jusqu'au 23/07/2029) |
| `vercel.json` | Redirections 301 de l'ancien site WordPress, redirection des autres domaines vers www.start-academia.fr, `noindex` sur *.vercel.app |
| `outils/` | Générateurs Python des pages (non déployés, voir `.vercelignore`) |
| `data/qualiof.json` | Catalogue et indicateurs récupérés de QualiOF (écrit par `outils/sync_qualiof.py`, non déployé) |
| `data/qualiof.exemple.json` | Fixture pour tester la synchro hors ligne |
| `.github/workflows/sync-qualiof.yml` | Synchro automatique avec QualiOF |

## Régénérer les pages

Depuis la racine du dépôt (ou de n'importe où) :

```bash
python3 outils/build.py
```

Le script enchaîne `pages.py` (sous-pages, en-tête et pied repris de `index.html`), `formations.py` (catalogue), `seo_pages.py`, `jsonld_pages.py` (données structurées) et `chiffres.py` (chiffres de l'accueil). Les chemins sont relatifs au dépôt. Relancer après toute modification de l'en-tête, du pied de page ou du contenu des pages.

## Synchronisation avec QualiOF

Le catalogue `/formations/` et les chiffres de l'accueil (apprenants formés, taux de recommandation) viennent de l'API publique de QualiOF, notre outil Qualiopi : `https://qualiof.vercel.app/api/public/v1/programmes` et `/indicateurs`.

**Déclencheurs** (workflow `.github/workflows/sync-qualiof.yml`) :

- QualiOF prévient le site après une modification (`repository_dispatch`, type `qualiof-sync`) ;
- chaque nuit à 3 h 40 UTC, en filet ;
- à la main : onglet Actions → sync-qualiof → Run workflow.

Le workflow de publication s’exécute uniquement sur `main`. Il contrôle les deux réponses CaliOF et compare leurs codes au dernier export versionné. Il prépare les nouveaux fichiers dans un worktree éphémère, vérifie le catalogue, les fiches, le sitemap et les compteurs, puis effectue un seul push en avance rapide si le candidat a changé. Si `main` avance, il repart de la nouvelle base, relit la source et régénère les fichiers. Trois tentatives sont prévues pour les conflits de concurrence. Vercel et la notification IndexNow continuent de suivre la publication validée.

**Sélection du catalogue** — Les programmes ayant au moins un apprenant formé restent affichés. Les catégories et ancres des fiches relèvent de `outils/qualiof_mapping.py`. Le catalogue de repli est historique. Un export absent, invalide ou inexploitable arrête la génération publique.

**Données publiques** — L’export conserve les champs nécessaires au site. Les lignes contenant un téléphone ou une adresse e-mail sont filtrées des textes pédagogiques. Une coordonnée détectée dans un autre champ exporté bloque le candidat. Les journaux indiquent les nombres et noms de champs, sans imprimer les réponses API.

**Récupération après échec** — Dans GitHub Actions → sync-qualiof, ouvrir l’exécution en échec et lire le résumé, l’étape et le diagnostic. La dernière version validée reste en ligne. Vérifier la connexion ou les champs du contrat, puis relancer après correction de la cause. Si l’export versionné manque ou est invalide, rétablir d’abord une copie de référence validée par la procédure de revue du dépôt.

**Retrait confirmé** — Après confirmation de l’exhaustivité de la réponse et du retrait, lancer le workflow sur `main` avec `retraits_confirmes` contenant exactement les codes concernés, séparés par des virgules. Le retrait d’un programme associé à une fiche existante exige un traitement préalable de la fiche et du sitemap, soumis à validation. Une comparaison en échec ou une fiche résiduelle bloque le push.

**Notifications** — GitHub Actions affiche l’échec, une annotation et le résumé de l’exécution. Les personnes concernées peuvent activer les notifications GitHub Actions dans leurs préférences, selon leur accès et leurs abonnements. Aucun destinataire ni service externe n’est configuré par cette modification.

**Tests hors ligne** — `python3 -B outils/test_sync_qualiof.py` lance les simulations et les tests Git sur un dépôt temporaire. La petite fixture `data/qualiof.exemple.json` illustre le contrat. Pour simuler un export candidat complet, partir du dernier export validé et modifier uniquement la copie. Le paramètre `--sortie` permet d’écrire le candidat hors du dépôt.

La variable d’environnement `QUALIOF_API_BASE` permet de viser une autre instance de CaliOF (défaut `https://qualiof.vercel.app`). Les modalités v1 connues sont `PRESENTIEL`, `DISTANCIEL` et `MIXTE`, observées dans l’export et la fixture. Un nouveau code exige une confirmation du contrat.

**Réglages à faire une fois** :

- GitHub : Settings → Actions → General → Workflow permissions → « Read and write permissions », sinon le workflow ne peut pas pousser.
- QualiOF : un token GitHub à accès fin, limité au dépôt `jean-guy-gif/start-academia-site`, permission Contents en lecture et écriture. QualiOF l'utilise pour appeler :

```bash
curl -X POST https://api.github.com/repos/jean-guy-gif/start-academia-site/dispatches \
  -H "Authorization: Bearer $GITHUB_TOKEN" -H "Accept: application/vnd.github+json" \
  -d '{"event_type":"qualiof-sync","client_payload":{"raison":"programme PROD-0042 modifié"}}'
```

## Déployer

Depuis la racine du dépôt :

```bash
npx vercel --prod
```

## Points d'attention

- Réglementation : loi Hoguet, RGPD, mentions DPE à respecter dans tout contenu.
- Les 17 objectifs marqués `data-a-valider` figurent dans la liste historique de `outils/formations.py`, désormais exclue de la génération.
