"""Concordance entre le registre, le HTML généré et le moteur du navigateur."""

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from baremes_financement import (
    PUBLIC_AGEFICE, estimer_budget_annuel, lire_registre, plafond_agefice_general, projection_budgets_annuels,
    projection_simulateur,
)
from simulateur_html import simulateur_fifpl, simulateur_financement


RACINE = Path(__file__).resolve().parents[1]
JOUR = date(2026, 12, 3)


class SimulateurFinancement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registre = lire_registre()
        cls.baremes = cls.registre['baremes']
        cls.agefice = next(b for b in cls.baremes if b['id'] == 'agefice-dispositif-general')

    def test_projection_publique_minimale(self):
        campagne, = projection_simulateur(self.baremes)
        self.assertEqual(set(campagne), {'du', 'au', 'paliers'})
        self.assertEqual((campagne['du'], campagne['au']), ('2026-01-01', '2026-12-31'))
        self.assertEqual(campagne['paliers'], self.agefice['regles']['plafonds_annuels_par_cfp'])
        for palier in campagne['paliers']:
            self.assertEqual(set(palier), {'cfp_min', 'cfp_max', 'plafond'})

    def test_projection_reproduite_dans_la_page_generee(self):
        script = re.compile(r'<script type="application/json" id="simu-baremes">([^<]+)</script>')
        page = (RACINE / 'financement-formation-immobilier/index.html').read_text(encoding='utf-8')
        projection = json.loads(script.search(page)[1])
        self.assertEqual(projection, projection_simulateur(self.baremes))
        self.assertIn(simulateur_financement(self.registre), page)
        self.assertNotIn('/data/baremes-financement.json', page)
        self.assertNotIn('/couverture.js', page)
        self.assertIn('data/', (RACINE / '.vercelignore').read_text().splitlines())
        bandeau = page.split('<section class="page-tete page-tete-simulateur">', 1)[1].split('</section>', 1)[0]
        titre = re.search(r'<h1>(.*?)</h1>', bandeau)[1]
        intro = re.search(r'<p class="promesse">(.*?)</p>', bandeau)[1]
        self.assertEqual(titre, 'Financer une formation dans l’immobilier')
        self.assertEqual(
            intro,
            'Vérifiez votre situation, estimez votre budget AGEFICE avec votre attestation CFP '
            'et préparez votre demande auprès du financeur compétent.',
        )

    def test_aucun_bareme_documentaire_ni_exception_projete(self):
        agefice = deepcopy(self.agefice)
        agefice['utilisation'] = 'documentation_uniquement'
        self.assertEqual(projection_simulateur([agefice]), [])
        agefice['utilisation'] = 'estimation_conditionnelle'
        agefice['verification']['statut'] = 'a_confirmer'
        self.assertEqual(projection_simulateur([agefice]), [])
        agefice['verification']['statut'] = 'valide'
        agefice['id'] = 'autre-dispositif-agefice'
        self.assertEqual(projection_simulateur([agefice]), [])

    def test_ambiguite_exclue_pendant_le_chevauchement_seulement(self):
        conflit = deepcopy(self.agefice)
        conflit['utilisation'] = 'documentation_uniquement'
        conflit['periode'] = {'du': '2026-12-01', 'au': '2026-12-15'}
        plages = [(c['du'], c['au']) for c in projection_simulateur([self.agefice, conflit])]
        self.assertEqual(plages, [('2026-01-01', '2026-11-30'), ('2026-12-16', '2026-12-31')])
        self.assertEqual(projection_simulateur([self.agefice, self.agefice]), [])

    @unittest.skipUnless(shutil.which('node'), 'Node.js nécessaire pour vérifier les calculs JavaScript.')
    def test_concordance_des_calculs_du_navigateur_avec_python(self):
        cas = [
            (JOUR, 'oui', cfp, mobilise)
            for cfp, mobilise in [(0, 0), (1, 0), (699, 0), (700, 0), (701, 25000), (700, 300000), (700, 300001),
                                  (700, None), (None, 0), (-1, 0), (700, -1), (700, 1.5)]
        ] + [
            (JOUR, 'inconnu', 700, 0), (JOUR, 'non', 700, 0),
            (date(2026, 1, 1), 'oui', 700, 0), (date(2026, 12, 31), 'oui', 700, 0),
            (date(2027, 1, 1), 'oui', 700, 0),
        ]
        attendu = []
        for jour, fonds, cfp, mobilise in cas:
            plafond = plafond_agefice_general(
                self.baremes, public=PUBLIC_AGEFICE, jour=jour, rattachement_confirme=fonds == 'oui',
                cfp_attestee=cfp,
            )
            resultat = None
            if plafond is not None and type(mobilise) is int and mobilise >= 0:
                resultat = dict(plafond=plafond, mobilise=mobilise, reste=max(0, plafond - mobilise))
            attendu.append(resultat)
        donnees = {
            'campagnes': projection_simulateur(self.baremes),
            'cas': [(j.isoformat(), f, c, m) for j, f, c, m in cas],
        }
        code = """
const fs = require('node:fs');
const { campagneApplicable, estimer } = require('./simulateur.js');
const { campagnes, cas } = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(cas.map(([jour, fonds, cfp, mobilise]) =>
  estimer(campagneApplicable(campagnes, jour), fonds, cfp, mobilise))));
"""
        sortie = subprocess.run(
            ['node', '-e', code], cwd=RACINE, input=json.dumps(donnees), text=True, capture_output=True, check=True,
        )
        self.assertEqual(json.loads(sortie.stdout), attendu)

    @unittest.skipUnless(shutil.which('node'), 'Node.js nécessaire pour vérifier le fuseau et la saisie JavaScript.')
    def test_saisies_en_centimes_et_date_de_paris(self):
        code = """
const assert = require('node:assert/strict');
const { jourParis, lireCentimes } = require('./simulateur.js');
for (const [saisie, centimes] of [['0', 0], ['0,01', 1], ['6,99', 699], ['7', 700],
                                  ['7.01', 701], ['1 250,50', 125050], ['', null]]) {
  assert.equal(lireCentimes(saisie), centimes);
}
for (const invalide of ['-1', '7,001', '1e3', '1 2', 'NaN', '999999999999999999']) {
  assert(Number.isNaN(lireCentimes(invalide)), invalide);
}
assert.equal(jourParis(new Date('2026-12-31T22:59:59Z')), '2026-12-31');
assert.equal(jourParis(new Date('2026-12-31T23:00:00Z')), '2027-01-01');
assert.equal(jourParis(new Date('2026-06-30T22:00:00Z')), '2026-07-01');
"""
        subprocess.run(['node', '-e', code], cwd=RACINE, check=True, capture_output=True, text=True)


class BudgetAnnuelFinancement(unittest.TestCase):
    def setUp(self):
        self.registre = lire_registre()
        self.campagnes = projection_budgets_annuels(self.registre)
        self.entrees = {
            'financeur': 'FIF PL', 'public': 'agents-immobiliers-6831z', 'rattachement_confirme': True,
            'code': '6831Z', 'micro': False, 'mobilise': 20000,
        }

    def estimer(self, *, jour=JOUR, **entrees):
        return estimer_budget_annuel(self.campagnes, jour=jour, **(self.entrees | entrees))

    def test_projection_html_limitee_au_fifpl_6831z(self):
        campagne, = self.campagnes
        self.assertEqual(set(campagne), {'du', 'au', 'financeur', 'public', 'codes', 'plafond', 'paliers_micro'})
        self.assertEqual(campagne['financeur'], 'FIF PL')
        self.assertEqual(campagne['codes'], ['6831Z'])
        self.assertEqual((campagne['du'], campagne['au']), ('2026-07-01', '2026-12-31'))
        self.assertEqual(campagne['plafond'], 90000)
        page = (RACINE / 'financement-formation-immobilier/index.html').read_text(encoding='utf-8')
        projection = re.search(r'<script type="application/json" id="simu-baremes-annuels">([^<]+)</script>', page)
        self.assertEqual(json.loads(projection[1]), self.campagnes)
        self.assertIn(simulateur_fifpl(self.registre), page)
        self.assertNotIn('données QualiOF', projection[1])

    def test_fifpl_paliers_micro_et_intervalles_non_documentes(self):
        for cfp, plafond in ((100, 18000), (2000, 18000), (2100, 54000), (4000, 54000),
                             (4100, 72000), (8000, 72000), (8100, 90000), (10000, 90000)):
            with self.subTest(cfp=cfp):
                self.assertEqual(self.estimer(micro=True, cfp=cfp, mobilise=0)['plafond'], plafond)
        for cfp in (None, -1, 0, 99, 2001, 2099, 4001, 4050, 8001, 8099):
            with self.subTest(cfp=cfp):
                self.assertIsNone(self.estimer(micro=True, cfp=cfp))
        self.assertEqual(self.estimer(), {'plafond': 90000, 'mobilise': 20000, 'reste': 70000})
        for mobilise in (90000, 90001):
            self.assertEqual(self.estimer(mobilise=mobilise)['reste'], 0)

    def test_fifpl_bloque_si_public_rattachement_montant_ou_date_invalide(self):
        for entrees in (
            {'public': 'agents-commerciaux-immobilier-codes-vises', 'code': '4611Z'},
            {'rattachement_confirme': False}, {'code': '4611Z'}, {'code': ''}, {'micro': None},
            {'mobilise': None}, {'mobilise': -1}, {'mobilise': True},
            {'jour': date(2026, 6, 30)}, {'jour': date(2027, 1, 1)},
        ):
            with self.subTest(entrees=entrees):
                self.assertIsNone(self.estimer(**entrees))
        self.assertEqual(self.estimer(jour=date(2026, 7, 1))['reste'], 70000)
        self.assertEqual(self.estimer(jour=date(2026, 12, 31))['reste'], 70000)

    def test_fifpl_total_transversal_deja_mobilise_et_conditions_communes(self):
        # 200 € cœur de métier et 150 € transversaux prélevés sur la même enveloppe.
        resultat = self.estimer(mobilise=35000)
        self.assertEqual(resultat, {'plafond': 90000, 'mobilise': 35000, 'reste': 55000})
        self.assertEqual(self.estimer(micro=True, cfp=2100, mobilise=35000)['reste'], 19000)
        for micro in (True, False):
            self.assertIsNone(self.estimer(micro=micro, cfp=2100, rattachement_confirme=False))
        bloc = simulateur_fifpl(self.registre)
        self.assertIn('aria-describedby="fif-eligibilite"', bloc)
        self.assertIn('installé et en exercice, à jour de vos cotisations', bloc)
        self.assertIn('vous avez acquitté votre CFP', bloc)
        self.assertIn('Ces conditions s’appliquent aussi hors micro-entreprise.', bloc)
        self.assertIn('formations transversales incluses', bloc)

    def test_fifpl_refuse_une_fenetre_ambigue_et_verifie_la_periode_du_prorata(self):
        immobilier = next(b for b in self.registre['baremes'] if b['id'] == 'fifpl-agents-immobiliers')
        self.registre['baremes'].append(deepcopy(immobilier))
        self.assertEqual(projection_budgets_annuels(self.registre), [])
        self.registre['baremes'].pop()
        prorata = self.registre['proratisations']['fifpl-micro-2026']
        prorata['periode']['au'] = '2026-11-30'
        self.campagnes = projection_budgets_annuels(self.registre)
        self.assertIsNone(self.estimer(micro=True, cfp=100))
        self.assertEqual(self.estimer()['reste'], 70000)
        self.assertEqual(self.estimer(jour=date(2026, 11, 30), micro=True, cfp=100, mobilise=0)['reste'], 18000)

    @unittest.skipUnless(shutil.which('node'), 'Node.js nécessaire pour vérifier les calculs JavaScript.')
    def test_moteurs_en_attente_et_concordance_python_javascript(self):
        fiches = {b['id']: b for b in self.registre['baremes']}
        commercial = fiches['fifpl-agents-commerciaux-immobilier']
        opco = fiches['opco-ep-entreprises-immobilier']
        cas_commercial = self.entrees | {
            'public': commercial['public']['id'], 'code': '4611Z', 'micro': True, 'cfp': 2100,
        }
        cas_opco = self.entrees | {'financeur': 'OPCO EP', 'public': opco['public']['id']}
        self.assertIsNone(self.estimer(**cas_commercial))
        self.assertIsNone(self.estimer(**(cas_opco | {'effectif': 50})))
        for fiche in (commercial, opco):
            fiche['estimation_annuelle']['statut'] = 'valide'
        self.assertEqual(projection_budgets_annuels(self.registre), self.campagnes)
        # Données de test uniquement : la date ne figure pas dans le registre de référence.
        for fiche in (commercial, opco):
            fiche['periode']['du'] = '2026-07-01'
        campagnes_fictives = projection_budgets_annuels(self.registre)
        self.campagnes = campagnes_fictives
        self.assertEqual(self.estimer(**cas_commercial)['plafond'], 63000)
        for sal, attendu in ((0, None), (1, 250000), (10, 250000), (11, 450000),
                             (49, 450000), (50, 450000), (51, None)):
            r = self.estimer(**(cas_opco | {'effectif': sal}))
            self.assertEqual(r['plafond'] if r else None, attendu)

        cas = [
            self.entrees | {'micro': True, 'cfp': cfp} for cfp in
            (None, -1, 0, 99, 100, 2000, 2001, 2099, 2100, 4000, 4001, 4050, 4100, 8000, 8001, 8099, 8100)
        ] + [
            self.entrees | {'mobilise': somme} for somme in (None, -1, 0, 90000, 91000, 2**53)
        ] + [self.entrees | {'code': '4611Z'}, self.entrees | {'micro': None},
             self.entrees | {'rattachement_confirme': False}, cas_commercial,
             *(cas_opco | {'effectif': e} for e in (0, 1, 10, 11, 49, 50, 51, 50.1))]
        series = [
            (campagnes, jour.isoformat(), entrees, estimer_budget_annuel(campagnes, jour=jour, **entrees))
            for campagnes in (projection_budgets_annuels(lire_registre()), campagnes_fictives)
            for jour in (date(2026, 6, 30), date(2026, 7, 1), JOUR, date(2026, 12, 31), date(2027, 1, 1))
            for entrees in cas
        ]
        code = """
const fs = require('node:fs');
const assert = require('node:assert/strict');
const { estimerBudgetAnnuel } = require('./simulateur.js');
for (const [campagnes, jour, {public: publicId, rattachement_confirme: rattachement, ...entrees}, attendu]
  of JSON.parse(fs.readFileSync(0, 'utf8'))) {
  assert.deepEqual(estimerBudgetAnnuel(campagnes, jour, {...entrees, publicId, rattachement}), attendu);
}
"""
        subprocess.run(
            ['node', '-e', code], cwd=RACINE, input=json.dumps(series), text=True, capture_output=True, check=True,
        )
