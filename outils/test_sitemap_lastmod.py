"""Contrats de projection, de calendrier et de rejeu sur des versions publiées."""
from datetime import date, datetime
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from contenu_significatif import empreinte
from sitemap_lastmod import (SITE, arbre_git, changements, date_valide, dates_attendues,
                             jour_paris, lire_sitemap, rejouer_rattrapage, serialiser)
from verifier_publication_qualiof import verifier_lastmod

JOUR = date(2026, 12, 7)
HISTORIQUE = date(2026, 11, 12)
SOURCE = '38cbdd8c62be0ae8e508f65b56a1f866b5b583db'
CANDIDAT = '9a16b1ef4adc90fa6deecc3ae42ede9bbd824ec4'
SITEMAP_HISTORIQUE = 'bbdb590cd142807a1d90fb07afd0ca7b15f95272'


def page(contenu='Texte de référence.', *, chemin='/', titre='Titre', description='Description'):
    return (f'<html><head><title>{titre}</title><meta name="description" content="{description}">'
            f'<link rel="canonical" href="{SITE}{chemin}"></head><body>{contenu}</body></html>')


def lecture(**fichiers):
    def lire(fichier):
        if fichier not in fichiers:
            raise FileNotFoundError(fichier)
        valeur = fichiers[fichier]
        return valeur.encode() if isinstance(valeur,str) else valeur
    return lire


class Empreinte(unittest.TestCase):
    def comparer(self, gauche, droite, equivalent=False, chemin='/', actifs=None):
        a,b = actifs or (lecture(),lecture())
        self.assertEqual(empreinte(gauche,chemin,a)==empreinte(droite,chemin,b),equivalent)

    def test_titre_description_paragraphe(self):
        for valeur in (page(titre='Autre titre'),page(description='Autre description'),page('<p>Autre texte.</p>')):
            with self.subTest(valeur=valeur):
                self.comparer(page(),valeur)

    def test_faq_tarif_duree_modalite_cta(self):
        for a,b in (
            ('<details><summary>Question ?</summary><p>Oui.</p></details>',
             '<details><summary>Question ?</summary><p>Non.</p></details>'),
            ('<p>500 € HT</p>','<p>502 € HT</p>'),
            ('<p>8 heures</p>','<p>9 heures</p>'),
            ('<p>Présentiel</p>','<p>À distance</p>'),
            ('<a href="/contact/">Réserver</a>','<a href="/rdv/">Réserver</a>'),
            ('<input name="effectif" min="1">','<input name="effectif" min="2">'),
        ):
            with self.subTest(a=a):
                self.comparer(page(a),page(b))

    def test_jsonld_objets_et_tableaux(self):
        def bloc(obj):
            return page(f'<script type="application/ld+json">{obj}</script>')
        a=bloc('{"name":"Cours","itemListElement":[1,2]}')
        self.comparer(a,bloc('{ "itemListElement": [1, 2], "name":"Cours" }'),True)
        self.comparer(a,bloc('{"name":"Autre","itemListElement":[1,2]}'))
        self.comparer(a,bloc('{"name":"Cours","itemListElement":[2,1]}'))

    def test_parametres_et_script_simulateur(self):
        def donnees(p):
            return page(f'<script type="application/json" id="simu-baremes">{{"plafond":{p}}}</script>')
        self.comparer(donnees(42),donnees(43))
        src=page('<script src="/simulateur.js"></script>')
        self.comparer(src,src,actifs=(lecture(**{'simulateur.js':'const plafond=42'}),
                                      lecture(**{'simulateur.js':'const plafond=43'})))
        self.comparer(page('<script>const plafond=42</script>'),page('<script>const plafond=43</script>'))

    def test_styles_espacement_et_pre(self):
        self.comparer(page('<p>Texte utile.</p>'),
                      page('\n<style>p{color:red}</style><p class="rouge"> Texte   utile. </p>\n'),True)
        self.comparer(page('<pre>  ligne 1</pre>'),page('<pre> ligne 1</pre>'))

    def test_decors_dates_techniques_et_copyright(self):
        a=page('<p>Offre</p><p class="saison-voeux">Joyeux Noël</p><footer><span>© 2025</span></footer>')
        b=page('<p>Offre</p><p class="saison-voeux">Joyeux Halloween</p><footer><span>© 2026</span></footer>'
               '<time data-date-generation>2026-12-07</time><script src="/logo.js"></script>')
        self.comparer(a,b,True)

    def test_compteur_global_et_compteur_propre(self):
        a='<span data-qualiof="apprenantsFormes">272 apprenants</span>'
        b=a.replace('272','271')
        self.comparer(page(a),page(b),True)
        self.comparer(page(a,chemin='/resultats/'),page(b,chemin='/resultats/'),chemin='/resultats/')
        self.comparer(page(f'<section id="resultats">{a}</section>'),page(f'<section id="resultats">{b}</section>'))
        self.comparer(page('<p data-appr="12">12 apprenants</p>'),page('<p data-appr="11">11 apprenants</p>'))

    def test_ressource_fonctionnelle_manquante_refusee(self):
        with self.assertRaises(FileNotFoundError):
            empreinte(page('<script src="/simulateur.js"></script>'),'/',lecture())


class DatesSitemap(unittest.TestCase):
    def test_coaching_sans_date_et_historique_conserve(self):
        precedent={'/':HISTORIQUE,'/coaching/':None}
        self.assertEqual(dates_attendues(precedent,precedent,[],None,JOUR),precedent)
        self.assertEqual(dates_attendues(precedent,precedent,['/coaching/'],JOUR,JOUR),
                         {'/':HISTORIQUE,'/coaching/':JOUR})

    def test_nouvelle_formation_eligible_et_retrait(self):
        avant={'/':HISTORIQUE,'/ancienne/':HISTORIQUE}
        apres={'/':HISTORIQUE,'/formations/nouvelle/':None}
        mod=changements(avant,apres,lecture(**{'index.html':page()}),
                        lecture(**{'index.html':page(),'formations/nouvelle/index.html':page(chemin='/formations/nouvelle/')}))
        self.assertEqual(mod,['/formations/nouvelle/'])
        self.assertEqual(dates_attendues(avant,apres,mod,JOUR,JOUR),{'/':HISTORIQUE,'/formations/nouvelle/':JOUR})

    def test_retrait_public_inexplique(self):
        with self.assertRaisesRegex(ValueError,'Retrait du sitemap'):
            changements({'/':None,'/existante/':None},{'/':None},lecture(),
                        lecture(**{'existante/index.html':page(chemin='/existante/')}))

    def test_url_non_canonique_ou_non_indexable(self):
        for texte in (page(chemin='/autre/'),page().replace('</head>','<meta name="robots" content="noindex"></head>')):
            with self.subTest(texte=texte), self.assertRaisesRegex(ValueError,'non canonique ou non indexable'):
                changements({}, {'/':None}, lecture(),lecture(**{'index.html':texte}))

    def test_sitemap_invalide_ou_duplique(self):
        with self.assertRaisesRegex(ValueError,'sitemap de pages'):
            lire_sitemap(b'<urlset/>',JOUR)
        x=serialiser({'/':None})
        with self.assertRaisesRegex(ValueError,'dupliqu'):
            lire_sitemap(x.replace(b'</urlset>',b'<url><loc>'+SITE.encode()+b'/</loc></url></urlset>'),JOUR)

    def test_date_future_ancienne_et_publication_differee(self):
        with self.assertRaisesRegex(ValueError,'futur'):
            date_valide('2026-12-08',JOUR)
        with self.assertRaisesRegex(ValueError,'périmée'):
            dates_attendues({'/':None},{'/':None},['/'],HISTORIQUE,JOUR,True)
        with self.assertRaisesRegex(ValueError,'antérieure'):
            dates_attendues({'/':JOUR},{'/':None},['/'],HISTORIQUE,JOUR)

        avant_minuit = datetime.fromisoformat('2026-12-07T22:59:59Z')
        apres_minuit = datetime.fromisoformat('2026-12-07T23:00:00Z')
        with patch('sitemap_lastmod.datetime') as horloge:
            horloge.now.side_effect = lambda zone: horloge.instant.astimezone(zone)
            horloge.instant = avant_minuit
            self.assertEqual(jour_paris(), JOUR)
            dates_attendues({'/':None}, {'/':None}, ['/'], JOUR, jour_paris(), True)
            horloge.instant = apres_minuit
            self.assertEqual(jour_paris(), date(2026, 12, 8))
            with self.assertRaisesRegex(ValueError, 'périmée'):
                dates_attendues({'/':None}, {'/':None}, ['/'], JOUR, jour_paris(), True)

    def test_date_explicite_requise(self):
        with self.assertRaisesRegex(ValueError,'date explicite'):
            dates_attendues({'/':None},{'/':None},['/'],None,JOUR)

    def test_reference_inaccessible_et_html_absent(self):
        with self.assertRaisesRegex(ValueError,'inaccessible'):
            arbre_git('revision-test-inexistante')
        with self.assertRaises(FileNotFoundError):
            changements({'/':None},{'/':None},lecture(),lecture())

    def test_deux_generations_reproductibles(self):
        avant={'/':HISTORIQUE,'/coaching/':None}
        def generer():
            return serialiser(dates_attendues(avant,avant,['/'],JOUR,JOUR))
        self.assertEqual(generer(),generer())
        self.assertEqual(lire_sitemap(generer(),JOUR),{'/':JOUR,'/coaching/':None})

    def test_rejeu_historique_qualiof(self):
        _,a=arbre_git(SOURCE)
        _,b=arbre_git(CANDIDAT)
        _,h=arbre_git(SITEMAP_HISTORIQUE)
        avant,apres=[lire_sitemap(lire('sitemap.xml'),JOUR) for lire in (a,b)]
        mod=changements(avant,apres,a,b)
        self.assertEqual(mod,['/','/formations/','/resultats/'])
        touches=[c for c in avant if a(c.lstrip('/')+'index.html')!=b(c.lstrip('/')+'index.html')]
        self.assertEqual(len(touches),31)
        self.assertEqual(len(set(touches)-set(mod)),28)
        hist=lire_sitemap(h('sitemap.xml'),JOUR)
        self.assertEqual(dates_attendues(hist,hist,mod,JOUR,JOUR),hist)

        dates, journal = rejouer_rattrapage(date(2026, 12, 8))
        self.assertEqual([len(urls) for _,_,urls in journal], [4,5,2,2])
        self.assertEqual([path for path in hist if dates[path] != hist[path]], [
            '/', '/formations/', '/formation-ia-immobilier/', '/resultats/',
            '/formations/formation-ia-conseillers-immobiliers-72h/',
            '/formations/formation-non-discrimination-deontologie-tracfin/',
        ])


class GardeFouDates(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.racine = Path(dossier.name)
        self.git('init', '-b', 'main')
        (self.racine / 'index.html').write_text(page(), encoding='utf-8')
        self.sitemap = self.racine / 'sitemap.xml'
        self.sitemap.write_bytes(serialiser({'/': HISTORIQUE}))
        self.commit('base du test')
        self.base = self.git('rev-parse', 'HEAD')
        contexte = patch('verifier_publication_qualiof.RACINE', self.racine)
        contexte.start()
        self.addCleanup(contexte.stop)

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.racine, text=True,
                                       stderr=subprocess.STDOUT).strip()

    def commit(self, message):
        self.git('add', '-A')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.test',
                 'commit', '-m', message)

    def modifier_contenu(self):
        (self.racine / 'index.html').write_text(page('Une nouvelle information.'), encoding='utf-8')
        self.sitemap.write_bytes(serialiser({'/': JOUR}))

    def test_detache_date_perimee_a_minuit_a_paris(self):
        self.git('checkout', '--detach', self.base)
        self.modifier_contenu()
        notee = self.sitemap.read_bytes()
        with patch('sitemap_lastmod.datetime') as horloge:
            horloge.now.side_effect = lambda zone: horloge.instant.astimezone(zone)
            horloge.instant = datetime.fromisoformat('2026-12-07T22:59:59Z')
            verifier_lastmod(date_preparation=JOUR.isoformat())
            horloge.instant = datetime.fromisoformat('2026-12-07T23:00:00Z')
            with self.assertRaisesRegex(ValueError, 'périmée'):
                verifier_lastmod(date_preparation=JOUR.isoformat())
        self.assertEqual(self.sitemap.read_bytes(), notee)

    def test_candidat_commite_exige_un_trailer_et_une_base_distincte(self):
        self.modifier_contenu()
        self.commit('candidat sans trailer')
        with patch('verifier_publication_qualiof.jour_paris', return_value=JOUR):
            with self.assertRaisesRegex(ValueError, 'Date explicite requise'):
                verifier_lastmod(base=self.base)
            with self.assertRaisesRegex(ValueError, 'doit précéder'):
                verifier_lastmod(base='HEAD')
            self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.test', 'commit',
                     '--amend', '-m', 'candidat', '-m', f'Lastmod-Date: {JOUR}')
            verifier_lastmod(base=self.base)
            with self.assertRaisesRegex(ValueError, 'Rattrapage .* inapplicable'):
                verifier_lastmod(base=self.base, rattrapage=True)
            self.sitemap.write_bytes(serialiser({'/': HISTORIQUE}))
            with self.assertRaisesRegex(ValueError, 'worktree propre'):
                verifier_lastmod(base=self.base)

    def test_dates_seules_refusees_sans_reecriture(self):
        attendu = serialiser({'/': JOUR})
        self.sitemap.write_bytes(attendu)
        with patch('verifier_publication_qualiof.jour_paris', return_value=JOUR):
            with self.assertRaisesRegex(ValueError, 'Dates non concordantes'):
                verifier_lastmod()
        self.assertEqual(self.sitemap.read_bytes(), attendu)
