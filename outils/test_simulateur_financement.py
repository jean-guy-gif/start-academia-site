"""Concordance entre le registre, le HTML généré et le moteur du navigateur."""

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from baremes_financement import PUBLIC_AGEFICE, lire_registre, plafond_agefice_general, projection_simulateur
from simulateur_html import simulateur_financement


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
