"""Pages SEO prioritaires (audit du 6 nov. 2026) : une page par recherche commerciale.
Chaque page : H1 descriptif, programme, outils, public, financement, preuves, FAQ (+ données structurées)."""
import pathlib, json, html as h, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from baremes_financement import bareme_documente, date_du_site, lire_registre
from course_jsonld import PROGRAMMES_MENTIONNES, mentions_cours
from simulateur_html import simulateur_fifpl, simulateur_financement
src = (pathlib.Path(__file__).resolve().parent / 'pages.py').read_text()
exec(src[:src.index("\npage('")])

SITE = 'https://www.start-academia.fr'

def faq_html(faq):
    items = ''.join(f'\n      <details><summary>{q}</summary><p>{r}</p></details>' for q, r in faq)
    return f'''  <div class="bloc">
    <h2>Questions fréquentes</h2>
    <div class="faq-liste">{items}
    </div>
  </div>'''

def jsonld(chemin, titre_page, desc, faq, mentions):
    graph = [
        {"@type": "WebPage", "@id": f"{SITE}/{chemin}", "url": f"{SITE}/{chemin}", "name": titre_page,
         "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": f"{SITE}/#site"},
         "about": {"@id": f"{SITE}/#organisation"}},
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": h.unescape(q).replace(' ', ' '),
             "acceptedAnswer": {"@type": "Answer", "text": h.unescape(r).replace(' ', ' ')}} for q, r in faq]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Accueil", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": titre_page, "item": f"{SITE}/{chemin}"}]},
    ]
    if chemin in GUIDES:
        graph[0]["dateModified"] = GUIDES[chemin][0]
        graph[0]["author"] = {"@type": "Person", "@id": AUTEURS[GUIDES[chemin][1]][2], "name": AUTEURS[GUIDES[chemin][1]][0]}
        if chemin in CAPTURES:
            graph[0]["primaryImageOfPage"] = {"@type": "ImageObject", "url": f"{SITE}/img/{CAPTURES[chemin][0]}"}
    if mentions:
        graph[0]["mentions"] = mentions
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False) + '</script>'

PAGES = {}  # chemin -> (titre affiché, description), rempli par ecrire() ; sert à la rubrique Guides


def ecrire(chemin, titre, desc, h1, intro, corps, faq, *, libelle_appel=None):
    PAGES[chemin] = (h1.rstrip('.'), desc)
    if chemin in GUIDES:
        corps = habiller_guide(chemin, corps)
    page(chemin, titre, desc, h1, intro, corps + '\n' + faq_html(faq), libelle_appel=libelle_appel)
    p = racine / chemin / 'index.html'
    t = p.read_text()
    mentions = []
    if chemin in PROGRAMMES_MENTIONNES:
        from formations import catalogue
        fiches, _ = catalogue()
        mentions = mentions_cours(chemin, fiches)
    t = t.replace('</head>', jsonld(chemin, h.unescape(h1).rstrip('.'), desc, faq, mentions) + '\n</head>', 1)
    p.write_text(t)
    print(chemin, len(titre), 'car. titre /', len(desc), 'car. description')

# Blocs communs, volontairement courts : répétés sur une quinzaine de pages, ils ne doivent pas peser
# plus que quelques lignes (Google recommande de limiter le contenu dupliqué). Le détail est sur les pages liées.
GARANTIES = '''  <div class="bloc">
    <h2>Financement et garanties</h2>
    <p>Selon votre statut et le parcours, vous pouvez solliciter votre <strong>OPCO</strong> ou votre fonds d’assurance formation (<a class="lien-texte" href="/financement-formation-auto-entrepreneur/">AGEFICE, FIF PL</a>). Toute prise en charge est soumise à l’accord du financeur. Formation non éligible au CPF à ce jour. Les heures comptent pour la <strong>loi ALUR</strong>. Organisme certifié <strong>Qualiopi</strong>&nbsp;: <span data-qualiof="apprenantsFormes">274</span> agents et collaborateurs formés, 239 avis Google.</p>
    <p><a class="lien-texte" href="/financement-formation-immobilier/#simulateur-financement">Découvrez vos possibilités de financement</a> &nbsp; <a class="lien-texte" href="/formation-loi-alur/">Loi ALUR</a> &nbsp; <a class="lien-texte" href="/resultats/">Résultats et avis</a></p>
  </div>'''

# Variante pour les pages Financement, qui détaillent déjà la prise en charge.
PREUVES_BREF = '''  <div class="bloc">
    <h2>Pourquoi Start Academia</h2>
    <p>Des formateurs du métier, nos propres outils, un organisme certifié <strong>Qualiopi</strong>&nbsp;: <span data-qualiof="apprenantsFormes">274</span> agents et collaborateurs formés, 239 avis Google.</p>
    <p><a class="lien-texte" href="/resultats/">Résultats et avis</a> &nbsp; <a class="lien-texte" href="/documents/certificat-qualiopi.pdf">Voir le certificat</a></p>
  </div>'''

# ---------------------------------------------------------------- Guides : signature, date et capture d'outil
# Date de dernière mise à jour du CONTENU de chaque guide (AAAA-MM-JJ). À changer à la main quand le texte
# du guide change : elle est affichée sous le titre et transmise à Google (dateModified).
# Chaque guide est signé par l'un des deux formateurs, en alternance dans l'ordre de la rubrique Guides.
AUTEURS = {
    'jg': ('Jean-Guy Ourmières', 'co-dirigeant et formateur', f'{SITE}/#jean-guy'),
    'lm': ('Laurent Marx', 'co-dirigeant et formateur', f'{SITE}/#laurent'),
}
# chemin -> (date de mise à jour, auteur)
GUIDES = {
    'prospecter-avec-le-dpe/': ('2026-11-12', 'jg'),
    'prospection-immobiliere-sans-pige/': ('2026-11-12', 'lm'),
    'ia-prospection-immobiliere/': ('2026-11-12', 'jg'),
    'vendeur-parti-trop-cher-reprendre-mandat/': ('2026-11-12', 'lm'),
    'ia-estimation-immobiliere/': ('2026-11-12', 'jg'),
    'ia-mandat-exclusif/': ('2026-11-12', 'lm'),
    'ia-annonce-immobiliere/': ('2026-11-12', 'jg'),
    'pv-assemblee-generale-gemini-notebook/': ('2026-11-12', 'lm'),
    'ia-decouverte-acquereur/': ('2026-11-28', 'jg'),
    'ia-visite-immobiliere/': ('2026-11-28', 'lm'),
    'ia-negociation-immobiliere/': ('2026-11-12', 'jg'),
    'financement-formation-auto-entrepreneur/': ('2026-11-28', 'lm'),
    'convaincre-vendeur-baisser-prix/': ('2026-12-14', 'lm'),
    'suivi-vendeur-immobilier/': ('2026-12-21', 'jg'),
}
# Capture d'un outil maison cité dans le guide : (fichier dans /img, largeur, hauteur, description, légende).
# Elle est insérée après la première liste numérotée du guide (la méthode).
CAPTURES = {
    'ia-prospection-immobiliere/': ('dossier-carte.webp', 1100, 648, "La carte d'un dossier Academia Secteur : le cercle de 300 m autour de l'adresse, avec les ventes réelles et les copropriétés.", "Academia Secteur · la carte d'un dossier d'adresse"),
    'ia-estimation-immobiliere/': ('acm-analyse-prix.webp', 1100, 648, "L'analyse des prix présentée au vendeur : sa valeur perçue, le prix des concurrents, l'analyse du conseiller et les prix affichés sur une ligne.", "Academia ACM · l'analyse des prix présentée au vendeur"),
    'ia-mandat-exclusif/': ('profiling-strategie.webp', 1100, 422, "La stratégie d'approche : levier psychologique principal, pitch idéal à copier et points à éviter absolument.", "Academia Profiling · la stratégie d'approche"),
    'ia-decouverte-acquereur/': ('vivre-ici-carte.webp', 1100, 648, "La carte Vivre ici : boulangerie, parc, supermarché et arrêt de bus autour de l'adresse, avec les cercles de 5, 10 et 15 minutes à pied.", "Academia Vivre ici · le quotidien autour de l'adresse"),
    'ia-visite-immobiliere/': ('radar-fiche.webp', 1100, 648, "La fiche d'un acquéreur de démonstration : sa recherche, les étapes biens idéaux, présentation, réponse, visites, et sa sélection de 3 biens dans le budget.", "Academia Radar Acheteur · la fiche d'un acquéreur de démonstration"),
    'ia-negociation-immobiliere/': ('acm-danger.webp', 1100, 301, "Le point marché : le bien est 5e sur 6 face à ses concurrents, aucun concurrent n'a baissé depuis le rendez-vous.", "Academia ACM · le point marché"),
    'vendeur-parti-trop-cher-reprendre-mandat/': ('acm-suivi-prix.webp', 900, 248, "Le suivi d'un mandat exclusif : prix voulu par le vendeur, prix après le marché, prix signé aligné sur le marché (nom du vendeur masqué).", "Academia ACM · du prix voulu au prix signé"),
    'prospection-immobiliere-sans-pige/': ('dossier-dynamique.webp', 1100, 281, "Les graphiques du dossier : prix médian au m² et nombre de ventes par an depuis 2021.", "Academia Secteur · les graphiques d'un dossier d'adresse"),
}
MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']


def date_fr(iso):
    a, m, j = (int(x) for x in iso.split('-'))
    return f"{'1er' if j == 1 else j} {MOIS[m - 1]} {a}"


def habiller_guide(chemin, corps):
    """Ajoute la signature datée en tête du guide et, s'il y en a une, la capture d'outil après la méthode."""
    if chemin in CAPTURES:
        img, larg, haut, alt, legende = CAPTURES[chemin]
        figure = (f'\n    <figure class="capture"><img src="/img/{img}" width="{larg}" height="{haut}" loading="lazy" alt="{h.escape(alt)}">'
                  f'<figcaption>{h.escape(legende)}</figcaption></figure>')
        if '</ol>' not in corps:
            raise SystemExit(f'seo_pages : pas de liste numérotée où placer la capture dans {chemin}')
        # Après la liste de la méthode, pas après une liste placée plus haut (le geste d'une page étape).
        debut = max(corps.find('class="points numerotes"'), 0)
        corps = corps[:debut] + corps[debut:].replace('</ol>', '</ol>' + figure, 1)
    nom, role, _ = AUTEURS[GUIDES[chemin][1]]
    signature = (f'  <p class="signature">Par <a href="/#equipe">{nom}</a>, {role} '
                 f'<span aria-hidden="true">·</span> Mis à jour le <time datetime="{GUIDES[chemin][0]}">{date_fr(GUIDES[chemin][0])}</time></p>')
    return signature + '\n' + corps

# ---------------------------------------------------------------- 1. Formation IA immobilier
def parcours_ia_immobilier():
    from fiches_map import FICHES
    from formations import catalogue, duree

    usages = (
        ('l-ia-au-service-des-conseillers-immobiliers-8h', 'Premiers usages de l’IA'),
        ('l-intelligence-artificielle-au-service-des-conseillers-immobiliers-16h', 'Prospection et suivi vendeur'),
        ('l-intelligence-artificielle-au-service-des-conseillers-immobiliers-72h', 'Intégrer l’IA à sa méthode de travail'),
    )
    fiches, _ = catalogue()
    par_ancre = {fiche['id']: fiche for fiche in fiches}
    articles = []
    for ancre, libelle in usages:
        fiche = par_ancre.get(ancre)
        if fiche is None:
            continue
        objectif = h.escape(fiche['obj'][0])
        titre = h.escape(fiche['titre'])
        articles.append(
            f'<h3>{libelle} — {duree(fiche["heures"])}</h3>\n'
            f'    <p>{objectif} <a class="lien-texte" href="/formations/{FICHES[ancre]}/">{titre}</a>.</p>'
        )
    return '\n    '.join(articles)


# Les groupes partagent les mêmes coupures avec Exo 2 et la police de secours.
titre_ia_groupes = (('Formation', 'IA appliquée'), ('aux métiers', 'de l’immobilier'))
titre_ia = ' '.join(partie for groupe in titre_ia_groupes for partie in groupe)
ecrire('formation-ia-immobilier/',
 'Formation IA immobilier pour agents et agences | Start Academia',
 "Appliquez l’IA à vos dossiers immobiliers : prospection, avis de valeur, mandat et suivi vendeur. Parcours pour agents, mandataires et équipes d’agence.",
 titre_ia,
 "Apprenez à utiliser l’IA pour préparer vos rendez-vous, suivre vos mandats et organiser votre travail. Comparez les parcours et découvrez des applications sur des dossiers immobiliers.",
 '''  <div class="bloc">
    <h2>Pourquoi intégrer l’intelligence artificielle dans son activité immobilière&nbsp;?</h2>
    <p>L’IA peut vous aider à exploiter des données de marché, à préparer une relance ou à structurer un compte rendu. En formation, vous apprenez à choisir les tâches à lui confier et les vérifications à faire avant d’utiliser un résultat dans un dossier ou face à un client.</p>
    <p><a class="lien-texte" href="#applications-ia">Découvrir les applications métier</a>.</p>
  </div>
  <div class="bloc">
    <h2>À quels professionnels s’adressent nos formations&nbsp;?</h2>
    <p>Aux agents immobiliers, négociateurs, mandataires et agents commerciaux qui veulent appliquer l’IA à leur pratique. Les collaborateurs, directeurs et managers peuvent aussi travailler sur des méthodes communes à leur agence ou à leur réseau.</p>
  </div>
  <div class="bloc" id="applications-ia">
    <h2>Applications de l’IA dans votre métier</h2>
    <ul class="points">
      <li><strong>Prospection.</strong> Analysez un secteur à partir des ventes DVF et des données DPE, repérez les opportunités et préparez des messages ou des scripts d’appel adaptés aux propriétaires. <a class="lien-texte" href="/ia-prospection-immobiliere/">Prospecter avec l’IA</a>.</li>
      <li><strong>Estimation.</strong> Constituez un dossier d’adresse, étudiez les ventes et la dynamique des prix autour du bien, puis sélectionnez des comparables pour argumenter votre avis de valeur. <a class="lien-texte" href="/ia-estimation-immobiliere/">Préparer une estimation avec l’IA</a>.</li>
      <li><strong>Mandat.</strong> Préparez le rendez-vous vendeur, travaillez les réponses aux objections sur les honoraires et l’exclusivité, puis rédigez un compte rendu avec les prochaines étapes. <a class="lien-texte" href="/ia-mandat-exclusif/">Préparer un mandat exclusif</a>.</li>
      <li><strong>Commercialisation.</strong> Rédigez des annonces en vérifiant les mentions obligatoires, valorisez le bien avec des visuels et des supports adaptés à chaque canal, puis préparez les relances et le bilan de suivi vendeur. <a class="lien-texte" href="/ia-annonce-immobiliere/">Rédiger une annonce immobilière avec l’IA</a>.</li>
      <li><strong>Acquéreurs.</strong> Qualifiez les critères lors de la <a class="lien-texte" href="/ia-decouverte-acquereur/">découverte acquéreur</a>, sélectionnez les biens, préparez les <a class="lien-texte" href="/ia-visite-immobiliere/">visites et leurs comptes rendus</a>, puis rassemblez les éléments utiles à la <a class="lien-texte" href="/ia-negociation-immobiliere/">négociation</a>.</li>
      <li><strong>Organisation.</strong> Structurez les communications et le suivi de l’activité avec des dossiers et des tableaux de suivi. Le catalogue détaille les objectifs des programmes qui abordent les assistants IA et l’automatisation.</li>
    </ul>
    <p>Retrouvez les méthodes étape par étape dans nos <a class="lien-texte" href="/guides/">guides pratiques IA et immobilier</a>.</p>
  </div>
  <div class="bloc">
    <h2>La méthode Start Academia appliquée à vos dossiers</h2>
    <p>Une annonce, une estimation ou un dossier vendeur illustrent les cas d’usage. Pour exploiter une réponse de l’IA, donnez-lui le contexte utile, vérifiez le résultat avec vos sources et anonymisez les données personnelles. Les fiches détaillent les méthodes, les exercices et les supports de chaque programme.</p>
    <p>L’analyse de votre semaine ci-dessous aide à repérer les tâches à travailler en priorité. <a class="lien-texte" href="#parcours-ia">Comparer les parcours</a>.</p>
  </div>
  <div class="bloc">
    <h2>Qu'est-ce qui vous mange votre semaine&nbsp;?</h2>
    <p>Les temps «&nbsp;avec la méthode&nbsp;» sont des repères indicatifs issus des livrets tactiques. Ce scénario hypothétique dépend des tâches et du temps que vous saisissez. Il ne garantit aucun gain de temps.</p>
    <div class="semaine">
      <p class="plan-intro">Cochez vos tâches et indiquez le temps que vous y passez aujourd'hui. La seconde pile, c'est la même semaine avec la méthode.</p>
      <div class="plan-scene">
        <div class="semaine-choix">
          <fieldset class="semaine-etape" data-lien="/ia-prospection-immobiliere/"><legend>Prospection</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="20" data-etape="prospection" data-unite="étude"><span class="tache-nom">Faire l'étude de marché de mon secteur</span><em class="tache-ia">20&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5" data-etape="prospection" data-unite="recherche"><span class="tache-nom">Repérer les propriétaires à contacter en priorité</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5" data-etape="prospection" data-unite="support"><span class="tache-nom">Préparer un flyer ou un boîtage de quartier</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="3" data-etape="prospection" data-unite="message"><span class="tache-nom">Rédiger mes messages de prospection</span><em class="tache-ia">3&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5" data-etape="prospection" data-unite="courrier"><span class="tache-nom">Écrire aux vendeurs entre particuliers</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="2" data-etape="prospection" data-unite="avis"><span class="tache-nom">Répondre à mes avis clients</span><em class="tache-ia">2&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5" data-etape="prospection" data-unite="semaine"><span class="tache-nom">Planifier mes publications de la semaine</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
          <fieldset class="semaine-etape" data-lien="/ia-estimation-immobiliere/"><legend>Vendeur</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="10" data-etape="vendeur" data-unite="rendez-vous"><span class="tache-nom">Préparer un premier rendez-vous vendeur</span><em class="tache-ia">10&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5" data-etape="vendeur" data-unite="dossier"><span class="tache-nom">Monter le dossier après la découverte</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="15" data-etape="vendeur" data-unite="rendez-vous"><span class="tache-nom">Préparer le second rendez-vous et la stratégie</span><em class="tache-ia">15&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="10" data-etape="vendeur" data-unite="bien"><span class="tache-nom">Défendre un prix par le potentiel de rénovation</span><em class="tache-ia">10&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
          <fieldset class="semaine-etape" data-lien="/ia-mandat-exclusif/"><legend>Mandat</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="5" data-etape="mandat" data-unite="annonce"><span class="tache-nom">Rédiger une annonce</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5" data-etape="mandat" data-unite="point"><span class="tache-nom">Faire le point de suivi avec un vendeur</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
          <fieldset class="semaine-etape" data-lien="/ia-decouverte-acquereur/"><legend>Acquéreurs</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="3" data-etape="acquereurs" data-unite="recherche"><span class="tache-nom">Sélectionner des annonces pour un acquéreur</span><em class="tache-ia">3&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
          <fieldset class="semaine-etape" data-lien="/ia-visite-immobiliere/"><legend>Visites</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="1" data-etape="visites" data-unite="compte rendu"><span class="tache-nom">Rédiger un compte rendu de visite, dans la langue du client</span><em class="tache-ia">1&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
        </div>
        <div class="plan-vue semaine-vue">
          <canvas class="plan-toile semaine-toile" aria-hidden="true"></canvas>
          <p class="plan-legende"><span class="pl-session">Aujourd'hui</span><span class="pl-deb">Avec la méthode</span><span class="plan-echelle">1 étage = 1 heure</span></p>
        </div>
      </div>
      <div class="plan-resultat" aria-live="polite">
        <div class="plan-chiffres">
          <p><strong id="sm-auj">0&nbsp;min</strong><span>aujourd'hui, par semaine</span></p>
          <p><strong id="sm-ia">0&nbsp;min</strong><span>avec la méthode</span></p>
          <p><strong id="sm-gain">–</strong><span>gain estimé par semaine</span></p>
        </div>
        <p class="semaine-phrase" id="sm-phrase">Cochez une première tâche pour commencer.</p>
        <ul class="semaine-programme" id="sm-programme" hidden></ul>
        <div class="plan-actions">
          <a class="action semaine-appel" href="https://meet.brevo.com/jean-guy-ourmieres/appel-decouverte" rel="noopener">Réserver mon appel découverte<svg aria-hidden="true"><use href="#fleche"/></svg></a>
          <button type="button" class="plan-copier" hidden>Copier ma semaine</button>
          <span class="plan-note">Simulation indicative, sans garantie de gain. Temps de référence tirés des livrets tactiques.</span>
        </div>
      </div>
    </div>
  </div>
  <div class="bloc">
    <h2>Exemples d’outils IA pour l’immobilier</h2>
    <ul class="points">
      <li><strong>ChatGPT</strong> pour préparer des annonces, des courriels et des comptes rendus, ou paramétrer un assistant. <a class="lien-texte" href="/formation-chatgpt-immobilier/">Voir la formation ChatGPT immobilier</a>.</li>
      <li><strong>Claude</strong> pour analyser des documents longs, par exemple des procès-verbaux de copropriété. <a class="lien-texte" href="/formation-claude-immobilier/">Voir la formation Claude immobilier</a>.</li>
      <li><strong>Gemini et Gemini Notebook</strong> selon le besoin, notamment pour travailler sur un dossier et retrouver les passages sources avec Notebook. <strong>Gamma</strong> sert à mettre en forme une présentation vendeur.</li>
    </ul>
    <p>Pour des exemples métier, découvrez les <a class="lien-texte" href="/#outils">outils conçus par Start Academia</a>, dont le dossier d’adresse et ACM Studio pour l’analyse comparative, le suivi vendeur ou le travail côté acquéreur.</p>
  </div>
  <div class="bloc" id="parcours-ia">
    <h2>Quel parcours de formation choisir&nbsp;?</h2>
    <p>Comparez les parcours selon votre niveau, vos objectifs et les besoins de votre équipe. Les fiches indiquent le programme, les prérequis, le tarif et la modalité de chaque formation.</p>
    ''' + parcours_ia_immobilier() + '''
    <p>Vous hésitez entre plusieurs programmes&nbsp;? Explorez le <a class="lien-texte" href="/formations/">catalogue de nos <span data-qualiof="nbFormations">27</span> formations</a> ou précisez votre besoin lors de l’appel découverte.</p>
  </div>
  <div class="bloc">
    <h2>Formation des directeurs et des réseaux immobiliers</h2>
    <p>Pour travailler le pilotage, les entretiens et la mise en pratique de l’IA dans l’équipe, consultez la <a class="lien-texte" href="/formation-ia-directeur-agence-immobiliere/">formation IA pour directeurs d’agence</a>. Pour déployer des pratiques communes auprès de plusieurs équipes de mandataires, découvrez la <a class="lien-texte" href="/formation-ia-reseau-mandataires/">formation IA pour les réseaux immobiliers</a>.</p>
  </div>
  <div class="bloc">
    <h2>Où consulter les modalités de formation&nbsp;?</h2>
    <p>La modalité figure sur la fiche du programme. Pour les informations locales, consultez la page <a class="lien-texte" href="/formation-ia-nice/">Formation IA à Nice et dans les Alpes-Maritimes</a>.</p>
  </div>
  <div class="bloc">
    <h2>Les formateurs, références et résultats</h2>
    <p>Les <a class="lien-texte" href="/#equipe">formateurs de Start Academia</a> ont exercé dans la transaction immobilière. Parmi les références publiées figurent Century 21 Albert 1er, Orpi MCH Immobilier et Akorimmo.</p>
    <p data-qualiof-bloc="apprenantsFormes">Start Academia a formé <strong data-qualiof="apprenantsFormes">274</strong> apprenants.</p>
    <p><a class="lien-texte" href="/resultats/">Découvrir les résultats des formations</a>, avec les indicateurs QualiOF et les avis clients.</p>
  </div>
  <div class="bloc">
    <h2>Financement, Qualiopi et formation continue ALUR</h2>
    <p>Start Academia est certifié <strong>Qualiopi</strong>. <a class="lien-texte" href="/documents/certificat-qualiopi.pdf">Voir le certificat</a>. Les formations liées à votre activité peuvent compter dans vos heures de formation continue. <a class="lien-texte" href="/formation-loi-alur/">Consulter les modalités de la formation loi ALUR</a>.</p>
    <p>Le tarif démarre à <strong>42&nbsp;€&nbsp;HT de l’heure</strong>, sur devis après l’appel découverte. Selon votre statut et les conditions du financeur, vous pouvez solliciter votre OPCO ou un fonds d’assurance formation (<a class="lien-texte" href="/financement-formation-auto-entrepreneur/">AGEFICE, FIF PL</a>). Ces formations ne sont pas éligibles au CPF à ce jour.</p>
    <p><a class="lien-texte" href="/financement-formation-immobilier/#simulateur-financement">Vérifier mes possibilités de financement</a>.</p>
  </div>
''',
 [("Faut-il savoir utiliser l’IA avant la formation&nbsp;?", "Consultez les prérequis de la formation qui vous intéresse. Lors de l’appel découverte, vous pouvez faire le point sur votre niveau et choisir le parcours adapté."),
  ("Combien coûte une formation IA immobilier&nbsp;?", "À partir de 42 € HT de l’heure. Le devis est établi après l’appel découverte et dépend du parcours choisi. Une prise en charge peut être possible selon votre statut et le financeur."),
  ("Est-ce que la formation compte pour la loi ALUR&nbsp;?", "Les formations liées à votre activité peuvent compter dans les 14 heures annuelles de formation continue."),
  ("Où se déroule la formation&nbsp;?", "La modalité est indiquée dans le catalogue. Le lieu de la session est précisé pour le programme retenu."),
  ("Comment utiliser l’IA avec des dossiers clients&nbsp;?", "Vous apprenez à choisir les informations utiles, à anonymiser les données personnelles et à régler les outils selon les bonnes pratiques RGPD.")],
 libelle_appel="Choisir mon parcours de formation IA immobilier")

page_ia = racine / 'formation-ia-immobilier' / 'index.html'
groupes_ia = ' '.join(
    '<span>' + ' '.join(f'<span>{h.escape(partie)}</span>' for partie in groupe) + '</span>'
    for groupe in titre_ia_groupes
)
style_titre_ia = '''<style>
.page-tete .titre-ia-immobilier { text-wrap: wrap; }
.titre-ia-immobilier > span { display: block; }
@media (max-width: 640px), (min-width: 1060px) {
  .titre-ia-immobilier > span > span { display: block; }
}
</style>
'''
html_ia = page_ia.read_text()
html_ia = html_ia.replace('<link rel="stylesheet" href="/styles.css">\n',
                          '<link rel="stylesheet" href="/styles.css">\n' + style_titre_ia, 1)
html_ia = html_ia.replace(f'<h1>{titre_ia}</h1>', f'<h1 class="titre-ia-immobilier">{groupes_ia}</h1>', 1)
page_ia.write_text(html_ia)

def parcours_publics_avec_outil(codes, outil):
    from formations import depuis_qualiof
    from sync_qualiof import lire_export

    export = lire_export()
    catalogue = depuis_qualiof(export)
    par_code = {programme['code']: programme for programme in export['programmes']}
    for code in codes:
        programme = par_code.get(code)
        if not programme or not re.search(rf'\b{re.escape(outil)}\b', programme.get('programme') or '', re.I):
            continue
        fiches = depuis_qualiof({'programmes': [programme]})
        if fiches and fiches[0] in catalogue:
            yield code, fiches[0]


# ---------------------------------------------------------------- 2. Formation ChatGPT immobilier
def cartes_chatgpt_immobilier():
    from fiches_map import FICHES
    from formations import duree

    reperes = {
        'PROD-0058': 'Découvrir et maîtriser les fondamentaux',
        'PROD-0066': "Intégrer l’IA dans son quotidien",
        'PROD-0042': 'Transformer ses méthodes de travail',
        'PROD-0044': 'Améliorer ses annonces et son suivi vendeur',
    }
    cartes = []
    for code, fiche in parcours_publics_avec_outil(reperes, 'ChatGPT'):
        identifiant = fiche['id']
        slug = FICHES.get(identifiant)
        lien = f'/formations/{slug}/' if slug else f'/formations/#{identifiant}'
        objectifs = ''.join(
            f'<li>{h.escape(objectif.strip().lstrip("●• ").strip())}</li>'
            for objectif in fiche['obj']
            if not objectif.rstrip().endswith(':')
        )
        cartes.append(f'''    <article data-code-qualiof="{code}">
        <p><strong>{reperes[code]}</strong></p>
        <h3><a class="lien-texte" href="{h.escape(lien, quote=True)}">{h.escape(fiche['titre'])}</a></h3>
        <p><strong>Durée</strong> {duree(fiche['heures'])}</p>
        <p><strong>Public</strong><br>{fiche['public']}</p>
        <details><summary>Objectifs du parcours</summary><ul class="points">{objectifs}</ul></details>
      </article>''')
    return '\n'.join(cartes)


chemin_chatgpt = 'formation-chatgpt-immobilier/'
titre_chatgpt = "Formation ChatGPT pour les professionnels de l'immobilier"
intro_chatgpt = "Appliquez ChatGPT à vos méthodes de transaction."
SCRIPTS_PAGE[chemin_chatgpt] = ['copier.js']
ecrire(chemin_chatgpt,
 'Formation ChatGPT immobilier | Start Academia',
 "Apprenez à utiliser ChatGPT pour prospecter, préparer vos rendez-vous, rédiger vos annonces et suivre vos clients. Découvrez nos formations IA pour l'immobilier.",
 titre_chatgpt,
 intro_chatgpt,
 '''  <div class="bloc" id="parcours-chatgpt">
    <h2>Choisir le parcours adapté à votre activité</h2>
    <p>Nous sommes d'abord des professionnels de l'immobilier. Notre objectif n'est pas de faire de vous un expert de ChatGPT, mais de vous aider à devenir un meilleur professionnel de l'immobilier grâce à lui.</p>
    <p>ChatGPT vous aide à préparer vos échanges et à structurer votre travail. Vous gardez la responsabilité des informations et des conseils transmis à vos clients.</p>
    <p>Les durées ci-dessous sont celles des parcours IA complets. Consultez les programmes pour repérer les exercices consacrés à ChatGPT et les autres outils abordés.</p>
    <div class="parcours-chatgpt">
''' + cartes_chatgpt_immobilier() + '''
    </div>
    <p><a class="lien-texte" href="/formations/">Voir le catalogue et les autres parcours qui intègrent ChatGPT</a>.</p>
    <p><a class="lien-texte" href="/formation-ia-immobilier/">Comparer les usages des outils IA dans l'immobilier</a> · <a class="lien-texte" href="/formation-ia-nice/">Formation IA à Nice</a> · <a class="lien-texte" href="/formation-claude-immobilier/">Découvrir les usages de Claude</a>.</p>
  </div>
  <div class="bloc">
    <h2>Cinq façons d'utiliser ChatGPT dans l'immobilier</h2>
    <p>Ces exemples montrent comment travailler sur une situation de transaction. Les fiches ci-dessus précisent ce qui est enseigné dans chaque parcours.</p>
    <h3>Préparer une annonce immobilière</h3>
    <p>Un nouveau mandat doit être publié. Donnez à ChatGPT les caractéristiques vérifiées du bien pour obtenir un brouillon et une version courte. Contrôlez les faits et les mentions applicables avant diffusion. <a class="lien-texte" href="/ia-annonce-immobiliere/">Voir le guide des annonces</a>.</p>
    <h3>Faire un compte rendu de suivi vendeur</h3>
    <p>Après plusieurs visites, le vendeur attend un point clair. À partir de notes fictives ou autorisées, demandez à ChatGPT de séparer les retours observés, les hypothèses et les prochaines actions. Relisez le compte rendu, vérifiez les chiffres et validez les suites proposées. <a class="lien-texte" href="/ia-visite-immobiliere/">Voir le guide du suivi après visite</a>.</p>
    <h3>Préparer un rendez-vous d'estimation</h3>
    <p>Vous préparez un premier rendez-vous. Demandez à ChatGPT une trame de questions et une liste de pièces à vérifier. Contrôlez ensuite les comparables, leurs dates et les caractéristiques du bien avant d'établir votre avis de valeur. <a class="lien-texte" href="/ia-estimation-immobiliere/">Voir le guide de l'estimation</a>.</p>
    <h3>Synthétiser un document immobilier</h3>
    <p>Un acquéreur vous interroge sur des travaux en copropriété. À partir d'un extrait fictif ou autorisé, demandez une synthèse séparant faits, points à confirmer et questions au syndic. Relisez les documents originaux et vérifiez les dates, pages et décisions citées. <a class="lien-texte" href="/pv-assemblee-generale-gemini-notebook/">Voir la méthode de lecture des PV d'AG</a>.</p>
    <h3>Préparer un contact de prospection vendeur</h3>
    <p>Vous avez repéré un sujet utile pour les propriétaires d'un quartier. Demandez à ChatGPT un premier message à partir de faits vérifiés, avec une proposition de prise de contact. Vérifiez le contexte, les règles de prospection et le droit d'utiliser les coordonnées avant tout envoi. <a class="lien-texte" href="/ia-prospection-immobiliere/">Voir le guide de prospection</a>.</p>
  </div>
  <div class="bloc b-prompt" id="prompt-annonce">
    <h2>Prompt à copier pour rédiger une annonce immobilière</h2>
    <p>Exemple entièrement fictif. Copiez le prompt et testez-le tel quel.</p>
    <pre class="prompt-bloc">Rôle : tu aides un conseiller immobilier à préparer un brouillon d'annonce de vente.
Contexte fictif : appartement de 3 pièces à Clairval-sur-Orme, commune imaginaire. Surface de 64 m², au 2e étage, balcon exposé ouest, cuisine séparée. Prix affiché de 248 000 €. Ces caractéristiques sont les seules données disponibles.
Tâche : rédige un titre et un brouillon commercial qui mettent en valeur les faits, puis une version courte en deux phrases. N'invente aucune caractéristique. N'ajoute ni distance, ni équipement, ni information sur l'immeuble qui ne figure dans les données.
Format : titre, brouillon, version courte, puis liste « À compléter ou à vérifier avant diffusion ». Identifie les informations manquantes et les mentions à contrôler, notamment les honoraires, le DPE et les informations sur la copropriété. Signale chaque donnée absente comme « à vérifier ».</pre>
  </div>
  <div class="bloc">
    <h2>Vérifier les réponses et protéger les dossiers clients</h2>
    <p>Utilisez les outils et comptes autorisés par votre agence. Limitez les données au nécessaire et retirez les éléments identifiants inutiles, y compris dans les pièces jointes. En cas de doute sur la confidentialité, testez la méthode sur un dossier fictif.</p>
    <p>Une réponse convaincante peut contenir des erreurs ou des détails inventés. Vérifiez toujours les caractéristiques du bien, les chiffres et les citations dans les sources. Faites valider les questions juridiques par un professionnel habilité.</p>
  </div>
  <div class="bloc">
    <h2>Accompagnement et possibilités de financement</h2>
    <p>Nous vous accompagnons dans vos démarches de financement. Une prise en charge peut être possible selon votre situation, le parcours et les critères de votre financeur. Le montant accordé dépend de sa décision.</p>
    <p><a class="lien-texte" href="/financement-formation-auto-entrepreneur/">Lire le guide du financement</a> · <a class="lien-texte" href="/financement-formation-immobilier/#simulateur-financement">Découvrir les possibilités de financement</a>.</p>
    <p><a class="lien-texte" href="#parcours-chatgpt">Comparer les parcours</a>.</p>
  </div>''',
 [("Quels parcours enseignent ChatGPT chez Start Academia&nbsp;?", "Les parcours affichés sur cette page sont issus du catalogue public et leur programme cite ChatGPT. Consultez chaque fiche pour connaître les exercices, les autres outils abordés et les conditions du parcours."),
  ("Quel parcours choisir pour les annonces ou le suivi vendeur&nbsp;?", "Si votre priorité est la rédaction d’annonces ou le suivi vendeur, consultez le programme du parcours présenté pour ce besoin. Comparez les fiches si vous souhaitez travailler d’autres étapes de la transaction."),
  ("Quel compte ChatGPT faut-il prévoir&nbsp;?", "Consultez les prérequis de la fiche du parcours retenu. Vous pouvez vérifier les conditions d’usage du compte lors de l’appel découverte."),
  ("Puis-je utiliser des documents clients&nbsp;?", "Vérifiez les règles de votre agence et les conditions d’utilisation de l’outil. N’utilisez que des documents et des données autorisés, en limitant les informations transmises au strict nécessaire."),
  ("Comment vérifier mes possibilités de financement&nbsp;?", "Consultez le guide du financement ou échangez avec nous lors de l’appel découverte. L’accord et le montant dépendent de votre situation, du parcours et de la décision du financeur.")],
 libelle_appel="Échanger sur mon projet de formation")

# Préserver les retours à la ligne du bandeau pendant le chargement des polices.
page_chatgpt = racine / chemin_chatgpt / 'index.html'
html_chatgpt = page_chatgpt.read_text()
style_chatgpt = '''<style>
.page-tete-chatgpt h1 { font-size: clamp(2.6rem, 6vw, 4.5rem); text-wrap: wrap; }
.page-tete-chatgpt h1 > span { display: block; }
.page-tete-chatgpt .promesse { max-width: none; }
.chatgpt-actions { display: flex; flex-wrap: wrap; gap: 8px; }
@media (min-width: 740px) {
  .chatgpt-actions .chatgpt-decouvrir { width: 280px; }
  .chatgpt-actions .action:last-child { width: 392px; }
}
.parcours-chatgpt { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); gap: 16px; }
.parcours-chatgpt article { min-width: 0; border: 1px solid rgb(47 68 206 / .18); border-radius: 14px; padding: 16px; }
.parcours-chatgpt article p { margin-block: 0 8px; }
/* Les halos deviennent transparents avant ces limites. Garder les points répétés sur toute la section. */
.texte-page:not(.page-catalogue) {
  background-size: 100% 380px, 100% 900px, 24px 24px;
  background-repeat: no-repeat, no-repeat, repeat;
}
#parcours-chatgpt { scroll-margin-top: 85px; }
@media (max-width: 640px) {
  .page-tete-chatgpt h1 > span > span { display: block; }
}
</style>
'''
titre_chatgpt_html = """<span><span>Formation</span> ChatGPT</span> <span>pour les <span>professionnels</span></span> <span>de l'immobilier</span>"""
appel_chatgpt = f'<a class="action" href="{CAL}" rel="noopener">Échanger sur mon projet de formation{fl}</a>'
decouvrir_chatgpt = f'<a class="action chatgpt-decouvrir" href="#parcours-chatgpt">Découvrir les formations{fl}</a>'
html_chatgpt = html_chatgpt.replace('</head>', style_chatgpt + '</head>', 1)
html_chatgpt = html_chatgpt.replace('<section class="page-tete">', '<section class="page-tete page-tete-chatgpt">', 1)
html_chatgpt = html_chatgpt.replace(f'<h1>{titre_chatgpt}</h1>', f'<h1>{titre_chatgpt_html}</h1>', 1)
html_chatgpt = html_chatgpt.replace(
    appel_chatgpt, f'<div class="chatgpt-actions">{decouvrir_chatgpt} {appel_chatgpt}</div>', 1,
)
page_chatgpt.write_text(html_chatgpt)

# ---------------------------------------------------------------- 3. Formation IA Nice
ecrire('formation-ia-nice/',
 "Formation IA immobilier à Nice et dans le 06 | Start Academia",
 "Formez votre équipe immobilière à l’IA à Nice et dans les Alpes-Maritimes. Prospection, estimation et suivi vendeur sur vos dossiers de transaction.",
 "Formation IA pour les professionnels de l’immobilier à Nice et dans les Alpes-Maritimes",
 "Formez votre équipe à l’IA sur ses dossiers de transaction.",
 '''  <div class="bloc">
    <h2>Une formation IA conçue pour les professionnels de l’immobilier</h2>
    <p>Agents, mandataires, directeurs et équipes d’agence&nbsp;: partez d’une difficulté rencontrée dans votre travail, du premier contact vendeur au suivi d’un mandat. Les exercices tiennent compte de situations du marché azuréen, comme les résidences secondaires, les biens de prestige, la clientèle internationale ou les maisons de l’arrière-pays.</p>
    <p><a class="lien-texte" href="#applications-ia">Découvrir les applications métier</a>. Pour un parcours de transaction, de management ou de formation continue plus large, consultez aussi nos <a class="lien-texte" href="/formation-immobilier-nice/">formations immobilières à Nice</a>.</p>
  </div>
  <div class="bloc">
    <h2>Ce que vous apprenez sur vos propres dossiers</h2>
    <p>Apportez par exemple un bien à estimer, une annonce à retravailler ou un dossier vendeur à préparer. Vous apprenez à donner le bon contexte à l’outil, à vérifier ses réponses avec vos sources métier, puis à adapter le résultat avant de l’utiliser avec un client.</p>
  </div>
  <div class="bloc" id="applications-ia">
    <h2>Les applications concrètes de l’IA dans la transaction</h2>
    <ul class="points">
      <li><strong>Prospection vendeurs et analyse du marché.</strong> Analysez un secteur à partir des données DVF et préparez des courriers, messages ou scripts d’appel adaptés aux propriétaires.</li>
      <li><strong>Estimation et mandat exclusif.</strong> Constituez un dossier d’adresse, sélectionnez des comparables pour étayer votre avis de valeur et préparez l’argumentaire du rendez-vous vendeur.</li>
      <li><strong>Suivi vendeur, annonces et communication.</strong> Préparez un bilan de commercialisation ou une relance. Rédigez des annonces en vérifiant les mentions obligatoires, puis déclinez-les pour une clientèle francophone ou étrangère, notamment en anglais ou en italien.</li>
      <li><strong>Découverte acquéreur et recherche immobilière.</strong> Structurez les critères issus de l’entretien, sélectionnez les biens à présenter et préparez les comptes rendus de visite ou les éléments de négociation.</li>
      <li><strong>Organisation et automatisation du travail.</strong> Repérez les tâches répétitives, préparez des modèles réutilisables et, selon le parcours, travaillez l’automatisation de séquences de prospection ou de suivi.</li>
    </ul>
    <p>Retrouvez les méthodes et exemples dans les <a class="lien-texte" href="/guides/">guides pratiques IA et immobilier</a>. Pour explorer le programme métier dans son ensemble, consultez la <a class="lien-texte" href="/formation-ia-immobilier/">formation IA pour les professionnels de l’immobilier</a>.</p>
  </div>
  <div class="bloc">
    <h2>Comment se déroule une session de formation&nbsp;?</h2>
    <p>Lors de l’appel découverte, nous faisons le point sur les tâches à travailler et le niveau des participants. En session, les formateurs présentent la méthode, puis vous l’appliquez à vos dossiers. La modalité figure sur la fiche de chaque programme.</p>
    <p><a class="lien-texte" href="#formats-ia">Comparer les formats de formation IA</a>.</p>
  </div>
  <div class="bloc" id="formats-ia">
    <h2>Les différents formats et niveaux de formation</h2>
    <p>Les parcours peuvent être adaptés en version débutant ou avancée. Le catalogue propose notamment les formats suivants&nbsp;:</p>
    <ul class="points">
      <li><a class="lien-texte" href="/formations/formation-ia-conseillers-immobiliers-8h/">Formation IA immobilier en 8&nbsp;heures</a>&nbsp;: premiers prompts, prospection avec les données DVF et préparation de la relation vendeur.</li>
      <li><a class="lien-texte" href="/formations/formation-ia-conseillers-immobiliers-16h/">Formation IA immobilier en 16&nbsp;heures</a>&nbsp;: pratiques de prospection et de relation vendeur avec ChatGPT, Gamma et les données DVF.</li>
      <li><a class="lien-texte" href="/formations/formation-ia-conseillers-immobiliers-72h/">Formation IA immobilier en 72&nbsp;heures</a>&nbsp;: parcours approfondi qui va des premiers prompts aux assistants et aux séquences automatisées.</li>
    </ul>
    <p>Pour un projet d’équipe, consultez la <a class="lien-texte" href="/formation-ia-directeur-agence-immobiliere/">formation IA pour directeurs d’agence</a> ou la <a class="lien-texte" href="/formation-ia-reseau-mandataires/">formation IA pour les réseaux de mandataires</a>.</p>
  </div>
  <div class="bloc">
    <h2>ChatGPT, Claude et les outils métier utilisés</h2>
    <p>Le choix dépend de la tâche. La <a class="lien-texte" href="/formation-chatgpt-immobilier/">formation ChatGPT immobilier</a> travaille notamment les annonces, la prospection et les comptes rendus. La <a class="lien-texte" href="/formation-claude-immobilier/">formation Claude immobilier</a> couvre aussi le travail sur des documents longs, dont les procès-verbaux de copropriété.</p>
    <p>Selon les exercices, nous utilisons aussi Gemini, Gemini Notebook, Gamma et nos outils métier&nbsp;: dossier d’adresse, localisateur, analyse comparative de marché, profil vendeur et assistant juridique.</p>
  </div>
  <div class="bloc">
    <h2>Nos formateurs et notre expérience immobilière</h2>
    <p>Les <a class="lien-texte" href="/#equipe">formateurs de Start Academia</a> ont exercé dans la transaction sur la Côte d’Azur. Ils sont basés à Cagnes-sur-Mer et à Antibes et s’appuient sur les dossiers des participants pour travailler les usages qui comptent dans leur agence.</p>
  </div>
  <div class="bloc">
    <h2>Nos interventions à Nice et dans les Alpes-Maritimes</h2>
    <p>Nous formons les équipes immobilières du département. De Nice à Menton, nous nous déplaçons notamment à Villefranche-sur-Mer, Beausoleil et Roquebrune-Cap-Martin. À l’ouest de Nice, nous intervenons à Saint-Laurent-du-Var et à Cagnes-sur-Mer, où se trouve notre siège.</p>
    <p>Du côté d’Antibes et de Cannes, nous intervenons aussi à Juan-les-Pins, Vallauris et Golfe-Juan, au Cannet et à Mandelieu-la-Napoule. Autour de Sophia Antipolis, nous nous déplaçons à Valbonne, Biot et Mougins. Nous accompagnons également les équipes de Grasse, Vence, Carros et de l’arrière-pays.</p>
  </div>
  <div class="bloc">
    <h2>Références locales et résultats</h2>
    <p>Parmi les agences de la Côte d’Azur qui nous ont fait confiance figurent Century 21 Albert 1er, Century 21 Azurim, Century 21 Villas d’Azur, Orpi MCH Immobilier, Akorimmo, Riviera King, L’Agence Signature, Octantimmo, Agence Bristol et Marclé Real Estate.</p>
    <p data-qualiof-bloc="apprenantsFormes">Start Academia a formé <strong data-qualiof="apprenantsFormes">240</strong> professionnels de l’immobilier.</p>
    <p data-qualiof-bloc="note5">La satisfaction mesurée dans les questionnaires de fin de formation est de <strong data-qualiof="note5">4,9</strong> sur 5.</p>
    <p>Consultez les <a class="lien-texte" href="/resultats/">résultats et avis clients</a>, ou <a class="lien-texte" href="https://www.google.com/maps?cid=14911917268621468356" rel="noopener">lisez les avis directement sur Google</a>.</p>
  </div>
  <div class="bloc">
    <h2>Financement et formation continue ALUR</h2>
    <p>Start Academia est un organisme certifié <strong>Qualiopi</strong>&nbsp;: <a class="lien-texte" href="/documents/certificat-qualiopi.pdf">voir le certificat</a>. Les formations centrées sur votre activité de transaction donnent lieu à une attestation pour vos heures de formation continue. <a class="lien-texte" href="/formation-loi-alur/">Consulter les modalités de la formation loi ALUR</a>.</p>
    <p>Le tarif démarre à <strong>42&nbsp;€&nbsp;HT de l’heure</strong>, sur devis après l’appel découverte. Selon votre statut et les conditions du financeur, une prise en charge par votre OPCO ou votre fonds d’assurance formation (<a class="lien-texte" href="/financement-formation-auto-entrepreneur/">AGEFICE, FIF PL</a>) peut être possible. Ces formations ne sont pas éligibles au CPF à ce jour.</p>
    <p><a class="lien-texte" href="/financement-formation-immobilier/#simulateur-financement">Vérifier mes possibilités de financement</a>.</p>
  </div>
''',
 [("Où ont lieu les formations IA immobilier dans les Alpes-Maritimes&nbsp;?", "Le catalogue précise la modalité de chaque programme. Le lieu et les dates sont précisés lors de l’appel découverte."),
  ("La formation est-elle réservée aux agences&nbsp;?", "Non. Nous formons aussi les mandataires et agents commerciaux indépendants, ainsi que les directeurs d’agence."),
  ("La formation IA compte-t-elle dans les heures loi ALUR&nbsp;?", "Nos formations portent sur votre activité de transaction et donnent lieu à une attestation de formation continue. Lors de l’appel découverte, nous faisons le point sur vos heures restantes."),
  ("La formation est-elle finançable&nbsp;?", "Une prise en charge par votre OPCO ou votre fonds d’assurance formation (AGEFICE, FIF PL) peut être possible selon votre statut et les conditions du financeur. Start Academia est certifié Qualiopi. Ces formations ne sont pas éligibles au CPF à ce jour."),
  ("Faut-il un niveau particulier en informatique&nbsp;?", "Non. Chaque parcours existe en version débutant et en version avancée."),
  ("Combien coûte une formation IA à Nice&nbsp;?", "À partir de 42 € HT de l’heure. Le devis est établi après l’appel découverte, selon le parcours retenu et les besoins de votre équipe."),
  ("Intervenez-vous à Antibes, Cannes ou Menton&nbsp;?", "Oui. Nous intervenons dans toutes les communes des Alpes-Maritimes, sur le littoral et dans l’arrière-pays.")],
 libelle_appel="Préparer une formation IA pour mon agence")


# ---------------------------------------------------------------- Formation immobilière continue à Nice et dans le 06
ecrire('formation-immobilier-nice/',
 "Formation immobilier à Nice : transaction et ALUR | Start Academia",
 "Formation continue à Nice et dans le 06 pour agents immobiliers, mandataires et agences : prospection, mandat, négociation et loi ALUR.",
 "Formation continue en immobilier à Nice et dans les Alpes-Maritimes",
 "Agents, mandataires, directeurs et équipes d’agence : travaillez la transaction, la loi ALUR et le pilotage.",
 '''  <div class="bloc">
    <h2>À qui s’adressent nos formations&nbsp;?</h2>
    <ul class="points">
      <li><strong>Agents et mandataires indépendants</strong>&nbsp;: structurer leur prospection, préparer les rendez-vous vendeurs ou améliorer leur suivi client.</li>
      <li><strong>Équipes d’agence</strong>&nbsp;: partager des méthodes pour qualifier un acquéreur, préparer une visite ou présenter une offre.</li>
      <li><strong>Directeurs et managers</strong>&nbsp;: choisir les compétences à développer et organiser le suivi de leur équipe.</li>
    </ul>
    <p>Les formations s’adressent aux professionnels en activité ou qui démarrent leur activité. Il s’agit de formation continue. Les cursus diplômants, comme le BTS Professions immobilières, relèvent des établissements d’enseignement.</p>
  </div>
  <div class="bloc">
    <h2>Développer sa performance commerciale immobilière</h2>
    <p>Choisissez l’étape qui freine votre activité : générer des contacts vendeurs, faire accepter un avis de valeur ou mieux conduire une négociation. Les exercices partent de vos dossiers et de situations rencontrées sur le marché azuréen, comme la vente d’un bien en copropriété ou les échanges avec une clientèle internationale.</p>
    <p><a class="lien-texte" href="#transaction">Découvrir les programmes de transaction</a>.</p>
  </div>
  <div class="bloc" id="transaction">
    <h2>Prospection, estimation, mandat exclusif et négociation</h2>
    <ul class="points">
      <li><strong>Prospection et négociation.</strong> Le <a class="lien-texte" href="/formations/formation-prospection-negociation-immobiliere/">cycle de prospection et négociation immobilière</a> couvre la recherche de contacts vendeurs, la qualification des prospects, la relation client et la négociation d’une offre.</li>
      <li><strong>Estimation et mandat exclusif.</strong> La <a class="lien-texte" href="/formations/formation-mandat-exclusif-pilotage/">formation mandat exclusif et pilotage</a> travaille le rendez-vous d’estimation, la présentation des honoraires, les objections et le suivi de l’activité.</li>
      <li><strong>Prospection foncière avec Cadastre.com.</strong> La <a class="lien-texte" href="/formations/formation-cadastre-com/">formation de niveau 1</a> couvre la recherche foncière et la prospection ciblée. Le <a class="lien-texte" href="/formations/#formation-logiciel-cadastre-com-level-2-pour-les-professionnels-confirmes">niveau 2</a> approfondit les fonctionnalités de l’outil.</li>
      <li><strong>Prospection à partir des DPE.</strong> En formation, vous travaillez sur votre secteur pour repérer les biens concernés et préparer un courrier ou un dossier pour le propriétaire. <a class="lien-texte" href="/ia-prospection-immobiliere/">Voir la méthode de prospection immobilière</a>.</li>
      <li><strong>Investissement locatif.</strong> Le programme de conseil aux investisseurs aborde l’analyse du marché locatif, l’évaluation de la rentabilité, la rénovation énergétique et la sécurisation de la location.</li>
    </ul>
    <p>Pour comparer les durées, les publics et les programmes, <a class="lien-texte" href="/formations/">consultez le catalogue des formations</a>.</p>
  </div>
  <div class="bloc">
    <h2>Formation continue et obligations ALUR</h2>
    <p>Vérifiez les heures qu’il vous reste à effectuer et les sujets à couvrir, notamment la déontologie et la non-discrimination. Le parcours se construit selon votre situation et les formations déjà suivies. Une attestation est remise pour les heures de formation suivies.</p>
    <p><a class="lien-texte" href="/formation-loi-alur/">Consulter les formations obligatoires</a> et les modalités du parcours loi ALUR.</p>
  </div>
  <div class="bloc">
    <h2>Pilotage et management d’agence</h2>
    <p>Pour une équipe, le point de départ peut être le choix des indicateurs à suivre, la préparation des entretiens individuels ou l’organisation de l’activité commerciale. Si le besoin porte sur l’organisation dans la durée, le <a class="lien-texte" href="/coaching-pour-directeur-dagence-immobiliere-dans-le-06/">coaching de directeur d’agence immobilière</a> associe un audit de direction et un suivi des priorités de l’agence.</p>
  </div>
  <div class="bloc">
    <h2>Intelligence artificielle appliquée à l’immobilier</h2>
    <p>L’IA peut aider à préparer un rendez-vous vendeur, structurer un compte rendu ou rédiger une relance. Si votre priorité est la prise en main de ces outils sur vos propres dossiers, Start Academia propose un parcours dédié dans le 06.</p>
    <p><a class="lien-texte" href="/formation-ia-nice/">Découvrir les formations IA</a> pour agents immobiliers à Nice et dans les Alpes-Maritimes.</p>
  </div>
  <div class="bloc">
    <h2>Formats et zone d’intervention</h2>
    <p>Nous formons les équipes immobilières à Nice et dans les Alpes-Maritimes. De Nice à Menton, nous nous déplaçons notamment à Villefranche-sur-Mer, Beausoleil et Roquebrune-Cap-Martin. À l’ouest de Nice, nous intervenons à Saint-Laurent-du-Var et à Cagnes-sur-Mer, où se trouve notre siège.</p>
    <p>Du côté d’Antibes et de Cannes, nous intervenons aussi à Juan-les-Pins, à Vallauris et Golfe-Juan, au Cannet et à Mandelieu-la-Napoule. Autour de Sophia Antipolis, nous nous déplaçons à Biot, Mougins et Valbonne. Nous accompagnons également les équipes de Grasse, Vence, Carros et de l’arrière-pays.</p>
    <p>Le calendrier dépend du programme. La modalité figure sur sa fiche dans le catalogue.</p>
  </div>
  <div class="bloc">
    <h2>Références locales, tarifs et financements</h2>
    <p>Les <a class="lien-texte" href="/#equipe">formateurs de Start Academia</a> ont exercé dans la transaction sur la Côte d’Azur. Parmi les agences de la Côte d’Azur qui nous ont fait confiance figurent Century 21 Albert 1er, Century 21 Azurim, Century 21 Villas d’Azur, Orpi MCH Immobilier, Akorimmo, Riviera King, L’Agence Signature, Octantimmo, Agence Bristol et Marclé Real Estate.</p>
    <p>Consultez les <a class="lien-texte" href="/resultats/">résultats et avis clients</a>, ou <a class="lien-texte" href="https://www.google.com/maps?cid=14911917268621468356" rel="noopener">lisez les avis directement sur Google</a>. Start Academia est un organisme certifié <strong>Qualiopi</strong>&nbsp;: <a class="lien-texte" href="/documents/certificat-qualiopi.pdf">voir le certificat</a>.</p>
    <p data-qualiof-bloc="apprenantsFormes">Start Academia a formé <strong data-qualiof="apprenantsFormes">274</strong> agents et collaborateurs.</p>
    <p>Le tarif démarre à <strong>42&nbsp;€&nbsp;HT de l’heure</strong>. Le devis est établi après l’appel découverte. Selon votre statut et les conditions du financeur, une prise en charge par votre OPCO ou votre fonds d’assurance formation (<a class="lien-texte" href="/financement-formation-auto-entrepreneur/">AGEFICE, FIF PL</a>) peut être possible. <a class="lien-texte" href="/financement-formation-immobilier/#simulateur-financement">Consulter les options de financement des formations</a>.</p>
  </div>
''',
 [("Par quel parcours commencer quand on est déjà agent immobilier&nbsp;?", "Commencez par l’étape que vous souhaitez améliorer : prospection, estimation, mandat, négociation ou suivi. L’appel découverte permet de choisir le programme et le format selon vos besoins."),
  ("Préparez-vous au BTS ou à un diplôme de l’immobilier&nbsp;?", "Non. Start Academia propose de la formation professionnelle continue pour les agents, mandataires et équipes d’agence. Pour préparer un diplôme, adressez-vous à un établissement d’enseignement."),
  ("Intervenez-vous en dehors de Nice&nbsp;?", "Oui, nous accompagnons les équipes des Alpes-Maritimes, par exemple à Antibes, Cannes, Cagnes-sur-Mer, Grasse, au Cannet, à Menton ou à Sophia Antipolis. Le catalogue précise la modalité de chaque programme."),
  ("Combien coûte une formation immobilière&nbsp;?", "À partir de 42 € HT de l’heure. Le devis est établi après l’appel découverte. Une prise en charge peut être possible auprès de votre OPCO ou de votre fonds d’assurance formation, selon votre situation et les conditions du financeur. Ces formations ne sont pas éligibles au CPF à ce jour."),
  ("Comment justifier les heures de formation suivies&nbsp;?", "Une attestation est remise pour les heures suivies. Le choix du parcours tient compte de vos besoins et des heures de formation continue qu’il vous reste à effectuer.")],
 libelle_appel="Définir le parcours de formation de votre agence")

# ---------------------------------------------------------------- 5. Loi ALUR (enrichie, audit du 7 nov. 2026)
ecrire('formation-loi-alur/',
 'Formation loi ALUR à Nice | Start Academia',
 'Formation loi ALUR à Nice et dans le 06 : 14 h par an, déontologie, non-discrimination. Agents et mandataires, dès 42 € HT/h, certifié Qualiopi.',
 'Formation loi ALUR pour les agents immobiliers, à Nice et dans le 06.',
 "Validez vos heures de formation continue obligatoires avec des formations utiles dès le lendemain, sur votre métier et vos vrais dossiers.",
 '''  <div class="bloc">
    <h2>Où en êtes-vous de vos 42&nbsp;heures&nbsp;?</h2>
    <p class="plan-intro">La loi demande 42 heures de formation continue sur 3 ans, dont 2 heures de déontologie et 2 heures sur la non-discrimination. Réglez ce que vous avez déjà fait&nbsp;: ce qui reste s'affiche.</p>
    <div class="alur">
      <div class="alur-saisie">
        <p class="plan-champ"><label for="al-h">Heures déjà suivies sur vos 3 ans <strong id="al-hv">0&nbsp;h</strong></label><input id="al-h" type="range" min="0" max="42" step="1" value="0"></p>
        <fieldset class="puces"><legend>Déjà faites sur ces 3 ans</legend><label><input type="checkbox" id="al-deo"><span>2 h de déontologie</span></label><label><input type="checkbox" id="al-dis"><span>2 h de non-discrimination</span></label></fieldset>
        <fieldset class="puces"><legend>Votre renouvellement arrive dans</legend><label><input type="radio" name="al-quand" value="3"><span>Plus de 2 ans</span></label><label><input type="radio" name="al-quand" value="2"><span>1 à 2 ans</span></label><label><input type="radio" name="al-quand" value="1"><span>Moins d'un an</span></label></fieldset>
      </div>
      <div class="alur-scene" hidden>
        <div class="offre-barre" aria-hidden="true"><i class="offre-pleine"></i><i class="offre-vide"></i></div>
        <p class="alur-reste" aria-live="polite"></p>
        <p class="alur-texte"></p>
        <p class="alur-suite"><a class="lien-texte" href="/formations/#non-discrimination-tracfin-et-deontologie">Le module Non-discrimination, Tracfin et déontologie (8&nbsp;h)</a> <a class="lien-texte alur-finance" href="/financement-formation-immobilier/#simulateur" data-suivi="alur-financement">Voir mon financement</a></p>
      </div>
    </div>
    <p class="freins-note">Repère indicatif, calculé sur ce que vous indiquez (décret n°&nbsp;2016-173 du 18 février 2016, complété par le décret n°&nbsp;2020-1259 du 14 octobre 2020). Le décompte qui fait foi est celui de vos attestations, au renouvellement de votre carte ou de votre habilitation.</p>
  </div>
  <div class="bloc">
    <h2>Ce que la loi vous demande</h2>
    <p>Depuis la loi ALUR du 24 mars 2014, les professionnels de l'immobilier doivent suivre une formation continue. Son contenu est fixé par le décret n°&nbsp;2016-173 du 18 février 2016, complété par le décret n°&nbsp;2020-1259 du 14 octobre 2020.</p>
    <ul class="points">
      <li><strong>Durée</strong>&nbsp;: 14 heures par an, ou 42 heures au cours de 3 années consécutives d'exercice.</li>
      <li><strong>Thèmes obligatoires sur 3 ans</strong>&nbsp;: au moins 2 heures sur la déontologie et au moins 2 heures sur la non-discrimination dans l'accès au logement.</li>
      <li><strong>Contenu</strong>&nbsp;: les formations doivent avoir un lien direct avec l'activité professionnelle exercée.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>Qui est concerné</h2>
    <ul class="points">
      <li>Les titulaires de la carte professionnelle (transaction, gestion, syndic) et les directeurs d'établissement.</li>
      <li>Les collaborateurs habilités à négocier pour le compte de l'agence, salariés ou non&nbsp;: négociateurs salariés, agents commerciaux, mandataires.</li>
    </ul>
    <p>Le titulaire de la carte justifie ses heures lors du renouvellement de sa carte, tous les 3 ans. Il lui revient aussi de vérifier que ses collaborateurs ont suivi leurs propres heures avant de renouveler leur attestation d'habilitation.</p>
  </div>
  <div class="bloc">
    <h2>Ce que nous vous proposons</h2>
    <ul class="points">
      <li><strong>Des heures qui servent à vendre.</strong> Prospection, estimation, mandat, découverte, visite, négociation, suivi&nbsp;: chaque module travaille une étape de votre métier, avec l'IA et nos outils maison.</li>
      <li><strong>Sur mesure.</strong> Le programme et la durée sont fixés avec vous selon vos besoins et les heures qu'il vous reste à faire.</li>
      <li><strong>Modalité du programme.</strong> Consultez la fiche correspondante dans le catalogue.</li>
      <li><strong>Une attestation</strong> de formation remise à chaque participant, à conserver pour le renouvellement de la carte ou de l'attestation.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>Exemple de parcours de 14 heures</h2>
    <p>Un parcours se construit avec vous. À titre d'exemple, sur deux journées de 7 heures&nbsp;:</p>
    <ol class="points numerotes">
      <li><strong>Jour 1, rentrer des mandats</strong>&nbsp;: prospection de secteur, dossier d'adresse, préparation du rendez-vous vendeur, estimation argumentée.</li>
      <li><strong>Jour 2, vendre et suivre</strong>&nbsp;: annonces conformes, découverte acquéreur, visite, négociation et suivi client, avec les bons réflexes pour protéger les données de vos clients.</li>
    </ol>
    <p>Chaque séquence part d'un cas réel de votre agence, avec un exercice pratique et un livret tactique pour réutiliser les méthodes au quotidien.</p>
    <p><strong>Déontologie et non-discrimination couvertes.</strong> Pour les heures obligatoires, nous proposons le module <a href="/formations/#non-discrimination-tracfin-et-deontologie">Non-discrimination, Tracfin et déontologie</a> (8&nbsp;h), à intégrer à votre parcours.</p>
  </div>
  <div class="bloc">
    <h2>Votre formation loi ALUR à Nice et dans les Alpes-Maritimes</h2>
    <p>Nous accompagnons les professionnels partout dans le 06&nbsp;: Nice, Antibes, Cannes, Cagnes-sur-Mer, Grasse, Le Cannet, Menton, Saint-Laurent-du-Var, Vallauris, Mandelieu-la-Napoule et l'arrière-pays.</p>
    <p>Dans les Alpes-Maritimes, la carte professionnelle est délivrée et renouvelée par la CCI Nice Côte d'Azur&nbsp;: c'est à elle que vous présenterez vos attestations tous les 3 ans. <a class="lien-texte" href="/formation-immobilier-nice/">Nos formations immobilier à Nice et dans le 06</a></p>
  </div>
  <div class="bloc">
    <h2>À distance ou en présentiel&nbsp;?</h2>
    <p>Le texte n'impose pas de format&nbsp;: une formation suivie à distance compte autant qu'une formation en salle, si elle remplit les conditions de durée et de contenu. Pour nos formations, consultez la modalité indiquée sur la fiche du programme.</p>
  </div>
''' + GARANTIES,
 [("Combien d'heures de formation loi ALUR faut-il faire&nbsp;?", "14 heures par an, ou 42 heures au cours de 3 années consécutives d'exercice. Sur ces 3 années, au moins 2 heures doivent porter sur la déontologie et au moins 2 heures sur la non-discrimination dans l'accès au logement."),
  ("Une formation à l'IA compte-t-elle pour la loi ALUR&nbsp;?", "Oui, si elle a un lien direct avec votre activité professionnelle. Nos formations sont appliquées à la transaction immobilière (prospection, estimation, mandat, vente) et donnent lieu à une attestation."),
  ("La formation loi ALUR peut-elle se faire à distance&nbsp;?", "Oui. Le texte n'impose pas de format : une formation à distance compte dès lors qu'elle respecte les conditions de durée et de contenu."),
  ("Les agents commerciaux et mandataires sont-ils concernés&nbsp;?", "Oui. Toutes les personnes habilitées à négocier pour le compte du titulaire de la carte, salariées ou non, doivent suivre la formation continue."),
  ("Qui contrôle les heures de formation&nbsp;?", "La CCI, lors du renouvellement de la carte professionnelle tous les 3 ans. Le titulaire de la carte vérifie de son côté les heures de ses collaborateurs."),
  ("Où suivre sa formation loi ALUR à Nice&nbsp;?", "La modalité figure dans le catalogue. Start Academia est installé à Cagnes-sur-Mer et forme les équipes d'agence comme les mandataires indépendants, avec une attestation pour chaque participant."),
  ("Combien coûte une formation loi ALUR&nbsp;?", "À partir de 42 € HT de l'heure, soit à partir de 588 € pour 14 heures. Le devis précis est établi après l'appel découverte, et la formation peut être prise en charge par votre OPCO ou votre fonds d'assurance formation."),
  ("Comment financer sa formation loi ALUR&nbsp;?", "L’agence peut solliciter son OPCO pour ses salariés. Les indépendants peuvent se tourner vers leur fonds d’assurance formation. La prise en charge dépend de l’accord du financeur. Start Academia est certifié Qualiopi. Nos formations ne sont pas éligibles au CPF à ce jour.")],
)


# ---------------------------------------------------------------- 4. Financement (reprend l'ancienne page OPCO)
registre_financement = lire_registre()
titre_financement = "Financer une formation dans l’immobilier"
intro_financement = ("Vérifiez votre situation, estimez votre budget AGEFICE avec votre attestation CFP "
                     "et préparez votre demande auprès du financeur compétent.")
ecrire('financement-formation-immobilier/',
 'Financement formation immobilier | Start Academia',
 "Estimez votre budget AGEFICE avec votre attestation CFP et préparez une étude de financement pour votre formation immobilière avec le FIF PL ou l’OPCO EP.",
 titre_financement,
 intro_financement,
 '''  <div class="bloc">
    <h2>Quel financeur contacter&nbsp;?</h2>
    <ul class="points">
      <li><strong>Vous êtes salarié d'une agence</strong> (négociateur salarié, assistant, manager)&nbsp;: votre employeur peut solliciter l’<strong>OPCO de l’agence</strong>, selon les critères du dispositif. Pour les agences immobilières (branche de l'immobilier), il s'agit en général de l'<strong>OPCO EP</strong>. La demande est faite par l'employeur.</li>
      <li><strong>Vous êtes agent commercial, mandataire en réseau ou auto-entrepreneur</strong>&nbsp;: identifiez le <strong>fonds d’assurance formation</strong> (FAF) indiqué sur votre attestation CFP.</li>
      <li><strong>Vous dirigez une agence</strong>&nbsp;: vérifiez le dispositif correspondant à votre statut et à celui du bénéficiaire de la formation.</li>
    </ul>
    <p><strong>Pour savoir à coup sûr de quel fonds vous dépendez</strong>, téléchargez votre <strong>attestation de contribution à la formation professionnelle</strong> dans votre espace URSSAF&nbsp;: le nom du fonds y figure.</p>
    <p><strong>Auto-entrepreneur&nbsp;?</strong> <a class="lien-texte" href="/financement-formation-auto-entrepreneur/">Consultez le guide du financement pour les indépendants</a></p>
  </div>
''' + simulateur_financement(registre_financement) + '''
  <div class="bloc" id="fif-pl">
    <h2>Préparer une demande auprès du FIF PL</h2>
    <p>Si la fiche des agents immobiliers 6831Z s’applique à votre activité, vous pouvez estimer le budget annuel théorique restant pour les formations cœur de métier. Pour les agents commerciaux, consultez les critères du FIF PL ou demandez une étude personnalisée.</p>
    <p>Préparez votre attestation CFP, votre code d’activité, le devis et le programme. Confirmez auprès du FIF PL les critères applicables à votre dossier.</p>
    <p><a class="lien-texte" href="https://fifpl.fr/" rel="noopener">Critères officiels du FIF PL</a> · <a class="lien-texte" href="/financement-formation-auto-entrepreneur/#fif-pl">Lire le guide pour les indépendants</a></p>
''' + simulateur_fifpl(registre_financement) + '''
  </div>
  <div class="bloc">
    <h2>Comment ça se passe avec nous</h2>
    <ol class="points numerotes">
      <li><strong>Appel découverte</strong>&nbsp;: on fait le point sur votre statut, vos besoins et vos heures loi ALUR.</li>
      <li><strong>Devis, programme et convention</strong>&nbsp;: vous recevez les documents exigés par votre financeur.</li>
      <li><strong>Demande de prise en charge</strong>&nbsp;: vous la déposez sur l'espace de votre OPCO ou de votre fonds, avec notre aide. Vérifiez le délai de dépôt auprès de votre financeur avant le début de la formation.</li>
      <li><strong>Formation</strong>, selon la modalité indiquée sur la fiche du programme.</li>
      <li><strong>Vous êtes indépendant</strong>&nbsp;: voyez le <a class="lien-texte" href="/financement-formation-auto-entrepreneur/">financement pour auto-entrepreneur et agent commercial</a>.</li>
      <li><strong>Attestation et facture</strong>&nbsp;: vous les transmettez à votre financeur pour le remboursement.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Et le CPF&nbsp;?</h2>
    <p>Nos formations ne sont pas éligibles au CPF à ce jour. Les heures suivies comptent en revanche dans vos <strong>14&nbsp;heures annuelles de formation continue</strong> exigées par la loi ALUR, avec attestation. <a class="lien-texte" href="/formation-loi-alur/">En savoir plus sur la loi ALUR</a></p>
  </div>
''' + PREUVES_BREF,
 [("Quand le simulateur peut-il estimer un budget AGEFICE&nbsp;?", "Si vous exercez à titre indépendant et que votre attestation CFP confirme l’AGEFICE, saisissez la CFP attestée et le budget déjà mobilisé pour la campagne indiquée. Un calcul est possible seulement si un barème vérifié est disponible pour cette campagne."),
  ("Quand le simulateur peut-il estimer un budget FIF PL&nbsp;?", "Le calcul annuel est disponible pour les agents immobiliers rattachés au FIF PL et relevant de la fiche 6831Z, pendant la période validée. Les agents commerciaux et les entreprises relevant de l’OPCO EP peuvent demander une étude personnalisée."),
  ("Comment payer ma formation&nbsp;?", "Demandez le devis et vérifiez les modalités d’avance ou de remboursement auprès du financeur. Le montant accordé sur votre notification et le prix au devis permettent de déterminer le reste à charge."),
  ("Quelles aides pour financer une formation dans l'immobilier&nbsp;?", "Les principales aides sont l'OPCO EP pour les salariés des agences, l'AGEFICE ou le FIF PL pour les indépendants et dirigeants, et le CPF pour les formations éligibles. Pour nos formations, vérifiez l’éligibilité du parcours auprès de votre OPCO ou de votre fonds. Elles ne sont pas éligibles au CPF à ce jour."),
  ("Un auto-entrepreneur ou une micro-entreprise a-t-il un OPCO&nbsp;?", "Pour votre propre formation en tant qu’indépendant, vérifiez le fonds indiqué sur votre attestation CFP dans votre espace URSSAF. Si vous employez des salariés, l’OPCO intervient selon le dispositif qui les concerne."),
  ("Quel OPCO pour une agence immobilière&nbsp;?", "Les agences de la branche de l'immobilier relèvent en général de l'OPCO EP. Il finance la formation des salariés, pas celle des agents commerciaux indépendants."),
  ("Quel montant puis-je obtenir&nbsp;?", "Votre financeur fixe le montant accordé selon la campagne, votre dossier et les dépenses retenues. Un plafond annuel ou un budget théorique ne constitue pas un accord."),
  ("Qui monte le dossier&nbsp;?", "La demande est déposée par vous ou votre employeur, mais nous fournissons tous les documents (devis, programme, convention, attestation) et nous vous guidons pas à pas."),
  ("Les formations Start Academia sont-elles éligibles au CPF&nbsp;?", "Pas à ce jour. Vérifiez la prise en charge du parcours auprès de votre financeur et consultez la fiche de la formation pour les informations sur les heures loi ALUR.")])

# Réserver la hauteur des textes du bandeau pendant le chargement des polices locales.
page_financement = racine / 'financement-formation-immobilier' / 'index.html'
style_financement = '''<style>
@media (max-width: 459px) {
  .page-tete-simulateur .promesse { min-block-size: 4lh; }
}
@media (max-width: 349px) {
  .page-tete-simulateur h1 { min-block-size: 4lh; }
  .page-tete-simulateur .promesse { min-block-size: 5lh; }
}
@media (min-width: 700px) and (max-width: 820px) {
  .page-tete-simulateur + .texte-page > .bloc:first-child .points > li:first-child > strong:first-child {
    display: block;
  }
}
</style>
'''
html_financement = page_financement.read_text()
polices_financement = ''.join(
    '<link rel="preload" as="font" type="font/woff2" crossorigin '
    f'href="/fonts/fontsource-5.3.0/ibm-plex-sans-latin-{graisse}-normal.woff2">\n'
    for graisse in (400, 600)
)
html_financement = html_financement.replace('<link rel="stylesheet" href="/styles.css">',
                                            polices_financement + '<link rel="stylesheet" href="/styles.css">', 1)
html_financement = html_financement.replace('</head>', style_financement + '</head>', 1)
html_financement = html_financement.replace('<section class="page-tete">', '<section class="page-tete page-tete-simulateur">', 1)
page_financement.write_text(html_financement)


# ================================================================ Pages cas pratiques (une étape du métier = une page)
def prompt_bloc(titre, texte):
    return f'''  <div class="bloc">
    <h2>{titre}</h2>
    <p>Copiez ce prompt dans <a class="lien-texte" href="/formation-chatgpt-immobilier/">ChatGPT</a> ou <a class="lien-texte" href="/formation-claude-immobilier/">Claude</a>, remplacez les zones entre crochets, et relisez toujours le résultat avant de l'utiliser.</p>
    <pre class="prompt-bloc">{texte}</pre>
  </div>'''


def formation_bloc(texte):
    return f'''  <div class="bloc">
    <h2>La formation qui va avec</h2>
    <p>{texte}</p>
    <p><a class="lien-texte" href="/formations/">Voir le catalogue des formations</a> &nbsp; <a class="lien-texte" href="/formation-ia-immobilier/">Voir la formation IA immobilier complète</a> &nbsp; <a class="lien-texte" href="/formation-ia-nice/">Formation en agence à Nice et sur la Côte d'Azur</a></p>
  </div>'''


AUTRES = '''  <div class="bloc">
    <h2>Les autres étapes boostées à l'IA</h2>
    <ul class="points">
      <li><a class="lien-texte" href="/prospection-immobiliere-sans-pige/">Prospecter sans pige depuis le 11 août 2026</a></li>
      <li><a class="lien-texte" href="/ia-prospection-immobiliere/">Prospection immobilière avec l'IA</a></li>
      <li><a class="lien-texte" href="/ia-estimation-immobiliere/">Estimation immobilière avec l'IA</a></li>
      <li><a class="lien-texte" href="/ia-mandat-exclusif/">Rentrer un mandat exclusif avec l'IA</a></li>
      <li><a class="lien-texte" href="/ia-annonce-immobiliere/">Rédiger une annonce immobilière avec l'IA</a></li>
      <li><a class="lien-texte" href="/ia-decouverte-acquereur/">Découverte acquéreur avec l'IA</a></li>
      <li><a class="lien-texte" href="/ia-visite-immobiliere/">Préparer et suivre une visite avec l'IA</a></li>
      <li><a class="lien-texte" href="/ia-negociation-immobiliere/">Négocier une offre avec l'IA</a></li>
    </ul>
  </div>'''

# ---------------------------------------------------------------- Cas pratique 1 : prospection
ecrire('ia-prospection-immobiliere/',
 "Prospection immobilière avec l'IA | Start Academia",
 "Prospecter son secteur avec l'IA : dossier d'adresse, signaux de vente, courriers personnalisés, routine de 45 minutes. Méthode, prompt gratuit et formation.",
 "Prospection immobilière avec l'IA.",
 "Le boîtage au hasard et les scripts d'appel tout faits ne rentrent plus de vendeurs. L'IA ne remplace pas le terrain&nbsp;: elle vous aide à arriver chez le bon propriétaire, au bon moment, avec quelque chose d'utile à lui apporter.",
 '''  <div class="bloc">
    <h2>Un signal dans votre rue. Par où l'aborder&nbsp;?</h2>
    <p class="plan-intro">Le boîtage au hasard ne dit rien au propriétaire. Un signal, si. Choisissez celui que vous avez sous la main&nbsp;: voici ce que vous lui apportez, et le temps que cela prend avec la méthode.</p>
    <div class="signaux">
      <div class="signaux-rue" aria-hidden="true">
        <svg viewBox="0 0 600 420" preserveAspectRatio="none"><path d="M0 150H600M0 300H600M190 0V420M430 0V420"/><g><rect x="20" y="20" width="70" height="100"/><rect x="100" y="20" width="70" height="100"/><rect x="220" y="20" width="90" height="100"/><rect x="320" y="20" width="90" height="100"/><rect x="460" y="20" width="120" height="100"/><rect x="20" y="180" width="150" height="90"/><rect x="220" y="180" width="60" height="90"/><rect x="290" y="180" width="120" height="90"/><rect x="460" y="180" width="55" height="90"/><rect x="525" y="180" width="55" height="90"/><rect x="20" y="330" width="70" height="70"/><rect x="100" y="330" width="70" height="70"/><rect x="220" y="330" width="190" height="70"/><rect x="460" y="330" width="120" height="70"/></g></svg>
      </div>
      <ul class="signaux-liste">
        <li class="signal" data-signal="un logement classé F ou G dans la rue" data-x="22" data-y="17">
          <h3>Un DPE F ou G</h3>
          <p>Le propriétaire reçoit un dossier sur la performance énergétique de son logement et ce qu'elle change pour une vente. Vous apportez une information, pas une estimation.</p>
          <p class="signal-chiffre"><strong>5&nbsp;min</strong> par dossier, en routine</p>
          <p class="signal-suite"><a class="lien-texte" href="/prospecter-avec-le-dpe/">Le guide&nbsp;: prospecter avec le DPE</a></p>
        </li>
        <li class="signal" data-signal="un particulier qui vend seul" data-x="60" data-y="54">
          <h3>Un particulier vend seul</h3>
          <p>Vous répondez par écrit aux questions qu'il se pose, sans l'appeler&nbsp;: depuis le 11 août 2026, le démarchage téléphonique exige son accord préalable.</p>
          <p class="signal-chiffre"><strong>5&nbsp;min</strong> par courrier</p>
          <p class="signal-suite"><a class="lien-texte" href="/prospection-immobiliere-sans-pige/">Le guide&nbsp;: prospecter sans pige</a></p>
        </li>
        <li class="signal" data-signal="une vente récente dans la rue" data-x="85" data-y="17">
          <h3>Une vente vient de se faire</h3>
          <p>Les voisins se demandent à quel prix. Vous leur donnez le marché de leur rue sur une demi-page, sans parler de leur bien.</p>
          <p class="signal-chiffre"><strong>5&nbsp;min</strong> par baromètre de rue, en routine</p>
        </li>
        <li class="signal" data-signal="une rue entière à couvrir" data-x="15" data-y="54">
          <h3>Une rue à couvrir</h3>
          <p>Le même passage en boîtes aux lettres, avec une information qui concerne vraiment cette rue plutôt qu'un prospectus d'agence.</p>
          <p class="signal-chiffre"><strong>5&nbsp;min</strong> par tournée, en routine</p>
        </li>
        <li class="signal" data-signal="un nouveau secteur à ouvrir" data-x="52" data-y="87">
          <h3>Un secteur à ouvrir</h3>
          <p>Avant le premier courrier, vous lisez le secteur&nbsp;: ventes passées, types de biens, ce qui se vend et à quel rythme.</p>
          <p class="signal-chiffre"><strong>15 à 20&nbsp;min</strong> pour l'étude complète</p>
        </li>
      </ul>
    </div>
    <p class="freins-note">Les temps sont ceux de la méthode, une fois les outils en place. Le signal choisi complète le prompt plus bas.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un conseiller finit sa semaine épuisé&nbsp;: photos, visites, flyers, mails, publications. À la question «&nbsp;quel vendeur as-tu fait avancer cette semaine&nbsp;?&nbsp;», le silence. Il n'a pas manqué d'activité, il a confondu activité et prospection. Le problème n'est pas le temps passé, c'est l'absence de méthode pour choisir où frapper et quoi dire.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Choisir son secteur.</strong> Les fondamentaux ne changent pas&nbsp;: un périmètre que vous connaissez, où vous pouvez être reconnu. L'IA vous aide à le lire&nbsp;: ventes passées, types de biens, signaux de vente.</li>
      <li><strong>Préparer chaque adresse.</strong> Avec <strong>Academia Secteur</strong>, notre outil maison, vous générez un <strong>dossier d'adresse</strong>&nbsp;: environnement, ventes récentes du quartier, vie locale avec «&nbsp;Vivre ici&nbsp;». Vous arrivez avec une information utile, pas avec un prix.</li>
      <li><strong>Écrire le bon message.</strong> ChatGPT ou Claude rédigent un courrier ou un message adapté au propriétaire et à la situation (succession, départ en retraite, bien vacant), que vous relisez et signez.</li>
      <li><strong>Tenir une routine.</strong> Une <strong>routine secteur de 45 minutes</strong> par jour&nbsp;: signaux du jour, deux dossiers d'adresse, trois messages, une relance. La régularité fait la différence, l'IA la rend tenable.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Un dossier d'adresse en quelques minutes</strong> au lieu d'une recherche à la main sur plusieurs sites.</li>
      <li><strong>Une routine de 45 minutes</strong> qui remplace des après-midi de boîtage sans suivi.</li>
      <li><strong>Des messages personnalisés</strong> au lieu du même courrier pour toute la rue.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : le courrier de prospection", '''Rôle : tu es un conseiller immobilier expérimenté sur [VILLE / QUARTIER].
Contexte : je prospecte la rue [NOM DE LA RUE]. Le signal qui m'amène : [SIGNAL DU JOUR]. Ventes récentes du quartier : [2 OU 3 EXEMPLES, TYPE ET SURFACE, SANS NOM DE PROPRIÉTAIRE]. Mon point fort : [CE QUE TU APPORTES].
Tâche : rédige un courrier de prospection de 120 mots pour les propriétaires de la rue. Apporte une information utile sur le marché local, ne promets aucun prix, termine par une proposition simple (un échange de 15 minutes).
Format : un objet, le courrier, une signature avec [TON NOM], [TON AGENCE], [TA CARTE PRO].''') + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Annoncer un prix par courrier.</strong> Une estimation se fait après visite. Le courrier ouvre la porte, il ne la referme pas.</li>
      <li><strong>Mettre des données personnelles dans l'IA.</strong> Pas de nom, de téléphone ou de situation familiale de propriétaires dans ChatGPT. Travaillez avec des informations anonymisées.</li>
      <li><strong>Prospecter sans respecter le RGPD.</strong> Le courrier postal est possible, avec un moyen simple de ne plus être sollicité. Depuis le 11 août 2026, appeler un particulier exige son consentement préalable, même s'il a publié une annonce. Pour l'e-mail ou le SMS, il faut aussi son accord préalable. <a class="lien-texte" href="/prospection-immobiliere-sans-pige/">Notre guide pour prospecter sans pige</a></li>
      <li><strong>Envoyer sans relire.</strong> L'IA peut inventer un chiffre ou un nom de rue. Vous signez, vous vérifiez.</li>
    </ul>
  </div>
''' + formation_bloc("La prospection est au cœur de nos formations IA, avec un atelier sur votre propre secteur et l'accès à nos outils maison (Academia Secteur, Academia Localisateur). Nous proposons aussi des parcours dédiés à la prospection et au développement d'un secteur.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("L'IA peut-elle trouver des vendeurs à ma place&nbsp;?", "Non. Elle vous fait gagner du temps sur la préparation et l'écriture, et vous aide à repérer les bons signaux. La relation avec le propriétaire reste votre métier."),
  ("Quel outil utiliser pour prospecter avec l'IA&nbsp;?", "ChatGPT ou Claude pour écrire, et un outil de dossier d'adresse comme Academia Secteur pour préparer le terrain. Nous choisissons toujours l'outil le plus simple pour la tâche."),
  ("Peut-on envoyer des e-mails de prospection à des particuliers&nbsp;?", "Seulement avec leur accord préalable. Le courrier postal reste possible, avec un moyen simple de s'opposer à la sollicitation. Pour le téléphone, il faut le consentement préalable du particulier depuis le 11 août 2026."),
  ("Combien de temps faut-il pour voir des résultats&nbsp;?", "La prospection reste un travail de régularité. La méthode vise une routine courte et tenue chaque jour plutôt que de gros efforts ponctuels.")],
)

# ---------------------------------------------------------------- Cas pratique 2 : estimation
ecrire('ia-estimation-immobiliere/',
 "Estimation immobilière avec l'IA | Start Academia",
 "Estimer un bien avec l'IA : analyse comparative de marché, avis de valeur argumenté, présentation au vendeur. Méthode, prompt gratuit et formation.",
 "Estimation immobilière avec l'IA.",
 "Le vendeur a déjà vu trois estimations en ligne et deux confrères. Ce qui fait la différence, ce n'est pas le chiffre&nbsp;: c'est la façon dont vous l'expliquez. L'IA vous aide à construire une analyse comparative solide et à la présenter clairement.",
 '''  <div class="bloc">
    <h2>Que contient votre avis de valeur&nbsp;?</h2>
    <p class="plan-intro">Le vendeur a déjà un chiffre en tête. Ce qui le fait bouger, c'est ce que vous posez à côté. Cochez les pièces que vous apportez aujourd'hui&nbsp;: votre dossier se monte, et ce qui manque apparaît.</p>
    <div class="avisv">
      <ul class="avisv-pieces">
        <li><label><input type="checkbox" data-piece="mes relevés de visite" data-manque="Sans visite, pas d'avis de valeur sérieux."><span>Vos relevés de visite</span></label></li>
        <li><label><input type="checkbox" data-piece="les ventes comparables du quartier" data-manque="Sans ventes réelles, le prix n'est qu'une opinion."><span>Les ventes comparables du quartier</span></label></li>
        <li><label><input type="checkbox" data-piece="les biens concurrents en vente" data-manque="Le vendeur compare déjà son bien à ceux-là. Autant le faire avec lui."><span>Les biens concurrents en vente</span></label></li>
        <li><label><input type="checkbox" data-piece="les biens retirés de la vente" data-manque="Ils montrent à quel prix le marché a dit non."><span>Les biens retirés de la vente</span></label></li>
        <li><label><input type="checkbox" data-piece="le DPE" data-manque="La classe énergie pèse sur le prix et sur la location."><span>Le DPE</span></label></li>
        <li><label><input type="checkbox" data-piece="les travaux chiffrés" data-manque="Sans chiffre, l'acquéreur imagine le pire et négocie d'autant."><span>Les travaux chiffrés <em>2&nbsp;h → 25&nbsp;min avec la méthode</em></span></label></li>
        <li><label><input type="checkbox" data-piece="le dossier de copropriété résumé" data-manque="Trois ans de procès-verbaux que personne ne lira en entier."><span>Le dossier de copropriété résumé <em>2&nbsp;h → 15&nbsp;min par famille de documents</em></span></label></li>
        <li><label><input type="checkbox" data-piece="la valeur perçue par le vendeur" data-manque="Tant que son chiffre n'est pas sur la table, il ne bougera pas."><span>La valeur perçue par le vendeur</span></label></li>
      </ul>
      <div class="avisv-scene" hidden>
        <div class="avisv-pile" aria-hidden="true"></div>
        <p class="avisv-compte" aria-live="polite"></p>
        <p class="avisv-verdict"></p>
        <ul class="avisv-manques"></ul>
      </div>
    </div>
    <p class="freins-note">Les pièces cochées complètent le prompt plus bas. Le prix reste le vôtre&nbsp;: l'IA aide à l'expliquer, pas à le fixer.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un vendeur vous reçoit avec un prix en tête, souvent trop haut. Si vous arrivez avec un simple chiffre, vous entrez dans une enchère avec les autres agences. Si vous arrivez avec une analyse claire du marché, vous devenez celui qui conseille.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Visiter et relever.</strong> Rien ne remplace la visite&nbsp;: état, exposition, nuisances, travaux à prévoir. Vous dictez vos observations à l'IA au lieu de les retaper le soir.</li>
      <li><strong>Construire l'ACM.</strong> Avec notre outil <strong>Academia ACM</strong>, vous rassemblez les biens comparables (vendus, en vente, retirés) et vous les comparez point par point.</li>
      <li><strong>Argumenter.</strong> ChatGPT ou Claude transforment vos relevés et votre ACM en un avis de valeur lisible&nbsp;: points forts, points faibles, fourchette, stratégie de prix.</li>
      <li><strong>Présenter.</strong> Gamma met l'avis de valeur en forme en quelques minutes, à vos couleurs, pour le présenter au vendeur ou le lui envoyer.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Un avis de valeur argumenté</strong> au lieu d'un chiffre seul, qui défend le prix par le marché.</li>
      <li><strong>Une présentation professionnelle</strong> sans passer votre soirée sur la mise en page.</li>
      <li><strong>Un vendeur qui comprend</strong> pourquoi le prix est juste, et qui revient vers vous.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : l'avis de valeur argumenté", '''Rôle : tu es un conseiller immobilier qui prépare un avis de valeur pour un vendeur.
Contexte : bien = [TYPE, SURFACE, PIÈCES, ÉTAGE, EXTÉRIEUR, DPE]. Mes relevés de visite : [POINTS FORTS / POINTS FAIBLES / TRAVAUX]. Biens comparables : [3 À 5 BIENS : SURFACE, PRIX, VENDU OU EN VENTE, DÉLAI]. Les pièces de mon dossier : [PIÈCES DU DOSSIER].
Tâche : rédige un avis de valeur clair. Explique comment chaque comparable justifie la fourchette, sans jargon. Propose une stratégie de prix et ce qui se passe si le prix est trop haut.
Format : 1. Le bien en 3 lignes. 2. Le marché en 5 lignes. 3. La fourchette argumentée. 4. La stratégie conseillée.''') + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Laisser l'IA fixer le prix.</strong> ChatGPT n'a pas accès à vos ventes réelles et peut inventer des références. Le prix vient de vos comparables, l'IA aide à l'expliquer.</li>
      <li><strong>Estimer sans visite.</strong> Un avis de valeur sérieux suppose d'avoir vu le bien.</li>
      <li><strong>Mettre le nom du vendeur ou l'adresse exacte dans l'IA.</strong> Décrivez le bien sans données personnelles.</li>
      <li><strong>Oublier le DPE.</strong> La performance énergétique pèse sur le prix et sur les possibilités de location&nbsp;: intégrez-la dans l'analyse.</li>
    </ul>
  </div>
''' + formation_bloc("L'estimation est travaillée dans nos formations IA avec votre propre dossier&nbsp;: relevés de visite, ACM avec notre outil maison Academia ACM, avis de valeur et présentation au vendeur.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("L'IA peut-elle estimer un bien immobilier&nbsp;?", "Elle peut aider à analyser et à présenter, mais elle ne remplace ni la visite ni vos comparables. Les estimations automatiques en ligne servent de repère, pas d'avis de valeur."),
  ("Qu'est-ce qu'une ACM&nbsp;?", "Une analyse comparative de marché : la comparaison du bien avec des biens similaires vendus, en vente ou retirés du marché. C'est la base d'un prix argumenté."),
  ("Quel outil pour présenter une estimation&nbsp;?", "Gamma permet de mettre en forme un avis de valeur en quelques minutes. Nous montrons aussi comment garder la charte de votre agence."),
  ("Peut-on utiliser ChatGPT avec des données de vendeur&nbsp;?", "Évitez les données personnelles (nom, adresse exacte, situation). Décrivez le bien : c'est suffisant pour obtenir une bonne analyse.")],
)

# ---------------------------------------------------------------- Cas pratique 3 : mandat exclusif
ecrire('ia-mandat-exclusif/',
 "Rentrer un mandat exclusif avec l'IA | Start Academia",
 "Préparer le rendez-vous vendeur en 10 minutes, comprendre son profil, envoyer le compte rendu dans la demi-heure : rentrer des mandats exclusifs avec l'IA.",
 "Rentrer un mandat exclusif avec l'IA.",
 "Le mandat exclusif se gagne avant, pendant et juste après le rendez-vous vendeur. L'IA vous aide à arriver préparé, à comprendre la personne en face de vous et à envoyer un suivi plus rapide que tous vos confrères.",
 '''  <div class="bloc">
    <h2>Le vendeur hésite. Qu'avez-vous à lui montrer&nbsp;?</h2>
    <p class="plan-intro">Un mandat se perd rarement sur le prix. Il se perd aux moments où vous n'avez rien à poser sur la table. Retournez chaque frein&nbsp;: voici la preuve que la méthode met entre vos mains, du premier rendez-vous (R1) à l'après deuxième rendez-vous (R2).</p>
    <ol class="freins-frise" aria-label="Les cinq temps du rendez-vous vendeur">
      <li>Avant le R1</li>
      <li>Pendant le R1</li>
      <li>Entre R1 et R2</li>
      <li>Pendant le R2</li>
      <li>Après le R2</li>
    </ol>
    <ul class="freins">
      <li class="frein" data-frein="une autre agence lui a annoncé un prix plus haut">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Avant le R1</p>
          <p class="frein-dit">«&nbsp;Une autre agence m'a annoncé plus.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Avant le R1</p>
          <h3>Le dossier d'adresse, sans prix</h3>
          <p>Vous arrivez avec le marché autour de son bien, chapitre par chapitre, et une fiche qu'il coche avec vous. Aucun chiffre lâché au premier rendez-vous&nbsp;: un prix se compare, une stratégie se choisit.</p>
          <p class="frein-chiffre"><strong>45 → 10&nbsp;min</strong> de préparation</p>
          <p class="frein-outil">Academia Secteur</p>
        </div>
      </li>
      <li class="frein" data-frein="il n'est pas pressé de vendre">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Pendant le R1</p>
          <p class="frein-dit">«&nbsp;Rien ne presse, on verra au printemps.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Pendant le R1</p>
          <h3>Ses mots, pas votre mémoire</h3>
          <p>Avec son accord, le rendez-vous est enregistré et transcrit. Le soir même, il reçoit un compte rendu qui reprend son projet et son calendrier, avec ses propres phrases.</p>
          <p class="frein-chiffre"><strong>1&nbsp;h → 10&nbsp;min</strong> de rédaction</p>
          <p class="frein-outil">Plaud, ChatGPT</p>
        </div>
      </li>
      <li class="frein" data-frein="il préfère confier le bien à plusieurs agences">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Entre R1 et R2</p>
          <p class="frein-dit">«&nbsp;Je préfère plusieurs agences.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Entre R1 et R2</p>
          <h3>Le dossier déjà prêt pour l'acquéreur</h3>
          <p>Procès-verbaux d'assemblée, règlement de copropriété, diagnostics&nbsp;: résumés, sourcés, lisibles. Au deuxième rendez-vous, le vendeur voit la différence sans que vous ayez à la dire.</p>
          <p class="frein-chiffre"><strong>2&nbsp;h → 15&nbsp;min</strong> par famille de documents</p>
          <p class="frein-outil">Gemini Notebook</p>
        </div>
      </li>
      <li class="frein" data-frein="il estime que son bien vaut plus">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Pendant le R2</p>
          <p class="frein-dit">«&nbsp;Mon bien vaut plus que ça.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Pendant le R2</p>
          <h3>Le marché, devant lui</h3>
          <p>Son bien face à cinq concurrents. Il devine leur prix, découvre le prix affiché, voit l'écart. Le prix de commercialisation, c'est lui qui le dit.</p>
          <p class="frein-chiffre"><strong>5&nbsp;concurrents</strong> analysés avec lui</p>
          <p class="frein-outil">Academia ACM</p>
        </div>
      </li>
      <li class="frein" data-frein="il veut réfléchir avant de signer">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Après le R2</p>
          <p class="frein-dit">«&nbsp;Je vais réfléchir.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Après le R2</p>
          <h3>L'estimation qu'il regarde et fait suivre</h3>
          <p>La synthèse devient une vidéo, dans sa langue, pour le conjoint qui n'était pas là. Et quand un concurrent baisse son prix, vous avez une vraie raison de le rappeler.</p>
          <p class="frein-chiffre"><strong>20&nbsp;min</strong> plus le temps de génération de la vidéo</p>
          <p class="frein-outil">Gemini Notebook, Academia ACM</p>
        </div>
      </li>
      <li class="freins-bilan">
        <p class="freins-compte" aria-live="polite">Cinq freins, cinq preuves à poser.</p>
        <p class="freins-fin" hidden>C'est ce parcours que nous montons avec vous, sur vos propres dossiers. <a class="lien-texte" href="#titre-final" data-suivi="freins-appel">Réserver mon appel découverte</a></p>
      </li>
    </ul>
    <p class="freins-note">Les temps sont ceux de la méthode, une fois les outils en place. Vos freins retournés complètent le prompt plus bas.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Trois agences ont vu le même vendeur dans la semaine. Elles ont toutes parlé de leur réseau et de leurs portails. Celle qui signe l'exclusivité est souvent celle qui a le mieux compris le projet du vendeur et qui lui a envoyé, le jour même, un compte rendu clair avec la suite.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Préparer le premier rendez-vous en 10 minutes.</strong> Dossier d'adresse avec Academia Secteur, ventes du quartier, questions de découverte&nbsp;: vos outils de prospection deviennent vos outils de préparation.</li>
      <li><strong>Comprendre le vendeur.</strong> Avec <strong>Academia Profiling</strong>, notre outil maison, vous identifiez le profil de votre interlocuteur et la façon de lui parler. Gemini Notebook vous aide à retrouver l'essentiel dans ses documents (diagnostics, règlement de copropriété).</li>
      <li><strong>Envoyer le compte rendu dans la demi-heure.</strong> Vous dictez vos notes après le rendez-vous, l'IA les met en forme, vous relisez et vous envoyez&nbsp;: le vendeur reçoit un récapitulatif avant même d'avoir appelé une autre agence.</li>
      <li><strong>Revenir avec le bon dossier.</strong> Au deuxième rendez-vous, l'analyse de marché et le plan de commercialisation défendent l'exclusivité par les faits, pas par la promesse.</li>
      <li><strong>Suivre le vendeur.</strong> Un process de suivi régulier, préparé avec l'IA, montre au vendeur ce que vous faites pour lui chaque semaine.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>10 minutes de préparation</strong> pour un premier rendez-vous vendeur, au lieu de 45, ou d'arriver les mains vides.</li>
      <li><strong>Un compte rendu envoyé dans la demi-heure</strong> au lieu du lendemain, ou jamais.</li>
      <li><strong>Un discours adapté au profil du vendeur</strong>, ce qui change le rapport de force sur l'exclusivité.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : le compte rendu du rendez-vous vendeur", '''Rôle : tu es mon assistant de conseiller immobilier.
Contexte : je sors d'un premier rendez-vous avec un vendeur. Mes notes brutes : [COLLE OU DICTE TES NOTES, SANS NOM NI ADRESSE]. Ses freins : [FREINS DU VENDEUR]. Ce que je propose : [MANDAT EXCLUSIF, DURÉE, PLAN D'ACTION].
Tâche : rédige le mail de compte rendu au vendeur. Reprends son projet avec ses mots, les points clés du bien, ce que j'ai compris de ses attentes, puis les prochaines étapes datées. Pour chaque frein, annonce ce que j'apporterai au prochain rendez-vous, sans promettre ni prix ni délai.
Format : un objet, 150 mots maximum, ton chaleureux et professionnel, vouvoiement, signature [TON NOM], [TON AGENCE].''') + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Envoyer le compte rendu sans relire.</strong> L'IA peut mal comprendre une note. Ce mail engage votre agence.</li>
      <li><strong>Utiliser le profiling pour manipuler.</strong> Il sert à mieux écouter et à adapter votre discours, pas à forcer une décision.</li>
      <li><strong>Négocier sans mandat signé.</strong> La loi Hoguet impose un mandat écrit avant toute action de commercialisation. La clause d'exclusivité doit figurer en caractères très apparents.</li>
      <li><strong>Mettre des données sensibles dans l'IA.</strong> Pas de situation de santé, de divorce ou de succession nominative dans ChatGPT&nbsp;: gardez ces informations dans votre dossier.</li>
    </ul>
  </div>
''' + formation_bloc("Le rendez-vous vendeur est un des modules les plus demandés&nbsp;: préparation du premier rendez-vous, découverte avec Academia Profiling et Gemini Notebook, compte rendu immédiat, deuxième rendez-vous et suivi vendeur, avec un atelier sur vos propres dossiers.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("Comment l'IA aide-t-elle à rentrer un mandat exclusif&nbsp;?", "En vous faisant arriver mieux préparé, en vous aidant à comprendre le vendeur et en envoyant un compte rendu clair très vite après le rendez-vous. La signature reste une affaire de confiance."),
  ("Qu'est-ce que l'outil Academia Profiling&nbsp;?", "Un outil maison de Start Academia qui aide à identifier le profil d'un vendeur pour adapter sa façon de lui parler. Il est utilisé pendant la formation."),
  ("Peut-on enregistrer un rendez-vous vendeur&nbsp;?", "Seulement avec l'accord explicite du vendeur, en lui expliquant à quoi sert l'enregistrement. Sinon, prenez des notes et dictez-les après."),
  ("Que dit la loi Hoguet sur le mandat exclusif&nbsp;?", "Le mandat doit être écrit et signé avant toute action de commercialisation, et la clause d'exclusivité doit apparaître en caractères très apparents.")],
)

# ---------------------------------------------------------------- Cas pratique 4 : annonce
ecrire('ia-annonce-immobiliere/',
 "Rédiger une annonce immobilière avec l'IA | Start Academia",
 "Écrire une annonce immobilière avec ChatGPT ou Claude : texte qui donne envie, déclinaisons par portail, mentions obligatoires et DPE. Prompt gratuit.",
 "Rédiger une annonce immobilière avec l'IA.",
 "Une annonce n'est neuve qu'une seule fois. L'IA vous aide à écrire un texte qui donne envie de visiter, à le décliner pour chaque portail et réseau social, sans jamais oublier les mentions obligatoires.",
 '''  <div class="bloc">
    <h2>Votre annonce est-elle complète&nbsp;?</h2>
    <p class="plan-intro">Une annonce qui donne envie et à laquelle il manque une mention reste une annonce en infraction. Décrivez votre cas, puis touchez ce qui figure déjà dans votre annonce de vente.</p>
    <div class="mentions">
      <div class="mentions-cas">
        <fieldset><legend>Le bien est en copropriété</legend><label><input type="radio" name="m-copro" value="oui" checked><span>Oui</span></label><label><input type="radio" name="m-copro" value="non"><span>Non</span></label></fieldset>
        <fieldset><legend>Honoraires à la charge</legend><label><input type="radio" name="m-hono" value="vendeur" checked><span>Du vendeur</span></label><label><input type="radio" name="m-hono" value="acquereur"><span>De l'acquéreur</span></label></fieldset>
        <fieldset><legend>Classe énergie</legend><label><input type="radio" name="m-dpe" value="ae" checked><span>A à E</span></label><label><input type="radio" name="m-dpe" value="fg"><span>F ou G</span></label></fieldset>
        <fieldset><legend>Vous publiez comme</legend><label><input type="radio" name="m-statut" value="agence" checked><span>Agence</span></label><label><input type="radio" name="m-statut" value="agentco"><span>Agent commercial</span></label></fieldset>
      </div>
      <div class="mentions-fiche">
        <p class="mentions-titre">Votre annonce</p>
        <ul class="mentions-liste">
          <li><label><input type="checkbox" data-mention="prix de vente honoraires inclus"><span>Prix de vente, honoraires inclus</span></label></li>
          <li><label><input type="checkbox" data-mention="à qui incombent les honoraires"><span>À qui incombent les honoraires</span></label></li>
          <li data-si="acquereur"><label><input type="checkbox" data-mention="prix hors honoraires"><span>Prix hors honoraires</span></label></li>
          <li data-si="acquereur"><label><input type="checkbox" data-mention="honoraires en pourcentage du prix"><span>Honoraires en pourcentage du prix</span></label></li>
          <li><label><input type="checkbox" data-mention="classes énergie et climat du DPE"><span>Classes énergie et climat du DPE</span></label></li>
          <li><label><input type="checkbox" data-mention="estimation des coûts annuels d'énergie et année de référence"><span>Coûts annuels d'énergie estimés, avec l'année de référence</span></label></li>
          <li data-si="fg"><label><input type="checkbox" data-mention="mention « Logement à consommation énergétique excessive »"><span>Mention «&nbsp;Logement à consommation énergétique excessive&nbsp;»</span></label></li>
          <li><label><input type="checkbox" data-mention="renvoi vers le site Géorisques"><span>Renvoi vers le site Géorisques pour les risques</span></label></li>
          <li data-si="copro"><label><input type="checkbox" data-mention="bien soumis au statut de la copropriété"><span>Bien soumis au statut de la copropriété</span></label></li>
          <li data-si="copro"><label><input type="checkbox" data-mention="nombre de lots"><span>Nombre de lots de la copropriété</span></label></li>
          <li data-si="copro"><label><input type="checkbox" data-mention="montant moyen annuel des charges"><span>Montant moyen annuel des charges</span></label></li>
          <li data-si="copro"><label><input type="checkbox" data-mention="procédures en cours dans la copropriété"><span>Procédures en cours, s'il y en a</span></label></li>
          <li data-si="agentco"><label><input type="checkbox" data-mention="statut d'agent commercial"><span>Votre statut d'agent commercial</span></label></li>
        </ul>
        <p class="mentions-verdict" aria-live="polite"></p>
      </div>
    </div>
    <p class="freins-note">Liste de contrôle pour une annonce de vente publiée par un professionnel (arrêté du 10 janvier 2017, article L.&nbsp;721-1 du Code de la construction et de l'habitation, règles du DPE). Elle ne remplace pas la relecture de votre responsable ou de votre syndicat. Les mentions de votre cas complètent le prompt plus bas.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Le mandat est signé, le vendeur attend de voir son bien en ligne. L'annonce est souvent écrite vite, le soir, sur le même modèle que les autres&nbsp;: «&nbsp;Rare&nbsp;!&nbsp;», «&nbsp;Coup de cœur assuré&nbsp;». Elle ne se distingue pas et le vendeur le voit.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Partir des faits.</strong> Surface, pièces, exposition, extérieur, DPE, charges, ce qui rend le bien unique. Vous les dictez ou les collez depuis votre logiciel.</li>
      <li><strong>Écrire l'annonce principale.</strong> ChatGPT ou Claude rédigent un texte qui parle à l'acquéreur visé (famille, investisseur, résidence secondaire), sans superlatifs vides.</li>
      <li><strong>Décliner par canal.</strong> Une version portail, une version réseaux sociaux, une version en anglais ou en italien pour la clientèle étrangère, à partir du même texte.</li>
      <li><strong>Faire vivre l'annonce.</strong> Une rotation sur 15 jours&nbsp;: nouvel angle, nouvelle photo de tête, nouveau titre, pour relancer l'intérêt sans baisser le prix.</li>
      <li><strong>Vérifier les mentions.</strong> Une relecture systématique des mentions obligatoires avant publication.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Une annonce et ses déclinaisons</strong> rédigées en une fois, au lieu de réécrire pour chaque portail.</li>
      <li><strong>Des annonces en langue étrangère</strong> sans passer par un traducteur.</li>
      <li><strong>Un vendeur rassuré</strong> qui voit son bien mis en valeur dès la mise en ligne.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : l'annonce qui donne envie", '''Rôle : tu es un rédacteur d'annonces immobilières qui connaît [VILLE / QUARTIER].
Contexte : bien = [TYPE, SURFACE, PIÈCES, ÉTAGE, EXPOSITION, EXTÉRIEUR, STATIONNEMENT]. Ce qui le rend unique : [2 OU 3 POINTS]. Acquéreur visé : [FAMILLE / INVESTISSEUR / RÉSIDENCE SECONDAIRE].
Tâche : rédige une annonce de 150 mots qui donne envie de visiter, concrète, sans superlatifs vides (pas de « rare », « coup de cœur », « exceptionnel »). Puis une version de 50 mots pour les réseaux sociaux.
Format : un titre de 60 caractères, l'annonce, la version courte. Laisse à la fin les champs à compléter : [MENTIONS OBLIGATOIRES DE TON ANNONCE].''') + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Publier sans les mentions obligatoires.</strong> Prix, honoraires et à qui ils incombent, classes énergie et climat du DPE, estimation des coûts annuels d'énergie, et pour une copropriété le nombre de lots, les charges annuelles et les éventuelles procédures en cours.</li>
      <li><strong>Laisser l'IA inventer.</strong> Une vue mer «&nbsp;dégagée&nbsp;» ou une surface arrondie engagent votre responsabilité. Chaque information doit être vérifiée.</li>
      <li><strong>Écrire une annonce discriminante.</strong> Aucune mention sur le profil des acquéreurs ou des locataires recherchés.</li>
      <li><strong>Copier l'annonce d'un confrère.</strong> L'IA réécrit, mais c'est votre bien et votre texte.</li>
    </ul>
  </div>
''' + formation_bloc("La rédaction d'annonces est travaillée dans nos formations ChatGPT et IA immobilier&nbsp;: annonce principale, déclinaisons par canal, version en langue étrangère, rotation et vérification des mentions obligatoires.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("Peut-on rédiger une annonce immobilière avec ChatGPT&nbsp;?", "Oui, à condition de lui donner des informations exactes et de relire. L'IA écrit, vous vérifiez les faits et les mentions obligatoires."),
  ("Quelles sont les mentions obligatoires d'une annonce immobilière&nbsp;?", "Le prix, les honoraires et la partie qui les paie, les classes énergie et climat du DPE, l'estimation des coûts annuels d'énergie et, en copropriété, le nombre de lots, les charges annuelles et les procédures en cours."),
  ("ChatGPT ou Claude pour écrire une annonce&nbsp;?", "Les deux conviennent. Nous montrons les deux en formation et vous gardez celui qui écrit le plus comme vous."),
  ("Peut-on traduire une annonce avec l'IA&nbsp;?", "Oui, c'est un vrai gain sur la Côte d'Azur. Faites relire la version traduite si l'enjeu est important.")],
)


# ---------------------------------------------------------------- Cas pratique 5 : découverte acquéreur
ecrire('ia-decouverte-acquereur/',
 "Découverte acquéreur avec l'IA | Start Academia",
 "Réussir la découverte acquéreur avec l’IA : profil, vrais critères, quartier, financement. Méthode, prompt gratuit et formation pour agents immobiliers.",
 "Découverte acquéreur avec l'IA.",
 "Un acquéreur mal découvert, c'est dix visites pour rien. L'IA ne fait pas la découverte à votre place&nbsp;: elle vous aide à la préparer, à aller chercher les vrais critères derrière la liste de souhaits, et à transformer vos notes en fiche exploitable.",
 '''  <div class="bloc">
    <h2>L'acquéreur vous donne une liste. Que cherche-t-il vraiment&nbsp;?</h2>
    <p class="plan-intro">Une découverte bâclée, c'est dix visites pour rien. Retournez ce que l'acquéreur vous dit au premier rendez-vous&nbsp;: derrière chaque phrase, la question qui va chercher le vrai critère, et ce qu'elle vous évite.</p>
    <ul class="freins" data-zone="[CE QUE L'ACQUÉREUR A DÉJÀ DIT]" data-un="question posée" data-plusieurs="questions posées" data-suite="avant la première visite" data-evenement="souhaits_acquereur">
      <li class="frein" data-frein="ses critères tiennent en une liste de souhaits">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Les critères</p>
          <p class="frein-dit">«&nbsp;On veut une terrasse et du calme.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Les critères</p>
          <h3>«&nbsp;Qu'est-ce qui vous manque le plus là où vous vivez aujourd'hui&nbsp;?&nbsp;»</h3>
          <p>La liste de souhaits décrit un bien. La réponse décrit un projet de vie, et sépare l'indispensable du négociable.</p>
        </div>
      </li>
      <li class="frein" data-frein="il annonce un budget sans dire s'il est validé">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Le financement</p>
          <p class="frein-dit">«&nbsp;Notre budget, c'est 450&nbsp;000&nbsp;€.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Le financement</p>
          <h3>«&nbsp;Ce montant, la banque l'a validé ou c'est ce que vous aimeriez mettre&nbsp;?&nbsp;»</h3>
          <p>Un financement n'est «&nbsp;validé&nbsp;» que s'il l'est. Posée dès la découverte, la question évite l'offre qui tombe trois semaines plus tard.</p>
        </div>
      </li>
      <li class="frein" data-frein="il dit ne pas être pressé">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Le délai</p>
          <p class="frein-dit">«&nbsp;On n'est pas pressés.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Le délai</p>
          <h3>«&nbsp;Que se passe-t-il si vous n'avez rien trouvé dans six mois&nbsp;?&nbsp;»</h3>
          <p>Un bail qui se termine, une rentrée scolaire, une vente en cours&nbsp;: le vrai calendrier sort rarement tout seul.</p>
        </div>
      </li>
      <li class="frein" data-frein="la décision ne se prendra pas seul">
        <div class="frein-face frein-recto">
          <p class="frein-quand">Le décideur</p>
          <p class="frein-dit">«&nbsp;Je visite d'abord seul.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">Le décideur</p>
          <h3>«&nbsp;Qui d'autre doit dire oui avant une offre&nbsp;?&nbsp;»</h3>
          <p>Tant que le décideur n'a pas vu le bien, il n'y a pas d'offre. Autant le savoir avant d'organiser la visite.</p>
        </div>
      </li>
      <li class="frein" data-frein="il compte travailler avec plusieurs agences">
        <div class="frein-face frein-recto">
          <p class="frein-quand">L'engagement</p>
          <p class="frein-dit">«&nbsp;On travaillera avec celui qui nous trouve la maison.&nbsp;»</p>
        </div>
        <div class="frein-face frein-verso">
          <p class="frein-quand">L'engagement</p>
          <h3>«&nbsp;Si je cherche pour vous chaque semaine, qu'attendez-vous de moi en échange&nbsp;?&nbsp;»</h3>
          <p>C'est la porte du mandat de recherche exclusif. Il est écrit, sur le modèle de votre agence, et aucune somme n'est due avant la conclusion de la vente.</p>
        </div>
      </li>
      <li class="freins-bilan">
        <p class="freins-compte" aria-live="polite">Cinq phrases, cinq questions.</p>
        <p class="freins-fin" hidden>Un acquéreur qui se sent compris va au bout. Mickael, conseiller formé, transforme 3 offres sur 4 en compromis, contre 1 sur 2 auparavant. <a class="lien-texte" href="#titre-final" data-suivi="souhaits-appel">Réserver mon appel découverte</a></p>
      </li>
    </ul>
    <p class="freins-note">Les phrases retournées complètent le prompt plus bas. Aucune question sur l'origine, la religion, la santé ou la situation de famille si l'acquéreur ne l'aborde pas.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un acquéreur appelle pour un T3 vu sur un portail. Le conseiller prend ses critères au téléphone&nbsp;: budget, surface, quartier. Trois visites plus tard, rien ne lui plaît. Ses vrais critères (le trajet de l'école, le bruit, le financement pas encore validé) n'ont jamais été posés.</p>
  </div>
  <div class="bloc">
    <h2>Ce qu'on entend en formation</h2>
    <p>Quand on demande aux conseillers comment ils traitent un acquéreur, la réponse est presque toujours la même&nbsp;: qualifier vite au téléphone, organiser une visite, puis «&nbsp;affiner&nbsp;» pendant les visites suivantes. Certains découvrent leur client après deux ou trois visites ratées. D'autres disent se disperser avec des acquéreurs qui n'ont pas encore leur financement.</p>
    <p>La règle que nous enseignons tient en une phrase&nbsp;: <strong>pas de découverte, pas de visite.</strong> Quinze visites concentrées sur trois acquéreurs engagés rapportent plus d'offres que quinze visites pour quinze acquéreurs différents.</p>
    <h3>Les mots qui ne veulent rien dire tant qu'on ne les a pas fait préciser</h3>
    <ul class="points">
      <li><strong>«&nbsp;Calme&nbsp;».</strong> Demandez ce qui le dérange là où il vit aujourd'hui, et regardez le secteur ensemble sur une carte.</li>
      <li><strong>«&nbsp;Pas de travaux&nbsp;».</strong> Emménager sans rien faire, accepter un coup de peinture ou refaire la cuisine sans toucher à l'électricité&nbsp;: trois projets différents.</li>
      <li><strong>«&nbsp;Une grande terrasse&nbsp;», «&nbsp;un grand séjour&nbsp;».</strong> Grande par rapport à quoi&nbsp;? Demandez l'usage&nbsp;: combien de personnes, à quelle fréquence.</li>
      <li><strong>«&nbsp;Une piscine&nbsp;».</strong> Indispensable, un plus, ou un terrain où l'on pourra la construire&nbsp;? Posez la question au lieu de décider à sa place.</li>
      <li><strong>«&nbsp;Notre budget&nbsp;».</strong> Frais de notaire compris ou non&nbsp;? L'écart change les biens à chercher.</li>
    </ul>
    <h3>Un exercice qui débloque les couples</h3>
    <p>Chacun note ses cinq critères, séparément, puis on compare. Les priorités apparaissent, et l'on comprend qui décide.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Comprendre la personne.</strong> Avec <strong>Academia Profiling</strong>, notre outil maison, vous repérez la façon dont l'acquéreur décide (rapide, analytique, besoin d'être rassuré) et vous adaptez vos questions et votre discours.</li>
      <li><strong>Creuser les vrais critères.</strong> Derrière «&nbsp;un T3 lumineux&nbsp;», il y a un projet de vie. L'IA vous prépare une trame de questions ouvertes&nbsp;: pourquoi acheter, pourquoi maintenant, ce qui est négociable et ce qui ne l'est pas.</li>
      <li><strong>Vendre le quartier, pas seulement le bien.</strong> Avec <strong>Academia Vivre ici</strong>, vous montrez écoles, commerces, transports et vie locale autour d'une adresse. L'acquéreur se projette avant même la visite.</li>
      <li><strong>Valider le financement.</strong> Apport, simulation bancaire, courtier&nbsp;: posé dès la découverte, ça évite les offres qui tombent.</li>
      <li><strong>Transformer les notes en fiche.</strong> Vous dictez vos notes en sortant du rendez-vous, l'IA en fait une fiche acquéreur claire à reporter dans votre CRM.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Moins de visites inutiles</strong>, parce que vous ne montrez que les biens qui collent aux vrais critères.</li>
      <li><strong>Une fiche acquéreur propre</strong> sans retaper vos notes le soir.</li>
      <li><strong>Un acquéreur qui vous fait confiance</strong>, parce qu'il se sent compris dès le premier échange.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : la trame de découverte", """Rôle : tu es un conseiller immobilier expérimenté qui prépare une découverte acquéreur.
Contexte : l'acquéreur a appelé pour [TYPE DE BIEN, SECTEUR, BUDGET ANNONCÉ]. Ce que je sais déjà : [PROJET : PREMIER ACHAT / AGRANDISSEMENT / INVESTISSEMENT / RÉSIDENCE SECONDAIRE]. Ce qu'il m'a dit au téléphone : [CE QUE L'ACQUÉREUR A DÉJÀ DIT].
Tâche : prépare-moi une trame de 12 questions ouvertes pour un entretien de 20 minutes : motivation et délai, vrais critères (indispensables / souhaitables / rédhibitoires), quartier et trajets, financement (apport, banque, courtier). Pas de question sur l'origine, la religion, la santé ou la situation familiale si l'acquéreur ne l'aborde pas.
Format : 4 blocs de 3 questions, puis un modèle de fiche acquéreur à remplir.""") + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Se contenter des critères du portail.</strong> Budget, surface et quartier ne disent pas pourquoi la personne achète.</li>
      <li><strong>Filtrer les acquéreurs sur des critères discriminatoires.</strong> Origine, nom, âge, situation de famille ou handicap ne peuvent jamais servir à choisir à qui présenter un bien.</li>
      <li><strong>Coller des données personnelles dans l'IA.</strong> Pas de nom, de téléphone ou de revenus détaillés dans ChatGPT&nbsp;: décrivez le projet de façon anonyme.</li>
      <li><strong>Faire visiter sans financement validé.</strong> C'est la première cause d'offre qui tombe.</li>
    </ul>
  </div>
''' + formation_bloc("La découverte acquéreur est travaillée dans nos formations avec nos outils maison Academia Profiling et Academia Vivre ici&nbsp;: trame de questions, mise en situation et fiche acquéreur.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("L'IA peut-elle faire la découverte acquéreur à ma place&nbsp;?", "Non. L'échange reste humain. L'IA vous aide à préparer les questions, à adapter votre discours au profil et à mettre vos notes au propre."),
  ("Qu'est-ce que le profiling acquéreur&nbsp;?", "C'est repérer la façon dont une personne prend ses décisions pour adapter votre discours : certains veulent des chiffres, d'autres être rassurés, d'autres aller vite. Notre outil Academia Profiling vous y aide."),
  ("Peut-on mettre les informations d'un acquéreur dans ChatGPT&nbsp;?", "Évitez les données personnelles. Décrivez le projet (type de bien, budget, motivation) sans nom ni coordonnées : c'est suffisant pour obtenir une bonne trame."),
  ("Quand parler du financement&nbsp;?", "Dès la découverte. Apport, simulation et accord de principe évitent les visites et les offres qui n'aboutissent pas."),
  ("Et si l'acquéreur refuse le rendez-vous de découverte&nbsp;?", "Proposez plusieurs lieux&nbsp;: l'agence, chez lui, son lieu de travail, un café ou la visio. Expliquez ce qu'il y gagne&nbsp;: moins de visites inutiles et l'accès à vos biens et à vos partenaires. S'il refuse tout, restez en contact, sans engager vos recherches."),
  ("Comment parler des revenus sans braquer l'acquéreur&nbsp;?", "Une fois la confiance installée, pas au premier appel. Expliquez pourquoi vous posez la question&nbsp;: éviter de visiter des biens hors budget, puis de se heurter à un refus de prêt. Ces chiffres restent dans votre dossier, jamais dans une IA."),
  ("La découverte peut-elle se faire en visio&nbsp;?", "Oui, notamment pour les acquéreurs éloignés ou à l'étranger. L'important est d'y consacrer un vrai temps, pas cinq minutes entre deux appels.")],
)

# ---------------------------------------------------------------- Cas pratique 6 : visite
ecrire('ia-visite-immobiliere/',
 "Préparer une visite immobilière avec l'IA | Start Academia",
 "Préparer une visite avec l'IA, sélectionner les bons biens, faire le compte rendu au vendeur et relancer l'acquéreur. Méthode, prompt gratuit et formation.",
 "Préparer et suivre une visite avec l'IA.",
 "La visite se gagne avant et après le rendez-vous. Avant, en choisissant les bons biens et en préparant les réponses. Après, avec un compte rendu au vendeur et une relance de l'acquéreur le jour même. C'est là que l'IA fait gagner du temps.",
 '''  <div class="bloc">
    <h2>La visite est finie. Qu'en dites-vous au vendeur&nbsp;?</h2>
    <p class="plan-intro">Ce qui s'est dit pendant la visite se perd avant la suivante. Touchez ce que vous avez entendu&nbsp;: le compte rendu au vendeur s'écrit, dans sa langue.</p>
    <div class="visite">
      <div class="visite-choix">
        <fieldset><legend>Ce qui a plu</legend>
          <label><input type="checkbox" name="v-plu" data-fr="la lumière" data-en="the light"><span>La lumière</span></label><label><input type="checkbox" name="v-plu" data-fr="le séjour" data-en="the living room"><span>Le séjour</span></label><label><input type="checkbox" name="v-plu" data-fr="la vue" data-en="the view"><span>La vue</span></label><label><input type="checkbox" name="v-plu" data-fr="le calme" data-en="the quiet"><span>Le calme</span></label><label><input type="checkbox" name="v-plu" data-fr="l'extérieur" data-en="the outdoor space"><span>L'extérieur</span></label><label><input type="checkbox" name="v-plu" data-fr="l'emplacement" data-en="the location"><span>L'emplacement</span></label>
        </fieldset>
        <fieldset><legend>Ce qui freine</legend>
          <label><input type="checkbox" name="v-frein" data-fr="le prix" data-en="the price"><span>Le prix</span></label><label><input type="checkbox" name="v-frein" data-fr="les travaux à prévoir" data-en="the work needed"><span>Les travaux</span></label><label><input type="checkbox" name="v-frein" data-fr="le bruit" data-en="the noise"><span>Le bruit</span></label><label><input type="checkbox" name="v-frein" data-fr="les charges" data-en="the service charges"><span>Les charges</span></label><label><input type="checkbox" name="v-frein" data-fr="le stationnement" data-en="the parking"><span>Le stationnement</span></label><label><input type="checkbox" name="v-frein" data-fr="le DPE" data-en="the energy rating"><span>Le DPE</span></label>
        </fieldset>
        <fieldset><legend>La suite</legend>
          <label><input type="radio" name="v-suite" value="seconde"><span>Seconde visite</span></label><label><input type="radio" name="v-suite" value="reflexion"><span>Réflexion</span></label><label><input type="radio" name="v-suite" value="offre"><span>Offre possible</span></label><label><input type="radio" name="v-suite" value="rien"><span>Pas de suite</span></label>
        </fieldset>
        <fieldset><legend>Langue du vendeur</legend>
          <label><input type="radio" name="v-langue" value="fr" checked><span>Français</span></label><label><input type="radio" name="v-langue" value="en"><span>English</span></label>
        </fieldset>
      </div>
      <div class="visite-message" hidden>
        <p class="visite-objet"></p>
        <div class="visite-corps" aria-live="polite"></div>
        <p class="visite-chiffre"><strong>1&nbsp;min</strong> avec la méthode, dicté en sortant de la visite</p>
      </div>
    </div>
    <p class="freins-note">Exemple assemblé ici à partir de vos choix. En formation, vous dictez la visite, l'IA rédige le compte rendu du vendeur et celui de l'acquéreur, et vous relisez avant d'envoyer. Vos choix complètent le prompt plus bas.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un conseiller enchaîne quatre visites l'après-midi. Le soir, il doit faire le retour à quatre vendeurs et relancer quatre acquéreurs. Faute de temps, il appelle deux vendeurs et oublie le reste. Le vendeur sans nouvelles pense que rien ne se passe&nbsp;; l'acquéreur qui n'est pas relancé visite chez le confrère.</p>
  </div>
  <div class="bloc">
    <h2>Les repères qu'on donne en formation</h2>
    <ul class="points">
      <li><strong>Une offre pour dix visites.</strong> C'est notre repère de travail. Au-delà, ce n'est pas le marché qui coince&nbsp;: c'est la découverte, la sélection ou la conclusion de la visite.</li>
      <li><strong>Trois biens, pas dix.</strong> Une sélection courte aide l'acquéreur à choisir. Dix fiches envoyées le soir, c'est souvent zéro réponse.</li>
      <li><strong>La date de visite avant les biens.</strong> Avec un acquéreur qualifié, fixez le rendez-vous de visite dès la découverte, puis cherchez. S'il faut plus de temps, prévenez-le.</li>
      <li><strong>L'offre d'achat dans la sacoche.</strong> Si l'acquéreur veut se positionner, remplissez-la sur place&nbsp;: de retour chez lui, l'enthousiasme retombe et d'autres avis s'en mêlent.</li>
      <li><strong>Rendre visible ce qui a été écarté.</strong> Quand rien ne correspond, dites-le, montrez les biens écartés et pourquoi. C'est la preuve de votre travail, et l'occasion de rouvrir les critères.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Sélectionner les bons biens.</strong> Avec <strong>Academia Radar Acheteur</strong>, vous croisez la fiche acquéreur avec les biens disponibles et vous ne proposez que ceux qui correspondent aux vrais critères.</li>
      <li><strong>Préparer la visite.</strong> L'IA vous prépare les points forts à montrer, les objections probables (travaux, DPE, charges) et les réponses, à partir de la fiche du bien.</li>
      <li><strong>Situer le prix.</strong> Avec <strong>Academia ACM</strong>, vous montrez à l'acquéreur où se situe le bien par rapport au marché&nbsp;: il sait si le prix est juste avant de faire une offre.</li>
      <li><strong>Faire le compte rendu au vendeur.</strong> Vous dictez vos impressions en sortant, l'IA rédige un compte rendu factuel&nbsp;: ce qui a plu, ce qui freine, la suite.</li>
      <li><strong>Relancer l'acquéreur.</strong> Un message personnalisé le jour même, qui reprend ce qu'il a aimé et propose la prochaine étape.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Des visites mieux ciblées</strong>, donc moins nombreuses pour une offre.</li>
      <li><strong>Un compte rendu au vendeur après chaque visite</strong>, sans y passer la soirée. C'est ce qui fait rester un vendeur avec vous.</li>
      <li><strong>Une relance acquéreur le jour même</strong>, au moment où il est le plus motivé.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : le compte rendu de visite au vendeur", """Rôle : tu es un conseiller immobilier qui fait son retour de visite au vendeur.
Contexte : bien = [TYPE, SECTEUR, PRIX AFFICHÉ]. Visite du [DATE] avec un acquéreur [PROFIL ANONYME : FAMILLE, INVESTISSEUR…]. Ce qui a plu : [POINTS QUI ONT PLU]. Ce qui freine : [POINTS QUI FREINENT]. Suite prévue : [SECONDE VISITE / RÉFLEXION / OFFRE POSSIBLE / PAS DE SUITE].
Tâche : rédige un compte rendu de 120 mots, factuel et rassurant, sans enjoliver. Si plusieurs visites font la même remarque, propose une piste d'action (présentation, prix, petits travaux) sans l'imposer.
Format : un e-mail avec un objet, 3 paragraphes courts, une signature avec [TON NOM] et [TON AGENCE].""") + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Faire visiter sans bon de visite.</strong> Il protège votre travail et votre droit à honoraires.</li>
      <li><strong>Enjoliver le retour au vendeur.</strong> Un compte rendu trop positif empêche ensuite de parler du prix.</li>
      <li><strong>Donner le nom de l'acquéreur à l'IA.</strong> Le profil suffit, sans nom ni coordonnées.</li>
      <li><strong>Laisser l'IA inventer un argument.</strong> Une école «&nbsp;à 5 minutes&nbsp;» ou un DPE «&nbsp;bientôt amélioré&nbsp;» engagent votre responsabilité&nbsp;: tout doit être vérifié.</li>
    </ul>
  </div>
''' + formation_bloc("La visite est travaillée dans nos formations avec nos outils maison Academia Radar Acheteur et Academia ACM&nbsp;: sélection des biens, préparation des objections, compte rendu vendeur et relance acquéreur.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("Comment faire un compte rendu de visite au vendeur&nbsp;?", "Rapidement après la visite, de façon factuelle : ce qui a plu, ce qui freine, la suite prévue. L'IA rédige le texte à partir de vos notes dictées, vous relisez et envoyez."),
  ("L'IA peut-elle choisir les biens à faire visiter&nbsp;?", "Elle vous aide à croiser les critères de l'acquéreur avec vos biens disponibles. La décision reste la vôtre, avec votre connaissance du terrain."),
  ("Quels outils utiliser pour les visites&nbsp;?", "ChatGPT ou Claude pour les comptes rendus et les relances, et nos outils maison Academia Radar Acheteur et Academia ACM pour la sélection et le prix."),
  ("Le bon de visite est-il obligatoire&nbsp;?", "Il n'est pas imposé par la loi, mais il est vivement recommandé : il prouve que vous avez présenté le bien et protège votre droit à honoraires."),
  ("Combien de biens faire visiter à un acquéreur&nbsp;?", "Trois biens bien choisis valent mieux que dix. Une sélection courte, tirée d'une vraie découverte, aide l'acquéreur à se décider et vous évite les visites pour rien."),
  ("Faut-il faire l'offre d'achat sur place&nbsp;?", "Si l'acquéreur veut se positionner, oui&nbsp;: venez avec le document prêt et réfléchissez le prix avec lui. Laissé seul, il fixe souvent une offre sans mesurer ses chances."),
  ("Que dire à l'acquéreur quand aucun bien ne correspond&nbsp;?", "La vérité, avec les biens écartés et la raison. Puis rouvrez la discussion&nbsp;: un balcon au lieu d'une terrasse, un autre quartier, un autre budget. C'est ce qui garde le lien.")],
)

# ---------------------------------------------------------------- Cas pratique 7 : négociation
ecrire('ia-negociation-immobiliere/',
 "Négocier une offre immobilière avec l'IA | Start Academia",
 "Négocier une offre d'achat avec l'IA : argumenter avec le marché, préparer l'appel au vendeur, présenter l'offre. Méthode, prompt gratuit et formation.",
 "Négocier une offre avec l'IA.",
 "Une offre arrive en dessous du prix. Le vendeur se vexe, l'acquéreur se braque, et la vente se joue dans les heures qui suivent. L'IA vous aide à préparer les arguments, à choisir les mots et à présenter l'offre clairement aux deux parties.",
 '''  <div class="bloc">
    <h2>Une offre arrive sous le prix. Comment la présenter&nbsp;?</h2>
    <p class="plan-intro">Le vendeur se vexe, l'acquéreur se braque, et la vente se joue dans les heures qui suivent. Posez les deux chiffres&nbsp;: l'écart s'affiche, et l'appel au vendeur se prépare en trois temps.</p>
    <div class="offre">
      <div class="offre-saisie">
        <p class="plan-champ"><label for="o-prix">Prix affiché, en euros</label><input id="o-prix" type="text" inputmode="numeric" autocomplete="off" placeholder="490 000"></p>
        <p class="plan-champ"><label for="o-offre">Offre reçue, en euros</label><input id="o-offre" type="text" inputmode="numeric" autocomplete="off" placeholder="452 000"></p>
        <fieldset><legend>Financement de l'acquéreur</legend>
          <label><input type="radio" name="o-fin" value="comptant"><span>Comptant</span></label><label><input type="radio" name="o-fin" value="prêt avec accord de principe"><span>Prêt, accord de principe</span></label><label><input type="radio" name="o-fin" value="prêt sans accord"><span>Prêt, sans accord</span></label>
        </fieldset>
      </div>
      <div class="offre-scene" hidden>
        <div class="offre-barre" aria-hidden="true"><i class="offre-pleine"></i><i class="offre-vide"></i></div>
        <p class="offre-ecart" aria-live="polite"></p>
      </div>
    </div>
    <ol class="offre-temps">
      <li><h3>L'offre, telle qu'elle est</h3><p class="offre-t1">Une offre écrite&nbsp;: prix, conditions suspensives, financement, délai. Vous la transmettez sans la commenter.</p></li>
      <li><h3>Le marché, pas votre avis</h3><p>Les ventes comparables et le temps passé en vente. Ce n'est plus votre avis contre le sien, c'est le marché.</p></li>
      <li><h3>La décision, au vendeur</h3><p>Vous restez neutre&nbsp;: il accepte, refuse ou contre-propose. Pendant sa réflexion, l'acquéreur est tenu informé, sans promesse de réponse.</p></li>
    </ol>
    <p class="offre-preuve">Mickael, conseiller formé, transforme <strong>3 offres sur 4 en compromis</strong>, contre 1 sur 2 auparavant.</p>
    <p class="freins-note">L'écart est un simple calcul sur vos deux chiffres, rien n'est enregistré. Ils complètent le prompt plus bas.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un acquéreur fait une offre à 6&nbsp;% sous le prix affiché. Le conseiller appelle le vendeur et lui annonce le chiffre sans préparation. Le vendeur refuse par principe, l'acquéreur part sur un autre bien. Avec les bons arguments, présentés dans le bon ordre, la vente se serait peut-être faite.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Recevoir une offre écrite.</strong> Prix, conditions suspensives, financement, délai&nbsp;: une offre claire et écrite, à transmettre au vendeur.</li>
      <li><strong>Argumenter avec le marché.</strong> Avec <strong>Academia ACM</strong>, vous montrez au vendeur les ventes comparables et le temps passé sur le marché. Ce n'est plus votre avis contre le sien, c'est le marché.</li>
      <li><strong>Préparer l'échange.</strong> L'IA vous aide à anticiper les réactions du vendeur selon son profil, repéré avec <strong>Academia Profiling</strong>, et à préparer vos réponses.</li>
      <li><strong>Mettre l'offre en forme.</strong> Avec <strong>Academia Radar Acheteur</strong>, vous présentez l'offre et le dossier de l'acquéreur (financement, délai) de façon professionnelle, avec le courrier de transmission.</li>
      <li><strong>Garder le lien des deux côtés.</strong> Un message à l'acquéreur pour le tenir informé pendant la réflexion du vendeur, sans promettre de réponse.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Un vendeur qui discute au lieu de refuser par principe</strong>, parce que vous lui montrez le marché.</li>
      <li><strong>Une offre présentée proprement en quelques minutes</strong>, avec le dossier de l'acquéreur.</li>
      <li><strong>Moins de ventes perdues</strong> par manque de préparation dans les heures qui comptent.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : préparer la présentation de l'offre au vendeur", """Rôle : tu es un conseiller immobilier qui prépare l'appel au vendeur pour lui présenter une offre.
Contexte : prix affiché [PRIX], en vente depuis [DURÉE], [NOMBRE] visites. Offre reçue : [MONTANT], soit [ÉCART AVEC LE PRIX AFFICHÉ], financement [COMPTANT / PRÊT AVEC ACCORD DE PRINCIPE / PRÊT SANS ACCORD], délai [DÉLAI]. Comparables : [2 OU 3 VENTES : SURFACE, PRIX, DÉLAI]. Profil du vendeur : [PRESSÉ / ATTACHÉ AU BIEN / TRÈS ANALYTIQUE].
Tâche : prépare le déroulé de l'appel : comment introduire l'offre, les 3 arguments de marché à utiliser, les 3 objections probables du vendeur et une réponse pour chacune. Reste neutre : je transmets l'offre, c'est le vendeur qui décide.
Format : déroulé en 5 étapes, puis un tableau objection / réponse.""") + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Garder une offre pour soi.</strong> Toute offre reçue doit être transmise au vendeur, même si elle vous paraît trop basse.</li>
      <li><strong>Annoncer le chiffre sans contexte.</strong> Présentez d'abord le marché et le sérieux de l'acquéreur, ensuite le montant.</li>
      <li><strong>Laisser l'IA rédiger un compromis.</strong> L'IA prépare l'échange, pas les actes&nbsp;: le compromis et ses clauses relèvent du notaire ou d'un modèle juridique validé.</li>
      <li><strong>Mettre les noms et la situation des clients dans l'IA.</strong> Travaillez avec des données anonymisées.</li>
    </ul>
  </div>
''' + formation_bloc("La négociation est travaillée dans nos formations avec nos outils maison Academia ACM, Academia Profiling et Academia Radar Acheteur&nbsp;: préparation de l'appel vendeur, mise en forme de l'offre et suivi des deux parties.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("L'IA peut-elle négocier à ma place&nbsp;?", "Non. Elle vous aide à préparer les arguments, anticiper les objections et mettre l'offre en forme. La négociation reste un échange humain."),
  ("Faut-il transmettre une offre très basse au vendeur&nbsp;?", "Oui. Le conseiller transmet toutes les offres qu'il reçoit. C'est la façon de les présenter, avec le marché, qui fait la différence."),
  ("Comment convaincre un vendeur de baisser son prix&nbsp;?", "Avec des faits : ventes comparables, temps passé sur le marché, retours de visites. Une analyse comparative de marché comme Academia ACM rend la discussion objective."),
  ("Peut-on rédiger une offre d'achat avec ChatGPT&nbsp;?", "L'IA peut aider à mettre en forme une lettre de présentation. Pour l'offre elle-même et le compromis, utilisez les modèles validés de votre agence ou du notaire.")],
)


# ---------------------------------------------------------------- Formation Claude immobilier
def parcours_claude_immobilier():
    from formations import duree

    cartes = []
    for code, fiche in parcours_publics_avec_outil(('PROD-0673', 'PROD-0674', 'PROD-cdd22466'), 'Claude'):
        titre = h.escape(fiche['titre'])
        modalite = h.escape(fiche['modalite']['libelle'])
        role = 'Parcours immobilier recommandé&nbsp;: ' if code == 'PROD-0673' else 'Parcours complémentaire&nbsp;: '
        cartes.append(
            f'<li>{role}<strong><a class="lien-texte" href="/formations/#{fiche["id"]}">{titre}</a></strong>'
            f' — {duree(fiche["heures"])}. {modalite}.</li>'
        )
    return '<ul class="points">' + '\n'.join(cartes) + '</ul>' if cartes else ''


titre_claude_groupes = (('Claude pour', 'les métiers'), ("de l'immobilier",))
titre_claude = ' '.join(partie for groupe in titre_claude_groupes for partie in groupe)
intro_claude_lignes = ('Analysez vos dossiers.', 'Vérifiez les sources.')
intro_claude = ' '.join(intro_claude_lignes)
ecrire('formation-claude-immobilier/',
 "Formation IA : utiliser Claude en immobilier | Start Academia",
 "Découvrez comment utiliser Claude en immobilier pour analyser vos documents, préparer vos rendez-vous et gagner en efficacité. Découvrez nos parcours IA.",
 titre_claude,
 intro_claude,
 '''  <div class="bloc">
    <h2>Comment utiliser Claude dans une agence immobilière&nbsp;?</h2>
    <p>Claude, l’assistant IA d’Anthropic, peut vous aider à exploiter des documents et à structurer un dossier. Voici cinq exemples d’usage à tester avec des documents fictifs ou préparés selon les règles de votre agence.</p>
    <ul class="points">
      <li><strong>Analyser des PV d’assemblée générale.</strong> Relevez les travaux, charges et points à vérifier pour un acquéreur.</li>
      <li><strong>Synthétiser des documents immobiliers.</strong> Faites ressortir les points à vérifier dans un règlement de copropriété ou un diagnostic, puis relisez les passages sources.</li>
      <li><strong>Préparer un rendez-vous acquéreur ou vendeur.</strong> Organisez les questions à poser et les justificatifs à recueillir.</li>
      <li><strong>Structurer un dossier.</strong> Classez les faits établis, les pièces manquantes et les prochaines étapes dans un tableau.</li>
      <li><strong>Préparer une décision commerciale.</strong> Comparez les pistes et explicitez leurs hypothèses avant de décider.</li>
    </ul>
    <p><a class="lien-texte" href="#prompt-pv-ag">Tester le prompt sur un PV d’AG</a>.</p>
  </div>
  <div class="bloc" id="prompt-pv-ag">
    <h2>Prompt gratuit pour analyser des PV d’assemblée générale</h2>
    <p>Copiez ce prompt dans Claude. Vérifiez les extraits cités dans les documents originaux avant d’en partager la synthèse. Pour une autre méthode de recherche dans les sources, consultez le <a class="lien-texte" href="/pv-assemblee-generale-gemini-notebook/">guide PV d’AG avec Gemini Notebook</a>.</p>
    <pre class="prompt-bloc">Rôle : tu es un conseiller immobilier qui prépare la visite d'un appartement en copropriété.
Contexte : je te fournis les trois derniers procès-verbaux d’assemblée générale, préparés selon les règles de confidentialité de mon agence. Appuie-toi uniquement sur ces documents.
Tâche : synthétise, pour un acquéreur, les travaux votés ou envisagés et leurs montants, les procédures en cours, l’évolution des charges et les points de vigilance.
Sources : pour chaque affirmation, cite le document, la date et la page lorsqu’ils sont disponibles. Si une référence manque, précise ce qui manque.
Format : cinq rubriques courtes, puis trois questions à poser au syndic. Distingue clairement les résolutions votées, les sujets seulement discutés et les informations absentes. Écris « non précisé dans les documents » si tu ne trouves pas la réponse.</pre>
  </div>
  <div class="bloc">
    <h2>Confidentialité et vérification humaine</h2>
    <p>Avant de transmettre un document à un outil d’IA, appliquez les règles de confidentialité et de protection des données de votre agence. Utilisez un outil et un compte autorisés, limitez les données au nécessaire et retirez les éléments identifiants inutiles, y compris dans les pièces jointes.</p>
    <p>Vérifiez les citations, les montants et le statut des résolutions dans les documents originaux. Une synthèse aide à préparer le rendez-vous. La validation des informations transmises au client et la décision restent humaines.</p>
  </div>
  <div class="bloc">
    <h2>Claude ou ChatGPT dans une agence&nbsp;?</h2>
    <p>Essayez les deux outils sur des tâches définies. Par exemple, demandez une synthèse sourcée d’un PV d’AG, puis un brouillon d’annonce. Comparez les références aux documents, les omissions et le travail de relecture nécessaire. Le choix dépend du dossier, de la version utilisée et des règles de votre agence.</p>
    <p><a class="lien-texte" href="/formation-chatgpt-immobilier/">Voir les exemples d’usage de ChatGPT en immobilier</a>.</p>
  </div>
  <div class="bloc">
    <h2>Quels parcours IA abordent Claude chez Start Academia&nbsp;?</h2>
    <p>Le catalogue indique la place de Claude dans chaque parcours, ainsi que le programme complet et les conditions applicables.</p>
    ''' + parcours_claude_immobilier() + '''
    <p>Pour comparer les usages et les parcours, consultez la <a class="lien-texte" href="/formation-ia-immobilier/">page Formation IA immobilier</a>. Pour les informations locales, voyez la <a class="lien-texte" href="/formation-ia-nice/">page Formation IA à Nice</a>.</p>
    <p>Retrouvez les <a class="lien-texte" href="/financement-formation-immobilier/">informations sur le financement des formations</a> et les <a class="lien-texte" href="/resultats/">résultats de l’organisme</a>.</p>
  </div>''',
 [("Quels parcours abordent Claude chez Start Academia&nbsp;?", "Les cartes indiquées sur cette page correspondent aux parcours publics dont le programme mentionne Claude. Consultez chaque fiche pour connaître les usages abordés."),
  ("Claude peut-il distinguer des travaux votés de travaux seulement discutés&nbsp;?", "Vous pouvez lui demander de séparer les deux et de citer la résolution, la date et la page du PV. Vérifiez ensuite le résultat dans les documents originaux."),
  ("Puis-je transmettre un document client à Claude&nbsp;?", "Vérifiez d’abord les règles de votre agence et les conditions de l’outil utilisé. Utilisez uniquement des documents et données autorisés, en limitant les informations transmises au strict nécessaire."),
  ("Comment choisir entre Claude et ChatGPT&nbsp;?", "Comparez les réponses sur une même tâche avec un dossier autorisé. Examinez les sources, les omissions et le temps de vérification avant de choisir.")],
 libelle_appel="Trouver le parcours adapté")

# Conserver la même géométrie du bandeau avec les polices de secours et les WOFF2.
page_claude = racine / 'formation-claude-immobilier' / 'index.html'
style_claude = '''<style>
.page-tete-claude h1, .page-tete-claude .promesse { text-wrap: wrap; }
.page-tete-claude h1 > span, .page-tete-claude .promesse > span { display: block; }
.page-tete-claude .promesse { max-width: none; }
@media (max-width: 640px), (min-width: 1060px) {
  .page-tete-claude h1 > span > span { display: block; }
}
</style>
'''
html_claude = page_claude.read_text()
html_claude = html_claude.replace('</head>', style_claude + '</head>', 1)
html_claude = html_claude.replace('<section class="page-tete">', '<section class="page-tete page-tete-claude">', 1)
titre_claude_html = ' '.join(
    '<span>' + h.escape(groupe[0]) + (f' <span>{h.escape(groupe[1])}</span>' if len(groupe) > 1 else '') + '</span>'
    for groupe in titre_claude_groupes
)
intro_claude_html = ' '.join(f'<span>{h.escape(ligne)}</span>' for ligne in intro_claude_lignes)
html_claude = html_claude.replace(f'<h1>{titre_claude}</h1>', f'<h1>{titre_claude_html}</h1>', 1)
html_claude = html_claude.replace(f'<p class="promesse">{intro_claude}</p>',
                                   f'<p class="promesse">{intro_claude_html}</p>', 1)
page_claude.write_text(html_claude)


# ---------------------------------------------------------------- Formation IA directeurs et managers d'agence
ecrire('formation-ia-directeur-agence-immobiliere/',
 "Formation IA directeur d'agence immobilière | Start Academia",
 "Formation IA pour directeurs et managers d'agence immobilière : pilotage, entretiens individuels, recrutement, déploiement de l'IA dans l'équipe. Dès 42 €/h.",
 "Formation IA pour directeurs et managers d'agence immobilière.",
 "Vos conseillers commencent à utiliser l'IA, chacun à sa façon. Votre rôle&nbsp;: en faire un levier collectif, mesurable et conforme. Cette formation vous donne les outils pour piloter l'activité, accompagner chaque conseiller et déployer l'IA dans toute l'agence.",
 '''  <div class="bloc">
    <h2>Le rythme de votre agence</h2>
    <div class="agence">
      <p class="plan-intro">Composez votre équipe et choisissez la fréquence de vos entretiens. Votre agence se dessine, votre mois de pilotage s'écrit en dessous.</p>
      <div class="plan-scene">
        <div class="agence-reglages">
          <div class="agence-postes">
            <div class="agence-poste" data-poste="conseillers" data-max="40"><span class="tr-label">Conseillers</span><button type="button" aria-label="Un de moins">−</button><output>6</output><button type="button" aria-label="Un de plus">+</button></div>
            <div class="agence-poste" data-poste="assistantes" data-max="10"><span class="tr-label">Assistantes</span><button type="button" aria-label="Un de moins">−</button><output>1</output><button type="button" aria-label="Un de plus">+</button></div>
            <div class="agence-poste" data-poste="managers" data-max="10"><span class="tr-label">Managers</span><button type="button" aria-label="Un de moins">−</button><output>1</output><button type="button" aria-label="Un de plus">+</button></div>
            <div class="agence-poste agence-vous"><span class="tr-label">Directeur</span><output>Vous</output></div>
          </div>
          <div class="plan-champ">
            <span class="plan-label" id="agence-freq-l">Vos entretiens individuels</span>
            <div class="plan-format agence-freq" role="group" aria-labelledby="agence-freq-l">
              <button type="button" data-freq="4" aria-pressed="false">Chaque semaine</button>
              <button type="button" data-freq="2" aria-pressed="false">Tous les quinze jours</button>
              <button type="button" data-freq="1" aria-pressed="true">Chaque mois</button>
            </div>
          </div>
        </div>
        <div class="plan-vue">
          <canvas class="plan-toile agence-toile" aria-hidden="true"></canvas>
          <p class="plan-legende"><span class="pl-session">Vous</span><span class="pl-av">Managers</span><span class="pl-deb">Conseillers</span><span class="pl-ass">Assistantes</span></p>
        </div>
      </div>
      <div class="plan-resultat" aria-live="polite">
        <div class="plan-chiffres">
          <p><strong id="ag-equipe">9</strong><span id="ag-equipe-l">personnes dans l'agence</span></p>
          <p><strong id="ag-entretiens">8</strong><span id="ag-entretiens-l">entretiens par mois</span></p>
          <p><strong id="ag-prepa">40&nbsp;min</strong><span>pour les préparer tous</span></p>
        </div>
        <ol class="plan-etapes agence-etapes">
          <li><strong>Le lundi</strong><span>Quinze minutes pour lire l'activité de l'agence et de chaque conseiller&nbsp;: rendez-vous, mandats, exclusivités, ventes.</span></li>
          <li><strong>La réunion</strong><span>Quarante-cinq minutes au plus, debout, avec un support et une sortie en action.</span></li>
          <li><strong>Les entretiens</strong><span id="ag-e3">Un entretien chaque mois avec chacun, soit 8 entretiens par mois. Cinq minutes de préparation chacun, à partir des indicateurs du conseiller&nbsp;: 40 min par mois.</span></li>
          <li><strong>Le cadre</strong><span>Une charte d'usage de l'IA pour toute l'agence&nbsp;: données clients, RGPD, relecture de ce que l'IA produit.</span></li>
        </ol>
        <ul class="semaine-programme" id="ag-plan"></ul>
        <div class="plan-actions">
          <a class="action agence-appel" href="https://meet.brevo.com/jean-guy-ourmieres/appel-decouverte" rel="noopener">Parler de mon agence&nbsp;: réserver l'appel<svg aria-hidden="true"><use href="#fleche"/></svg></a>
          <button type="button" class="plan-copier" hidden>Copier mon plan</button>
          <span class="plan-note">Devis établi après l'appel découverte de 30 minutes.</span>
        </div>
      </div>
    </div>
  </div>
  <div class="bloc">
    <h2>Et votre semaine de directeur&nbsp;?</h2>
    <div class="semaine" data-pour="votre équipe et vos clients" data-evenement="semaine_directeur">
      <p class="plan-intro">Cochez vos tâches et indiquez le temps que vous y passez aujourd'hui. La seconde pile, c'est la même semaine avec la méthode.</p>
      <div class="plan-scene">
        <div class="semaine-choix">
          <fieldset class="semaine-etape"><legend>Piloter</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="15"><span class="tache-nom">Lire l'activité de l'agence et de chaque conseiller</span><em class="tache-ia">15&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5"><span class="tache-nom">Préparer un entretien individuel</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
          <fieldset class="semaine-etape"><legend>Animer</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="1"><span class="tache-nom">Préparer la réunion d'équipe</span><em class="tache-ia">1&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5"><span class="tache-nom">Préparer une formation ou un atelier pour l'équipe</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
          <fieldset class="semaine-etape"><legend>Faire grandir l'équipe</legend><ul>
            <li class="tache"><label><input type="checkbox" data-ia="30"><span class="tache-nom">Coacher un agent, mail de récap et plan d'action compris</span><em class="tache-ia">30&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="10"><span class="tache-nom">Recruter&nbsp;: annonce, tri des candidatures, préparation de l'entretien</span><em class="tache-ia">10&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
          <fieldset class="semaine-etape"><legend>Gérer l'agence</legend><ul>
            <li class="tache"><label><input type="checkbox" data-gain="30"><span class="tache-nom">Traiter l'administratif&nbsp;: courriers, mails, comptes rendus</span><em class="tache-ia">30&nbsp;% de temps gagné</em></label></li>
            <li class="tache"><label><input type="checkbox" data-gain="50"><span class="tache-nom">Suivre la comptabilité&nbsp;: honoraires et commissions</span><em class="tache-ia">50&nbsp;% de temps gagné</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="0.5"><span class="tache-nom">Répondre à une question juridique de l'équipe</span><em class="tache-ia">30&nbsp;s avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="5"><span class="tache-nom">Planifier les publications de l'agence</span><em class="tache-ia">5&nbsp;min avec la méthode</em></label></li>
            <li class="tache"><label><input type="checkbox" data-ia="2"><span class="tache-nom">Répondre à un avis client</span><em class="tache-ia">2&nbsp;min avec la méthode</em></label></li>
          </ul></fieldset>
        </div>
        <div class="plan-vue semaine-vue">
          <canvas class="plan-toile semaine-toile" aria-hidden="true"></canvas>
          <p class="plan-legende"><span class="pl-session">Aujourd'hui</span><span class="pl-deb">Avec la méthode</span><span class="plan-echelle">1 étage = 1 heure</span></p>
        </div>
      </div>
      <div class="plan-resultat" aria-live="polite">
        <div class="plan-chiffres">
          <p><strong id="sm-auj">0&nbsp;min</strong><span>aujourd'hui, par semaine</span></p>
          <p><strong id="sm-ia">0&nbsp;min</strong><span>avec la méthode</span></p>
          <p><strong id="sm-gain">–</strong><span>rendues à votre équipe</span></p>
        </div>
        <p class="semaine-phrase" id="sm-phrase">Cochez une première tâche pour commencer.</p>
        <ul class="semaine-programme" id="sm-programme" hidden></ul>
        <div class="plan-actions">
          <a class="action semaine-appel" href="https://meet.brevo.com/jean-guy-ourmieres/appel-decouverte" rel="noopener">Parler de mon agence&nbsp;: réserver l'appel<svg aria-hidden="true"><use href="#fleche"/></svg></a>
          <button type="button" class="plan-copier" hidden>Copier ma semaine</button>
          <span class="plan-note">Temps annoncés dans nos formations, une fois l'outil en place. Les pourcentages s'appliquent à votre temps actuel.</span>
        </div>
      </div>
    </div>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un directeur passe ses lundis à compiler des chiffres dans trois logiciels, prépare ses entretiens individuels de mémoire, et découvre que deux conseillers collent les coordonnées de vendeurs dans ChatGPT. Il n'a pas besoin d'un outil de plus&nbsp;: il a besoin d'une méthode de pilotage et de règles communes.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Piloter avec les bons indicateurs.</strong> Avec <strong>Academia Pilotage</strong>, notre outil maison, vous suivez l'activité de l'agence et de chaque conseiller&nbsp;: rendez-vous, mandats, exclusivités, ventes.</li>
      <li><strong>Préparer des entretiens individuels utiles.</strong> Avec <strong>Academia Parcours</strong>, chaque conseiller a son diagnostic de performance immobilière et ses objectifs. L'entretien part des faits, pas des impressions.</li>
      <li><strong>Recruter et intégrer plus vite.</strong> L'IA vous aide à rédiger l'annonce de recrutement, à préparer l'entretien et à construire le parcours d'intégration du nouveau conseiller.</li>
      <li><strong>Déployer l'IA dans l'équipe.</strong> Une charte d'usage de l'IA pour l'agence (RGPD, données clients, vérification), des prompts partagés, et un plan de formation par poste.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Un point d'activité hebdomadaire prêt.</strong> Sans compiler les chiffres à la main.</li>
      <li><strong>Des entretiens individuels préparés.</strong> À partir de données, avec des objectifs suivis.</li>
      <li><strong>Une équipe qui utilise l'IA de la même façon.</strong> Dans un cadre conforme.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : préparer un entretien individuel", """Rôle : tu es un directeur d'agence immobilière expérimenté qui prépare l'entretien mensuel d'un conseiller.
Contexte : indicateurs du mois du conseiller [RENDEZ-VOUS VENDEURS, ESTIMATIONS, MANDATS, DONT EXCLUSIFS, VISITES, OFFRES, VENTES] et ceux du mois précédent. Objectifs fixés : [OBJECTIFS]. Ce que j'ai observé : [POINTS FORTS / DIFFICULTÉS].
Tâche : prépare-moi un déroulé d'entretien de 30 minutes : ce qui progresse, le point bloquant principal dans la chaîne (prospection, estimation, mandat, visite, offre), 2 actions concrètes pour le mois prochain et la façon de les suivre. Ton bienveillant et exigeant.
Format : déroulé en 4 temps, puis 5 questions ouvertes à poser au conseiller.""") + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Laisser chacun utiliser l'IA sans cadre.</strong> Sans charte commune, les données clients finissent dans des outils non maîtrisés.</li>
      <li><strong>Piloter uniquement au chiffre d'affaires.</strong> Il arrive trop tard. Les indicateurs d'activité permettent d'agir avant.</li>
      <li><strong>Mettre les données nominatives des salariés dans l'IA.</strong> Travaillez avec des indicateurs anonymisés.</li>
      <li><strong>Former l'équipe d'un bloc.</strong> Un débutant et un conseiller avancé n'ont pas les mêmes besoins&nbsp;: un parcours par niveau.</li>
    </ul>
  </div>
''' + formation_bloc("Pour les directeurs et managers, la formation s'appuie sur nos outils maison Academia Pilotage et Academia Parcours, et peut se compléter d'un <a class=\"lien-texte\" href=\"/coaching-pour-directeur-dagence-immobiliere-dans-le-06/\">coaching de direction et d'un audit d'agence</a>.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("Cette formation est-elle réservée aux directeurs&nbsp;?", "Elle s'adresse aux directeurs, managers, responsables d'équipe et animateurs de réseau de mandataires, c'est-à-dire à toute personne qui accompagne des conseillers."),
  ("Faut-il déjà utiliser l'IA&nbsp;?", "Non. La formation existe en version débutant et en version avancée. Le but est de piloter l'agence et d'encadrer les usages, pas de devenir technicien."),
  ("Peut-on former toute l'équipe ensuite&nbsp;?", "Oui. Nous construisons un plan de formation par poste. Les fiches du catalogue précisent les modalités des programmes."),
  ("Combien coûte la formation&nbsp;?", "À partir de 42 € HT de l'heure. Le devis précis est établi après l'appel découverte. L’OPCO de l’agence ou le fonds d’assurance formation du dirigeant peut intervenir selon la situation et ses critères.")],
)

# ---------------------------------------------------------------- Formation IA réseaux de mandataires
ecrire('formation-ia-reseau-mandataires/',
 "Formation IA réseau de mandataires | Start Academia",
 "Formation IA pour réseaux de mandataires immobiliers : diagnostic par mandataire, outils inclus. Certifié Qualiopi.",
 "Formation IA pour réseaux de mandataires immobiliers.",
 "Vos mandataires testent déjà l'IA, chacun dans son coin et avec des résultats inégaux. Nous déployons une formation concrète dans tout le réseau&nbsp;: mêmes méthodes, mêmes outils, un cadre conforme, et un parcours adapté au niveau de chacun.",
 '''  <div class="bloc">
    <h2>Construisez votre plan de déploiement</h2>
    <div class="plan-reseau">
      <p class="plan-intro">Réglez les quatre curseurs&nbsp;: votre réseau se répartit en groupes de niveau et votre plan s'écrit en dessous. Les formats du simulateur sont des hypothèses. Le catalogue indique les modalités des formations proposées.</p>
      <div class="plan-scene">
        <form class="plan-reglages" onsubmit="return false">
          <div class="plan-champ">
            <label for="plan-n">Votre réseau</label>
            <output class="plan-val plan-val-n" for="plan-n">120 mandataires</output>
            <input id="plan-n" type="range" min="10" max="1000" step="10" value="120">
          </div>
          <div class="plan-champ">
            <label for="plan-deb">Part de débutants en IA</label>
            <output class="plan-val plan-val-deb" for="plan-deb">72 débutants · 48 déjà utilisateurs</output>
            <input id="plan-deb" type="range" min="0" max="100" step="10" value="60">
          </div>
          <div class="plan-champ">
            <label for="plan-h">Durée du parcours</label>
            <output class="plan-val plan-val-h" for="plan-h">16 h par mandataire</output>
            <input id="plan-h" type="range" min="4" max="32" step="4" value="16">
          </div>
          <div class="plan-champ">
            <span class="plan-label" id="plan-format-l">Format du scénario</span>
            <div class="plan-format" role="group" aria-labelledby="plan-format-l">
              <button type="button" data-format="visio" aria-pressed="true">Visio</button>
              <button type="button" data-format="presentiel" aria-pressed="false">Présentiel</button>
              <button type="button" data-format="mixte" aria-pressed="false">Les deux</button>
            </div>
          </div>
        </form>
        <div class="plan-vue">
          <canvas class="plan-toile" aria-hidden="true"></canvas>
          <p class="plan-legende"><span class="pl-deb">Débutants</span><span class="pl-av">Déjà utilisateurs</span><span class="pl-session">Une session, 50 au plus</span><span class="plan-echelle">1 point = 1 mandataire</span></p>
        </div>
      </div>
      <div class="plan-resultat" aria-live="polite">
        <div class="plan-chiffres">
          <p><strong id="pt-groupes">3</strong><span id="pt-groupes-l">groupes de niveau</span></p>
          <p><strong id="pt-h">16&nbsp;h</strong><span>par mandataire</span></p>
          <p><strong id="pt-format">Visio</strong><span>format du scénario</span></p>
        </div>
        <ol class="plan-etapes">
          <li><strong>Diagnostic</strong><span id="pe-1">Les 120 mandataires font leur diagnostic avec Academia Parcours&nbsp;: vous savez qui débute et qui est avancé.</span></li>
          <li><strong>Groupes</strong><span id="pe-2">2 groupes débutants et 1 groupe avancé, 50 mandataires au plus par session.</span></li>
          <li><strong>Sessions</strong><span id="pe-3">16 h par mandataire, en visio. Les heures comptent pour la loi ALUR.</span></li>
          <li><strong>Outils et cadre</strong><span>Nos outils maison remis à chaque mandataire, et une charte d'usage de l'IA commune au réseau.</span></li>
        </ol>
        <div class="plan-actions">
          <a class="action plan-appel" href="https://meet.brevo.com/jean-guy-ourmieres/appel-decouverte" rel="noopener">Recevoir mon devis&nbsp;: réserver l'appel<svg aria-hidden="true"><use href="#fleche"/></svg></a>
          <button type="button" class="plan-copier" hidden>Copier mon plan</button>
          <span class="plan-note">Devis établi après l'appel découverte de 30 minutes.</span>
        </div>
      </div>
    </div>
  </div>
  <div class="bloc">
    <h2>Le cas en réseau</h2>
    <p>Un réseau réunit des mandataires qui démarrent et d'autres qui signent depuis dix ans. Certains rédigent déjà leurs annonces avec ChatGPT, d'autres n'ont jamais ouvert l'outil, et quelques-uns y collent les coordonnées de leurs vendeurs. L'animateur n'a ni le temps ni le support pour remettre tout le monde au même niveau. Il lui faut un programme commun, découpé par niveau, que chaque mandataire applique dès le lendemain sur ses propres dossiers.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Situer chaque mandataire.</strong> Avec <strong>Academia Parcours</strong>, notre outil maison gratuit, chacun fait son diagnostic de performance immobilière. Vous savez qui est débutant, qui est avancé, et sur quelle étape du métier chacun perd du temps.</li>
      <li><strong>Un programme calé sur la chaîne du métier.</strong> Prospection, découverte vendeur, estimation, mandat, acquéreurs, visites et offres, organisation, administratif&nbsp;: on part des fondamentaux que vos mandataires connaissent, puis on les accélère avec l'IA. Le programme reprend vos process et vos outils réseau.</li>
      <li><strong>Des exercices adaptés au niveau.</strong> Version débutant et version avancée, sur des dossiers réels apportés par les participants.</li>
      <li><strong>Les outils pour chaque mandataire.</strong> Nos outils maison (Academia Secteur, Localisateur, Profiling, ACM) sont utilisés pendant la formation et restent accessibles ensuite.</li>
      <li><strong>Un cadre commun.</strong> Une charte d'usage de l'IA pour le réseau&nbsp;: données clients et RGPD, mentions obligatoires des annonces, relecture systématique de ce que l'IA produit.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que le réseau y gagne</h2>
    <ul class="points">
      <li><strong>Des mandataires autonomes plus vite.</strong> Y compris ceux qui démarrent dans le métier.</li>
      <li><strong>Des pratiques homogènes et conformes.</strong> Les mêmes méthodes et le même cadre d'un mandataire à l'autre.</li>
      <li><strong>Un argument de recrutement et de fidélisation.</strong> Une formation certifiée Qualiopi, avec des outils fournis.</li>
      <li><strong>Des heures qui comptent pour la loi ALUR.</strong> Avec une attestation pour chaque participant.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>Deux façons de financer</h2>
    <ul class="points">
      <li><strong>Partenariat réseau.</strong> Le réseau peut financer la formation pour tout ou partie de ses mandataires. Le devis est établi après l'appel découverte.</li>
      <li><strong>Financement individuel.</strong> Les mandataires indépendants peuvent solliciter leur fonds d’assurance formation, selon leur situation et les critères du fonds. Nous montons le dossier avec eux. Le financeur décide de la prise en charge.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : préparer le plan de montée en compétence du réseau", """Rôle : tu es un animateur de réseau de mandataires immobiliers expérimenté, responsable de la formation.
Contexte : mon réseau compte [NOMBRE] mandataires, dont [NOMBRE] en première année. Niveau en IA : [DÉBUTANTS / QUELQUES UTILISATEURS / USAGE RÉGULIER]. Les étapes du métier où ils perdent le plus de temps : [EX. PROSPECTION, RÉDACTION D'ANNONCES, SUIVI VENDEUR]. Format possible : [VISIO / PRÉSENTIEL / LES DEUX].
Tâche : propose un plan de montée en compétence sur 3 mois, avec un parcours débutant et un parcours avancé. Pour chaque mois : l'étape du métier travaillée, l'objectif concret pour le mandataire, et l'indicateur que je peux suivre.
Format : un tableau par parcours, puis 5 règles d'usage de l'IA à faire respecter dans le réseau (données clients, mentions obligatoires, relecture).""") + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Une visio unique pour tout le réseau.</strong> Les débutants décrochent, les avancés s'ennuient. Mieux vaut deux groupes de niveau.</li>
      <li><strong>Former à un outil plutôt qu'au métier.</strong> Un mandataire retient ce qui lui fait gagner un mandat ou une heure, pas une liste de fonctionnalités.</li>
      <li><strong>Laisser circuler les données clients.</strong> Sans règle commune, des coordonnées de vendeurs finissent dans des outils grand public.</li>
      <li><strong>Publier sans relire.</strong> Une annonce rédigée par l'IA reste soumise aux mentions obligatoires (honoraires, DPE, statut du mandataire).</li>
    </ul>
  </div>
''' + formation_bloc("Pour un réseau, le programme est construit avec vous à partir de nos formations existantes. Les animateurs et managers de réseau peuvent suivre en complément la <a class=\"lien-texte\" href=\"/formation-ia-directeur-agence-immobiliere/\">formation IA pour directeurs et managers</a>.") + '\n' + GARANTIES,
 [("Comment connaître la modalité proposée pour mon réseau&nbsp;?", "La modalité est indiquée sur la fiche du programme. Les choix du simulateur servent à explorer des scénarios."),
  ("Nos mandataires n'ont pas tous le même niveau. Comment faites-vous&nbsp;?", "Chacun fait d'abord son diagnostic avec Academia Parcours. Le diagnostic sert à adapter les exercices, avec une version débutant et une version avancée du programme."),
  ("Qui finance la formation&nbsp;?", "Le réseau peut financer la formation dans le cadre d’un partenariat. Un mandataire indépendant peut solliciter son fonds d’assurance formation, sous réserve de son accord. Nous montons les dossiers avec vous. La formation n'est pas éligible au CPF à ce jour."),
  ("Les outils restent-ils accessibles après la formation&nbsp;?", "Oui. Les outils maison utilisés pendant la formation restent accessibles ensuite. Les conditions sont précisées dans le devis."),
  ("Combien coûte la formation&nbsp;?", "À partir de 42 € HT de l'heure. Le devis dépend du nombre de mandataires, du format et de la durée&nbsp;: il est établi après l'appel découverte.")],
)



# ================================================================ Guide : auto-entrepreneur et 3 000 € (reprise de l'article le plus vu de l'ancien site)
def donnees_guide_financement(registre, jour):
    def euros(centimes):
        entier, cents = divmod(centimes, 100)
        montant = f'{entier:,}'.replace(',', '&nbsp;')
        return montant + (f',{cents:02d}' if cents else '') + '&nbsp;€'

    def source(identifiant, libelle):
        url = h.escape(registre['sources'][identifiant]['url'], quote=True)
        return f'<a class="lien-texte" href="{url}" rel="noopener">{h.escape(libelle)}</a>'

    def reference(bareme):
        return (f'<strong>Barème de référence {bareme["annee"]} — vérifiez les conditions '
                f"applicables à l'année de votre demande.</strong>")

    agefice = bareme_documente(
        registre['baremes'], financeur='AGEFICE', public='independants-rattaches-agefice', jour=jour,
    )
    if agefice:
        regles = agefice['regles']
        lignes = []
        for borne in regles['plafonds_annuels_par_cfp']:
            minimum, maximum = borne['cfp_min'], borne['cfp_max']
            if maximum == 0:
                cfp = 'CFP nulle'
            elif maximum is None:
                cfp = f'CFP d’au moins {euros(minimum)}'
            elif minimum == 1:
                cfp = f'CFP positive, inférieure à {euros(maximum + 1)}'
            else:
                cfp = f'CFP entre {euros(minimum)} et {euros(maximum)}'
            lignes.append(f'<li>{cfp} : plafond annuel de {euros(borne["plafond"])}.</li>')
        horaires = regles['plafonds_horaires']
        delai = regles['depot_au_siege']
        minimum = delai['minimum_avant_debut']['valeur']
        maximum = delai['maximum_avant_debut']['valeur']
        periode = agefice['periode']
        liens_agefice = ' · '.join(source(ref, registre['sources'][ref]['titre']) for ref in agefice['sources'])
        agefice_html = f'''<p>{reference(agefice)} Dispositif général AGEFICE, période du {date_fr(periode["du"])} au {date_fr(periode["au"])}. Vérifiez les exclusions auprès de l’AGEFICE.</p>
    <ul class="points">{"".join(lignes)}</ul>
    <p>Plafonds horaires de cette campagne&nbsp;: {euros(horaires["presentiel"])} en présentiel, {euros(horaires["distanciel_synchrone"])} en distanciel synchrone et {euros(horaires["distanciel_asynchrone"])} en distanciel asynchrone. Ces catégories sont celles du financeur.</p>
    <p>Délais de dépôt de cette campagne au siège de l’AGEFICE&nbsp;: au moins {minimum} jours calendaires et au maximum {maximum} mois avant le début de la formation. Les dispositifs particuliers, dont certaines formations RNCP, suivent des critères propres.</p>
    <p>{liens_agefice}</p>'''
    else:
        agefice_html = '''<p>Aucun barème AGEFICE vérifié pour la période de consultation n’est affiché ici. Consultez les critères officiels de la campagne de votre demande.</p>
    <p><a class="lien-texte" href="https://communication-agefice.fr/" rel="noopener">Vérifier la campagne auprès de l’AGEFICE</a>.</p>'''

    publics_fifpl = (
        ('agents-immobiliers-6831z', 'Agents immobiliers 6831Z', 'fifpl_immobiliers_2026'),
        ('agents-commerciaux-immobilier-codes-vises', 'Agents commerciaux exerçant dans l’immobilier',
         'fifpl_commerciaux_2026'),
    )
    lignes = []
    for public, libelle, identifiant in publics_fifpl:
        fiche = bareme_documente(registre['baremes'], financeur='FIF PL', public=public, jour=jour)
        if fiche:
            regles = fiche['regles']
            periode = fiche['periode']
            texte = (f'{reference(fiche)} Fiche du {date_fr(periode["du"])} au {date_fr(periode["au"])} : '
                     f'plafonds cœur de métier de {euros(regles["plafond_annuel_coeur_de_metier"])} par an et '
                     f'{euros(regles["plafond_journalier_coeur_de_metier"])} par jour. '
                     'Vérifiez la fiche applicable à votre activité.')
            lien = source(fiche['sources'][0], 'Consulter la fiche professionnelle officielle')
        else:
            texte = 'Vérifiez la fiche correspondant à votre code d’activité et à votre campagne.'
            lien = (source(identifiant, 'Consulter la fiche 2026 à titre de référence')
                    if jour.year == 2026 else
                    '<a class="lien-texte" href="https://fifpl.fr/" rel="noopener">Consulter le FIF PL</a>')
        lignes.append(f'<li><strong>{libelle}.</strong> {texte} {lien}.</li>')
    fifpl_html = '<ul class="points">' + '\n'.join(lignes) + '</ul>'
    sources = ' · '.join(source(ref, registre['sources'][ref]['titre']) for ref in registre['sources_generales'])
    return agefice_html, fifpl_html, sources


agefice_guide, fifpl_guide, sources_guide_financement = donnees_guide_financement(lire_registre(), date_du_site())
chemin_guide_financement = 'financement-formation-auto-entrepreneur/'
titre_guide_financement = 'Financer sa formation quand on est auto-entrepreneur'
intro_guide_financement = ("Vous exercez à votre compte dans l’immobilier&nbsp;? Commencez par identifier votre fonds "
                          "de financement. Votre attestation CFP vous aide à préparer la demande.")
ecrire(chemin_guide_financement,
 'Financement formation auto-entrepreneur | Start Academia',
 "Auto-entrepreneur ou mandataire immobilier ? Vérifiez votre attestation CFP, identifiez votre fonds de formation et préparez votre demande de financement.",
 titre_guide_financement,
 intro_guide_financement,
 '''  <div class="bloc">
    <h2>Comprendre ses droits à la formation professionnelle</h2>
    <p>En tant qu’indépendant, vous pouvez solliciter un fonds d’assurance formation (FAF) si vous remplissez ses conditions. La contribution à la formation professionnelle (CFP) et le rattachement au fonds font partie des éléments à vérifier. Le financeur décide de la prise en charge du parcours retenu.</p>
  </div>
  <div class="bloc">
    <h2>Identifier son statut et son fonds de financement</h2>
    <p>Agent commercial, mandataire en réseau ou dirigeant d’agence&nbsp;: partez de votre situation réelle. Si vous exercez comme indépendant, relevez le fonds indiqué sur votre attestation CFP. Votre intitulé de métier et votre régime fiscal peuvent orienter la recherche. Confirmez le rattachement avec l’attestation.</p>
    <p>Si vous êtes salarié ou recherchez un financement pour vos salariés, consultez la <a class="lien-texte" href="/financement-formation-immobilier/">page financement des formations immobilières</a>.</p>
  </div>
  <div class="bloc" id="attestation-cfp">
    <h2>Télécharger et lire son attestation CFP</h2>
    <ol class="points numerotes">
      <li>Connectez-vous à votre <a class="lien-texte" href="https://www.autoentrepreneur.urssaf.fr/" rel="noopener">espace officiel URSSAF</a>.</li>
      <li>Dans vos attestations, téléchargez celle de contribution à la formation professionnelle correspondant à la campagne de votre demande.</li>
      <li>Vérifiez le fonds indiqué, la période de référence et le montant de CFP attesté. En cas d’information manquante ou de doute, contactez l’URSSAF ou votre fonds avant d’estimer un budget.</li>
    </ol>
    <p>Préparez ces informations pour votre appel découverte. Gardez le PDF pour vos démarches auprès du financeur.</p>
  </div>
  <div class="bloc" id="agefice">
    <h2>Comprendre les conditions AGEFICE</h2>
    <p>Ce dispositif concerne les ressortissants AGEFICE. Le montant attesté de CFP, le programme et la date de dépôt font partie des éléments examinés.</p>
    ''' + agefice_guide + '''
  </div>
  <div class="bloc" id="fif-pl">
    <h2>Comprendre les conditions FIF PL</h2>
    <p>Les agents immobiliers et les agents commerciaux exerçant dans l’immobilier peuvent relever de fiches professionnelles différentes. Vérifiez le rattachement, le code d’activité et le thème de formation. Pour une micro-entreprise, demandez la règle de proratisation applicable à votre dossier.</p>
    ''' + fifpl_guide + '''
  </div>
  <div class="bloc">
    <h2>OPCO ou fonds d’assurance formation&nbsp;?</h2>
    <p>Le FAF intervient pour la formation d’un indépendant qui relève de ses critères. L’OPCO intervient notamment pour les formations des salariés, à la demande de l’employeur, selon la branche et le dispositif. Si vous êtes à la fois indépendant et employeur, vérifiez quel dispositif correspond au bénéficiaire de la formation.</p>
  </div>
  <div class="bloc">
    <h2>Du devis au reste à charge</h2>
    <ul class="points">
      <li><strong>Prix au devis</strong>&nbsp;: tarif du programme retenu, consultable dans le <a class="lien-texte" href="/formations/">catalogue des formations</a> et sur le devis.</li>
      <li><strong>Plafond du financeur</strong>&nbsp;: limite de prise en charge fixée par le dispositif, par exemple à l’heure ou à la journée.</li>
      <li><strong>Enveloppe disponible</strong>&nbsp;: budget qui peut rester pour la campagne après les financements déjà mobilisés.</li>
      <li><strong>Montant accordé</strong>&nbsp;: somme confirmée sur votre notification, selon les dépenses et les heures retenues.</li>
      <li><strong>Reste à charge et avance de frais</strong>&nbsp;: vérifiez la différence entre le coût et la somme accordée, ainsi que l’éventuel paiement à avancer avant remboursement.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>Préparer sa demande de financement</h2>
    <p>Choisissez un parcours, relevez la durée et la modalité indiquées sur sa fiche, puis demandez le devis et le programme. Confirmez auprès du financeur les pièces, les délais de dépôt et les modalités de remboursement. Lors de l’appel découverte, apportez le nom du fonds, la période de l’attestation CFP et le programme qui vous intéresse.</p>
    <p><a class="lien-texte" href="/documents/certificat-qualiopi.pdf">Consulter le certificat Qualiopi de Start Academia</a>.</p>
  </div>
  <div class="bloc">
    <h2>Sources officielles</h2>
    <p>''' + sources_guide_financement + '''</p>
  </div>''',
 [("Où trouver l’attestation CFP&nbsp;?", "Téléchargez-la dans la rubrique des attestations de votre espace URSSAF. Relevez le fonds, la période de référence et le montant attesté."),
  ("Mon statut de mandataire détermine-t-il mon fonds&nbsp;?", "Vérifiez le fonds indiqué sur votre attestation. Le rattachement et la fiche applicable dépendent de votre situation et de votre activité."),
  ("Puis-je obtenir une formation sans reste à charge&nbsp;?", "Cela dépend du devis, de l’enveloppe disponible, des critères du financeur et de son accord. Vérifiez aussi l’avance éventuelle de frais."),
  ("Quels barèmes s’appliquent à ma demande&nbsp;?", "Vérifiez la campagne, la date d’effet de la fiche et les critères de votre financeur. Les montants des campagnes précédentes ne sont pas reconduits automatiquement.")],
 libelle_appel="Faire le point sur mon financement")

# Fixer les retours à la ligne du bandeau avant l'arrivée des polices locales.
page_guide_financement = racine / chemin_guide_financement / 'index.html'
style_guide_financement = '''<style>
.page-tete-financement h1, .page-tete-financement .promesse { text-wrap: wrap; }
.page-tete-financement .promesse { max-width: none; }
.page-tete-financement br { display: none; }
@media (width < 350px) {
  .page-tete-financement .titre-etroit { display: inline; }
}
@media (350px <= width < 450px), (width >= 1280px) {
  .page-tete-financement .titre-quatre { display: inline; }
}
@media (450px <= width < 600px), (960px <= width < 1280px) {
  .page-tete-financement .titre-trois { display: inline; }
}
@media (600px <= width < 960px) {
  .page-tete-financement .titre-deux { display: inline; }
}
@media (width < 420px) {
  .page-tete-financement .intro-etroite { display: inline; }
}
@media (420px <= width < 560px) {
  .page-tete-financement .intro-mobile { display: inline; }
}
@media (width >= 560px) {
  .page-tete-financement .intro-large { display: inline; }
}
</style>
'''
titre_guide_html = (
    'Financer sa<br class="titre-etroit titre-quatre"> formation<br class="titre-etroit titre-trois"> '
    'quand<br class="titre-deux titre-quatre"> on<br class="titre-etroit"> est<br class="titre-trois"> '
    'auto-<br class="titre-etroit titre-quatre">entrepreneur'
)
intro_guide_html = (
    'Vous exercez à votre compte dans<br class="intro-etroite intro-mobile"> '
    'l’immobilier&nbsp;? Commencez par<br class="intro-etroite intro-large"> '
    'identifier<br class="intro-mobile"> votre fonds de<br class="intro-etroite"> '
    'financement. Votre attestation<br class="intro-mobile"> CFP<br class="intro-etroite intro-large"> '
    'vous aide à préparer la demande.'
)
html_guide_financement = page_guide_financement.read_text()
html_guide_financement = html_guide_financement.replace('</head>', style_guide_financement + '</head>', 1)
html_guide_financement = html_guide_financement.replace(
    '<section class="page-tete">', '<section class="page-tete page-tete-financement">', 1,
)
html_guide_financement = html_guide_financement.replace(f'<h1>{titre_guide_financement}</h1>', f'<h1>{titre_guide_html}</h1>', 1)
html_guide_financement = html_guide_financement.replace(
    f'<p class="promesse">{intro_guide_financement}</p>', f'<p class="promesse">{intro_guide_html}</p>', 1,
)
page_guide_financement.write_text(html_guide_financement)


# ================================================================ Guide : prospecter sans pige (fin du démarchage téléphonique, 11 août 2026)
# Inspiré de la masterclass Immo2 « Les nouvelles techniques de prospection dans un monde sans pige »
# (Sébastien Tedesco et Jean-Guy Ourmières, 21 mai 2026).
ecrire('prospection-immobiliere-sans-pige/',
 'Prospection immobilière sans pige : la méthode 2026',
 "Pige interdite depuis le 11 août 2026 : ce qui reste permis et 7 tactiques pour rentrer des vendeurs sans appel à froid. Méthode et prompt gratuit.",
 "Prospecter sans pige&nbsp;: la méthode qui remplace le téléphone.",
 "Depuis le 11 août 2026, appeler un particulier repéré sur une annonce est interdit sans son accord. Vous perdez une tactique, la pige. Vous gagnez une méthode&nbsp;: apporter de la valeur à la bonne personne, par le bon canal, assez souvent pour devenir l'agent du quartier.",
 """  <div class="bloc">
    <h2>Ce qui a changé le 11 août 2026</h2>
    <ul class="points">
      <li><strong>Plus d'appel sans consentement.</strong> La loi du 30 juin 2025 interdit de démarcher un consommateur par téléphone s'il n'a pas donné son accord au préalable. Le numéro affiché dans une annonce de particulier ne vaut pas accord&nbsp;: la pige téléphonique classique est terminée.</li>
      <li><strong>Un consentement encadré.</strong> Le décret du 23 juillet 2026 limite sa durée à un an, sans reconduction tacite. Il doit résulter d'un acte clair, et vous devez pouvoir le prouver.</li>
      <li><strong>Des sanctions lourdes.</strong> Jusqu'à 75&nbsp;000&nbsp;€ d'amende pour une personne physique et 375&nbsp;000&nbsp;€ pour une société.</li>
      <li><strong>Bloctel n'existe plus.</strong> Il n'y a plus de liste à consulter&nbsp;: sans accord, on n'appelle pas.</li>
    </ul>
    <p><strong>Ce qui reste permis</strong>&nbsp;: le courrier adressé, le boîtage (en respectant le «&nbsp;Stop Pub&nbsp;»), le terrain, les réseaux sociaux, et l'appel d'une personne qui vous l'a demandé, par exemple via un formulaire. L'e-mail et le SMS de prospection vers un particulier demandent, eux, son accord préalable.</p>
  </div>
  <div class="bloc">
    <h2>La grammaire de la prospection&nbsp;: cible × contenu × canal</h2>
    <p>La pige n'était qu'une seule combinaison&nbsp;: vendeur particulier × «&nbsp;je peux vous aider&nbsp;» × téléphone. Une tactique, c'est toujours trois choix&nbsp;:</p>
    <ul class="points">
      <li><strong>La cible</strong>&nbsp;: voisins d'un bien que vous venez de rentrer, vendeurs particuliers, acquéreurs reçus en agence, anciens clients vendeurs ou acheteurs, réseau personnel, habitants du secteur.</li>
      <li><strong>Le contenu</strong>&nbsp;: baromètre de la résidence, dossier expert (DPE, succession), guide vendeur, foire aux questions interactive, étude de cas, gazette du quartier, avis clients, simple «&nbsp;j'ai pensé à vous&nbsp;».</li>
      <li><strong>Le canal</strong>&nbsp;: courrier adressé, boîtage, e-mail, SMS, QR code, réseaux sociaux, rencontre terrain, téléphone quand la personne l'a accepté.</li>
    </ul>
    <p>7 cibles × 8 contenus × 8 canaux&nbsp;: plus de 400 combinaisons possibles. Et une règle pour les faire fonctionner&nbsp;: <strong>régularité × présence sur plusieurs canaux × valeur apportée</strong>. Un propriétaire ne vous confie pas son bien au premier contact&nbsp;: il faut passer d'une prospection <em>intéressée</em> à une prospection <em>intéressante</em>.</p>
  </div>
  <div class="bloc">
    <h2>7 tactiques qui rentrent des vendeurs sans appel à froid</h2>
    <ol class="points numerotes">
      <li><strong>Le baromètre de la résidence.</strong> Vous venez de faire une estimation&nbsp;? Compilez en moins d'une semaine un baromètre de la résidence (prix au m², évolution, délais de vente) et déposez-le dans toutes les boîtes. Une estimation devient 70 points de contact qui apportent une information, pas une sollicitation.</li>
      <li><strong>Le dossier DPE.</strong> À un vendeur dont le logement est mal classé, ne dites pas «&nbsp;j'ai vu votre DPE, je peux vous aider&nbsp;» (rejet immédiat). Envoyez par courrier un dossier qui montre comment gagner une classe avec un budget réaliste. Vous créez un capital de confiance.</li>
      <li><strong>La FAQ «&nbsp;vendre seul, bien accompagné&nbsp;» par QR code.</strong> Un courrier avec un QR code mène à un assistant qui répond aux questions du vendeur particulier. Pour obtenir la réponse détaillée ou être rappelé, il laisse ses coordonnées <strong>et coche son accord</strong>&nbsp;: c'est un consentement documenté, et un contact qualifié.</li>
      <li><strong>Les zones qui tournent.</strong> Le fichier public des ventes (DVF), analysé avec l'IA, fait ressortir les rues où les biens changent de mains plus souvent que la moyenne. Vous concentrez vos baromètres et vos courriers là où ça vend.</li>
      <li><strong>Les acquéreurs reçus en agence.</strong> Recevez vos acheteurs physiquement et poussez la découverte&nbsp;: beaucoup sont aussi vendeurs, et ils repèrent sur les portails des biens que vous n'avez pas vus.</li>
      <li><strong>Les avis Google aux bons moments.</strong> Demandez l'avis à chaque moment fort (offre acceptée, signature, remise des clés). Les avis nourrissent votre visibilité locale et sont lus par les assistants comme ChatGPT ou Claude quand on leur demande «&nbsp;quel agent choisir&nbsp;».</li>
      <li><strong>Les anciens clients, à vie.</strong> Quatre moments dans l'année&nbsp;: l'anniversaire de l'achat avec un point sur la valeur, le baromètre de leur résidence, les vœux personnalisés, un «&nbsp;j'ai pensé à vous&nbsp;». Par courrier, ou par e-mail et SMS s'ils l'ont accepté.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Recueillir un consentement qui tient</h2>
    <p>Pour pouvoir rappeler quelqu'un, votre formulaire (estimation en ligne, QR code, page de contact) doit indiquer clairement&nbsp;:</p>
    <ul class="points">
      <li>l'identité de votre agence et la nature des appels (estimation, vente, recherche)&nbsp;;</li>
      <li>un choix libre d'accepter ou de refuser, avec une case non cochée par défaut&nbsp;;</li>
      <li>la durée de l'accord, un an au maximum&nbsp;;</li>
      <li>la façon de le retirer à tout moment, aussi simplement qu'il a été donné.</li>
    </ul>
    <p>Gardez la preuve (date, formulaire, texte accepté) dans votre logiciel de transaction. Un lead acheté à un fournisseur ne vous autorise à appeler que si ce consentement vous couvre aussi.</p>
  </div>
  <div class="bloc">
    <h2>Ce que change l'IA</h2>
    <ul class="points">
      <li><strong>Le baromètre de résidence</strong>&nbsp;: 2&nbsp;heures de compilation à la main, environ 20&nbsp;minutes avec un dossier d'adresse <strong>Academia Secteur</strong> et ChatGPT ou Claude pour la mise en forme.</li>
      <li><strong>Le dossier DPE</strong>&nbsp;: données publiques de l'ADEME, travaux chiffrés par l'IA, mise en page avec Gamma.</li>
      <li><strong>Les zones qui tournent</strong>&nbsp;: un fichier DVF donné à Claude ou ChatGPT, qui en sort les secteurs les plus actifs.</li>
      <li><strong>La FAQ vendeur</strong>&nbsp;: un assistant personnalisé, signé de votre nom, qui répond la nuit et le week-end.</li>
    </ul>
    <p>Temps indicatifs, constatés en formation. La relecture reste obligatoire&nbsp;: vous signez, vous vérifiez.</p>
  </div>
""" + prompt_bloc("Prompt gratuit : le baromètre de la résidence", """Rôle : tu es un conseiller immobilier qui connaît bien [VILLE / QUARTIER].
Contexte : je viens d'estimer un bien dans la résidence [NOM OU RUE]. Voici les ventes des 3 dernières années dans la résidence et la rue, sans aucun nom de propriétaire : [DATE, TYPE, SURFACE, PRIX POUR CHAQUE VENTE]. Prix moyen du quartier : [PRIX AU M²].
Tâche : rédige un baromètre d'une page pour les habitants de la résidence : prix moyen au m² et son évolution, délai de vente constaté, 3 conseils pour vendre au bon prix. Ton neutre et informatif, aucune promesse de prix, aucune information permettant d'identifier un vendeur.
Format : un titre, 3 chiffres clés, 3 conseils, une signature avec [TON NOM], [TON AGENCE], [TA CARTE PRO] et un QR code vers [TA PAGE DE CONTACT AVEC CONSENTEMENT].""") + """
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Appeler le numéro d'une annonce.</strong> Depuis le 11 août 2026, c'est un démarchage sans consentement. Et un mandat obtenu ainsi peut être contesté.</li>
      <li><strong>Envoyer des e-mails ou des SMS sans accord.</strong> La prospection par message vers un particulier demande aussi son accord préalable.</li>
      <li><strong>Se servir du fichier DVF pour retrouver un vendeur.</strong> Ses conditions d'utilisation interdisent de réidentifier les personnes. Utilisez-le pour des statistiques de rue ou de quartier, jamais pour cibler un propriétaire.</li>
      <li><strong>Le flyer centré sur l'agence.</strong> «&nbsp;Nous avons vendu, nous recherchons&nbsp;» n'apporte rien au lecteur. Apportez une information qu'il ne trouve nulle part ailleurs.</li>
      <li><strong>Une seule action, sans suite.</strong> Un propriétaire a besoin de plusieurs contacts avant d'identifier un professionnel. La régularité fait la différence.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>D'où vient cette méthode</h2>
    <p>Ces tactiques ont été présentées en direct lors de la masterclass Immo2 «&nbsp;Les nouvelles techniques de prospection dans un monde sans pige&nbsp;», animée par Sébastien Tedesco et Jean-Guy Ourmières. Nous les déployons depuis en agence, sur les dossiers des conseillers.</p>
    <p>Sources&nbsp;: <a class="lien-texte" href="https://www.economie.gouv.fr/dgccrf/les-fiches-pratiques/les-regles-du-demarchage-telephonique-simposant-aux-entreprises" rel="noopener">DGCCRF, les règles du démarchage téléphonique</a> · <a class="lien-texte" href="https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres/" rel="noopener">DVF, conditions d'utilisation</a></p>
  </div>
""" + formation_bloc("La prospection sans pige est un module de nos formations IA&nbsp;: atelier sur votre propre secteur, baromètre et dossier DPE construits en séance, formulaire de consentement prêt à l'emploi, avec nos outils maison Academia Secteur et Academia Vivre ici.") + '\n' + AUTRES.replace('      <li><a class="lien-texte" href="/prospection-immobiliere-sans-pige/">Prospecter sans pige depuis le 11 août 2026</a></li>\n', '') + '\n' + GARANTIES,
 [("La pige immobilière est-elle interdite&nbsp;?", "La pige téléphonique l'est depuis le 11 août 2026 : appeler un particulier repéré sur une annonce sans son accord préalable est un démarchage interdit. Repérer les annonces reste possible ; c'est l'appel à froid qui ne l'est plus."),
  ("Peut-on encore envoyer un courrier à un vendeur particulier&nbsp;?", "Oui. Le courrier adressé et le boîtage restent possibles, en respectant le Stop Pub pour le boîtage et le droit de la personne à ne plus être sollicitée."),
  ("Comment obtenir le consentement d'un vendeur&nbsp;?", "Par une démarche où il vous demande de le recontacter : formulaire d'estimation, QR code sur un courrier, page de contact. Le formulaire doit indiquer votre identité, l'objet des appels, la durée de l'accord (un an maximum) et la façon de le retirer, avec une case non cochée par défaut."),
  ("Combien de temps dure un consentement&nbsp;?", "Un an au maximum, sans reconduction tacite, selon le décret du 23 juillet 2026. Au-delà, il faut le redemander."),
  ("Peut-on appeler un ancien client&nbsp;?", "Pour lui proposer vos services, seulement s'il a donné son accord. Le courrier reste possible, et l'e-mail aussi pour des services analogues à ceux qu'il a déjà utilisés, avec un lien pour se désinscrire."),
  ("Qu'est-ce que la formation apporte de plus&nbsp;?", "Un atelier sur votre secteur réel : baromètre, dossier DPE et formulaire de consentement construits en séance avec l'IA et nos outils, pour repartir avec une routine de prospection conforme.")])


# ================================================================ Guides tirés des formations (novembre 2026)
# Rédigés à partir de ce qui est dit en formation. Règles de rédaction : aucun nom de client, d'agence,
# de notaire ou de concurrent ; aucun chiffre d'agence cliente ; toute règle de droit citée avec sa source.

# ---------------------------------------------------------------- Guide : le vendeur parti plus cher ailleurs
ecrire('vendeur-parti-trop-cher-reprendre-mandat/',
 "Vendeur parti ailleurs : reprendre le mandat | Start Academia",
 "Votre vendeur a signé chez un concurrent qui annonçait plus haut ? La méthode pour garder le lien, le rappeler chaque mois et reprendre le mandat au bon prix.",
 "Vendeur parti plus cher ailleurs&nbsp;: comment reprendre le mandat.",
 "Vous estimez un bien, un concurrent annonce 100&nbsp;000&nbsp;€ de plus, le vendeur signe chez lui. La plupart des conseillers tournent la page. C'est une erreur&nbsp;: trois à quatre mois plus tard, ce vendeur a besoin de quelqu'un qui a tenu le même discours depuis le début.",
 '''  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Vous estimez une maison entre 450&nbsp;000 et 480&nbsp;000&nbsp;€. Un confrère passe derrière vous et annonce entre 550&nbsp;000 et 580&nbsp;000&nbsp;€. Le vendeur signe avec lui.</p>
    <p>Le réflexe est de ne plus rappeler&nbsp;: la frustration, l'ego. Vu du vendeur, le message est clair&nbsp;: ce conseiller souriant au deuxième rendez-vous ne s'intéressait qu'à son mandat. Vous venez de lui donner raison d'avoir choisi quelqu'un d'autre.</p>
    <p class="preuve-texte">Ce n'est pas à vous que le vendeur a dit non, c'est à votre prix.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Annoncer la suite dès le deuxième rendez-vous.</strong> Dites-le avant de donner votre prix&nbsp;: «&nbsp;Vous allez recevoir des estimations plus hautes que la mienne. Si vous choisissez un autre professionnel, je ne le prendrai pas mal, et avec votre accord je continuerai à prendre de vos nouvelles.&nbsp;» Le vendeur sait qu'il garde le choix, la tension du rendez-vous retombe.</li>
      <li><strong>Maîtriser le projet et le délai.</strong> Départ, décès, divorce, dettes&nbsp;: derrière un projet sérieux, il y a une échéance. Un vendeur qui n'a pas de délai en tête choisira toujours le prix le plus haut. C'est la question à creuser avant de parler de prix.</li>
      <li><strong>Rappeler chaque mois, en position neutre.</strong> Vous n'êtes plus en concurrence, vous êtes un regard extérieur. Les questions suffisent&nbsp;: combien de visites, qu'en disent les visiteurs, y a-t-il eu des offres, qu'en pense votre conseiller, et vous, comment le vivez-vous&nbsp;? Au bout de deux ou trois mois, c'est souvent le vendeur qui prononce le mot «&nbsp;prix&nbsp;».</li>
      <li><strong>Préparer chaque appel en quelques minutes.</strong> Un projet par vendeur dans ChatGPT ou Claude&nbsp;: vous y dictez le compte rendu du rendez-vous, puis chaque échange. Avant de rappeler, l'IA vous ressort ce qui a été dit, les questions à poser et ce qui a changé sur le marché.</li>
      <li><strong>Tenir son prix au retour.</strong> Quand le vendeur revient, il propose une petite baisse. Vous réactualisez votre estimation avec <strong>Academia ACM</strong>, notre outil maison, et vous gardez le même discours qu'au premier jour&nbsp;: pas de magie, un prix stratégique, argumenté par les biens concurrents.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Des mandats récupérés</strong> sur des estimations que vous aviez déjà faites, sans nouvelle prospection.</li>
      <li><strong>Un rapport de force inversé</strong>&nbsp;: le vendeur revient vers celui qui avait raison, au prix que vous défendiez.</li>
      <li><strong>Un suivi qui tient dans la durée</strong>&nbsp;: l'historique de chaque vendeur est prêt avant l'appel, vous ne repartez jamais de zéro.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : préparer l'appel mensuel", '''Rôle : tu es mon assistant de conseiller immobilier.
Contexte : j'ai estimé le bien de [PRÉNOM DU VENDEUR] le [DATE] entre [FOURCHETTE]. Il a signé avec un autre professionnel à [PRIX AFFICHÉ]. Il m'a autorisé à le rappeler. Son projet : [PROJET ET DÉLAI]. Mes notes des échanges précédents : [NOTES].
Tâche : prépare mon appel de ce mois. Je ne critique jamais le confrère et je ne propose pas mes services : je prends des nouvelles et je pose des questions.
Format : 1. Rappel en 3 lignes de ce que le vendeur m'a dit la dernière fois. 2. Cinq questions ouvertes, de la plus simple à la plus engageante. 3. Ce que je note après l'appel.''') + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Rappeler sans accord.</strong> Depuis le 11&nbsp;août 2026, appeler un particulier pour lui proposer ses services suppose son consentement, valable un an au plus. Demandez-le au deuxième rendez-vous et gardez-en la trace. <a class="lien-texte" href="/prospection-immobiliere-sans-pige/">Notre guide sur la prospection sans pige</a></li>
      <li><strong>Critiquer le confrère.</strong> Le dénigrement se retourne contre vous. Posez des questions, laissez le vendeur conclure.</li>
      <li><strong>Pousser à rompre une exclusivité.</strong> Un mandat exclusif ne se dénonce qu'après trois mois, avec un préavis de quinze jours par lettre recommandée. Vous ne signez rien tant que l'ancien mandat n'est pas régulièrement résilié.</li>
      <li><strong>Baisser son estimation pour signer.</strong> Si vous cédez au retour du vendeur, vous perdez ce qui vous a fait revenir&nbsp;: la cohérence.</li>
      <li><strong>Laisser l'IA décider du prix.</strong> Elle prépare l'appel et met en forme l'analyse. L'estimation reste la vôtre.</li>
    </ul>
  </div>
''' + formation_bloc("Le deuxième rendez-vous, l'annonce du prix et le suivi des vendeurs non signés sont travaillés dans nos formations, en jeux de rôle et sur vos propres dossiers, avec Academia ACM pour suivre la position d'un bien face à ses concurrents.") + '\n' + GARANTIES,
 [("Faut-il rappeler un vendeur qui a signé ailleurs&nbsp;?", "Oui, s'il vous y a autorisé. Il vous a fait venir pour une estimation : il vous connaît et il a vu votre travail. Un appel par mois, sans rien demander, entretient ce lien."),
  ("Au bout de combien de temps un vendeur revient-il&nbsp;?", "Souvent après trois à quatre mois sans offre. C'est le moment où les visites se raréfient et où le professionnel choisi commence à parler de baisse de prix."),
  ("Que dire à un vendeur qui dit ne pas être pressé&nbsp;?", "Lui faire préciser son projet et son échéance. Sans délai clair, il n'a aucune raison de se placer au prix du marché, et c'est normal."),
  ("Comment éviter de perdre le mandat au deuxième rendez-vous&nbsp;?", "En expliquant d'entrée le déroulé du rendez-vous et votre méthode d'estimation, en le prévenant des estimations plus hautes qu'il recevra, et en lui disant qu'il garde le choix.")])

# ---------------------------------------------------------------- Guide : prospecter avec le DPE
ecrire('prospecter-avec-le-dpe/',
 "Prospecter avec le DPE : la réforme 2027 | Start Academia",
 "Le calcul du DPE change encore au 1er janvier 2027. Comment apporter leur nouvelle étiquette aux propriétaires de votre secteur, avec l'IA et sans démarchage.",
 "Prospecter avec le DPE&nbsp;: la réforme de 2027 comme motif de contact.",
 "Le 1<sup>er</sup>&nbsp;janvier 2027, des logements chauffés à l'électricité gagneront une classe sans travaux. La plupart de leurs propriétaires ne le sauront pas. Leur apporter l'information est un motif de contact utile, légitime et daté.",
 '''  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un flyer «&nbsp;estimation gratuite&nbsp;» ne dit rien au propriétaire qui le reçoit. «&nbsp;Votre étiquette énergie vient de passer de E à D, voici l'attestation officielle&nbsp;» lui apprend quelque chose sur son bien, et ne lui demande rien en retour.</p>
    <p class="preuve-texte">Une prospection intéressante, pas une prospection intéressée.</p>
  </div>
  <div class="bloc">
    <h2>Ce qui change, et quand</h2>
    <ul class="points">
      <li><strong>Depuis le 1<sup>er</sup>&nbsp;janvier 2026</strong>, le coefficient de conversion de l'électricité utilisé dans le calcul du DPE est passé de 2,3 à 1,9.</li>
      <li><strong>Au 1<sup>er</sup>&nbsp;janvier 2027</strong>, il passera de 1,9 à 1,7 (arrêté du 19&nbsp;août 2026).</li>
      <li><strong>Pas de nouvelle visite.</strong> Le DPE existant reste valable dix ans. Si l'étiquette s'améliore, une attestation gratuite se télécharge sur l'Observatoire DPE-Audit de l'ADEME, à partir du numéro du diagnostic.</li>
      <li><strong>Rien d'automatique.</strong> L'amélioration dépend du logement, et aucune étiquette ne peut être dégradée par ce changement.</li>
    </ul>
    <p>Sources&nbsp;: <a class="lien-texte" href="https://www.service-public.gouv.fr/particuliers/actualites/A18446" rel="noopener">Service-Public.fr, nouveau calcul du DPE</a> &nbsp; <a class="lien-texte" href="https://www.economie.gouv.fr/actualites/un-nouveau-dpe-au-1er-janvier-2026-pour-favoriser-le-chauffage-electrique" rel="noopener">ministère de l'Économie, DPE 2026</a></p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Commencer par vos mandats.</strong> Vérifiez l'étiquette de chaque bien en vente ou en location dans votre portefeuille. Si un confrère apporte l'attestation à votre vendeur avant vous, le signal est mauvais.</li>
      <li><strong>Repérer les logements du secteur.</strong> Avec <strong>Academia Secteur</strong>, notre outil maison, vous voyez autour d'une adresse les DPE récents et les logements susceptibles de gagner une classe. À la main, compter une demi-journée pour une vingtaine de biens.</li>
      <li><strong>Apporter l'attestation.</strong> En main propre ou par courrier&nbsp;: «&nbsp;Votre étiquette a changé, je vous l'ai imprimée. Si un jour vous avez un projet, vous savez où me trouver.&nbsp;»</li>
      <li><strong>Aller plus loin avec un dossier.</strong> À partir des données du diagnostic, l'IA rédige un dossier clair&nbsp;: ce qui pèse sur la note, les travaux qui la feraient évoluer, un ordre de grandeur des coûts. Mis en page dans Gamma, il se laisse au propriétaire, qui peut le transmettre à un acquéreur.</li>
      <li><strong>Préparer janvier dès maintenant.</strong> Le 1<sup>er</sup>&nbsp;janvier 2027 ouvre une fenêtre de quelques semaines. Listez les adresses concernées en décembre, rédigez le courrier, et soyez le premier dans les boîtes aux lettres.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Un motif de contact daté</strong>, que tout propriétaire concerné a intérêt à recevoir.</li>
      <li><strong>Quelques minutes par adresse</strong> avec l'outil, au lieu d'une recherche diagnostic par diagnostic.</li>
      <li><strong>Une image d'expert du quartier</strong>, pas de chasseur de mandats.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : le dossier « comprendre mon DPE »", '''Rôle : tu es un conseiller immobilier pédagogue. Tu n'es pas diagnostiqueur et tu le dis.
Contexte : voici les données du DPE du logement situé [QUARTIER, SANS ADRESSE NI NOM] : [COLLER LES DONNÉES DU DIAGNOSTIC]. Étiquette actuelle : [LETTRE].
Tâche : rédige un dossier de 2 pages pour le propriétaire. Explique ce qui pèse le plus sur la note, les travaux qui pourraient la faire évoluer et un ordre de grandeur de leur coût, à faire confirmer par des devis. Ne promets aucune étiquette.
Format : 1. Votre DPE en clair (5 lignes). 2. Les 3 postes qui pèsent le plus. 3. Les pistes de travaux, de la plus simple à la plus lourde. 4. Une mention : « Document d'information, seul un diagnostiqueur certifié peut établir un DPE. » 5. Signature : [TON NOM], [TON AGENCE], [TA CARTE PRO].''') + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Annoncer une étiquette que l'attestation ne confirme pas.</strong> Seule l'attestation officielle de l'ADEME fait foi. Dans une annonce, affichez l'étiquette du document que vous avez en main.</li>
      <li><strong>Se substituer au diagnostiqueur.</strong> Le dossier de l'IA est une explication, pas un diagnostic. Écrivez-le noir sur blanc.</li>
      <li><strong>Téléphoner au propriétaire.</strong> Sans son accord, l'appel de prospection est interdit depuis le 11&nbsp;août 2026. Le courrier et la remise en main propre restent possibles. <a class="lien-texte" href="/prospection-immobiliere-sans-pige/">Notre guide sur la prospection sans pige</a></li>
      <li><strong>Mettre des noms dans l'IA.</strong> Les données du diagnostic suffisent. Pas de nom ni d'adresse complète dans le prompt.</li>
      <li><strong>Confondre les deux réformes de 2027.</strong> L'une modifie le calcul, donc l'étiquette. L'autre ajoute des informations au document, sans changer la lettre.</li>
    </ul>
  </div>
''' + formation_bloc("La prospection par le DPE est travaillée dans nos formations sur votre propre secteur&nbsp;: repérage des adresses avec Academia Secteur, courrier, dossier et calendrier de janvier.") + '\n' + GARANTIES,
 [("Qu'est-ce qui change pour le DPE au 1er janvier 2027&nbsp;?", "Le coefficient de conversion de l'électricité passe de 1,9 à 1,7. Certains logements chauffés à l'électricité gagnent une classe, sans travaux ni nouvelle visite."),
  ("Faut-il refaire le DPE&nbsp;?", "Non. Le DPE reste valable dix ans. Si l'étiquette s'améliore, une attestation gratuite se télécharge sur l'Observatoire DPE-Audit de l'ADEME avec le numéro du diagnostic."),
  ("Un agent immobilier peut-il télécharger l'attestation d'un bien&nbsp;?", "L'attestation se génère à partir du numéro du DPE. Pour vos mandats, vous l'avez au dossier. Pour un propriétaire que vous ne connaissez pas, le plus simple est de lui indiquer la démarche, ou de lui remettre le document en lui expliquant d'où il vient."),
  ("L'IA peut-elle recalculer un DPE&nbsp;?", "Non. Elle explique un diagnostic existant et met en forme des pistes de travaux. Seul un diagnostiqueur certifié établit un DPE.")])

# ---------------------------------------------------------------- Guide : PV d'AG avec Gemini Notebook (ex-NotebookLM)
ecrire('pv-assemblee-generale-gemini-notebook/',
 "PV d'AG : les lire avec Gemini Notebook | Start Academia",
 "Trois ans de PV d'assemblée générale, un règlement de copropriété scanné : comment en tirer une synthèse vérifiable pour l'acquéreur avec Gemini Notebook.",
 "Lire trois ans de PV d'AG avec Gemini Notebook, l'ancien NotebookLM.",
 "Travaux votés, fonds travaux, charges, procédures en cours&nbsp;: les réponses sont dans les procès-verbaux d'assemblée générale, que personne ne lit en entier. L'outil gratuit de Google les lit pour vous, et vous montre où il a trouvé chaque réponse.",
 '''  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>En visite, l'acquéreur demande s'il y a des travaux votés dans la copropriété. Vous avez trois PV d'assemblée générale, un règlement de 1972 scanné de travers et les diagnostics. Soit vous répondez «&nbsp;je vérifie et je reviens vers vous&nbsp;», soit vous avez la réponse sur votre téléphone, avec la page du PV qui la justifie.</p>
  </div>
  <div class="bloc">
    <h2>Pourquoi cet outil plutôt que ChatGPT</h2>
    <p>Gemini Notebook, qui s'appelait NotebookLM jusqu'à l'été 2026, ne répond qu'à partir des documents que vous lui donnez. Chaque réponse porte un numéro&nbsp;: vous cliquez, vous voyez le passage exact du document. Le contrôle prend quelques secondes, au lieu de relire tout le dossier.</p>
    <p>La version gratuite accepte 50&nbsp;sources par dossier, ce qui couvre largement un bien.</p>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Un dossier par bien.</strong> Dès la prise de mandat, vous déposez les trois derniers PV d'assemblée générale, le règlement de copropriété, les diagnostics et l'avis de taxe foncière.</li>
      <li><strong>Poser les questions de l'acquéreur avant lui.</strong> Travaux votés et restant à payer, fonds travaux, évolution des charges, procédures en cours, ce qui est partie commune ou privative.</li>
      <li><strong>Vérifier chaque réponse.</strong> Un clic sur le numéro affiche la source. Si la réponse ne renvoie à aucun passage, vous ne l'utilisez pas.</li>
      <li><strong>Restituer en clair.</strong> Une synthèse d'une page, une infographie, ou un court résumé audio que l'acquéreur écoute chez lui.</li>
      <li><strong>Parler la langue du client.</strong> Pour un acquéreur étranger, le même résumé se génère en anglais, à partir des documents en français.</li>
    </ol>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Une réponse immédiate et sourcée</strong> aux questions sur la copropriété, en visite comme au téléphone.</li>
      <li><strong>Un dossier lisible</strong> à remettre à l'acquéreur, au lieu d'une pile de PDF que personne n'ouvre.</li>
      <li><strong>Un argument de mandat</strong>&nbsp;: montrer au vendeur comment son bien sera présenté.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : la synthèse copropriété pour l'acquéreur", '''Rôle : tu es l'assistant d'un conseiller immobilier. Tu réponds uniquement à partir des documents fournis et tu indiques la source de chaque information.
Contexte : les documents concernent le lot [NUMÉRO DE LOT] d'une copropriété. Lecteur : un acquéreur qui n'a jamais lu un PV d'assemblée générale.
Tâche : rédige une synthèse de la copropriété sur les trois dernières années. Si une information ne figure pas dans les documents, écris « non précisé dans les documents » au lieu de supposer.
Format : 1. La copropriété en 5 lignes (nombre de lots, syndic, budget annuel). 2. Travaux votés : nature, montant, date, part restant à payer. 3. Fonds travaux et évolution des charges. 4. Procédures et points de vigilance. 5. Les 3 questions à poser au syndic.''') + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Croire que l'outil ne se trompe jamais.</strong> Il limite ses réponses à vos documents, ce qui réduit fortement les erreurs sans les supprimer. Un scan illisible ou un PV manquant donnent une réponse fausse ou incomplète. Vous vérifiez toujours la source.</li>
      <li><strong>Remplacer les documents par la synthèse.</strong> La synthèse aide à comprendre. Elle ne dispense jamais de remettre à l'acquéreur les documents que la loi impose d'annexer à la promesse de vente.</li>
      <li><strong>Laisser des données personnelles.</strong> Un PV cite des copropriétaires, parfois leurs impayés. La synthèse remise à l'acquéreur ne nomme personne.</li>
      <li><strong>Diffuser un PV à des tiers.</strong> Les documents confiés par votre vendeur servent à vendre son bien, pas à démarcher l'immeuble.</li>
      <li><strong>Garder les défauts pour soi.</strong> Si la synthèse révèle une procédure ou de gros travaux, l'acquéreur doit le savoir. Votre devoir de conseil passe avant la vente.</li>
    </ul>
  </div>
''' + formation_bloc("L'analyse des documents de copropriété est travaillée dans nos formations IA sur un dossier réel de votre agence&nbsp;: questions à poser, vérification des sources, synthèse et résumé audio pour l'acquéreur.") + '\n' + GARANTIES,
 [("NotebookLM existe-t-il encore&nbsp;?", "Oui, sous un autre nom. L'outil de Google s'appelle Gemini Notebook depuis l'été 2026. Le fonctionnement est le même : il répond à partir de vos documents et cite ses sources."),
  ("Est-ce gratuit&nbsp;?", "La version gratuite suffit pour un usage en agence : 50 sources par dossier et quelques résumés audio par jour. Un compte Google est nécessaire."),
  ("Peut-on y déposer les documents d'un client&nbsp;?", "Oui pour les documents du bien à vendre, dans le cadre de votre mandat. Informez votre vendeur des outils que vous utilisez et ne déposez pas de pièces d'identité ni de documents sans rapport avec la vente."),
  ("Combien de temps faut-il pour un dossier&nbsp;?", "Le dépôt des documents prend quelques minutes. Le plus long reste votre relecture : chaque réponse utilisée doit être vérifiée dans sa source.")])

# ---------------------------------------------------------------- Guide : convaincre un vendeur de baisser son prix
# Source : atelier et jeux de rôle « analyses comparatives et baisses de prix » (formation du 11 décembre 2026).
ecrire('convaincre-vendeur-baisser-prix/',
 "Convaincre un vendeur de baisser son prix | Start Academia",
 "Mandat qui ne se vend pas : préparez le rendez-vous de baisse de prix avec un bilan de commercialisation fait avec l'IA. Méthode, prompt gratuit et règles.",
 "Convaincre un vendeur de baisser son prix avec l'IA.",
 "Les visites s'enchaînent, les offres ne viennent pas, et c'est à vous de parler prix. Ce rendez-vous se gagne avant d'arriver&nbsp;: avec un bilan de commercialisation où le marché et les acheteurs parlent à votre place. L'IA le prépare, vous le présentez.",
 '''  <div class="bloc">
    <h2>Votre mandat ne se vend pas. Qui doit parler du prix&nbsp;?</h2>
    <p>Pas vous, et pas par e-mail. Envoyé seul, un bilan reçoit au mieux un pouce levé, au pire aucune réponse. Présenté en face à face, il ouvre une décision. C'est le principe travaillé en atelier&nbsp;: les biens concurrents et les retours des acheteurs disent que le prix ne passe pas. Vous, vous apportez la solution.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Un appartement est en vente depuis plusieurs mois. Les visites ont eu lieu, aucune offre. Le conseiller sait que le prix bloque&nbsp;; le vendeur le sent aussi, sans vouloir l'entendre. Le conseiller appelle, énumère les défauts du bien, et le vendeur se braque&nbsp;: «&nbsp;C'est vous qui l'avez estimé, ce prix.&nbsp;»</p>
    <p>En formation, nous rejouons ce rendez-vous sur les mandats des stagiaires. Ceux qui obtiennent l'accord du vendeur partent du marché, pas de leur avis, et arrivent avec un document préparé.</p>
    <p class="preuve-texte">Ce n'est pas vous qui dites que le prix est trop haut. C'est le marché.</p>
  </div>
  <div class="bloc">
    <h2>Les repères qu'on donne en formation</h2>
    <ul class="points">
      <li><strong>Commencer par le mandat qui clignote.</strong> Celui qui doit se vendre en priorité. Puis faites ce rendez-vous pour chacun de vos mandats.</li>
      <li><strong>Une offre pour dix visites.</strong> C'est notre repère de travail. Quand les visites s'accumulent sans offre, la question du prix est posée.</li>
      <li><strong>Un document présenté, pas envoyé.</strong> Il sert de support au rendez-vous. Sans vous pour l'expliquer, il ne déclenche pas de décision.</li>
      <li><strong>Des points, pas des phrases.</strong> Plus la phrase est longue, plus le vendeur lit et moins il vous écoute. L'explication, c'est vous.</li>
      <li><strong>Les défauts passent par les acheteurs.</strong> La règle des trois C&nbsp;: une caresse, un coup de poing, une comparaison. «&nbsp;Les acheteurs ont aimé la vue. Ils ont cependant regretté le vis-à-vis. Au même prix, ils ont trouvé un bien avec parking.&nbsp;» Ce n'est pas vous qui le dites.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Rassembler la matière.</strong> La fiche commerciale du bien en PDF, sans nom ni coordonnées du vendeur, les comptes rendus de visite anonymisés et la liste des actions menées&nbsp;: diffusions, certificats de parution, visites, relances.</li>
      <li><strong>Faire sortir les biens concurrents.</strong> Dans ChatGPT, avec les connecteurs de portails d'annonces ou les liens que vous collez vous-même, demandez les biens en vente qui attireraient le même acquéreur, dans la même gamme de prix, avec de meilleurs atouts&nbsp;: plus de surface, un jardin, un parking. Expliquez-lui comment vous feriez la recherche à la main.</li>
      <li><strong>Trier vous-même.</strong> L'IA compare des prix au mètre carré. Elle ne sait pas qu'un plafond est bas, qu'il y a du vis-à-vis ou du bruit. Vous écartez ce qui n'est pas comparable, et les biens plus chers qu'elle propose parfois. Avancez par étapes&nbsp;: d'abord les biens, puis votre sélection, ensuite seulement le document.</li>
      <li><strong>Situer le prix avec Academia ACM.</strong> Notre outil maison place le bien face à ses concurrents et suit l'écart entre le prix voulu par le vendeur et le prix du marché.</li>
      <li><strong>Produire le bilan de commercialisation.</strong> Un document visuel, en cinq parties&nbsp;: les actions menées pour le vendeur, son projet, le marché aujourd'hui avec un bouton vers chaque annonce, les retours des acheteurs, la préconisation de prix en net vendeur. Aux couleurs de l'agence.</li>
      <li><strong>Garder la recette dans un projet.</strong> Une fois satisfait, dans la même conversation, demandez&nbsp;: «&nbsp;Donne-moi le prompt parfait que j'aurais dû utiliser dès le départ pour arriver à ce résultat.&nbsp;» Collez la réponse dans les instructions d'un projet ChatGPT. Au mandat suivant, vous déposez la fiche commerciale et le bilan se refait.</li>
      <li><strong>Mener le rendez-vous.</strong> D'abord le projet du vendeur, avec la question qui le fait réfléchir&nbsp;: «&nbsp;Que se passe-t-il pour vous si le bien n'est pas vendu à cette date&nbsp;?&nbsp;» Puis les concurrents, les actions, les retours d'acheteurs, et le prix, clairement. Dès que le vendeur accepte, vous n'ajoutez rien&nbsp;: vous sortez l'avenant.</li>
    </ol>
    <p>Pour poser le bon prix dès l'estimation, lisez notre guide <a class="lien-texte" href="/ia-estimation-immobiliere/">estimation immobilière avec l'IA</a>. Si votre vendeur a signé ailleurs, plus cher, voyez <a class="lien-texte" href="/vendeur-parti-trop-cher-reprendre-mandat/">comment reprendre le mandat</a>.</p>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Un bilan prêt à présenter</strong> sans recopier les annonces une par une&nbsp;: une fois le projet en place, la fiche commerciale suffit pour le refaire.</li>
      <li><strong>Un vendeur qui décide sur des faits</strong>, et non contre votre avis.</li>
      <li><strong>Un rendez-vous à tenir sur tous vos mandats</strong>&nbsp;: il mène à un prix réaliste, ou au passage d'un mandat simple en exclusif.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : le bilan de commercialisation", """Rôle : tu es l'assistant d'un conseiller immobilier qui prépare un rendez-vous de baisse de prix avec son vendeur.
Contexte : bien = [TYPE, SURFACE, SECTEUR, ATOUTS ET DÉFAUTS], en vente depuis [DURÉE] à [PRIX AFFICHÉ HONORAIRES INCLUS], [NOMBRE] visites, [NOMBRE] offres. Projet du vendeur : [PROJET ET ÉCHÉANCE, SANS NOM]. Actions menées : [DIFFUSIONS, PHOTOS, VISITES, RELANCES]. Retours des acheteurs, sans nom : [RETOURS DE VISITE]. Biens concurrents que j'ai retenus : [LIEN, SURFACE, PRIX ET ATOUTS DE CHAQUE BIEN]. Ma préconisation : [NOUVEAU PRIX NET VENDEUR ET HONORAIRES].
Tâche : prépare un bilan de commercialisation à présenter en face à face. N'invente aucune donnée, ne dénigre aucun bien ni aucun confrère, et ne cite les défauts du bien qu'à travers les retours des acheteurs : un point positif, une réserve, une comparaison.
Format : 5 parties courtes, en points et non en phrases : 1. Les actions menées. 2. Le projet du vendeur. 3. Le marché aujourd'hui, un bien par ligne avec son lien. 4. Ce que disent les acheteurs. 5. La préconisation de prix. Puis, à part et pour moi seul : la question à poser sur l'échéance du projet, et 3 objections probables du vendeur avec une réponse pour chacune.""") + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Envoyer le bilan au lieu de le présenter.</strong> Le document appuie votre discours, il ne le remplace pas.</li>
      <li><strong>Lister vous-même les défauts du bien.</strong> Le vendeur défend son bien. Laissez parler le marché et les acheteurs.</li>
      <li><strong>Noyer le prix sous les qualités du bien.</strong> Le vendeur attend le chiffre&nbsp;: déroulez le marché, puis donnez-le clairement.</li>
      <li><strong>En rajouter après l'accord.</strong> «&nbsp;Vous faites une super affaire&nbsp;» est la phrase de trop, celle qui fait douter.</li>
      <li><strong>Confondre prix affichés et prix de vente.</strong> Les annonces concurrentes montrent ce que voit l'acquéreur. Les ventes réelles disent à quel prix le marché a conclu. Présentez les deux sans les mélanger.</li>
      <li><strong>Copier les photos des annonces concurrentes.</strong> Elles ne vous appartiennent pas&nbsp;: montrez chaque bien par le lien de son annonce.</li>
      <li><strong>Mettre des données personnelles dans l'IA.</strong> Ni le nom du vendeur ni celui des acheteurs. Les retours de visite portent sur le bien, jamais sur le voisinage ou ses habitants.</li>
      <li><strong>Changer le prix sans écrit.</strong> Le nouveau prix se formalise par un avenant au mandat signé par le vendeur. L'annonce est ensuite mise à jour partout, avec les honoraires et les mentions obligatoires, DPE compris.</li>
    </ul>
  </div>
''' + formation_bloc("Le rendez-vous de baisse de prix est travaillé dans nos formations IA, en atelier sur vos propres mandats&nbsp;: analyse comparative avec ChatGPT et Academia ACM, bilan de commercialisation, projet réutilisable et jeux de rôle face au vendeur.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("Faut-il envoyer l'analyse comparative au vendeur par e-mail&nbsp;?", "Non. Envoyée seule, elle reste souvent sans réponse. Appelez le vendeur pour fixer un rendez-vous et présentez-la en face à face : c'est là que la décision se prend."),
  ("Faut-il demander le document final à l'IA dès le départ&nbsp;?", "Non. L'IA travaille mieux par étapes : elle sort d'abord les biens concurrents, vous faites votre sélection, puis vous lui demandez le document avec une structure précise."),
  ("L'IA me propose des biens plus chers que le mien. Que faire&nbsp;?", "Lui rappeler l'objectif : montrer à votre vendeur ce que l'acquéreur trouve au même prix, avec de meilleurs atouts. Elle ignore l'état intérieur, le vis-à-vis ou le bruit : c'est vous qui jugez ce qui est comparable."),
  ("Comment refaire le même document pour un autre mandat&nbsp;?", "Dans la conversation où vous avez obtenu le bon résultat, demandez à l'IA le prompt qui l'aurait produit du premier coup. Collez-le dans les instructions d'un projet : il suffira ensuite d'y déposer la fiche commerciale du bien suivant."),
  ("Comment parler des défauts du bien sans vexer le vendeur&nbsp;?", "Par les retours des acheteurs, avec la règle des trois C : un point positif, une réserve, une comparaison avec un bien au même prix. Le constat vient du marché, pas de vous."),
  ("Que faire quand le vendeur accepte la baisse&nbsp;?", "Ne plus argumenter. Vous faites signer l'avenant au mandat, vous mettez l'annonce à jour et vous continuez à rendre compte des visites.")])

# ---------------------------------------------------------------- Guide : le suivi vendeur après la signature du mandat
# Source : formation « IA, prospection et suivi des mandats » du 16 décembre 2026 (partie suivi vendeur et projets ChatGPT).
ecrire('suivi-vendeur-immobilier/',
 "Suivi vendeur immobilier avec l'IA | Start Academia",
 "Mandat signé, et après ? Rendez compte au vendeur de chaque action avec un projet IA par vendeur : point de la semaine, bilan en rendez-vous. Prompt gratuit.",
 "Faire le suivi de son vendeur avec l'IA.",
 "Jusqu'à la signature du mandat, vous êtes partout. Ensuite, le vendeur n'entend parler de vous que lorsqu'il se passe quelque chose. Le suivi se gagne en montrant ce que vous faites, pas seulement ce que ça donne. L'IA garde la mémoire de chaque action&nbsp;; vous, vous reprenez les rendez-vous.",
 '''  <div class="bloc">
    <h2>Votre vendeur dit qu'il n'a pas de nouvelles. Que sait-il de votre travail&nbsp;?</h2>
    <p>Souvent, presque rien. Il voit l'annonce, les visites quand il y en a, un e-mail de temps en temps. Le boîtage dans son quartier, la relance de votre fichier, la présentation aux confrères, l'annonce remontée sur les portails&nbsp;: il ne le sait pas. Pour lui, une fois le mandat signé, vous attendez que le téléphone sonne. C'est le point de départ travaillé en formation&nbsp;: rendre compte des actions, pas seulement des résultats.</p>
  </div>
  <div class="bloc">
    <h2>Le cas en agence</h2>
    <p>Le vendredi soir, un conseiller envoie à son vendeur un bel e-mail de suivi&nbsp;: statistiques, marché, commentaires. Deux réponses possibles&nbsp;: un pouce levé, ou rien. Le vendeur a lu les premières lignes, compris où le conseiller voulait en venir, puis fait défiler jusqu'à «&nbsp;bon week-end&nbsp;». Le but de l'e-mail, se voir pour parler de la suite, n'est pas atteint.</p>
    <p>Quand les semaines sont calmes, le même conseiller appelle et rassure&nbsp;: «&nbsp;C'est la période des fêtes.&nbsp;» Le vendeur entend qu'il a le temps, alors que chaque semaine passée loin du prix du marché lui coûte.</p>
    <p class="preuve-texte">Le vendeur ne vous reproche pas l'absence d'offre. Il vous reproche de ne pas savoir ce que vous faites pour lui.</p>
  </div>
  <div class="bloc">
    <h2>Les repères qu'on donne en formation</h2>
    <ul class="points">
      <li><strong>Rendre compte de l'action, pas seulement du résultat.</strong> «&nbsp;J'ai distribué des courriers dans votre quartier, relancé mon fichier d'acquéreurs, présenté votre bien aux confrères, remonté l'annonce&nbsp;: voici ce que chaque action a donné.&nbsp;» Quand tout a été fait et que rien ne vient, la discussion change de nature.</li>
      <li><strong>Le prochain rendez-vous se fixe avant de partir.</strong> En quittant la signature du mandat, vous fixez le premier rendez-vous de suivi&nbsp;; en quittant celui-ci, le suivant. Appelé à l'improviste, le vendeur sait pourquoi vous voulez le voir, et il repousse.</li>
      <li><strong>L'e-mail du vendredi, l'appel du lundi.</strong> «&nbsp;Vous avez bien reçu mon point de la semaine&nbsp;? Quelles sont vos questions&nbsp;?&nbsp;» L'e-mail informe, l'appel ouvre la discussion.</li>
      <li><strong>Les retours de visite en trois C.</strong> Une caresse, un coup de poing, une comparaison. «&nbsp;L'acheteur a trouvé l'appartement très bien rénové. Il a regretté le vis-à-vis. Au même prix, il a trouvé un bien sans vis-à-vis.&nbsp;» Le constat vient de l'acheteur, pas de vous.</li>
      <li><strong>Ne jamais laisser croire qu'une action va marcher.</strong> Une petite baisse de prix acceptée pour faire plaisir, puis rien ne se passe&nbsp;: le vendeur a fait un effort, et c'est votre relation qui en paie le prix. Si vous n'y croyez pas, dites-le, et revoyez-vous au rendez-vous suivant.</li>
    </ul>
  </div>
  <div class="bloc">
    <h2>La méthode classique, boostée à l'IA</h2>
    <ol class="points numerotes">
      <li><strong>Caler le suivi dès la signature.</strong> Au rendez-vous de mandat, vous présentez votre façon de suivre le dossier et vous fixez ensemble la fréquence des rendez-vous de suivi. Chacun les note dans son agenda. Pour un mandat exclusif, ces modalités s'écrivent dans le mandat (voir les règles plus bas).</li>
      <li><strong>Ouvrir un projet par vendeur.</strong> Dans ChatGPT ou Claude, créez un projet pour chaque mandat. Nommez-le avec votre référence de mandat, le type de bien et le secteur, pas avec le nom du vendeur. Un seul projet pour tous vos vendeurs finit par mélanger les dossiers.</li>
      <li><strong>Coller les instructions.</strong> Dans les paramètres du projet, collez le prompt gratuit plus bas&nbsp;: il dit à l'IA quoi faire quand vous dictez une action, une visite ou des statistiques. Ajoutez en source la fiche commerciale du bien et votre estimation, sans nom ni coordonnées.</li>
      <li><strong>Dicter chaque action, sur le moment.</strong> Depuis votre téléphone, un message vocal dans le projet&nbsp;: la distribution de courriers et ce qu'elle a donné, la relance de votre fichier, l'annonce remontée, la publication sur les réseaux et ses réactions, la présentation aux confrères, chaque visite. Sans nom d'acquéreur. L'IA note et ne vous répond rien de plus.</li>
      <li><strong>Le compte rendu de visite, tout de suite.</strong> En sortant de la visite, vous dictez&nbsp;; l'IA prépare le compte rendu au vendeur avec les trois C. Vous relisez, vous envoyez. Le détail est dans notre guide <a class="lien-texte" href="/ia-visite-immobiliere/">préparer et suivre une visite avec l'IA</a>.</li>
      <li><strong>Le vendredi, le point de la semaine.</strong> Vous écrivez «&nbsp;point de la semaine&nbsp;»&nbsp;: l'IA reprend tout ce que vous avez dicté. Vous relisez, vous envoyez, et vous appelez le lundi.</li>
      <li><strong>Avant chaque rendez-vous de suivi, le bilan.</strong> Vous écrivez «&nbsp;bilan&nbsp;»&nbsp;: l'IA sort le bilan de commercialisation depuis le début du mandat, en cartes. Collez-les dans <strong>Gamma</strong>&nbsp;: vous obtenez une présentation courte, que vous commentez face au vendeur, et qui se retouche plus vite que dans ChatGPT. Le dossier détaillé, vous le laissez à la fin.</li>
      <li><strong>Faire décider.</strong> Après le bilan&nbsp;: «&nbsp;Maintenant, qu'est-ce qu'on fait&nbsp;?&nbsp;» S'il veut réfléchir&nbsp;: «&nbsp;À quoi, et combien de temps&nbsp;?&nbsp;» Puis vous fixez la date du prochain échange.</li>
    </ol>
    <p>Si le bilan pose la question du prix, lisez notre guide <a class="lien-texte" href="/convaincre-vendeur-baisser-prix/">convaincre un vendeur de baisser son prix</a>. Pour signer le mandat en exclusivité dès le départ, voyez <a class="lien-texte" href="/ia-mandat-exclusif/">rentrer un mandat exclusif avec l'IA</a>.</p>
  </div>
  <div class="bloc">
    <h2>Ce que vous gagnez</h2>
    <ul class="points">
      <li><strong>Plus d'oubli.</strong> Ce que vous faites pour le vendeur est noté au moment où vous le faites, en quelques secondes de dictée, sans ouvrir de logiciel.</li>
      <li><strong>Le compte rendu de visite en 1&nbsp;minute</strong>, dicté en sortant de la visite.</li>
      <li><strong>Un vendeur qui voit votre travail chaque semaine</strong>, sans y passer votre vendredi soir.</li>
      <li><strong>Des rendez-vous de suivi préparés.</strong> Le bilan sort du projet&nbsp;: vous ne reconstituez plus l'historique de mémoire.</li>
      <li><strong>Des décisions prises en face à face</strong>, et non reportées d'e-mail en e-mail.</li>
    </ul>
  </div>
''' + prompt_bloc("Prompt gratuit : les instructions du projet de suivi", """Rôle : tu es l'assistant de suivi de mandat d'un conseiller immobilier. Tu tiens le journal de ce mandat et tu prépares les comptes rendus au vendeur.
Contexte : bien = [TYPE, SURFACE, SECTEUR], en vente à [PRIX AFFICHÉ HONORAIRES INCLUS] depuis le [DATE DE MISE EN VENTE]. Projet du vendeur : [MOTIF ET ÉCHÉANCE, SANS NOM NI DÉTAIL PERSONNEL]. Rendez-vous de suivi prévus : [DATES]. Signature des messages : [TON PRÉNOM ET TON AGENCE]. Je te dicte au fil de l'eau mes actions, mes visites et mes statistiques de diffusion, sans nom de vendeur ni d'acquéreur.
Tâche : 1. Quand je te dicte une action, note-la avec sa date et son résultat, et réponds seulement « Noté ». 2. Quand je te dicte une visite, prépare le compte rendu au vendeur avec la règle des trois C : un point positif, une réserve, une comparaison. 3. Quand j'écris « point de la semaine », prépare l'e-mail du vendredi : les actions de la semaine, ce qu'elles ont donné, et une proposition d'appel lundi. 4. Quand j'écris « bilan », prépare le bilan de commercialisation depuis le début du mandat. N'invente rien : s'il manque une information, demande-la-moi. Aucun jugement sur les acquéreurs ni sur les habitants du quartier, aucun dénigrement de confrère.
Format : comptes rendus et e-mails courts, en points, en vouvoyant le vendeur. Bilan en cartes, une idée par carte : 1. Le projet du vendeur. 2. Les actions menées et leurs résultats. 3. Les visites et ce qu'en disent les acheteurs. 4. Le marché aujourd'hui. 5. Les décisions à prendre ensemble. Puis, à part et pour moi seul : les 3 questions probables du vendeur, avec une réponse pour chacune.""") + '''
  <div class="bloc">
    <h2>Erreurs fréquentes et règles à respecter</h2>
    <ul class="points">
      <li><strong>Ne rendre compte que des résultats.</strong> Sans visite ni offre, le vendeur conclut qu'il ne se passe rien. Montrez les actions.</li>
      <li><strong>Rassurer à tort.</strong> «&nbsp;C'est la période&nbsp;» repousse la décision et fait perdre du temps au vendeur.</li>
      <li><strong>Envoyer le bilan au lieu de le présenter.</strong> Lu seul, un document chargé ne déclenche pas de décision. Présentez-le, puis laissez-le.</li>
      <li><strong>Un seul projet pour tous les vendeurs.</strong> L'IA mélange les dossiers. Un vendeur, un projet.</li>
      <li><strong>Laisser l'IA envoyer seule.</strong> Chaque compte rendu et chaque e-mail se relisent avant d'être envoyés&nbsp;: l'IA peut s'écarter de la consigne.</li>
      <li><strong>Mettre des données personnelles dans l'IA.</strong> Ni nom, ni coordonnées, ni situation familiale ou professionnelle du vendeur&nbsp;; ni nom des acquéreurs. Le projet du vendeur se résume à son motif et à son échéance. Un rendez-vous ne s'enregistre qu'avec l'accord du client.</li>
      <li><strong>Des retours de visite qui portent sur les personnes.</strong> Ils portent sur le bien, jamais sur le profil des acquéreurs ni sur les habitants du quartier.</li>
      <li><strong>Mandat exclusif&nbsp;: ce que dit la loi.</strong> Lorsque le mandat comporte une clause d'exclusivité, il précise les actions que vous vous engagez à mener et la façon dont vous en rendez compte au vendeur, selon une fréquence fixée ensemble (loi Hoguet, modifiée par la loi ALUR). Le journal tenu dans votre projet vous aide à le faire.</li>
      <li><strong>Changer le prix sans écrit.</strong> Un nouveau prix se formalise par un avenant au mandat signé par le vendeur, puis l'annonce est mise à jour partout, avec les honoraires et les mentions obligatoires, DPE compris.</li>
    </ul>
  </div>
''' + formation_bloc("Le suivi vendeur est travaillé dans nos formations IA, en atelier sur vos propres mandats&nbsp;: projet par vendeur, instructions à coller, journal d'actions dicté, point de la semaine et bilan présenté en rendez-vous. Voir aussi la fiche <a class=\"lien-texte\" href=\"/formations/formation-ia-suivi-vendeur-annonces/\">Vendez mieux avec l'IA</a>.") + '\n' + AUTRES + '\n' + GARANTIES,
 [("Un projet par vendeur ou un seul projet avec des sous-dossiers&nbsp;?", "Un projet par vendeur. Un projet commun finit par mélanger les dossiers. Pour vous y retrouver, nommez chaque projet avec votre référence de mandat, le type de bien et le secteur."),
  ("Faut-il coller les instructions dans chaque projet&nbsp;?", "Oui, dans les paramètres de chaque projet, rubrique Instructions. Une fois votre texte prêt, le copier prend quelques secondes à chaque nouveau mandat."),
  ("Que mettre dans les sources du projet&nbsp;?", "La fiche commerciale du bien et votre estimation, sans nom ni coordonnées du vendeur. Le reste, vous le dictez au fil de vos actions."),
  ("Le vendeur me répond&nbsp;: «&nbsp;C'est vous qui l'avez estimé à ce prix-là.&nbsp;» Que dire&nbsp;?", "Qu'un prix d'estimation n'est pas un prix de positionnement. L'estimation s'appuie sur les ventes et les biens en vente à une date donnée ; depuis, la concurrence a bougé. Montrez où se situe le bien aujourd'hui face aux biens comparables : c'est son rang qui a changé."),
  ("ChatGPT ou Gamma pour le bilan&nbsp;?", "Les deux. Le projet ChatGPT prépare le contenu à partir de tout ce que vous avez dicté ; Gamma le met en présentation et se retouche plus vite. ChatGPT seul suffit, avec quelques demandes de retouche en plus."),
  ("Et si le vendeur veut réfléchir&nbsp;?", "Demandez-lui à quoi, et combien de temps. Puis fixez la date du prochain échange avant de partir. Au téléphone ou par e-mail, la décision se reporte ; en face à face, elle se prend.")])


# ================================================================ Rubrique Guides (/guides/)
# Liste tous les guides, rangés par étape du métier. Pour ajouter un guide : l'écrire avec ecrire() plus haut,
# l'inscrire dans GUIDES (date) et dans une rubrique ci-dessous.
RUBRIQUES = [
    ('Prospection', ['prospecter-avec-le-dpe/', 'prospection-immobiliere-sans-pige/', 'ia-prospection-immobiliere/']),
    ('Estimation et prix', ['vendeur-parti-trop-cher-reprendre-mandat/', 'ia-estimation-immobiliere/', 'convaincre-vendeur-baisser-prix/']),
    ('Mandat et annonce', ['ia-mandat-exclusif/', 'suivi-vendeur-immobilier/', 'ia-annonce-immobiliere/']),
    ('Acquéreurs', ['pv-assemblee-generale-gemini-notebook/', 'ia-decouverte-acquereur/', 'ia-visite-immobiliere/', 'ia-negociation-immobiliere/']),
    ('Financement', ['financement-formation-auto-entrepreneur/']),
]


# Page Guides : chaque guide reçoit une « situation » (la phrase que l'agent se dit, en lien vers le guide)
# et une « promesse » courte affichée sur sa fiche. Chiffres : uniquement ceux validés par Jean-Guy.
SITUATIONS = {
    'prospecter-avec-le-dpe/': "Je cherche un vrai motif pour appeler les propriétaires",
    'prospection-immobiliere-sans-pige/': "La pige est interdite, je fais comment ?",
    'ia-prospection-immobiliere/': "Je veux devenir l'expert de mon quartier",
    'vendeur-parti-trop-cher-reprendre-mandat/': "Mon vendeur a signé ailleurs, plus cher",
    'ia-estimation-immobiliere/': "Mon vendeur trouve mon estimation trop basse",
    'convaincre-vendeur-baisser-prix/': "Mon bien ne se vend pas, je dois parler prix au vendeur",
    'ia-mandat-exclusif/': "Je veux rentrer plus d'exclusifs",
    'suivi-vendeur-immobilier/': "Mon vendeur dit qu'il n'a pas de nouvelles",
    'ia-annonce-immobiliere/': "Mes annonces me prennent un temps fou",
    'pv-assemblee-generale-gemini-notebook/': "Mon acquéreur me questionne sur la copro",
    'ia-decouverte-acquereur/': "Mes acquéreurs ne savent pas ce qu'ils veulent",
    'ia-visite-immobiliere/': "J'enchaîne les visites sans offre",
    'ia-negociation-immobiliere/': "Je dois défendre une offre basse au vendeur",
    'financement-formation-auto-entrepreneur/': "Quelles solutions de financement pour les indépendants ?",
}
PROMESSES = {
    'prospecter-avec-le-dpe/': "Un motif de contact daté, sans démarchage",
    'prospection-immobiliere-sans-pige/': "7 tactiques à la place de l'appel à froid",
    'ia-prospection-immobiliere/': "Une routine de prospection en 45 minutes",
    'vendeur-parti-trop-cher-reprendre-mandat/': "Garder le lien, reprendre le mandat au bon prix",
    'ia-estimation-immobiliere/': "Un avis de valeur argumenté, prêt à présenter",
    'convaincre-vendeur-baisser-prix/': "Le marché parle prix à votre place",
    'ia-mandat-exclusif/': "Préparer le R1 : 45 min → 10 min",
    'suivi-vendeur-immobilier/': "Le vendeur voit tout ce que vous faites",
    'ia-annonce-immobiliere/': "Une annonce rédigée en 5 minutes",
    'pv-assemblee-generale-gemini-notebook/': "Une synthèse de copro vérifiable pour l'acquéreur",
    'ia-decouverte-acquereur/': "+50 % de transformation chez Mickael",
    'ia-visite-immobiliere/': "Le compte rendu de visite en 1 minute",
    'ia-negociation-immobiliere/': "Défendre l'offre avec le marché, pas à l'instinct",
    'financement-formation-auto-entrepreneur/': "Identifier son fonds et préparer sa demande de financement",
}
# Guide mis à la une quand plusieurs guides ont la même date (sinon : le plus récent).
UNE_PAR_DEFAUT = 'ia-mandat-exclusif/'
SCRIPTS_PAGE['guides/'] = ['guides.js']

FLECHE = ('<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h9M8.5 4.5 12 8l-3.5 3.5" fill="none" '
          'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def lecture(chemin):
    t = (racine / chemin / 'index.html').read_text()
    corps = re.search(r'<section class="clair texte-page">(.*?)</section>', t, re.S).group(1)
    return max(3, -(-len(re.sub(r'<[^>]+>', ' ', corps).split()) // 200))


def avatar(code):
    return f'<span class="av av-{code}" aria-hidden="true">{code.upper()}</span>'


def couverture(c, nom, num, une=False):
    if c in CAPTURES:
        f, w, ht, alt, _ = CAPTURES[c]
        charge = 'eager' if une else 'lazy'
        return (f'<span class="fiche-couv"><span class="fc-trame" aria-hidden="true"></span>'
                f'<img src="/img/{f}" width="{w}" height="{ht}" alt="{alt}" loading="{charge}" decoding="async"></span>')
    return (f'<span class="fiche-couv fiche-couv-gen" aria-hidden="true"><span class="fc-trame"></span>'
            f'<span class="fc-num">{num:02d}</span><span class="fc-nom">{nom}</span></span>')


def rubrique_guides():
    classes = [c for _, liste in RUBRIQUES for c in liste]
    oublis = sorted(set(GUIDES) - set(classes))
    manquants = sorted((set(classes) - set(SITUATIONS)) | (set(classes) - set(PROMESSES)))
    if oublis or len(classes) != len(set(classes)) or manquants:
        raise SystemExit(f'seo_pages : guides absents, en double ou sans situation/promesse : {oublis or manquants}')
    lect = {c: lecture(c) for c in classes}
    rub = {c: (i, nom) for i, (nom, liste) in enumerate(RUBRIQUES, 1) for c in liste}
    plus_recente = max(GUIDES[c][0] for c in classes)
    recents = [c for c in classes if GUIDES[c][0] == plus_recente]
    une = UNE_PAR_DEFAUT if UNE_PAR_DEFAUT in recents else recents[0]

    def titre(c):
        return PAGES[c][0]

    def meta(c):
        a = GUIDES[c][1]
        return (f'<span class="fiche-pied">{avatar(a)}<span>{AUTEURS[a][0]}</span><span class="fp-sep" aria-hidden="true">·</span>'
                f'<span>{lect[c]} min de lecture</span></span>')

    # 1. Tête : la question, les situations (liens vers les guides), la constellation et la carte du guide montré
    situations = ''.join(f'<li><a href="/{c}" data-g="/{c}">{SITUATIONS[c]}</a></li>' for c in classes)
    i_une, nom_une = rub[une]
    tete = f'''
    <div class="gx-question">
      <p class="gx-label"><span class="gx-point" aria-hidden="true"></span>Qu'est-ce qui coince cette semaine&nbsp;?</p>
      <ul class="gx-situations">{situations}</ul>
    </div>
  </div>
  <div class="gx-scene">
    <div class="gx-ciel" aria-hidden="true"><canvas></canvas></div>
    <div class="gx-carte-zone" aria-live="polite">
      <a class="gx-carte" href="/{une}"><span class="gc-etape">{nom_une}</span><strong>{titre(une)}</strong><span class="gx-promesse">{PROMESSES[une]}</span><span class="gx-lire">Lire le guide {FLECHE}</span></a>
    </div>'''

    # 2. À la une
    bloc_une = f'''  <article class="gx-une" aria-labelledby="titre-une">
    <a class="gx-une-lien" href="/{une}">
      {couverture(une, nom_une, i_une, une=True)}
      <span class="gx-une-texte">
        <span class="gx-badges"><span class="gx-badge">À la une</span><span class="gc-etape">{nom_une}</span></span>
        <strong id="titre-une">{titre(une)}</strong>
        <span class="gx-une-desc">{PAGES[une][1]}</span>
        <span class="gx-promesse">{PROMESSES[une]}</span>
        {meta(une)}
        <span class="gx-lire">Lire le guide {FLECHE}</span>
      </span>
    </a>
  </article>'''

    # 3. Rail des étapes (filtre) et fiches par rubrique
    boutons = ''.join(f'<li><button type="button" data-rubrique="{nom}" aria-pressed="false"><span class="ch-num">{i:02d}</span>{nom}'
                      f'<span class="ch-nb">{len(liste)}</span></button></li>' for i, (nom, liste) in enumerate(RUBRIQUES, 1))
    filtre = (f'  <div class="gx-rail-zone"><ol class="cf-chaine guides-chaine gx-rail" aria-label="Filtrer les guides par étape">'
              f'<li><button type="button" data-rubrique="" aria-pressed="true">Tous les guides<span class="ch-nb">{len(classes)}</span></button></li>'
              f'{boutons}</ol></div>\n')
    sections, elements, donnees = [], [], []
    for i, (nom, liste) in enumerate(RUBRIQUES, 1):
        fiches = ''
        for c in liste:
            fiches += (f'\n      <a class="fiche" href="/{c}">{couverture(c, nom, i)}<span class="fiche-corps">'
                       f'<span class="gc-etape">{nom}</span><strong>{titre(c)}</strong><span class="fiche-promesse">{PROMESSES[c]}</span>'
                       f'{meta(c)}</span></a>')
            elements.append({"@type": "ListItem", "position": len(elements) + 1,
                             "name": h.unescape(titre(c)).replace('\xa0', ' '), "url": f"{SITE}/{c}"})
            donnees.append({"u": f"/{c}", "t": h.unescape(titre(c)).replace('\xa0', ' '), "r": nom, "ri": i,
                            "p": PROMESSES[c], "l": lect[c], "a": AUTEURS[GUIDES[c][1]][0]})
        pluriel = 's' if len(liste) > 1 else ''
        sections.append(f'  <section class="guides-rubrique" aria-label="{nom}">\n    <h2><span class="gr-num">{i:02d}</span>{nom}'
                        f'<span class="gr-nb">{len(liste)} guide{pluriel}</span></h2>\n'
                        f'    <div class="gx-grille">{fiches}\n    </div>\n  </section>')
    donnees_js = ('<script type="application/json" id="gx-donnees">'
                  + json.dumps(donnees, ensure_ascii=False).replace('</', '<\\/') + '</script>')

    chemin = 'guides/'
    desc = ("Les guides pratiques de Start Academia pour les agents immobiliers : prospection, estimation, mandat, acquéreurs. "
            "Méthode, prompt gratuit et règles à respecter.")
    page(chemin, 'Guides pratiques IA et immobilier | Start Academia', desc, 'Les guides.',
         f"{len(classes)} fiches tactiques tirées de nos formations. Dites-nous ce qui coince&nbsp;: on vous emmène au bon guide.",
         bloc_une + '\n' + filtre + '\n'.join(sections) + '\n' + donnees_js)
    graph = [
        {"@type": "CollectionPage", "@id": f"{SITE}/{chemin}", "url": f"{SITE}/{chemin}", "name": "Guides pratiques IA et immobilier",
         "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": f"{SITE}/#site"}, "about": {"@id": f"{SITE}/#organisation"}},
        {"@type": "ItemList", "itemListElement": elements},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Accueil", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": f"{SITE}/{chemin}"}]},
    ]
    pf = racine / chemin / 'index.html'
    t = pf.read_text()
    # Tête propre à la page Guides : le bouton d'appel reste dans l'en-tête et en fin de page ;
    # à sa place, la question, les situations et la constellation.
    t, n = re.subn(r'(<section class="page-tete)(">.*?<p class="promesse">.*?</p>)\s*<a class="action"[^>]*>.*?</a>',
                   lambda m: m.group(1) + ' gx-tete' + m.group(2) + tete, t, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('seo_pages : tête de la page Guides introuvable')
    t = t.replace('<section class="clair texte-page">', '<section class="clair texte-page gx-page">', 1)
    t = t.replace('</head>', '<script type="application/ld+json">'
                  + json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False) + '</script>\n</head>', 1)
    pf.write_text(t)
    print(chemin, len(classes), 'guides, à la une :', une)


rubrique_guides()
