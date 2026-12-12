"""Contrôles IndexNow hors ligne, avec HTTP, GitHub et Vercel simulés."""
from argparse import Namespace
from copy import deepcopy
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import indexnow as outil
from sitemap_lastmod import DEBUT_RATTRAPAGE, PUBLICATIONS_RATTRAPAGE, SITE, arbre_git, serialiser

A, B, C = ('a' * 40, 'b' * 40, 'c' * 40)
JOUR = date(2026, 12, 12)
HEURE = 1797073000
ROBOTS = b'User-agent: *\nAllow: /\n'


def page(chemin='/', texte='Contenu', entete='', corps=''):
    return (f'<html><head><title>Titre</title><link rel="canonical" href="{SITE}{chemin}">{entete}'
            f'</head><body><main><p>{texte}</p>{corps}</main></body></html>').encode()


def arbre(pages, dates=None, config=None, **ressources):
    fichiers = {'sitemap.xml': serialiser(dates if dates is not None else dict.fromkeys(pages)),
                'vercel.json': json.dumps(config or {}).encode(), 'robots.txt': ROBOTS, **ressources}
    fichiers.update({outil.chemin_html(url): html for url, html in pages.items()})
    return fichiers.__getitem__


def http(arbre_git, **reponses):
    def lire(chemin):
        if chemin in reponses:
            return reponses[chemin]
        fichier = chemin if chemin in {'/robots.txt', '/sitemap.xml'} else outil.chemin_html(chemin)
        return 200, {}, arbre_git(fichier.lstrip('/'))
    return lire


def etat(sha=A, mode='production'):
    return outil.nouveau_journal(mode, sha, HEURE)


def intention(mode='production', nombre=1):
    registre = etat(mode=mode)
    registre['urls']['/'] = outil.item_url(A, 'modification', 'empreinte', {}, HEURE)
    registre['urls']['/']['tentatives'] = nombre - 1
    outil.preparer_intention(registre, ['/'], HEURE)
    return registre


class Selection(unittest.TestCase):
    def preparer(self, avant, apres, **options):
        registre = etat()
        urls = outil.preparer_etat(registre, B, HEURE, arbres=lambda sha: (sha, {A: avant, B: apres}[sha]),
                                   lire=http(apres, **options))
        return registre, urls

    def test_quatre_publications_et_rattrapage(self):
        precedent = DEBUT_RATTRAPAGE
        nombres = []
        for revision, _ in (*PUBLICATIONS_RATTRAPAGE, ('b75310dcdb7d5f5bf4c10937c58ce6eac5ad493a', None)):
            avant, apres = (arbre_git(sha)[1] for sha in (precedent, revision))
            projections, _, _ = outil.projection(avant, apres, JOUR)
            nombres.append(len(projections))
            precedent = revision
        self.assertEqual(nombres, [4, 5, 2, 2, 0])

    def test_creations_jsonld_faq_et_dependance_partagee(self):
        skript = '<script src="/simulateur.js"></script>'
        faq = '<details><summary>Question ?</summary><p>Réponse.</p></details>'
        jsonld = '<script type="application/ld+json">{"@type":"WebPage","name":"Avant"}</script>'
        pages = {'/': page(corps=skript), '/sim/': page('/sim/', corps=skript),
                 '/faq/': page('/faq/', corps=faq), '/schema/': page('/schema/', entete=jsonld),
                 '/ailleurs/': page('/ailleurs/')}
        avant = arbre(pages, **{'simulateur.js': b'let total=0'})
        pages.update({'/nouvelle/': page('/nouvelle/'), '/faq/': page('/faq/', corps=faq.replace('Réponse', 'Autre')),
                      '/schema/': page('/schema/', entete=jsonld.replace('Avant', 'Après'))})
        apres = arbre(pages, **{'simulateur.js': b'let total=1'})
        registre, urls = self.preparer(avant, apres)
        self.assertEqual(urls, ['/', '/faq/', '/nouvelle/', '/schema/', '/sim/'])
        self.assertEqual(registre['urls']['/nouvelle/']['motif'], 'creation')

    def test_variation_accessoire_cosmetique_et_dates_seules(self):
        html = page('/guide/', corps='<span data-qualiof="apprenantsFormes">304</span>')
        avant = arbre({'/guide/': html})
        apres = arbre({'/guide/': html.replace(b'304', b'305').replace(b'<p>', b'<p class="autre">')},
                      dates={'/guide/': JOUR})
        self.assertEqual(self.preparer(avant, apres)[1], [])

    def test_retrait_redirection_noindex_et_sortie_sans_retrait(self):
        pages = {u: page(u) for u in ('/', '/retrait/', '/redirect/', '/exclue/', '/hors-sitemap/')}
        avant = arbre(pages)
        nouvelle = page('/exclue/', entete='<meta name="robots" content="noindex">')
        apres = arbre({'/': pages['/'], '/exclue/': nouvelle, '/hors-sitemap/': pages['/hors-sitemap/']},
                      dates={'/': None, '/exclue/': None}, config={'redirects': [{'source': '/redirect/',
                                                                                'destination': '/'}]})
        registre, urls = self.preparer(avant, apres, **{'/retrait/': (410, {}, b''),
                                                       '/redirect/': (308, {'location': '/'}, b'')})
        self.assertEqual(urls, ['/exclue/', '/redirect/', '/retrait/'])
        self.assertEqual([registre['urls'][u]['motif'] for u in urls], ['noindex', 'redirection', 'retrait'])
        self.assertEqual(registre['urls']['/hors-sitemap/']['statut'], 'indisponible')

    def test_entete_de_configuration_et_html_public_incoherent(self):
        pages = {'/': page(), '/guide/': page('/guide/')}
        avant = arbre(pages)
        apres = arbre(pages, config={'headers': [{'source': '/guide/'}]})
        self.assertEqual(self.preparer(avant, apres, **{'/guide/': (200, {'x-robots-tag': 'noindex'},
                                                                  pages['/guide/'])})[1], ['/guide/'])
        with self.assertRaisesRegex(outil.Diagnostic, 'HTML public différent'):
            self.preparer(avant, apres, **{'/guide/': (200, {}, page('/guide/', 'Autre déploiement'))})

    def test_perte_evenement_rattrapage_et_cooldown(self):
        avant, apres = arbre({'/': page()}), arbre({'/': page(texte='Troisième publication')})
        registre = etat()
        registre['urls']['/'] = outil.item_url(A, 'modification', 'ancienne', {}, HEURE)
        registre['urls']['/']['reprendre_apres'] = HEURE + 300
        arbres = lambda sha: (sha, {A: avant, C: apres}[sha])
        self.assertEqual(outil.preparer_etat(registre, C, HEURE, arbres=arbres, lire=http(apres)), [])
        self.assertEqual(registre['sha'], C)
        self.assertEqual(registre['urls']['/']['statut'], 'a_envoyer')
        self.assertEqual(outil.preparer_etat(registre, C, HEURE+300, arbres=arbres, lire=http(apres)), ['/'])

    def test_correction_du_marqueur_ne_perd_aucun_changement_depuis_la_simulation_initiale(self):
        reference = '941dbcfb565da1fe1299f07c30e852306e2b1f39'
        _, avant = arbre_git(reference)
        config = json.loads(avant('vercel.json'))
        config['headers'] = [r for r in config['headers'] if r['source'] != outil.MARQUEUR]
        config['rewrites'] = [{'source': outil.MARQUEUR, 'destination': '/api/indexnow-version'}]

        def apres(fichier):
            return outil.encode(config) if fichier == 'vercel.json' else avant(fichier)

        projets, anciennes, nouvelles = outil.projection(avant, apres, JOUR)
        self.assertEqual(anciennes, nouvelles)
        self.assertEqual(projets, dict.fromkeys(anciennes, 'controle'))
        self.assertEqual(len(projets), 37)
        registre = etat(reference, mode='simulation')
        urls = outil.preparer_etat(registre, B, HEURE, arbres=lambda sha: (sha, avant if sha == reference else apres),
                                   lire=http(apres))
        self.assertEqual(urls, [])
        self.assertEqual(registre['urls'], {})


class Publication(unittest.TestCase):
    def test_marqueur_valide_manquant_perime_ou_cache(self):
        entetes = {'cache-control': 'no-store', 'x-robots-tag': 'noindex, nofollow', 'content-type': 'text/plain'}
        self.assertEqual(outil.sha_public(
            lambda defi: (200, {**entetes, 'x-indexnow-verification': defi}, A.encode())), A)
        for code, variations, corps in ((404, {}, b''), (503, {}, b''), (200, {'age': '100'}, A.encode()),
                                        (200, {'x-vercel-cache': 'HIT, MISS'}, A.encode()),
                                        (200, {'x-vercel-cache': 'STALE'}, A.encode()),
                                        (200, {'x-indexnow-verification': 'ancien'}, A.encode()),
                                        (200, {'x-robots-tag': 'noindex'}, A.encode()),
                                        (200, {'content-type': 'text/html'}, A.encode()), (200, {}, b'invalide')):
            with self.subTest(code=code, variations=variations), self.assertRaises(outil.Diagnostic):
                outil.sha_public(lambda defi: (code, {**entetes, 'x-indexnow-verification': defi, **variations}, corps))
        with self.assertRaisesRegex(outil.Diagnostic, 'Défi de fraîcheur'):
            outil.sha_public(lambda _: (200, entetes, A.encode()))
        with patch.object(outil, 'git', side_effect=(C, 'commit')), patch.object(
                outil, 'ancetre', side_effect=(True, False)):
            with self.assertRaisesRegex(outil.Diagnostic, 'Recul'):
                outil.valider_version(A, B)
        with patch.object(outil, 'git', side_effect=(C, 'commit')), patch.object(outil, 'ancetre', return_value=False):
            with self.assertRaisesRegex(outil.Diagnostic, 'ne fait pas partie de main'):
                outil.valider_version(A, B)

    def test_fonction_node_sans_cache_et_sans_information_sensible(self):
        javascript = """
import { strict as assert } from 'node:assert';
import { once } from 'node:events';
import { createServer } from 'node:http';
import { setTimeout as attendre } from 'node:timers/promises';
import handler from './api/indexnow-version.mjs';

const serveur = createServer(handler).listen(0, '127.0.0.1');
await once(serveur, 'listening');
const url = `http://127.0.0.1:${serveur.address().port}/__indexnow-version.txt`;
const sha = 'a'.repeat(40);
process.env.VERCEL_GIT_COMMIT_SHA = sha;
process.env.DONNEE_CONFIDENTIELLE = 'sentinelle-confidentielle';

async function lire(suffixe, statut, verification) {
  const rep = await fetch(url + suffixe);
  assert.equal(rep.status, statut);
  for (const nom of ['cache-control', 'cdn-cache-control', 'vercel-cdn-cache-control']) {
    assert.equal(rep.headers.get(nom), 'no-store');
  }
  assert.equal(rep.headers.get('x-robots-tag'), 'noindex, nofollow');
  assert.equal(rep.headers.get('content-type'), 'text/plain; charset=utf-8');
  assert.equal(rep.headers.get('x-indexnow-verification'), verification ?? null);
  const corps = await rep.text();
  if (statut === 200) assert.equal(corps, sha);
  else assert.ok(!corps.includes('sentinelle-confidentielle') && !corps.includes(sha));
}

try {
  await lire('', 200);
  for (const defi of ['1'.repeat(32), '2'.repeat(32), '2'.repeat(32)]) {
    await attendre(25);
    await lire('?verification=' + defi, 200, defi);
  }
  await lire('', 200);
  await lire('?verification=' + '1'.repeat(32) + '%0A', 400);
  await lire('?verification=abc&verification=abc', 400);
  delete process.env.VERCEL_GIT_COMMIT_SHA;
  await lire('', 503);
  process.env.VERCEL_GIT_COMMIT_SHA = sha + '\\n';
  await lire('', 503);
} finally {
  serveur.close();
}
"""
        subprocess.run(['node', '--input-type=module', '-e', javascript], cwd=outil.RACINE,
                       check=True, capture_output=True, timeout=15)

    def test_version_remplacee_avant_post(self):
        envoi = Mock()
        with self.assertRaisesRegex(outil.Diagnostic, 'changé avant'):
            outil.transmettre(intention(), lire_sha=lambda: B, envoyer=envoi)
        envoi.assert_not_called()

    def test_codes_http_et_delais(self):
        cas = {200: 'accepte', 202: 'recu_cle_en_attente', 400: 'refuse', 403: 'refuse',
               422: 'refuse', 429: 'differe', 500: 'differe', 503: 'differe'}
        for code, statut in cas.items():
            with self.subTest(code=code):
                registre = intention()
                transport = Mock(return_value=(code, {'retry-after': '900'}, b''))
                outil.transmettre(registre, lire_sha=lambda: A, envoyer=transport, horloge=lambda: HEURE)
                self.assertEqual(registre['urls']['/']['statut'], statut)
                self.assertEqual(registre['urls']['/']['trace'][-1]['http'], code)
                self.assertGreaterEqual(registre['urls']['/']['reprendre_apres'], HEURE+300)
                if code == 429:
                    self.assertEqual(registre['reprendre_apres'], HEURE+900)
                corps = json.loads(transport.call_args.kwargs['donnees'])
                self.assertEqual(corps['urlList'], [SITE + '/'])
                self.assertEqual(registre['intentions'], [])
        self.assertEqual(outil.resultat(429, {'retry-after': '10'}, HEURE, 1), ('differe', 300))
        self.assertEqual(outil.delai_retry('Sat, 12 Dec 2026 12:00:00 GMT', 1797076200), 600)
        self.assertEqual(outil.resultat(503, {}, HEURE, 3)[0], 'epuise')

    def test_incident_reseau_et_echec_de_sauvegarde_apres_post(self):
        avant_post = intention()
        registre = deepcopy(avant_post)
        outil.transmettre(registre, lire_sha=lambda: A, envoyer=Mock(side_effect=TimeoutError),
                          horloge=lambda: HEURE)
        self.assertEqual(registre['urls']['/']['statut'], 'incertain')
        registre = deepcopy(avant_post)
        outil.transmettre(registre, lire_sha=lambda: A, envoyer=Mock(return_value=(200, {}, b'')),
                          horloge=lambda: HEURE)
        self.assertEqual(registre['urls']['/']['statut'], 'accepte')
        # La réception n'a pas été sauvegardée. L'artefact d'intention reste le dernier état disponible.
        outil.reprendre_intentions(avant_post, HEURE+100)
        self.assertEqual(avant_post['urls']['/']['statut'], 'incertain')
        self.assertGreaterEqual(avant_post['urls']['/']['reprendre_apres'], HEURE+400)
        dernier = intention(nombre=3)
        outil.reprendre_intentions(dernier, HEURE+100)
        self.assertEqual(dernier['urls']['/']['statut'], 'incertain_epuise')

    def test_compatibilite_ancien_lanceur_sans_reseau(self):
        processus = subprocess.run([sys.executable, '-B', 'outils/indexnow.py', A, B], cwd=outil.RACINE,
                                   env={**os.environ, 'https_proxy': 'http://127.0.0.1:1'}, text=True,
                                   capture_output=True, check=True)
        self.assertIn('notification confiée au workflow', processus.stdout)


class Journal(unittest.TestCase):
    def fixture(self):
        registre = intention()
        registre['run'] = '71'
        contenu = outil.encode({'empreinte': sha256(outil.encode(registre)).hexdigest(), 'etat': registre})
        fichier = BytesIO()
        with ZipFile(fichier, 'w') as archive:
            archive.writestr('etat.json', contenu)
        zip_octets = fichier.getvalue()
        artifact = {'name': 'indexnow-production-intention', 'created_at': '2026-12-12T10:00:00Z',
                    'id': 42, 'expired': False, 'digest': 'sha256:' + sha256(zip_octets).hexdigest(),
                    'size_in_bytes': len(zip_octets), 'workflow_run': {'id': 71, 'head_sha': A}}
        run = {'id': 71, 'path': outil.WORKFLOW, 'head_branch': 'main', 'repository': {'full_name': outil.DEPOT},
               'head_repository': {'full_name': outil.DEPOT}, 'event': 'schedule', 'head_sha': A}

        def api(chemin, **options):
            if 'name=indexnow-production-intention' in chemin:
                return {'total_count': 1, 'artifacts': [artifact]}
            if 'name=indexnow-production-journal' in chemin:
                return {'total_count': 0, 'artifacts': []}
            return zip_octets if options.get('brut') else run
        return registre, artifact, run, api

    def test_provenance_digest_et_expiration(self):
        registre, artifact, run, api = self.fixture()
        self.assertEqual(outil.charger('production', lire_api=api), registre)
        artifact['expired'] = True
        with self.assertRaisesRegex(outil.Diagnostic, 'expiré'):
            outil.charger('production', lire_api=api)
        artifact['expired'] = False
        run['head_branch'] = 'preview'
        with self.assertRaisesRegex(outil.Diagnostic, 'workflow autorisé'):
            outil.charger('production', lire_api=api)
        run['head_branch'] = 'main'
        artifact['digest'] = 'sha256:' + '0' * 64
        with self.assertRaisesRegex(outil.Diagnostic, 'Empreinte'):
            outil.charger('production', lire_api=api)

    def test_absence_api_inaccessible_et_journaux_separes(self):
        self.assertIsNone(outil.charger('simulation', lire_api=lambda _: {'total_count': 0, 'artifacts': []}))
        with self.assertRaisesRegex(outil.Diagnostic, 'inaccessible'):
            outil.charger('production', lire_api=Mock(side_effect=outil.Diagnostic('API inaccessible')))
        registre = etat(mode='simulation')
        magasin = outil.encode({'empreinte': sha256(outil.encode(registre)).hexdigest(), 'etat': registre})
        with self.assertRaisesRegex(outil.Diagnostic, 'origine inattendue'):
            outil.decoder(magasin, 'production', '')
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / 'etat.json'
            with patch.object(outil, 'sha_public', return_value=A), patch.object(
                    outil, 'charger', return_value=None), patch.object(outil, 'valider_version'), patch.object(
                    outil, 'arbre_git', return_value=(A, arbre({'/': page()}))), patch.object(
                    outil, 'verifier_sitemap_public'), patch.object(outil, 'sorties'), patch.object(outil, 'resume'):
                args = Namespace(mode='simulation', initialiser='', journal=fichier)
                with self.assertRaisesRegex(outil.Diagnostic, 'Aucune initialisation automatique'):
                    outil.preparer(args, '71', HEURE)
                self.assertFalse(fichier.exists())
                args.initialiser = A
                outil.preparer(args, '71', HEURE)
                self.assertEqual(outil.decoder(fichier.read_bytes(), 'simulation', '71')['urls'], {})

    def test_expiration_sans_artefact_ne_reinitialise_aucun_mode(self):
        charger = outil.charger

        def absent(mode):
            return charger(mode, lire_api=lambda _: {'total_count': 0, 'artifacts': []})

        with tempfile.TemporaryDirectory() as dossier, patch.object(
                outil, 'sha_public', return_value=C), patch.object(outil, 'charger', side_effect=absent):
            fichier = Path(dossier) / 'etat.json'
            for mode in ('simulation', 'production'):
                with self.subTest(mode=mode), self.assertRaisesRegex(outil.Diagnostic, 'Aucune initialisation automatique'):
                    outil.preparer(Namespace(mode=mode, initialiser='', journal=fichier), '72', HEURE)
            with self.assertRaisesRegex(outil.Diagnostic, 'Journal de simulation absent ou expiré'):
                outil.preparer(Namespace(mode='production', initialiser=A, journal=fichier), '72', HEURE)
            self.assertFalse(fichier.exists())

    def test_activation_rejoue_plusieurs_versions_simulees_depuis_la_base(self):
        pages = {'/': page(), '/stable/': page('/stable/')}
        a = arbre(pages)
        b = arbre({**pages, '/': page(texte='Publication B'), '/stable/': page('/stable/', 'État provisoire')})
        c = arbre({**pages, '/': page(texte='Publication B'), '/nouvelle/': page('/nouvelle/', 'Publication C')})
        arbres = lambda sha: (sha, {A: a, B: b, C: c}[sha])
        simulation = etat(mode='simulation')
        preparer = outil.preparer_etat
        for sha, fichier in ((B, b), (C, c)):
            urls = preparer(simulation, sha, HEURE, arbres=arbres, lire=http(fichier))
            for url in urls:
                outil.tracer(simulation['urls'][url], 'simule', HEURE)
        self.assertEqual(simulation['base_initiale'], A)
        self.assertEqual(simulation['sha'], C)
        self.assertIn('/stable/', simulation['urls'])
        self.assertEqual(simulation['urls']['/']['statut'], 'simule')

        with tempfile.TemporaryDirectory() as dossier, patch.object(
                outil, 'sha_public', return_value=C), patch.object(
                outil, 'charger', side_effect=lambda mode: simulation if mode == 'simulation' else None), patch.object(
                outil, 'valider_version'), patch.object(outil, 'ancetre', return_value=True), patch.object(
                outil, 'arbre_git', side_effect=arbres), patch.object(outil, 'lire_public', side_effect=http(c)), patch.object(
                outil, 'preparer_etat', side_effect=lambda journal, sha, date: preparer(
                    journal, sha, date, arbres=arbres, lire=http(c))), patch.object(outil, 'sorties'), patch.object(
                outil, 'resume'):
            fichier = Path(dossier) / 'etat.json'
            args = Namespace(mode='production', initialiser=C, journal=fichier)
            with self.assertRaisesRegex(outil.Diagnostic, 'base initiale de la simulation'):
                outil.preparer(args, '73', HEURE)
            self.assertFalse(fichier.exists())
            args.initialiser = A
            outil.preparer(args, '73', HEURE)
            production = outil.decoder(fichier.read_bytes(), 'production', '73')
        self.assertEqual(production['base_initiale'], A)
        self.assertEqual(production['sha'], C)
        self.assertEqual(production['intentions'], ['/', '/nouvelle/'])
        self.assertTrue(all(item['statut'] == 'intention' for item in production['urls'].values()))
        self.assertFalse(any(trace['statut'] in {'simule', 'accepte'}
                             for item in production['urls'].values() for trace in item['trace']))

    def test_commande_du_marqueur_vercel_sans_secret(self):
        config = json.loads((outil.RACINE / 'vercel.json').read_text())
        self.assertEqual(config['buildCommand'], 'node outils/generer_marqueur_indexnow.cjs')
        self.assertLessEqual(len(config['buildCommand']), 256)
        with tempfile.TemporaryDirectory() as dossier:
            racine = Path(dossier)
            script = racine / 'outils/generer_marqueur_indexnow.cjs'
            script.parent.mkdir()
            shutil.copyfile(outil.RACINE / script.relative_to(racine), script)
            (racine / 'data').mkdir()
            (racine / 'data/qualiof.json').write_text('privé')
            (racine / 'api').mkdir()
            (racine / 'api/indexnow-version.mjs').write_text('source privée au build')
            (racine / '.git').mkdir()
            (racine / 'index.html').write_bytes(b'<html>conserver ces octets</html>')
            (racine / outil.MARQUEUR.removeprefix('/')).write_text('marqueur parasite')
            sortie = racine / config['outputDirectory']
            fichier = sortie / outil.MARQUEUR.removeprefix('/')
            subprocess.run(config['buildCommand'], shell=True, cwd=racine,
                           env={**os.environ, 'VERCEL_GIT_COMMIT_SHA': A}, check=True, capture_output=True)
            self.assertFalse(fichier.exists())
            self.assertEqual(sorted(p.name for p in sortie.iterdir()), ['index.html'])
            self.assertEqual((sortie / 'index.html').read_bytes(), (racine / 'index.html').read_bytes())
        self.assertIn({'source': outil.MARQUEUR, 'destination': '/api/indexnow-version'}, config['rewrites'])

    def test_journal_renouvele_une_fois_par_jour_sans_changement(self):
        registre = etat(mode='simulation')
        registre['sauvegarde'] = HEURE
        args = Namespace(mode='simulation', initialiser='', journal=Path('etat.json'))
        with patch.object(outil, 'sha_public', return_value=A), patch.object(
                outil, 'charger', side_effect=lambda mode: deepcopy(registre)), patch.object(
                outil, 'valider_version'), patch.object(outil, 'resume'), patch.object(
                outil, 'ecrire') as ecrire, patch.object(outil, 'sorties') as sortie:
            outil.preparer(args, '72', HEURE + 3600)
            ecrire.assert_not_called()
            sortie.assert_called_with(intention=False, journal=False, anomalie=False)
            outil.preparer(args, '73', HEURE + 86400)
            ecrire.assert_called_once()
            self.assertEqual(ecrire.call_args.args[1]['run'], '73')

    def test_aucun_post_sans_intention_distante_correspondante(self):
        environnement = {'GITHUB_REPOSITORY': outil.DEPOT, 'GITHUB_REF': 'refs/heads/main',
                          'GITHUB_WORKFLOW_REF': f'{outil.DEPOT}/{outil.WORKFLOW}@refs/heads/main',
                          'GITHUB_RUN_ID': '71'}
        registre = intention()
        registre['run'] = '71'
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / 'etat.json'
            outil.ecrire(fichier, registre)
            argv = ['indexnow.py', 'envoyer', '--mode', 'production', '--journal', str(fichier),
                    '--artefact-intention', '42']
            with patch.dict(os.environ, environnement), patch.object(sys, 'argv', argv), patch.object(
                    outil, 'api', return_value={'name': 'indexnow-production-intention'}), patch.object(
                    outil, 'charger_artefact', return_value={**registre, 'sha': B}), patch.object(
                    outil, 'transmettre') as envoyer:
                self.assertEqual(outil.main(), 1)
                envoyer.assert_not_called()
                fichier.unlink()
                registre['mode'] = 'simulation'
                outil.ecrire(fichier, registre)
                argv[3] = 'simulation'
                self.assertEqual(outil.main(), 1)
                envoyer.assert_not_called()


if __name__ == '__main__':
    unittest.main()
