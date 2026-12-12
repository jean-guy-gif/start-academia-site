# Instructions du dépôt Start Academia

## CaliOF est la source unique de vérité

CaliOF fait autorité pour les données administratives, pédagogiques et statistiques du site. La synchronisation doit restituer les données de l’organisme de formation. Le dépôt utilise notamment le nom `qualiof` dans les chemins et les identifiants techniques existants.

### Données protégées

- Catalogue, programmes, durées, tarifs, objectifs pédagogiques et prérequis.
- Modalités d’inscription, d’accès, de déroulement, modalités pédagogiques et d’évaluation.
- Nombre d’apprenants, résultats, indicateurs de satisfaction et autres informations administratives issues de CaliOF.

### Règles de restitution

- Ne jamais modifier les données de CaliOF pour atteindre un objectif SEO ou commercial.
- Ne jamais remplacer une donnée dynamique par une valeur statique, ou écraser une donnée CaliOF avec une information éditoriale.
- Ne jamais inventer une donnée protégée, déduire une valeur absente, ni annoncer une modalité dont la disponibilité n’est pas confirmée par CaliOF. En l’absence de donnée confirmée, omettre l’affirmation et signaler l’information manquante.
- Ne jamais contourner ou dégrader la synchronisation. Appliquer les mêmes règles à tous les supports concernés, y compris au catalogue, aux fiches, aux FAQ, aux métadonnées et au JSON-LD.
- En cas d’écart, faire prévaloir CaliOF et identifier le point où la restitution diverge, notamment le générateur, le gabarit, un texte statique, les données structurées ou la logique de synchronisation. Soumettre le diagnostic et la correction à validation avant de modifier la restitution publique. Corriger le site à la source sans modifier CaliOF.
- Les titres, métadonnées, introductions, arguments commerciaux vérifiables, guides, liens internes, appels à l’action, présentations d’outils et de méthodes et améliorations de l’expérience utilisateur peuvent évoluer tant qu’ils respectent les données CaliOF.

## Dates de modification du sitemap

`sitemap.xml` contient les URL autorisées et leurs dates historiques. L'outil compare le HTML final,
après `chiffres.py`, à un commit Git explicite de production. Une mise à jour significative concerne
le contenu utile, les offres et tarifs affichés, les FAQ, le JSON-LD, une destination de CTA ou des
paramètres fonctionnels. Une modification de CSS, de décoration saisonnière ou de compteur global
accessoire ne suffit pas. Le total d'apprenants compte sur Résultats et dans le bloc Résultats de
l'accueil. Les effectifs propres à un parcours comptent sur sa carte ou sa fiche.

Pour une édition manuelle, actualiser la branche depuis `main`, effectuer le build si nécessaire,
puis exécuter `python3 -B outils/sitemap_lastmod.py --base <SHA-main> --date AAAA-MM-JJ --prepare`.
Fournir la date réelle de préparation en Europe/Paris. Vérifier la liste de pages signalées et
intégrer le sitemap dans le même candidat. Ajouter un trailer `Lastmod-Date: AAAA-MM-JJ` au dernier
commit significatif du candidat (le contrôle lit ce trailer dans le commit en tête). Avant publication,
relancer `python3 -B outils/sitemap_lastmod.py --base <SHA-main> --check --publication` sur le candidat.
Sans changement significatif, les dates historiques et les dates absentes restent telles quelles.
Si une publication significative est différée à un autre jour à Paris, préparer et faire valider
un nouveau candidat avec la date correcte. La vérification ne réécrit jamais une date.

Toute nouvelle URL ou suppression doit faire l'objet d'une décision éditoriale explicite dans le
sitemap. Une nouvelle entrée doit correspondre à un HTML indexable et canonique. Pour un retrait,
supprimer la page de publication ou ajuster sa canonical ou son indexabilité selon la décision
validée. Une fiche QualiOF doit également satisfaire le contrôle de concordance existant. Les
générateurs n'inscrivent plus de nouvelles URL automatiquement.

QualiOF fournit la date de préparation explicitement au début du job, en heure de Paris. Son
script réutilise cette date lors des tentatives, après validation de l'export et des approbations.
Il compare l'intégralité des sorties finales, contrôle le candidat avant le push et reprend
depuis la nouvelle référence si main a avancé. Une publication après minuit à Paris est bloquée
si une nouvelle date doit être appliquée. L'export, le HTML et le sitemap restent dans un seul commit.

Le vérificateur officiel contrôle également les dates sans les réécrire. Sans `--base`, il compare
le worktree généré avec son `HEAD`, qui reste le commit récupéré depuis `main` pendant la génération.
Une modification significative exige `--date-preparation AAAA-MM-JJ` avec le jour civil courant
à Paris. Le lanceur officiel fournit cette date et la revérifie avant le push. Un lanceur historique
sans date peut publier uniquement si le contenu significatif et les dates sont inchangés.

Pour un candidat déjà commité, lancer le vérificateur depuis un worktree propre avec
`--base <SHA-de-publication>`. La date d'un changement significatif est lue dans le trailer
`Lastmod-Date` du candidat. Pour vérifier le rattrapage historique initial, ajouter
`--autoriser-rattrapage-20261208` avec sa base attestée.

Le workflow de pull request est en lecture seule. Pour en faire un verrou GitHub, rendre la
vérification « Vérifier les dates du candidat » obligatoire et la branche à jour avant intégration.
Un fast-forward direct doit exécuter le même contrôle juste avant publication. Aucun webhook,
droit d'écriture supplémentaire ou changement d'IndexNow n'est requis.

### Rattrapage ponctuel du 8 décembre 2026

Le premier candidat contient un commit de sitemap séparé. Il corrige les dates de six pages
après rejeu des quatre publications QualiOF attestées sur Vercel. Le contrôle de pull request
autorise cette correction seulement sur la base historique `2466ad7`, pour les mêmes URL dans
le même ordre et sans différence de contenu significatif. Il recalcule et compare toutes les dates.
L'option `--autoriser-rattrapage-20261208` n'accorde aucune dérogation sur les bases suivantes.
Utiliser cette option également pour le contrôle local de ce premier candidat avant son intégration.

Avant de rendre le job obligatoire sur GitHub, vérifier l'identité utilisée pour les pushes QualiOF.
Le workflow actuel publie en avance rapide avec le jeton du dépôt, hors pull request. Un contrôle de
pull request requis pour tous les pushes le bloquerait. Configurer d'abord une identité de publication
autorisée à passer cette règle, ou adapter le workflow à des pull requests contrôlées dans un lot
séparé. Le vérificateur de publication QualiOF reste obligatoire dans les deux cas.

## Notifications IndexNow

Le workflow `indexnow.yml` rapproche le dernier SHA public traité et le SHA servi par
`/__indexnow-version.txt` sur le domaine canonique. Vercel réécrit cette URL vers la fonction
`api/indexnow-version.mjs`, qui lit uniquement `VERCEL_GIT_COMMIT_SHA` de son propre déploiement.
Le répertoire statique `indexnow-public` exclut tout marqueur concurrent, la source de la fonction,
le script de build et les données privées. Vérifier les réponses successives en prévisualisation.
Le marqueur renvoie le SHA exact en texte brut sans cache et avec `X-Robots-Tag: noindex, nofollow`.
Le rapprochement vérifie aussi l’écho d’un identifiant aléatoire différent par requête.
L’absence de preuve de fraîcheur interdit l’envoi. Le marqueur ne fait pas partie du sitemap.

Le workflow est livré en mode `simulation`. Il se déclenche sur les pushes sur `main`, toutes les
heures à la minute 23 et manuellement pour rapprocher les changements. Initialiser la simulation
avec le champ manuel `initialiser` et le SHA exact du premier déploiement public contrôlé.
La référence initiale reste distincte du dernier SHA traité. Pour activer plus tard l’envoi,
utiliser cette même référence initiale et conserver le journal de simulation jusqu’à l’initialisation
de la production. Le workflow authentifie le journal de simulation et recalcule les changements
encore visibles depuis sa référence initiale jusqu’au SHA public courant. Il ne transfère aucun
statut simulé dans le journal de production.
Une tentative ordinaire sans journal valide échoue. La disparition ou l’expiration d’un journal
demande une analyse des notifications en attente avant toute initialisation explicite.

Le journal et l’intention sont des artefacts Actions propres à chaque mode. Le journal est remplacé
logiquement à chaque changement et renouvelé au plus tôt après 24 h en l’absence de changement.
Les artefacts expirent après 30 jours. Le workflow vérifie leur origine et leurs empreintes. En
production, il dépose une intention avant le POST. Une intention sans résultat enregistré est reprise
comme incertaine après un délai borné. IndexNow ne fournit pas de garantie d’envoi exactement unique.
Les résultats `202` restent distincts des `200`, les `429` reportent les envois selon `Retry-After`,
et les anomalies durables sont conservées dans le journal. Cette reprise ne dépend pas des dates
lastmod. Elle ne modifie aucune donnée QualiOF.

Avant l’activation, vérifier en simulation le site et le SHA de référence, puis valider séparément
le basculement de `INDEXNOW_MODE` sur `production` et l’initialisation du journal de production.
Le lanceur QualiOF actuel ne contacte pas IndexNow. Son ancien appel à deux SHA reste sans envoi.
Le retour arrière consiste à repasser le workflow en simulation, en conservant le journal de
production et le garde-fou QualiOF. Ne pas réintroduire l’envoi direct ni soumettre tout le sitemap.
