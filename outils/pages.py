"""Génère les sous-pages du site à partir de l'en-tête et du pied de page de index.html."""
import re, pathlib
racine = pathlib.Path(__file__).resolve().parents[1]  # racine du dépôt
idx = (racine / 'index.html').read_text()
consentement = re.search(r'<section class="consentement".*?</section>', idx, re.S).group(0)
symboles = re.search(r'<svg width="0".*?</svg>', idx, re.S).group(0)
entete = re.search(r'<header class="entete">.*?</header>', idx, re.S).group(0).replace('href="#', 'href="/#')
pied = re.search(r'<footer class="pied">.*?</footer>', idx, re.S).group(0).replace('href="#', 'href="/#')
CAL = 'https://meet.brevo.com/jean-guy-ourmieres/appel-decouverte'
fl = '<svg aria-hidden="true"><use href="#fleche"/></svg>'

# Titre du bloc final (appel découverte) quand la page ne s'adresse pas à une agence.
FINALS = {'formation-ia-reseau-mandataires/': 'Parlons de votre réseau.'}

# Mise en page enrichie des blocs (passe graphique du 12/11/2026), repérés par le début de leur titre.
# PILOTES : pages qui l'utilisent. À étendre aux autres pages de même structure une fois validée.
PILOTES = {'formation-ia-reseau-mandataires/', 'formation-ia-immobilier/', 'formation-ia-directeur-agence-immobiliere/'}
# Scripts propres à une page
SCRIPTS_PAGE = {'formation-ia-reseau-mandataires/': ['plan-reseau.js'], 'formation-ia-immobilier/': ['semaine.js'], 'formation-ia-directeur-agence-immobiliere/': ['agence.js', 'semaine.js']}
VARIANTES = [('Construisez votre plan', 'b-plan'), ("Qu'est-ce qui vous mange", 'b-plan b-semaine'), ('Le rythme de votre agence', 'b-plan b-agence'), ('Et votre semaine de directeur', 'b-plan b-semaine'), ('Le cas en', 'b-cas'), ('La méthode classique', 'b-methode'), ('Ce que (?:vous gagnez|le réseau y gagne)', 'b-gains'),
             ('Deux façons de financer', 'b-duo'), ('Prompt gratuit', 'b-prompt'), ('Erreurs fréquentes', 'b-erreurs')]

# Lot 3 : les sept pages « une étape de la vente ». Elles partagent un rail (où l'on est dans la vente)
# et portent chacune un geste. ETAPES_PILOTES : celles dont le geste est construit et validé.
ETAPES = [('ia-prospection-immobiliere/', 'Prospection'), ('ia-estimation-immobiliere/', 'Estimation'), ('ia-mandat-exclusif/', 'Mandat'),
          ('ia-annonce-immobiliere/', 'Annonce'), ('ia-decouverte-acquereur/', 'Acquéreur'), ('ia-visite-immobiliere/', 'Visite'), ('ia-negociation-immobiliere/', 'Négociation')]
ETAPES_PILOTES = {c for c, _ in ETAPES}
PILOTES |= ETAPES_PILOTES
PILOTES.add('formation-loi-alur/')
# Lot 5 : les guides de même structure que les pages par étape et la page coaching reçoivent les blocs enrichis.
PILOTES |= {'vendeur-parti-trop-cher-reprendre-mandat/', 'prospecter-avec-le-dpe/', 'pv-assemblee-generale-gemini-notebook/',
            'prospection-immobiliere-sans-pige/', 'coaching-pour-directeur-dagence-immobiliere-dans-le-06/'}
VARIANTES.append(('Comment ça se passe', 'b-methode'))
# Guide auto-entrepreneur : même traitement, avec ses propres intitulés.
PILOTES.add('financement-formation-auto-entrepreneur/')
VARIANTES += [("Les démarches, dans l'ordre", 'b-methode'), ('Les erreurs qui font perdre', 'b-erreurs')]
# Les gains des guides sont rédigés « Titre : suite » ou « Titre, suite » : en tuiles, la ponctuation de liaison
# resterait orpheline en début de ligne. On la retire sur ces pages seulement.
GAINS_A_NETTOYER = {'vendeur-parti-trop-cher-reprendre-mandat/', 'prospecter-avec-le-dpe/', 'pv-assemblee-generale-gemini-notebook/'}
SCRIPTS_PAGE['formation-loi-alur/'] = ['gestes.js']
SCRIPTS_PAGE['ia-mandat-exclusif/'] = ['freins.js']
SCRIPTS_PAGE.update({'ia-decouverte-acquereur/': ['freins.js'], 'ia-visite-immobiliere/': ['gestes.js'], 'ia-negociation-immobiliere/': ['gestes.js'], 'ia-prospection-immobiliere/': ['gestes.js'], 'ia-estimation-immobiliere/': ['gestes.js'], 'ia-annonce-immobiliere/': ['gestes.js']})
VARIANTES.insert(0, ('Le vendeur hésite', 'b-plan b-freins'))
VARIANTES[:0] = [('Où en êtes-vous de vos 42', 'b-plan b-geste b-alur'), ("L'acquéreur vous donne une liste", 'b-plan b-freins b-souhaits'), ('La visite est finie', 'b-plan b-geste b-visite'), ('Une offre arrive sous le prix', 'b-plan b-geste b-offre'), ('Un signal dans votre rue', 'b-plan b-geste b-signaux'), ('Que contient votre avis de valeur', 'b-plan b-geste b-dossier'), ('Votre annonce est-elle complète', 'b-plan b-geste b-mentions')]


def rail(chemin):
    if chemin not in ETAPES_PILOTES:
        return ''
    lis = ''.join(
        f'<li class="ici"><a href="/{c}" aria-current="page"><span>{i}</span>{nom}</a></li>' if c == chemin
        else f'<li><a href="/{c}"><span>{i}</span>{nom}</a></li>'
        for i, (c, nom) in enumerate(ETAPES, 1))
    return f'<nav class="rail-etapes" aria-label="Les étapes de la vente"><ol>{lis}</ol></nav>'


def page(chemin, titre, desc, h1, intro, corps, robots='index, follow', appel=True, *, libelle_appel=None):
    corps = re.sub(r'(<h2>.*?</h2>)(.*?)(\n  </div>)', r'\1<div class="corps">\2</div>\3', corps, flags=re.S)
    if chemin in PILOTES:
        for debut, classe in VARIANTES:
            corps = re.sub(r'<div class="bloc">(\s*<h2>' + debut + ')', rf'<div class="bloc {classe}">\1', corps)
    if chemin in GAINS_A_NETTOYER:
        corps = re.sub(r'(<div class="bloc b-gains">.*?\n  </div>)',
                       lambda m: re.sub(r'</strong>(?:&nbsp;)?\s*[:,]\s*', '</strong> ', m.group(1)), corps, flags=re.S)
    url = f'https://www.start-academia.fr/{chemin}'
    libelle_appel = libelle_appel or 'Réserver mon appel découverte'
    final = f'''
<section class="final final-simple" aria-labelledby="titre-final">
  <div class="contenu">
    <h2 id="titre-final">{FINALS.get(chemin, 'Parlons de votre agence.')}</h2>
    <p>30 minutes pour faire le point sur vos besoins et votre financement. Gratuit et sans engagement.</p>
    <a class="action" href="{CAL}" rel="noopener">{libelle_appel}{fl}</a>
    <p class="tel">Vous préférez appeler&nbsp;? <a href="tel:+33610230060">06 10 23 00 60</a></p>
  </div>
</section>''' if appel else ''
    html = f'''<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titre}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#0b1033">
<meta property="og:type" content="website">
<meta property="og:locale" content="fr_FR">
<meta property="og:site_name" content="Start Academia">
<meta property="og:title" content="{h1}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="https://www.start-academia.fr/img/og.jpg">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon-96x96.png" type="image/png" sizes="96x96">
<link rel="icon" href="/favicon-192x192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="/apple-touch-icon.png" sizes="180x180">
<link rel="stylesheet" href="/styles.css">
<script src="/suivi.js" defer></script>
{'<script src="/copier.js" defer></script>' if chemin in PILOTES else ''}
{''.join(f'<script src="/{f}" defer></script>' for f in SCRIPTS_PAGE.get(chemin, []))}
</head>
<body class="sous-page">
<a class="evite" href="#contenu">Aller au contenu</a>
{consentement}
{symboles}
{entete}
<main id="contenu">
<section class="page-tete">
  <div class="contenu">
    <nav class="fil" aria-label="Fil d'Ariane"><a href="/">Accueil</a> <span aria-hidden="true">/</span> {h1.rstrip('.')}</nav>
    <h1>{h1}</h1>
    <p class="promesse">{intro}</p>
    {f'<a class="action" href="{CAL}" rel="noopener">{libelle_appel}{fl}</a>' if appel else ''}{rail(chemin)}
  </div>
</section>
<section class="clair texte-page">
{corps}
</section>{final}
</main>
{pied}
<script src="/logo.js" defer></script>
</body>
</html>
'''
    corps_html = None
    dossier = racine / chemin
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / 'index.html').write_text(html)

page('coaching-pour-directeur-dagence-immobiliere-dans-le-06/',
 'Coaching de directeur d’agence immobilière | Start Academia',
 'Audit et coaching pour directeurs d’agence immobilière dans les Alpes-Maritimes : organisation, équipe, résultats et outils IA. Accompagnement sur l’année.',
 'Coaching et audit de direction.',
 'Pour les directeurs et managers d’agence qui veulent une équipe plus efficace, plus de mandats et des résultats qui tiennent dans la durée.',
 '''  <div class="bloc">
    <h2>Comment ça se passe</h2>
    <ol class="points numerotes">
      <li><strong>Appel découverte.</strong> 30 minutes pour comprendre votre agence, votre équipe et vos objectifs.</li>
      <li><strong>Audit de l'agence.</strong> Vos process, votre organisation commerciale et administrative, vos résultats&nbsp;: ce qui fonctionne et ce qui freine.</li>
      <li><strong>Plan d'action.</strong> Des recommandations concrètes, priorisées, et la place de l'IA et de nos outils dans votre organisation.</li>
      <li><strong>Coaching sur le terrain.</strong> Du directeur et de l'équipe&nbsp;: management, organisation, techniques de vente, temps.</li>
      <li><strong>Suivi dans la durée.</strong> On mesure les résultats avec vous et on ajuste.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous en retirez</h2>
    <ul class="points">
      <li>Une équipe qui suit la même méthode, à chaque étape de la transaction.</li>
      <li>Des outils partagés par tous&nbsp;: dossier d'adresse, analyse comparative de marché, profiling, assistant juridique.</li>
      <li>Un regard extérieur de gens du terrain, pas de consultants.</li>
    </ul>
    <p class="preuve-texte">Accompagnée toute l'année, une agence a réalisé le meilleur chiffre d'affaires de son histoire.</p>
  </div>
  <div class="bloc">
    <h2>Informations pratiques</h2>
    <p>Accompagnement sur mesure dans les Alpes-Maritimes et alentours, ou à distance. Tarif sur devis après l'appel découverte. Prise en charge possible par votre OPCO.</p>
  </div>''')

page('mentions-legales/',
 'Mentions légales | Start Academia',
 'Mentions légales, données personnelles et documents de Start Academia, organisme de formation certifié Qualiopi.',
 'Mentions légales.',
 'Les informations sur l’éditeur du site, l’hébergement, vos données et nos documents.',
 '''  <div class="bloc">
    <h2>Éditeur du site</h2>
    <p>START ACADEMY (marque Start Academia), SAS au capital de 7&nbsp;€, 12 avenue des Camélias, 06800 Cagnes-sur-Mer.<br>
    RCS Antibes 951&nbsp;319&nbsp;094 · SIRET&nbsp;: 951&nbsp;319&nbsp;094&nbsp;00029 · TVA intracommunautaire&nbsp;: FR14951319094<br>
    Organisme de formation enregistré sous le numéro de déclaration d'activité 93&nbsp;06&nbsp;10481&nbsp;06 auprès du préfet de la région Provence-Alpes-Côte d'Azur. Cet enregistrement ne vaut pas agrément de l'État.<br>
    Directeur de la publication&nbsp;: Laurent Marx, président.<br>
    Contact&nbsp;: <a href="mailto:info@start-academia.fr">info@start-academia.fr</a>, <a href="tel:+33610230060">06 10 23 00 60</a></p>
  </div>
  <div class="bloc">
    <h2>Hébergement</h2>
    <p>Vercel Inc., 440 N Barranca Avenue #4133, Covina, CA 91723, États-Unis. <a href="https://vercel.com" rel="noopener">vercel.com</a></p>
  </div>
  <div class="bloc">
    <h2>Propriété intellectuelle</h2>
    <p>Les textes, images, logos et contenus de ce site appartiennent à Start Academia ou sont utilisés avec autorisation. Toute reproduction sans accord écrit est interdite. Les logos des réseaux et agences partenaires appartiennent à leurs propriétaires.</p>
  </div>
  <div class="bloc" id="donnees">
    <h2>Données personnelles</h2>
    <div>
    <p>Le formulaire de démonstration de l’accueil envoie l’adresse saisie au service de géocodage de l’IGN (Base Adresse Nationale), puis les coordonnées à l’API publique DVF du Cerema, pour afficher le résultat. Start Academia ne conserve pas ces saisies. Les réservations sont effectuées sur Brevo Meetings. Les polices de caractères sont hébergées sur ce site.</p>
    <p>Si vous choisissez un profil ou un niveau sur l’accueil, votre navigateur en conserve la catégorie pour personnaliser le site. Avec votre accord pour la mesure d’audience, certaines interactions, dont le choix d’une catégorie de profil ou de niveau, peuvent aussi être comptabilisées par Vercel Web Analytics.</p>
    <h3 id="traceurs">Traceurs et mesure d’audience</h3>
    <p>Avec votre consentement, Google Analytics 4 utilise des cookies pour mesurer les visites, leurs sources, les pages et certaines interactions, comme les clics vers Brevo ou l’utilisation de la démonstration. Vercel Web Analytics mesure les visites et interactions sans cookie. Ces mesures sont facultatives. Nous ne transmettons pas aux outils statistiques les adresses saisies ni les coordonnées de réservation. Les fonctions publicitaires de la balise sont désactivées.</p>
    <p>Les cookies <code>_ga</code> et <code>_ga_8MP20BDX7Y</code> servent à distinguer les navigateurs et à mesurer les visites. Leur durée est limitée à 180 jours. Votre choix est mémorisé dans ce navigateur pendant la même durée. Vous pouvez le modifier ou retirer votre accord à tout moment depuis « Préférences de mesure d’audience », en bas de chaque page. Un refus ne vous empêche pas d’utiliser le site ou de prendre rendez-vous. La gestion des réservations est distincte de la mesure d’audience du site.</p>
    <p>Responsable du traitement&nbsp;: START ACADEMY (coordonnées ci-dessus). Pour toute question sur vos données&nbsp;: <a href="mailto:info@start-academia.fr">info@start-academia.fr</a>.</p>
    <h3>Pourquoi nous utilisons vos données, et sur quelle base</h3>
    <ul class="points">
      <li><strong>Répondre à votre demande et organiser l'appel découverte</strong> (nom, e-mail, téléphone, agence, message)&nbsp;: mesures précontractuelles prises à votre demande.</li>
      <li><strong>Organiser et suivre votre formation</strong> (identité, coordonnées, employeur, positionnement, émargements, évaluations, attestations)&nbsp;: exécution du contrat ou de la convention de formation.</li>
      <li><strong>Facturation, dossiers de financement (OPCO, AGEFICE, FIF PL…) et contrôles de la formation professionnelle</strong>&nbsp;: obligations légales.</li>
      <li><strong>Vous recontacter après un premier échange</strong>&nbsp;: notre intérêt légitime à suivre nos demandes. Vous pouvez vous y opposer à tout moment.</li>
    </ul>
    <h3>Combien de temps nous les gardons</h3>
    <ul class="points">
      <li>Demandes et rendez-vous sans suite&nbsp;: 3 ans après le dernier contact.</li>
      <li>Dossiers de formation&nbsp;: 5 ans après la fin de la formation (contrôles des financeurs et de la certification Qualiopi).</li>
      <li>Factures et pièces comptables&nbsp;: 10 ans.</li>
    </ul>
    <h3>Qui les reçoit</h3>
    <p>Vos données ne sont ni vendues ni cédées. Elles sont traitées par Jean-Guy Ourmières et Laurent Marx, et par nos prestataires, pour les seuls besoins décrits ci-dessus&nbsp;: Brevo Meetings (Sendinblue SAS, Paris) pour la réservation de l'appel découverte et l'envoi des e-mails et SMS de confirmation et de rappel&nbsp;; Google (Google Meet pour le rendez-vous, Google Workspace pour nos e-mails et Google Analytics pour la mesure d’audience avec votre accord)&nbsp;; Vercel pour l’hébergement du site (journaux techniques, dont votre adresse IP) et la mesure d’audience avec votre accord. Pour une formation financée, les pièces du dossier sont transmises à votre financeur.</p>
    <h3>Transferts hors de l'Union européenne</h3>
    <p>Vercel et Google sont des sociétés américaines&nbsp;: certaines données peuvent être traitées aux États-Unis. Ces transferts sont encadrés par le Data Privacy Framework ou par les clauses contractuelles types de la Commission européenne.</p>
    <h3>Vos droits</h3>
    <p>Vous pouvez demander l'accès à vos données, leur rectification, leur effacement, la limitation de leur traitement, leur portabilité, ou vous opposer à leur utilisation, en écrivant à <a href="mailto:info@start-academia.fr">info@start-academia.fr</a>. Nous répondons sous un mois. Vous pouvez aussi saisir la CNIL (<a href="https://www.cnil.fr" rel="noopener">cnil.fr</a>).</p>
    </div>
  </div>
  <div class="bloc">
    <h2>Documents</h2>
    <ul class="points">
      <li><a class="lien-texte" href="/documents/conditions-generales-de-vente.pdf">Conditions générales de vente</a></li>
      <li><a class="lien-texte" href="/documents/reglement-interieur.pdf">Règlement intérieur</a></li>
      <li><a class="lien-texte" href="/documents/charte-accueil-handicap.pdf">Charte d'accueil des personnes en situation de handicap</a>. Référent handicap&nbsp;: Jean-Guy Ourmières, <a href="tel:+33610230060">06 10 23 00 60</a></li>
      <li><a class="lien-texte" href="/documents/certificat-qualiopi.pdf">Certificat Qualiopi</a></li>
    </ul>
  </div>
  <div class="bloc">
    <h2>Droit applicable</h2>
    <p>Le présent site est soumis au droit français.</p>
  </div>''', appel=False)


# Page de remerciement après réservation Brevo
page('merci-rendez-vous/', 'Appel réservé | Start Academia', 'Votre appel découverte est réservé.', 'Votre appel est réservé.',
 'Merci. Vous recevez une confirmation par e-mail avec le lien Google Meet, puis un rappel la veille et une heure avant.',
 '''  <div class="bloc">
    <h2>Pour gagner du temps pendant l'appel</h2>
    <ul class="points">
      <li>Notez vos 2 ou 3 tâches les plus chronophages de la semaine (annonces, relances, estimations, compte rendu…).</li>
      <li>Dites-nous les outils que vous utilisez déjà&nbsp;: logiciel de transaction, CRM, ChatGPT ou Claude.</li>
      <li>Si vous êtes salarié ou en réseau, pensez à votre financement possible (OPCO, AGEFICE, FIF PL…)&nbsp;: on regarde ensemble pendant l'appel.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>En attendant&nbsp;: faites votre diagnostic gratuit</h2>
    <p>Academia Parcours mesure votre activité sur les étapes du métier (prospection, mandat, acquéreurs, visites…) et vous donne votre diagnostic de performance immobilière en quelques minutes. On s'en servira pendant l'appel pour aller droit à l'essentiel.</p>
    <p><a class="action" href="https://app.myacademia.ai" rel="noopener">Faire mon diagnostic gratuit<svg aria-hidden="true"><use href="#fleche"/></svg></a></p>
  </div>
  <div class="bloc">
    <h2>Un empêchement&nbsp;?</h2>
    <p>Utilisez le lien « modifier ou annuler » de votre e-mail de confirmation, ou appelez-nous au <a href="tel:+33610230060">06 10 23 00 60</a>. Ça libère le créneau pour un autre conseiller.</p>
  </div>''', robots='noindex', appel=False)

# Page 404
page('404-tmp/', 'Page introuvable | Start Academia', 'Cette page n’existe pas ou plus.', 'Page introuvable.',
 'Cette page n’existe pas ou a été déplacée lors de la refonte du site.',
 '''  <div class="bloc"><p><a class="lien-texte" href="/">Revenir à l'accueil</a> ou <a class="lien-texte" href="/#chaine">découvrir notre méthode</a>.</p></div>''', robots='noindex')
(racine / '404.html').write_text((racine / '404-tmp/index.html').read_text().replace('<link rel="canonical" href="https://www.start-academia.fr/404-tmp/">\n',''))
import shutil; shutil.rmtree(racine / '404-tmp')
print('ok')
