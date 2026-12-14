"""Tests hors ligne. Les tests de publication utilisent exclusivement des dépôts Git temporaires."""
from contextlib import redirect_stderr, redirect_stdout
import copy
from datetime import timedelta
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from approbations_qualiof import REGISTRE, empreinte
from course_jsonld import mentions_cours, noeud_cours
from fiches_map import FICHES
from qualiof_mapping import CODE_VERS_SLUG_SITE
from indexnow import projection
from sitemap_lastmod import arbre_git, jour_paris, lire_sitemap, serialiser
import urllib.error

import sync_qualiof as sync


RACINE = Path(__file__).resolve().parents[1]
LANCEUR_HISTORIQUE = '6418d5424fefaef361517ef3bb22951507448f31:outils/publier_qualiof.sh'
CANDIDAT_GELE = '8c6975c391141a9d1d7c510c2b293d2ef0590c6d'
REFERENCE = json.loads(sync.SORTIE.read_text(encoding='utf-8'))
REFERENCE.pop(sync.PEDAGOGIE_VERSION, None)
for programme in REFERENCE['programmes']:
    for champ in sync.CHAMPS_PEDAGOGIQUES:
        programme.pop(champ, None)


PEDAGOGIE_FICTIVE = {
    'methodesPedagogiques': 'Méthode fictive pour les tests.',
    'modalitesEvaluation': 'Évaluation fictive pour les tests.',
    'delaiAcces': 'Délai fictif pour les tests.',
}


def reponses():
    copie = copy.deepcopy(REFERENCE)
    for programme in copie['programmes']:
        for champ, valeur in PEDAGOGIE_FICTIVE.items():
            programme.setdefault(champ, valeur)
    return {
        'programmes': {k: v for k, v in copie.items() if k != 'indicateurs'},
        'indicateurs': {'version': '1', 'methode': copie['methodeIndicateurs'], **copie['indicateurs']},
    }


def registre_fictif(donnees):
    export = sync.normaliser(donnees['programmes'], donnees['indicateurs'])
    reference = sha256(json.dumps(export, sort_keys=True).encode()).hexdigest()
    registre = {
        'version': 1,
        'programmes': {
            p['code']: {
                champ: {'sha256': empreinte(p['code'], champ, p[champ]),
                        'dateApprobation': '2026-01-01', 'exportSha256': reference}
                for champ in sync.CHAMPS_PEDAGOGIQUES
            }
            for p in export['programmes']
        },
    }
    return json.dumps(registre, indent=2) + '\n'


def git(dossier, *args):
    return subprocess.check_output(['git', '-C', str(dossier), *args], text=True,
                                   stderr=subprocess.STDOUT).strip()


class SchemaCours(unittest.TestCase):
    def test_identite_stable_apres_changement_de_titre_et_ancre(self):
        fiche = {'id': 'ancienne-ancre', 'code': 'PROD-cdd22466', 'titre': 'Titre initial',
                 'obj': ['Comprendre les usages.'], 'heures': 1.5, 'modalite': {'libelle': 'Présentiel'}}
        avant = noeud_cours(fiche)
        apres = noeud_cours({**fiche, 'id': 'nouvelle-ancre', 'titre': 'Titre actualisé'})
        self.assertEqual(avant['@id'], 'https://www.start-academia.fr/formations/#course-PROD-cdd22466')
        self.assertEqual(avant['@id'], apres['@id'])
        self.assertNotEqual(avant['name'], apres['name'])
        self.assertTrue(apres['url'].endswith('#nouvelle-ancre'))
        self.assertEqual(apres['timeRequired'], 'PT1.5H')
        self.assertNotIn('inLanguage', apres)

    def test_mentions_limitees_aux_programmes_publics_identifies(self):
        fiches = [{'code': 'PROD-0058'}, {'code': 'PROD-0062'}, {'code': 'TEST-123'}]
        self.assertEqual(mentions_cours('formation-ia-nice/', fiches), [
            {'@id': 'https://www.start-academia.fr/formations/#course-PROD-0058'}
        ])
        self.assertEqual(mentions_cours('ia-prospection-immobiliere/', fiches), [])


class Export(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.dossier = Path(dossier.name)
        self.sortie = self.dossier / 'candidat.json'
        self.reference = self.dossier / 'reference.json'
        self.reference.write_text(json.dumps(REFERENCE), encoding='utf-8')
        self.donnees = reponses()

    def lancer(self, urlopen=None, confirmations=''):
        args = ['sync', '--sortie', str(self.sortie), '--retraits-confirmes', confirmations]
        if urlopen is None:
            fixture = self.dossier / 'fixture.json'
            fixture.write_text(json.dumps(self.donnees), encoding='utf-8')
            args += ['--fixture', str(fixture)]
        lire_export = sync.lire_export

        def lire_reference():
            return lire_export(self.reference)

        with patch.object(sys, 'argv', args), patch.object(sync, 'lire_export', lire_reference), \
                redirect_stderr(io.StringIO()) as erreurs, redirect_stdout(io.StringIO()), \
                patch.object(sync.urllib.request, 'urlopen', side_effect=urlopen):
            code = sync.main()
        return code, erreurs.getvalue()

    def refus(self, motif, **options):
        reference = self.reference.read_bytes() if self.reference.exists() else None
        self.sortie.write_text('candidat précédent', encoding='utf-8')
        code, message = self.lancer(**options)
        self.assertEqual(code, 1, message)
        self.assertIn(motif, message)
        self.assertIn('programmes reçus', message)
        self.assertIn('Aucune publication', message)
        self.assertEqual(self.sortie.read_text(encoding='utf-8'), 'candidat précédent')
        self.assertEqual(self.reference.read_bytes() if self.reference.exists() else None, reference)
        return message

    def premier(self):
        return self.donnees['programmes']['programmes'][0]

    def test_inchange(self):
        self.assertEqual(self.lancer()[0], 0)
        self.reference.write_bytes(self.sortie.read_bytes())
        self.assertEqual(self.lancer()[0], 0)
        self.assertEqual(self.sortie.read_bytes(), self.reference.read_bytes())

    def test_export_historique_compatible(self):
        historique = copy.deepcopy(REFERENCE)
        historique.pop(sync.PEDAGOGIE_VERSION, None)
        for programme in historique['programmes']:
            for champ in sync.CHAMPS_PEDAGOGIQUES:
                programme.pop(champ, None)
        self.reference.write_text(json.dumps(historique), encoding='utf-8')
        self.assertEqual(sync.lire_export(self.reference), historique)

    def test_export_enrichi_conserve_les_formulations(self):
        programme = self.premier()
        programme.update(methodesPedagogiques='Démonstration <exemple> & retour.\nExercice.',
                         profilFormateur='Profil fictif.', supportsPedagogiques=None)
        self.assertEqual(self.lancer()[0], 0)
        export = sync.lire_export(self.sortie)
        self.assertEqual(export[sync.PEDAGOGIE_VERSION], 1)
        p = next(p for p in export['programmes'] if p['code'] == programme['code'])
        self.assertEqual(p['methodesPedagogiques'], programme['methodesPedagogiques'])
        self.assertEqual(p['profilFormateur'], 'Profil fictif.')
        self.assertIsNone(p['supportsPedagogiques'])

    def test_champ_requis_absent_apres_migration(self):
        self.assertEqual(self.lancer()[0], 0)
        self.reference.write_bytes(self.sortie.read_bytes())
        del self.premier()['delaiAcces']
        self.refus('delaiAcces : texte pédagogique requis')

    def test_champ_requis_absent_des_la_premiere_synchronisation(self):
        del self.premier()['methodesPedagogiques']
        self.refus('methodesPedagogiques : texte pédagogique requis')

    def test_champ_pedagogique_type_incorrect(self):
        self.premier()['supportsPedagogiques'] = {'texte': 'Exemple'}
        self.refus('supportsPedagogiques : texte ou null attendu')

    def test_texte_pedagogique_vide(self):
        self.premier()['profilFormateur'] = '   '
        self.assertEqual(self.lancer()[0], 0)
        self.assertIsNone(sync.lire_export(self.sortie)['programmes'][0]['profilFormateur'])
        self.premier()['modalitesEvaluation'] = '\n '
        self.refus('modalitesEvaluation : texte pédagogique requis')

    def test_coordonnees_nouveau_champ_ne_quittent_pas_la_source(self):
        self.premier()['profilFormateur'] = 'Contact : confidentiel&#64;exemple.test'
        diagnostic = self.refus('profilFormateur : contenu potentiellement sensible')
        self.assertNotIn('confidentiel', diagnostic)

    def test_projection_ignore_les_champs_hors_lot(self):
        exclus = dict(prixHT=99, capacite={'min': 1, 'max': 2},
                      accessibilite='Contact : test@example.org', conditionsAcces='Texte exclu',
                      modules=[{'titre': 'Module exclu'}])
        self.premier().update(exclus)
        self.donnees['programmes']['organisme'] = {'email': 'test@example.org'}
        self.assertEqual(self.lancer()[0], 0)
        export = sync.lire_export(self.sortie)
        self.assertNotIn('organisme', export)
        self.assertTrue(all(not (set(exclus) & p.keys()) for p in export['programmes']))

    def test_export_enrichi_ne_peut_pas_redevenir_historique(self):
        self.assertEqual(self.lancer()[0], 0)
        export = sync.lire_export(self.sortie)
        historique = copy.deepcopy(REFERENCE)
        historique.pop(sync.PEDAGOGIE_VERSION, None)
        with self.assertRaisesRegex(sync.Invalide, 'régression'):
            sync.comparer(export, historique, set())

    def test_export_absent(self):
        self.reference.unlink()
        self.refus('export CaliOF absent')

    def test_export_invalide(self):
        self.reference.write_text('illisible')
        self.refus('export CaliOF absent ou illisible')

    def test_statistiques_actualisees(self):
        self.donnees['indicateurs']['total']['apprenantsFormes'] -= 1
        self.assertEqual(self.lancer()[0], 0)
        self.assertEqual(json.loads(self.sortie.read_text())['indicateurs']['total']['apprenantsFormes'],
                         REFERENCE['indicateurs']['total']['apprenantsFormes'] - 1)

    def test_api_indisponible(self):
        self.refus('injoignable', urlopen=urllib.error.URLError('information sensible'))

    def test_http(self):
        erreur = urllib.error.HTTPError('http://local.invalid', 503, 'message sensible', {}, None)
        message = self.refus('HTTP 503', urlopen=erreur)
        self.assertNotIn('message sensible', message)

    def test_timeout(self):
        self.refus('délai dépassé', urlopen=urllib.error.URLError(TimeoutError()))

    def test_json_illisible(self):
        class Reponse(io.BytesIO):
            status = 200
        message = self.refus('JSON illisible', urlopen=lambda *a, **k: Reponse(b'corps sensible'))
        self.assertNotIn('corps sensible', message)

    def test_vide(self):
        self.donnees['programmes']['programmes'].clear()
        self.refus('liste non vide')

    def test_partiel(self):
        programmes = self.donnees['programmes']['programmes']
        eligibles = [p for p in programmes if p['indicateurs']['apprenantsFormes']]
        seuil_test = min(10, len(eligibles) - 1)
        if seuil_test <= 0:
            self.skipTest('La référence doit permettre un export partiel contenant encore une formation dispensée.')
        self.donnees['programmes']['programmes'] = [p for p in programmes if p not in eligibles[:seuil_test]]
        self.refus('à confirmer')

    def test_version(self):
        self.donnees['indicateurs']['version'] = 'autre'
        self.refus('version 1')

    def test_champ_obligatoire(self):
        del self.premier()['titre']
        self.refus('.titre')

    def test_doublon(self):
        self.donnees['programmes']['programmes'].append(copy.deepcopy(self.premier()))
        self.refus('dupliqué')

    def test_duree_negative(self):
        self.premier()['dureeHeures'] = -5
        self.refus('strictement positif')

    def test_objectifs_invalides(self):
        self.premier()['objectifs'] = [{'texte': 'objectif'}]
        self.refus('liste non vide de textes')

    def test_modalite_non_reconnue(self):
        self.premier()['modalite']['code'] = 'INCONNU'
        self.refus('code v1 reconnu')

    def test_modalites_documentees(self):
        for modalite in ('DISTANCIEL', 'MIXTE'):
            with self.subTest(modalite=modalite):
                self.premier()['modalite']['code'] = modalite
                self.assertEqual(self.lancer()[0], 0)

    def test_note_hors_bareme(self):
        self.donnees['indicateurs']['total']['satisfaction']['note5'] = 6
        self.refus('hors barème')

    def test_taux_hors_bareme(self):
        self.donnees['indicateurs']['total']['satisfaction']['tauxRecommandation'] = 101
        self.refus('hors barème')

    def test_note_nulle_sans_questionnaire(self):
        sat = self.premier()['indicateurs']['satisfaction']
        sat.update(nbReponses=0, note5=0)
        self.refus('hors barème')
        sat['note5'] = 5
        self.refus('valeur sans réponse')

    def test_indicateurs_incoherents(self):
        self.premier()['indicateurs']['apprenantsFormes'] = 3
        self.premier()['indicateurs']['sessionsRealisees'] = 0
        self.refus('sans session réalisée')

    def test_total_vide(self):
        self.donnees['indicateurs']['total'] = {}
        self.refus('indicateurs.total.apprenantsFormes')

    def test_disparition_non_confirmee(self):
        retiré = self.donnees['programmes']['programmes'].pop()['code']
        self.refus(f'à confirmer : {retiré}')
        self.refus('confirmations sans objet', confirmations='AUTRE')
        self.assertEqual(self.lancer(confirmations=retiré)[0], 0)

    def test_coordonnees(self):
        self.premier()['programme'] = 'Exercice pratique\nNom fictif — test@example.org'
        self.donnees['programmes']['organisme'] = {'email': 'autre@example.org'}
        self.assertEqual(self.lancer()[0], 0)
        self.assertNotIn('example.org', self.sortie.read_text(encoding='utf-8'))
        self.premier()['theme'] = 'autre@example.org'
        self.assertNotIn('example.org', self.refus('coordonnées détectées'))


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dossier = tempfile.TemporaryDirectory()
        cls.addClassCleanup(dossier.cleanup)
        cls.modele = Path(dossier.name)
        git(cls.modele, 'init', '-b', 'main')
        for relatif in ('outils', 'data'):
            shutil.copytree(RACINE / relatif, cls.modele / relatif,
                            ignore=shutil.ignore_patterns('__pycache__'))
        for fichier in (*RACINE.glob('**/index.html'), *RACINE.glob('*.js'), *(RACINE / nom for nom in ('404.html', 'sitemap.xml', '.gitignore', 'vercel.json', 'robots.txt'))):
            cible = cls.modele / fichier.relative_to(RACINE)
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fichier, cible)
        (cls.modele / 'data/qualiof.json').write_text(json.dumps(REFERENCE), encoding='utf-8')
        (cls.modele / REGISTRE.relative_to(RACINE)).write_text(registre_fictif(reponses()), encoding='utf-8')
        git(cls.modele, 'add', '.')
        cls.commit(cls.modele, 'référence de test')

    @staticmethod
    def commit(depot, message):
        git(depot, '-c', 'user.name=Test', '-c', 'user.email=test@example.test', 'commit', '-m', message)
        return git(depot, 'rev-parse', 'HEAD')

    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.dossier = Path(dossier.name)
        self.distant = self.dossier / 'distant.git'
        self.clone = self.dossier / 'workflow'
        git(self.dossier, 'clone', '--bare', str(self.modele), str(self.distant))
        git(self.dossier, 'clone', str(self.distant), str(self.clone))
        self.base = self.tete()
        self.donnees = reponses()
        self.requetes = []
        self.evenement = None

    def tete(self):
        return git(self.distant, 'rev-parse', 'refs/heads/main')

    def edition(self, relatif, contenu):
        depot = self.dossier / 'edition'
        if not depot.exists():
            git(self.dossier, 'clone', str(self.distant), str(depot))
        fichier = depot / relatif
        if contenu is None:
            fichier.unlink()
        else:
            fichier.write_text(contenu, encoding='utf-8')
        git(depot, 'add', '-A')
        version = self.commit(depot, 'édition concurrente de test')
        git(depot, 'push', 'origin', 'main')
        return version

    def lancer(self, confirmations='', *, historique=False, date_preparation=None):
        cas = self
        lanceur = 'outils/publier_qualiof.sh'
        environnement = dict(os.environ)
        if historique:
            lanceur = self.dossier / 'lanceur-historique.sh'
            lanceur.write_bytes(subprocess.check_output(['git', 'show', LANCEUR_HISTORIQUE], cwd=RACINE))
            environnement.pop('LASTMOD_DATE_PREPARATION', None)
        else:
            environnement['LASTMOD_DATE_PREPARATION'] = (date_preparation or jour_paris()).isoformat()

        class API(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                nom = self.path.split('?')[0].rsplit('/', 1)[-1]
                cas.requetes.append(nom)
                if cas.evenement:
                    cas.evenement(nom)
                if nom not in cas.donnees:
                    self.send_error(503)
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(cas.donnees[nom]).encode())

        with ThreadingHTTPServer(('127.0.0.1', 0), API) as api:
            thread = threading.Thread(target=api.serve_forever, daemon=True)
            thread.start()
            try:
                resultat = subprocess.run(
                    ['bash', lanceur], cwd=self.clone, text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=40,
                    env={**environnement, 'QUALIOF_API_BASE': f'http://127.0.0.1:{api.server_port}',
                         'NO_PROXY': '127.0.0.1', 'no_proxy': '127.0.0.1',
                         'GITHUB_STEP_SUMMARY': str(self.dossier / 'resume'),
                         'CALIOF_RETRAITS_CONFIRMES': confirmations},
                )
            finally:
                api.shutdown()
                thread.join()
        self.assertEqual(git(self.clone, 'status', '--porcelain'), '')
        self.assertEqual(git(self.clone, 'worktree', 'list', '--porcelain').count('worktree '), 1)
        return resultat.returncode, resultat.stdout

    def normaliser_reference(self):
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        return self.tete()

    def historique_refuse(self, motif, base):
        code, sortie = self.lancer(historique=True)
        self.assertNotEqual(code, 0, sortie)
        self.assertIn(motif, sortie)
        self.assertEqual(self.tete(), base)
        self.assertNotIn('IndexNow : réponse', sortie)
        return sortie

    def test_historique_recupere_garde_fou_avant_la_lecture_de_main(self):
        self.normaliser_reference()
        sitemap = git(self.distant, 'show', 'HEAD:sitemap.xml').encode()
        dates = lire_sitemap(sitemap, jour_paris())
        dates['/'] = dates['/resultats/'] = None
        base = self.edition('sitemap.xml', serialiser(dates).decode())
        self.assertNotEqual(git(self.clone, 'rev-parse', 'HEAD'), base)
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        sortie = self.historique_refuse('lastmod : Dates non concordantes', base)
        self.assertIn(f'Début de la tentative 1 sur {base[:12]}', sortie)
        self.assertIn('/, /resultats/', sortie)

    def test_historique_identique_sans_commit(self):
        base = self.normaliser_reference()
        code, sortie = self.lancer(historique=True)
        self.assertEqual(code, 0, sortie)
        self.assertIn('0 mises à jour significatives vérifiées', sortie)
        self.assertIn('Candidat identique', sortie)
        self.assertNotIn('IndexNow : réponse', sortie)
        self.assertEqual(self.tete(), base)

    def test_historique_conforme_statistique_accessoire(self):
        base = self.normaliser_reference()
        self.donnees['indicateurs']['total']['heuresStagiaires'] += 1
        code, sortie = self.lancer(historique=True)
        self.assertEqual(code, 0, sortie)
        self.assertIn('0 mises à jour significatives vérifiées', sortie)
        self.assertEqual(sortie.count('IndexNow historique : notification confiée'), 1)
        self.assertNotIn('IndexNow : réponse', sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), base)
        self.assertEqual(git(self.distant, 'rev-parse', f'{base}:sitemap.xml'),
                         git(self.distant, 'rev-parse', 'HEAD:sitemap.xml'))

    def test_historique_significatif_meme_si_dates_du_jour(self):
        base = self.normaliser_reference()
        dates = lire_sitemap(git(self.distant, 'show', f'{base}:sitemap.xml').encode(), jour_paris())
        dates['/'] = dates['/resultats/'] = jour_paris()
        base = self.edition('sitemap.xml', serialiser(dates).decode())
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        self.historique_refuse('Date explicite requise', base)

    def test_historique_pedagogie_non_approuvee(self):
        base = self.normaliser_reference()
        self.donnees['programmes']['programmes'][0]['profilFormateur'] = 'Texte fictif non approuvé.'
        self.historique_refuse('valeur non approuvée', base)

    def test_historique_fichier_hors_perimetre(self):
        self.normaliser_reference()
        relatif = 'outils/chiffres.py'
        code = git(self.distant, 'show', f'HEAD:{relatif}') + (
            "\nif __name__ == '__main__':\n"
            "    (RACINE / 'intrus.txt').write_text('hors périmètre')\n"
        )
        base = self.edition(relatif, code)
        self.historique_refuse('Des fichiers hors du périmètre de génération ont changé', base)

    def test_historique_refus_du_push_puis_revalidation_sans_ecrasement(self):
        self.normaliser_reference()
        self.requetes.clear()
        relatif = 'outils/verifier_publication_qualiof.py'
        ancien = git(RACINE, 'show', f'{CANDIDAT_GELE}:{relatif}')
        self.edition(relatif, ancien)
        depot = self.dossier / 'edition'
        (depot / relatif).write_bytes((RACINE / relatif).read_bytes())

        concurrent = copy.deepcopy(self.donnees)
        concurrent['indicateurs']['total']['heuresStagiaires'] += 5
        export = sync.normaliser(concurrent['programmes'], concurrent['indicateurs'])
        (depot / 'data/qualiof.json').write_text(json.dumps(export), encoding='utf-8')
        subprocess.run([sys.executable, '-B', 'outils/build.py'], cwd=depot, check=True, capture_output=True)
        git(depot, 'add', '-A')
        bascule = self.commit(depot, 'bascule avec une nouvelle statistique validée')
        (self.clone / '.git/hooks/pre-push').write_text(
            '#!/usr/bin/env bash\n'
            'rm -- "$0"\n'
            f'git -C "{depot}" push origin main\n',
            encoding='utf-8',
        )
        (self.clone / '.git/hooks/pre-push').chmod(0o700)

        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        def reponse_apres_bascule(endpoint):
            if endpoint == 'programmes' and self.requetes.count('programmes') == 2:
                self.donnees['indicateurs']['total']['heuresStagiaires'] = concurrent['indicateurs']['total']['heuresStagiaires']
        self.evenement = reponse_apres_bascule
        sortie = self.historique_refuse('lastmod :', bascule)
        self.assertIn('rejected', sortie)
        self.assertIn('Main a changé', sortie)
        self.assertIn(f'Début de la tentative 2 sur {bascule[:12]}', sortie)
        self.assertEqual(self.requetes, ['programmes', 'indicateurs'] * 2)
        self.assertEqual(json.loads(git(self.distant, 'show', 'HEAD:data/qualiof.json')), export)

    def refuser_publication(self, attendu, base=None):
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertIn(attendu, sortie)
        self.assertNotIn('--- pages.py', sortie)
        self.assertEqual(self.tete(), base or self.base)
        return sortie

    def test_nouveau_texte_non_approuve(self):
        p = self.donnees['programmes']['programmes'][0]
        p['profilFormateur'] = 'Texte inédit fictif.'
        sortie = self.refuser_publication(f"valeur non approuvée pour {p['code']}.profilFormateur")
        self.assertNotIn(p['profilFormateur'], sortie)

    def test_texte_approuve_modifie(self):
        p = self.donnees['programmes']['programmes'][0]
        p['methodesPedagogiques'] += ' '
        self.refuser_publication(f"valeur non approuvée pour {p['code']}.methodesPedagogiques")

    def test_nouveau_programme_non_approuve(self):
        programmes = self.donnees['programmes']['programmes']
        programmes.append(dict(programmes[0], code='TEST-456', slug='test-non-approuve'))
        self.refuser_publication('périmètre à approuver (ajouts : TEST-456')

    def test_approbation_non_transferable(self):
        premier, second, *_ = self.donnees['programmes']['programmes']
        registre = json.loads(registre_fictif(self.donnees))
        champs = registre['programmes']
        champs[second['code']]['methodesPedagogiques'] = champs[premier['code']]['methodesPedagogiques']
        base = self.edition(REGISTRE.relative_to(RACINE), json.dumps(registre))
        self.refuser_publication(f"valeur non approuvée pour {second['code']}.methodesPedagogiques", base)

    def test_registre_absent_bloque_publication(self):
        base = self.edition(REGISTRE.relative_to(RACINE), None)
        self.refuser_publication('registre des approbations QualiOF absent', base)

    def test_export_historique_refuse_a_la_publication(self):
        chemin = 'outils/sync_qualiof.py'
        script = (self.clone / chemin).read_text(encoding='utf-8')
        script = script[:script.index("if __name__ == '__main__':")] + (
            "if __name__ == '__main__':\n"
            "    pathlib.Path(sys.argv[2]).write_bytes(SORTIE.read_bytes())\n"
            "    pathlib.Path(sys.argv[4]).write_text('complete\\n')\n"
        )
        base = self.edition(chemin, script)
        self.refuser_publication('export enrichi requis', base)

    def test_inchange_sans_push(self):
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        reference_enrichie = self.tete()
        if sync.PEDAGOGIE_VERSION not in REFERENCE:
            self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), self.base)
        arbres = git(self.distant, 'ls-tree', '-r', reference_enrichie)
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn('Candidat identique', sortie)
        self.assertEqual(self.tete(), reference_enrichie)
        self.assertEqual(git(self.distant, 'ls-tree', '-r', 'HEAD'), arbres)

    def test_nouveau_programme_sans_envoi_indexnow_direct(self):
        nouveau = copy.deepcopy(next(p for p in self.donnees['programmes']['programmes']
                                      if p['indicateurs']['apprenantsFormes']))
        nouveau.update(code='TEST-123', slug='test-programme-cali')
        self.donnees['programmes']['programmes'].append(nouveau)
        base_approuvee = self.edition(REGISTRE.relative_to(RACINE), registre_fictif(self.donnees))
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), base_approuvee)
        self.assertIn('Candidat validé présent sur main', sortie)
        self.assertNotIn('IndexNow', sortie)
        self.assertIn('id="test-programme-cali"', git(self.distant, 'show', 'HEAD:formations/index.html'))
        self.assertIn('TEST-123', git(self.distant, 'show', 'HEAD:data/qualiof.json'))
        catalogue = git(self.distant, 'show', 'HEAD:formations/index.html')
        carte = catalogue.split('id="test-programme-cali"', 1)[1].split('</article>', 1)[0]
        self.assertIn('data-qualiof-modalite="catalogue">Présentiel (en agence ou dans nos locaux)', carte)
        bloc = re.search(r'<script type="application/ld\+json">(.*?)</script>', catalogue, re.S)
        graph = json.loads(bloc[1])['@graph']
        items = next(obj['itemListElement'] for obj in graph if obj['@type'] == 'ItemList')
        nouveau_item = next(e for e in items if e['url'].endswith('#test-programme-cali'))
        identifiant = 'https://www.start-academia.fr/formations/#course-TEST-123'
        self.assertEqual(nouveau_item['item'], {'@id': identifiant})
        cours = next(obj for obj in graph if obj.get('@id') == identifiant)
        self.assertEqual(cours['url'], nouveau_item['url'])
        self.assertIn('Modalité : Présentiel (en agence ou dans nos locaux).', cours['description'])
        self.assertNotIn('offers', cours)
        self.assertNotIn('hasCourseInstance', cours)

    def test_statistiques_et_push_unique(self):
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        reference_normalisee = self.tete()
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), reference_normalisee)
        self.assertIn('2 mises à jour significatives vérifiées', sortie)
        nombre = self.donnees['indicateurs']['total']['apprenantsFormes']
        self.assertIn(f'{nombre} apprenants formés', git(self.distant, 'show', 'HEAD:index.html'))

        jour = jour_paris()
        avant = lire_sitemap(git(self.distant, 'show', reference_normalisee+':sitemap.xml').encode(), jour)
        apres = lire_sitemap(git(self.distant, 'show', 'HEAD:sitemap.xml').encode(), jour)
        self.assertEqual(list(avant), list(apres))
        self.assertEqual(apres, {url: jour if url in ('/', '/resultats/') else date
                                  for url, date in avant.items()})

    def verifier_publication_statistique(self, base, sortie):
        self.assertIn('Publication statistique seule', sortie)
        self.assertIn('Catalogue en attente d’approbation', sortie)
        self.assertIn('HTML reconstruits à partir de la référence Git', sortie)
        self.assertNotIn('--- pages.py', sortie)
        self.assertNotIn('IndexNow : réponse', sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), base)
        _, avant = arbre_git(base, racine=self.distant)
        _, apres = arbre_git('HEAD', racine=self.distant)
        reference = json.loads(avant('data/qualiof.json'))
        candidat = json.loads(apres('data/qualiof.json'))
        self.assertEqual(candidat, sync.avec_agregats(reference, sync.projeter_agregats(self.donnees['indicateurs'])))
        self.assertEqual(avant('formations/index.html'), apres('formations/index.html'))
        self.assertEqual(avant('data/approbations-pedagogie-qualiof.json'),
                         apres('data/approbations-pedagogie-qualiof.json'))
        return projection(avant, apres, jour_paris())

    def ajouter_programme_non_approuve(self, avec_apprenant):
        programmes = self.donnees['programmes']['programmes']
        nouveau = copy.deepcopy(next(p for p in programmes
                                     if bool(p['indicateurs']['apprenantsFormes']) == avec_apprenant))
        nouveau.update(code='TEST-A-RELIRE', slug='test-a-relire')
        programmes.append(nouveau)
        return nouveau

    def verifier_ajout_en_attente(self, avec_apprenant):
        base = self.normaliser_reference()
        self.ajouter_programme_non_approuve(avec_apprenant)
        agregats = self.donnees['indicateurs']
        agregats['total']['apprenantsFormes'] += 1
        agregats['parAnnee'][0]['apprenantsFormes'] += 1
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        urls, avant, apres = self.verifier_publication_statistique(base, sortie)
        self.assertEqual(urls, {'/': 'modification', '/resultats/': 'modification'})
        self.assertEqual(list(avant), list(apres))
        self.assertEqual(apres, {url: jour_paris() if url in urls else date for url, date in avant.items()})
        return self.tete()

    def test_ajout_sans_apprenant_et_retour_au_parcours_complet(self):
        base = self.verifier_ajout_en_attente(False)
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn('Statistiques inchangées', sortie)
        self.assertEqual(self.tete(), base)
        approbation = self.edition(REGISTRE.relative_to(RACINE), registre_fictif(self.donnees))
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn('Publication complète', sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), approbation)
        self.assertIn('TEST-A-RELIRE', git(self.distant, 'show', 'HEAD:data/qualiof.json'))

    def test_ajout_avec_apprenant(self):
        self.verifier_ajout_en_attente(True)

    def test_retrait_non_confirme_et_baisse_statistique(self):
        base = self.normaliser_reference()
        self.donnees['programmes']['programmes'].pop()
        self.donnees['indicateurs']['total']['apprenantsFormes'] -= 1
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn('retraits autorisés', sortie)
        self.verifier_publication_statistique(base, sortie)

    def test_pedagogie_en_attente_note_et_recommandation_absentes_puis_retablies(self):
        base = self.normaliser_reference()
        self.donnees['programmes']['programmes'][0]['delaiAcces'] = 'Délai fictif à relire.'
        sat = self.donnees['indicateurs']['total']['satisfaction']
        anciennes_valeurs = sat.copy()
        sat.update(note5=None, tauxRecommandation=None)
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn('Délai fictif à relire.', sortie)
        self.verifier_publication_statistique(base, sortie)
        marqueur = 'data-qualiof-bloc="tauxRecommandation"'
        self.assertIn(f'{marqueur} hidden', git(self.distant, 'show', 'HEAD:resultats/index.html'))
        note = 'data-qualiof-bloc="note5"'
        self.assertIn(f'{note} hidden', git(self.distant, 'show', 'HEAD:formation-ia-nice/index.html'))
        base = self.tete()
        sat.update(anciennes_valeurs)
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.verifier_publication_statistique(base, sortie)
        resultats = git(self.distant, 'show', 'HEAD:resultats/index.html')
        self.assertIn(f'<div {marqueur}>', resultats)
        self.assertNotIn(f'{marqueur} hidden', resultats)
        self.assertNotIn(f'{note} hidden', git(self.distant, 'show', 'HEAD:formation-ia-nice/index.html'))
        self.assertIn('class="surtitre">239 avis Google', resultats)

    def test_methode_incompatible_ou_absente(self):
        base = self.normaliser_reference()
        self.ajouter_programme_non_approuve(True)
        agregats = self.donnees['indicateurs']
        agregats['total']['apprenantsFormes'] += 1
        agregats['methode'] = 'Méthode différente.'
        self.refuser_publication('méthode absente, incompatible ou non vérifiable', base)
        del agregats['methode']
        self.refuser_publication('méthode absente, incompatible ou non vérifiable', base)

    def test_agregats_invalides_avec_programme_en_attente(self):
        base = self.normaliser_reference()
        self.ajouter_programme_non_approuve(True)
        self.donnees['indicateurs']['parAnnee'][0]['apprenantsFormes'] = -1
        self.refuser_publication('indicateurs.parAnnee #1.apprenantsFormes', base)

    def test_programmes_invalides_avec_agregats_valides(self):
        base = self.normaliser_reference()
        self.donnees['programmes']['programmes'][0]['dureeHeures'] = -1
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        self.refuser_publication('dureeHeures : nombre strictement positif attendu', base)

    def test_erreur_technique_sans_repli(self):
        base = self.edition('outils/sync_qualiof.py',
                            (RACINE / 'outils/sync_qualiof.py').read_text().replace(
                                '    valider(prog, ind)\n', '    raise RuntimeError("panne inconnue")\n', 1))
        self.refuser_publication('panne inconnue', base)

    def test_partiel_refuse_fuite_de_programme_tarif_ou_jsonld(self):
        self.normaliser_reference()
        self.ajouter_programme_non_approuve(True)
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        fichier = 'outils/chiffres.py'
        original = (RACINE / fichier).read_text()
        substitutions = (
            ("""
export = json.loads(QUALIOF.read_text())
export['programmes'][0]['dureeHeures'] += 1
QUALIOF.write_text(json.dumps(export))
""", 'export modifié hors des agrégats'),
            ("""
CATALOGUE.write_text(CATALOGUE.read_text().replace('42&nbsp;€', '777&nbsp;€', 1))
""", 'HTML hors du périmètre'),
            ("""
CATALOGUE.write_text(CATALOGUE.read_text().replace('"numberOfItems":', '"numberOfItemsBis":', 1))
""", 'HTML hors du périmètre'),
        )
        for code, attendu in substitutions:
            with self.subTest(attendu=attendu, code=code):
                base = self.edition(fichier, original + code)
                self.refuser_publication(attendu, base)

    def test_concurrence_statistique_repart_du_nouvel_export(self):
        self.normaliser_reference()
        self.ajouter_programme_non_approuve(True)
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        editions = []
        def pendant_extraction(endpoint):
            if endpoint == 'indicateurs' and not editions:
                editions.append(self.edition('editorial.txt', 'édition conservée\n'))
                self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        self.evenement = pendant_extraction
        self.requetes.clear()
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn('Main a changé', sortie)
        self.verifier_publication_statistique(editions[0], sortie)
        self.assertEqual(self.requetes, ['programmes', 'indicateurs'] * 2)

    def test_date_statistique_perimee_a_paris(self):
        base = self.normaliser_reference()
        self.ajouter_programme_non_approuve(True)
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        code, sortie = self.lancer(date_preparation=jour_paris() - timedelta(days=1))
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('Date de préparation périmée pour publication en Europe/Paris', sortie)
        self.assertEqual(self.tete(), base)

    def test_api_echec_sans_generation(self):
        del self.donnees['indicateurs']
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('HTTP 503', sortie)
        self.assertNotIn('--- pages.py', sortie)
        self.assertEqual(self.tete(), self.base)

    def test_export_partiel_sans_generation(self):
        self.donnees['programmes']['programmes'].pop()
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertNotIn('--- pages.py', sortie)
        self.assertEqual(self.tete(), self.base)

    def test_echec_generateur_sans_push(self):
        base = self.edition('outils/fiches_formations.py', 'raise SystemExit(13)\n')
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('génération isolée', sortie)
        self.assertEqual(self.tete(), base)

    def test_concurrence_revalidation(self):
        edition = []
        def pendant_extraction(endpoint):
            if endpoint == 'indicateurs' and not edition:
                edition.append(self.edition('editorial.txt', 'édition conservée\n'))
        self.evenement = pendant_extraction
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn('Main a changé', sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), edition[0])
        self.assertEqual(self.requetes, ['programmes', 'indicateurs'] * 2)
        self.assertEqual(git(self.distant, 'show', 'HEAD:editorial.txt'), 'édition conservée')

    def test_concurrence_pendant_push(self):
        edition = self.dossier / 'edition'
        git(self.dossier, 'clone', str(self.distant), str(edition))
        (edition / 'editorial.txt').write_text('édition pendant le push', encoding='utf-8')
        git(edition, 'add', 'editorial.txt')
        version = self.commit(edition, 'édition durant le push')
        hook = self.clone / '.git/hooks/pre-push'
        hook.write_text(f'#!/usr/bin/env bash\nrm -- "$0"\ngit -C "{edition}" push origin main\n',
                        encoding='utf-8')
        hook.chmod(0o700)
        self.donnees['indicateurs']['total']['apprenantsFormes'] += 1
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertIn('Main a changé', sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), version)
        self.assertEqual(self.requetes, ['programmes', 'indicateurs'] * 2)

    def test_export_absent_et_repli_bloque(self):
        base = self.edition('data/qualiof.json', None)
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('export CaliOF absent', sortie)
        self.assertEqual(self.requetes, [])
        self.assertEqual(self.tete(), base)
        (self.clone / 'data/qualiof.json').unlink()
        for script in ('build.py', 'formations.py'):
            resultat = subprocess.run([sys.executable, '-B', f'outils/{script}'], cwd=self.clone,
                                      text=True, capture_output=True)
            self.assertNotEqual(resultat.returncode, 0)
            self.assertIn('Génération bloquée', resultat.stderr)
        self.assertEqual(git(self.clone, 'status', '--porcelain').strip(), 'D data/qualiof.json')

    def test_verification_post_build_bloque_repli(self):
        chemin = 'outils/chiffres.py'
        script = (self.clone / chemin).read_text(encoding='utf-8')
        base = self.edition(chemin, script + """
if __name__ == '__main__':
    catalogue = RACINE / 'formations/index.html'
    catalogue.write_text(catalogue.read_text() + '<article data-a-valider></article>')
""")
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('entrée de repli détectée', sortie)
        self.assertEqual(self.tete(), base)

    def test_presentiel_visible_et_structure(self):
        for chemin, marqueur in (
            ('formations/index.html', 'catalogue'),
            ('formations/formation-ia-conseillers-immobiliers-8h/index.html', 'fiche'),
        ):
            html = git(self.distant, 'show', f'HEAD:{chemin}')
            self.assertIn(f'data-qualiof-modalite="{marqueur}">Présentiel (en agence ou dans nos locaux)', html)
            self.assertIn('Modalité : Présentiel (en agence ou dans nos locaux).', html)
            self.assertNotIn('"hasCourseInstance"', html)
            self.assertNotIn('"location": "Alpes-Maritimes, France"', html)

    def test_changement_distanciel_et_mixte(self):
        editions = (
            ('PROD-0058', 'formation-ia-conseillers-immobiliers-8h', 'DISTANCIEL', 'À distance'),
            ('PROD-0042', 'formation-ia-conseillers-immobiliers-72h', 'MIXTE', 'Modalité mixte'),
        )
        programmes = {p['code']: p for p in self.donnees['programmes']['programmes']}
        for code, _, modalite, libelle in editions:
            programmes[code]['modalite'] = {'code': modalite, 'libelle': libelle}
        retour, sortie = self.lancer()
        self.assertEqual(retour, 0, sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), self.base)
        catalogue = git(self.distant, 'show', 'HEAD:formations/index.html')
        for _, slug, _, libelle in editions:
            fiche = git(self.distant, 'show', f'HEAD:formations/{slug}/index.html')
            self.assertIn(f'data-qualiof-modalite="catalogue">{libelle}', catalogue)
            self.assertIn(f'data-qualiof-modalite="fiche">{libelle}', fiche)
            self.assertIn(f'data-qualiof-modalite="faq">{libelle}', fiche)
            self.assertIn(f'"text": "{libelle}."', fiche)
            self.assertIn(f'Modalité : {libelle}.', catalogue)
            self.assertIn(f'Modalité : {libelle}.', fiche)

    def test_modalite_absente_conserve_la_reference(self):
        del self.donnees['programmes']['programmes'][0]['modalite']
        retour, sortie = self.lancer()
        self.assertNotEqual(retour, 0, sortie)
        self.assertIn('.modalite', sortie)
        self.assertNotIn('--- pages.py', sortie)
        self.assertEqual(self.tete(), self.base)

    def test_modalite_inconnue_conserve_la_reference(self):
        self.donnees['programmes']['programmes'][0]['modalite']['code'] = 'INCONNU'
        retour, sortie = self.lancer()
        self.assertNotEqual(retour, 0, sortie)
        self.assertIn('.modalite', sortie)
        self.assertEqual(self.tete(), self.base)

    def verifier_corruption_modalites(self, cible, avant, apres, erreur):
        chemin = 'outils/chiffres.py'
        script = (self.clone / chemin).read_text(encoding='utf-8')
        base = self.edition(chemin, script + f"""
if __name__ == '__main__':
    chemin = RACINE / {cible!r}
    original = chemin.read_text()
    assert {avant!r} in original
    chemin.write_text(original.replace({avant!r}, {apres!r}, 1))
""")
        retour, sortie = self.lancer()
        self.assertNotEqual(retour, 0, sortie)
        self.assertIn(erreur, sortie)
        self.assertEqual(self.tete(), base)

    def test_catalogue_jsonld_contradictoire(self):
        self.verifier_corruption_modalites(
            'formations/index.html', 'Modalité : Présentiel', 'Modalité : Distanciel', 'nœuds Course',
        )

    def test_reference_itemlist_orpheline_sans_publication(self):
        self.verifier_corruption_modalites(
            'formations/index.html', '"item": {"@id": "https://www.start-academia.fr/formations/#course-PROD-',
            '"item": {"@id": "https://www.start-academia.fr/formations/#course-INCONNU-', 'ItemList ou référence Course',
        )

    def test_fiche_liee_a_un_autre_programme_sans_publication(self):
        self.verifier_corruption_modalites(
            'formations/formation-ia-conseillers-immobiliers-8h/index.html',
            '"mainEntity": {"@id": "https://www.start-academia.fr/formations/#course-PROD-0058"}',
            '"mainEntity": {"@id": "https://www.start-academia.fr/formations/#course-PROD-0042"}',
            'Course ou référence différent du catalogue',
        )

    def test_offre_non_justifiee_sans_publication(self):
        self.verifier_corruption_modalites(
            'formations/formation-ia-conseillers-immobiliers-8h/index.html',
            '"@type": "Course",',
            '"@type": "Course", "offers": {"@type": "Offer", "availability": "https://schema.org/InStock"},',
            'Course ou référence différent du catalogue',
        )

    def test_fiche_visible_contradictoire(self):
        self.verifier_corruption_modalites(
            'formations/formation-ia-conseillers-immobiliers-8h/index.html',
            'data-qualiof-modalite="fiche">Présentiel',
            'data-qualiof-modalite="fiche">Distanciel', 'libellé visible',
        )

    def test_faq_jsonld_contradictoire(self):
        self.verifier_corruption_modalites(
            'formations/formation-ia-conseillers-immobiliers-8h/index.html',
            '"text": "Présentiel (en agence ou dans nos locaux)."',
            '"text": "Possible en visio."', 'réponse sur les modalités absente ou divergente',
        )

    def test_programme_et_modalite_contradictoires(self):
        programme = next(p for p in self.donnees['programmes']['programmes'] if p['code'] == 'PROD-0058')
        programme['programme'] += '\nLa formation se déroule en distanciel.'
        retour, sortie = self.lancer()
        self.assertNotEqual(retour, 0, sortie)
        self.assertIn('mode annoncé dans le texte différent', sortie)
        self.assertEqual(self.tete(), self.base)

    def test_modifications_pedagogiques_visibles_et_persistees(self):
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        p = next(p for p in self.donnees['programmes']['programmes'] if p['code'] == 'PROD-0058')
        modifications = {
            'methodesPedagogiques': 'Exemple <fictif> & exercice.\nRetour.',
            'modalitesEvaluation': 'Nouvelle évaluation fictive.',
            'delaiAcces': 'Nouveau délai fictif.',
        }
        p.update(modifications, profilFormateur=None, supportsPedagogiques=None)
        depart = self.edition(REGISTRE.relative_to(RACINE), registre_fictif(self.donnees))
        code, sortie = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(git(self.distant, 'rev-parse', 'HEAD^'), depart)
        d = json.loads(git(self.distant, 'show', 'HEAD:data/qualiof.json'))
        p = next(p for p in d['programmes'] if p['code'] == 'PROD-0058')
        self.assertEqual({k:p[k] for k in modifications}, modifications)
        for chemin, zone in (
            ('formations/index.html', 'catalogue'),
            ('formations/formation-ia-conseillers-immobiliers-8h/index.html', 'fiche'),
        ):
            page = git(self.distant, 'show', f'HEAD:{chemin}')
            if zone == 'catalogue':
                page = page.split('id="l-ia-au-service-des-conseillers-immobiliers-8h"', 1)[1].split('</article>', 1)[0]
            self.assertIn('Exemple &lt;fictif&gt; &amp; exercice.<br>Retour.', page)
            self.assertIn('Nouvelle évaluation fictive.', page)
            self.assertIn('Nouveau délai fictif.', page)
            self.assertNotIn(f'data-qualiof-pedagogie="{zone}:profilFormateur"', page)
            self.assertNotIn(f'data-qualiof-pedagogie="{zone}:supportsPedagogiques"', page)

    def test_reponse_pedagogique_incomplete_sans_publication(self):
        del self.donnees['programmes']['programmes'][0]['modalitesEvaluation']
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('texte pédagogique requis', sortie)
        self.assertNotIn('--- pages.py', sortie)
        self.assertEqual(self.tete(), self.base)

    def test_restitution_pedagogique_incoherente_sans_publication(self):
        self.verifier_corruption_modalites(
            'formations/formation-ia-conseillers-immobiliers-8h/index.html',
            PEDAGOGIE_FICTIVE['methodesPedagogiques'], 'Texte inventé.',
            'données pédagogiques visibles différentes de QualiOF',
        )

    def test_recodage_sans_confirmation_bloque_la_publication(self):
        programme = next(p for p in self.donnees['programmes']['programmes'] if p['code'] == 'PROD-0058')
        programme['code'] = 'TEST-RECODE'
        code, sortie = self.lancer()
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('retraits autorisés', sortie)
        self.assertIn('PROD-0058', sortie)
        self.assertEqual(self.tete(), self.base)

    def test_fiche_residuelle_bloque_meme_si_retrait_confirme(self):
        programmes = self.donnees['programmes']['programmes']
        programme = next(p for p in programmes if
                         p['indicateurs']['apprenantsFormes'] and
                         (CODE_VERS_SLUG_SITE.get(p['code']) or p['slug']) in FICHES)
        programmes.remove(programme)
        base_approuvee = self.edition(REGISTRE.relative_to(RACINE), registre_fictif(self.donnees))
        code, sortie = self.lancer(confirmations=programme['code'])
        self.assertNotEqual(code, 0, sortie)
        self.assertIn('fiche historique', sortie)
        self.assertEqual(self.tete(), base_approuvee)


if __name__ == '__main__':
    unittest.main(verbosity=2)
