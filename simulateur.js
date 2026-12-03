// Estimations annuelles à partir des projections du registre.
(() => {
  'use strict';

  const dateParis = new Intl.DateTimeFormat('fr-FR', {
    timeZone: 'Europe/Paris', year: 'numeric', month: '2-digit', day: '2-digit'
  });

  function jourParis(date) {
    const parties = Object.fromEntries(dateParis.formatToParts(date).map(({ type, value }) => [type, value]));
    return [parties.year.padStart(4, '0'), parties.month, parties.day].join('-');
  }

  function campagneApplicable(campagnes, jour) {
    const candidates = campagnes.filter(campagne => campagne.du <= jour && jour <= campagne.au);
    return candidates.length === 1 ? candidates[0] : null;
  }

  function lireCentimes(texte) {
    const valeur = texte.trim();
    if (!valeur) return null;
    if (!/^(?:\d+|\d{1,3}(?:[ \u00a0\u202f]\d{3})+)(?:[,.]\d{1,2})?$/.test(valeur)) return NaN;
    const [entier, fraction = ''] = valeur.replace(/[ \u00a0\u202f]/g, '').split(/[,.]/);
    const centimes = Number(entier + fraction.padEnd(2, '0'));
    return Number.isSafeInteger(centimes) ? centimes : NaN;
  }

  function estimer(campagne, rattachement, cfp, mobilise) {
    if (!campagne || rattachement !== 'oui'
        || ![cfp, mobilise].every(montant => Number.isSafeInteger(montant) && montant >= 0)) return null;
    const paliers = campagne.paliers.filter(({ cfp_min, cfp_max }) => cfp >= cfp_min && (cfp_max === null || cfp <= cfp_max));
    if (paliers.length !== 1) return null;
    const plafond = paliers[0].plafond;
    return { plafond, mobilise, reste: Math.max(0, plafond - mobilise) };
  }

  function campagneAnnuelle(campagnes, jour, financeur, publicId) {
    return campagneApplicable(campagnes.filter(c => c.financeur === financeur && c.public === publicId), jour);
  }

  function palierAnnuel(paliers, axe, valeur) {
    if (!Number.isSafeInteger(valeur) || valeur < 0) return null;
    const choix = paliers.filter(ligne => valeur >= ligne[axe + '_min']
      && (ligne[axe + '_max'] === null || valeur <= ligne[axe + '_max']));
    return choix.length === 1 ? choix[0] : null;
  }

  function estimerBudgetAnnuel(campagnes, jour, { financeur, publicId, rattachement, code, micro, cfp, mobilise, effectif }) {
    if (rattachement !== true || !Number.isSafeInteger(mobilise) || mobilise < 0) return null;
    const campagne = campagneAnnuelle(campagnes, jour, financeur, publicId);
    if (!campagne) return null;
    let plafond;
    if (financeur === 'FIF PL') {
      if (typeof micro !== 'boolean' || !campagne.codes?.includes(code)) return null;
      plafond = campagne.plafond;
      if (micro) {
        const tranche = palierAnnuel(campagne.paliers_micro, 'cfp', cfp);
        if (!tranche) return null;
        plafond = plafond * tranche.pourcentage / 100;
      }
    } else if (financeur === 'OPCO EP') {
      plafond = palierAnnuel(campagne.paliers_effectif, 'salaries', effectif)?.plafond_annuel_ht;
    }
    if (!Number.isSafeInteger(plafond) || plafond < 0) return null;
    return { plafond, mobilise, reste: Math.max(0, plafond - mobilise) };
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { jourParis, campagneApplicable, lireCentimes, estimer, estimerBudgetAnnuel };
    return;
  }

  const racine = document.getElementById('simulateur');
  if (!racine) return;

  const $ = id => document.getElementById(id);
  const cfp = $('simu-cfp');
  const mobilise = $('simu-age-montant');
  const copier = $('age-copier');
  const onglets = ['age', 'opco'];
  const eurosEntiers = new Intl.NumberFormat('fr-FR', {
    style: 'currency', currency: 'EUR', minimumFractionDigits: 0
  });
  const eurosDecimaux = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });
  const euro = centimes => (centimes % 100 ? eurosDecimaux : eurosEntiers).format(centimes / 100);
  const dateCourte = iso => iso.split('-').reverse().join('/');

  const campagnes = JSON.parse($('simu-baremes').textContent);
  const duree = new URLSearchParams(location.search).get('heures') ?? '';
  if (/^[1-9]\d{0,2}$/.test(duree)) {
    $('simu-duree').textContent = `Durée envisagée : ${duree} h. Indiquez-la lors de votre appel découverte.`;
    $('simu-duree').hidden = false;
  }
  let jourPrecedent;
  let campagnePrecedente;

  function texte(element, valeur) {
    if (element.textContent !== valeur) element.textContent = valeur;
  }

  function montantSaisi(champ) {
    const valeur = lireCentimes(champ.value);
    const invalide = Number.isNaN(valeur);
    champ.setAttribute('aria-invalid', String(invalide));
    $(champ.id + '-erreur').hidden = !invalide;
    return valeur;
  }

  function afficher(estimation, message) {
    for (const [id, valeur] of Object.entries({
      'age-reste': estimation?.reste, 'age-plafond': estimation?.plafond, 'age-deja': estimation?.mobilise
    })) {
      texte($(id), valeur === undefined ? '—' : euro(valeur));
    }
    texte($('age-message'), message);
    copier.disabled = !estimation?.plafond;
    texte(copier, 'Copier mon estimation');
  }

  function actualiser() {
    const jour = jourParis(new Date());
    const campagne = campagneApplicable(campagnes, jour);
    if (jourPrecedent && campagnePrecedente !== campagne) {
      // La CFP et les dépenses de la campagne précédente ne s'appliquent pas à la suivante.
      racine.querySelector('input[name="simu-faf"][value="inconnu"]').checked = true;
      cfp.value = '';
      mobilise.value = '';
    }
    jourPrecedent = jour;
    campagnePrecedente = campagne;
    texte($('simu-campagne'), campagne
      ? `Période de calcul du ${dateCourte(campagne.du)} au ${dateCourte(campagne.au)} (heure de Paris).`
      : 'Aucun barème AGEFICE validé pour le calcul à cette date (heure de Paris).');
    $('simu-saisie').disabled = !campagne;
    const fonds = racine.querySelector('input[name="simu-faf"]:checked').value;
    $('simu-montants').hidden = !campagne || fonds !== 'oui';

    if (!campagne) return afficher(null, 'Consultez les critères officiels ou demandez une étude personnalisée.');
    if (fonds === 'inconnu') return afficher(null, 'Vérifiez votre situation et le fonds indiqué sur votre attestation CFP.');
    if (fonds === 'non') return afficher(null, 'Ce calcul est réservé aux indépendants rattachés à l’AGEFICE. Consultez le fonds indiqué sur votre attestation.');

    const cfpAttestee = montantSaisi(cfp);
    const deja = montantSaisi(mobilise);
    const estimation = estimer(campagne, fonds, cfpAttestee, deja);
    if (!estimation) return afficher(null, 'Renseignez la CFP attestée et le budget déjà mobilisé avec des montants valides.');
    let message = 'Budget théorique, sous réserve des critères et de l’accord de l’AGEFICE.';
    if (deja > estimation.plafond) {
      message = 'Le budget saisi dépasse le plafond annuel. Vérifiez la campagne et vos montants.';
    } else if (estimation.plafond === 0) {
      message = 'Une CFP nulle ne donne aucune enveloppe au titre du dispositif général AGEFICE.';
    }
    afficher(estimation, message);
    return { ...estimation, campagne, jour };
  }

  function activer(actif, focus = false) {
    for (const nom of onglets) {
      const selectionne = nom === actif;
      $(nom + '-panneau').hidden = !selectionne;
      $(nom + '-onglet').setAttribute('aria-selected', String(selectionne));
      $(nom + '-onglet').tabIndex = selectionne ? 0 : -1;
    }
    if (focus) $(actif + '-onglet').focus();
  }

  const liste = racine.querySelector('[role="tablist"]');
  for (const nom of onglets) {
    $(nom + '-panneau').setAttribute('role', 'tabpanel');
    $(nom + '-panneau').setAttribute('aria-labelledby', nom + '-onglet');
    $(nom + '-panneau').tabIndex = 0;
    $(nom + '-onglet').addEventListener('click', () => activer(nom));
  }
  liste.addEventListener('keydown', evenement => {
    const touches = ['ArrowLeft', 'ArrowRight', 'Home', 'End'];
    if (!touches.includes(evenement.key)) return;
    evenement.preventDefault();
    let cible = $('age-onglet').getAttribute('aria-selected') === 'true' ? 'opco' : 'age';
    if (evenement.key === 'Home') cible = 'age';
    if (evenement.key === 'End') cible = 'opco';
    activer(cible, true);
  });
  activer('age');
  liste.hidden = false;

  $('simu-saisie').addEventListener('input', actualiser);
  copier.addEventListener('click', async () => {
    // Relire la campagne à l'instant de la copie, même si le rafraîchissement est en attente.
    const resultat = actualiser();
    if (!resultat?.plafond) return;
    const { plafond, mobilise: deja, reste, campagne, jour } = resultat;
    const resume = [
      `Start Academia — estimation AGEFICE du ${dateCourte(campagne.du)} au ${dateCourte(campagne.au)}`,
      `Plafond annuel théorique : ${euro(plafond)}`,
      `Budget déjà mobilisé : ${euro(deja)}`,
      `Budget potentiellement restant : ${euro(reste)}`,
      'Sous réserve des critères et de l’accord du financeur.'
    ].join('\n');
    try {
      await navigator.clipboard.writeText(resume);
      if (jourParis(new Date()) === jour && !copier.disabled) texte(copier, 'Estimation copiée');
    } catch {
      if (!copier.disabled) texte(copier, 'Copie indisponible');
    }
  });

  const campagnesAnnuelles = JSON.parse($('simu-baremes-annuels').textContent);
  const fifPublic = $('fif-public');
  const fifRattachement = $('fif-rattachement');
  const fifCode = $('fif-code');
  const fifStatut = $('fif-statut');
  const fifCfp = $('fif-cfp');
  const fifMobilise = $('fif-mobilise');
  let fifCampagnePrecedente;

  function effacerSaisieFif() {
    for (const champ of [fifRattachement, fifCode, fifStatut, fifCfp, fifMobilise]) champ.value = '';
  }

  function actualiserFif() {
    const jour = jourParis(new Date());
    const financeur = 'FIF PL';
    const publicId = fifPublic.value;
    const campagne = campagneAnnuelle(campagnesAnnuelles, jour, financeur, publicId);
    if (campagne !== fifCampagnePrecedente) effacerSaisieFif();
    fifCampagnePrecedente = campagne;
    $('fif-conditions').hidden = !campagne;
    const micro = fifStatut.value === 'micro';
    $('fif-micro').hidden = !micro;
    texte($('fif-campagne'), campagne
      ? `Période de calcul du ${dateCourte(campagne.du)} au ${dateCourte(campagne.au)} (heure de Paris).`
      : 'Aucun barème FIF PL validé pour le calcul avec cette fiche à cette date (heure de Paris).');

    const rattachement = fifRattachement.value === 'oui';
    const code = fifCode.value.trim().toUpperCase();
    const cfp = micro ? montantSaisi(fifCfp) : null;
    const mobilise = montantSaisi(fifMobilise);
    const estimation = estimerBudgetAnnuel(campagnesAnnuelles, jour, {
      financeur, publicId, rattachement, code, micro: fifStatut.value ? micro : null, cfp, mobilise
    });
    for (const [id, valeur] of Object.entries({
      'fif-reste': estimation?.reste, 'fif-plafond': estimation?.plafond, 'fif-deja': estimation?.mobilise
    })) {
      texte($(id), valeur === undefined ? '—' : euro(valeur));
    }

    let message = 'Confirmez votre rattachement, votre code d’activité, votre statut et les montants requis.';
    if (!publicId) message = 'Sélectionnez votre fiche professionnelle.';
    else if (!campagne) message = 'Consultez les critères officiels ou demandez une étude personnalisée.';
    else if (estimation) {
      message = mobilise > estimation.plafond
        ? 'Le budget saisi dépasse le plafond annuel. Vérifiez la campagne et vos montants.'
        : 'Budget théorique de la campagne, sous réserve des critères et de l’accord du FIF PL.';
    } else if (rattachement && campagne.codes?.includes(code) && micro && Number.isSafeInteger(cfp)
               && !palierAnnuel(campagne.paliers_micro, 'cfp', cfp)) {
      message = 'Cette CFP ne correspond à aucun intervalle de calcul validé. Consultez le FIF PL.';
    }
    texte($('fif-message'), message);
  }

  $('fif-saisie').disabled = false;
  $('fif-saisie').addEventListener('input', actualiserFif);

  // Renouvellement d'une page ouverte, reprise d'un onglet masqué ou mis en cache par le navigateur.
  function verifierDate() {
    if (jourParis(new Date()) !== jourPrecedent) {
      actualiser();
      actualiserFif();
    }
  }
  window.setInterval(verifierDate, 1000);
  window.addEventListener('pageshow', verifierDate);
  window.addEventListener('focus', verifierDate);
  document.addEventListener('visibilitychange', verifierDate);
  actualiser();
  actualiserFif();
})();
