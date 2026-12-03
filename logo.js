// Le site au fil des saisons : selon la date de Paris, une classe « s-… » sur <html> choisit le décor du moment
// (frise fine en haut de toutes les pages, accessoire sur le logo, chute légère et mot de saison sur l'accueil).
// Chaque décor a sa petite feuille dans saisons/ (générée par outils/saisons.py) ; seule celle du moment est chargée.
// Tout est automatique, année après année.
//   Interrupteur général : passer ACTIF à false éteint tous les décors.
//   Aperçu d'un décor quelle que soit la date : ajouter ?saison=halloween à l'adresse (gardé le temps de la visite),
//   ?saison=aucune pour voir le site nu, ?saison=auto pour revenir à la date du jour.
(() => {
  const ACTIF = true;
  const DECORS = ['nouvel-an', 'hiver', 'saint-valentin', 'printemps', 'poisson-avril', 'paques', 'muguet', 'beaux-jours',
    'musique', 'ete', 'fete-nationale', 'rentree', 'automne', 'halloween', 'noel'];
  // Dimanche de Pâques (calcul de Meeus), en nombre de jours depuis le 1er janvier 1970.
  const paques = (an) => {
    const a = an % 19, b = Math.floor(an / 100), c = an % 100, d = Math.floor(b / 4), e = b % 4;
    const f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
    const mois = Math.floor((h + l - 7 * m + 114) / 31), jour = (h + l - 7 * m + 114) % 31 + 1;
    return Date.UTC(an, mois - 1, jour) / 864e5;
  };
  // Les événements passent avant les saisons. Les bornes sont incluses.
  const decorDu = (an, mois, jour) => {
    const n = mois * 100 + jour, entre = (debut, fin) => n >= debut && n <= fin;
    const ecartPaques = Date.UTC(an, mois - 1, jour) / 864e5 - paques(an);
    if (n === 401) return 'poisson-avril';
    if (ecartPaques >= -7 && ecartPaques <= 1) return 'paques';          // de la semaine qui précède au lundi de Pâques
    if (n === 501) return 'muguet';
    if (entre(713, 714)) return 'fete-nationale';
    if (entre(208, 214)) return 'saint-valentin';
    if (entre(615, 621)) return 'musique';
    if (entre(1015, 1031) || entre(1101, 1102)) return 'halloween';
    if (entre(1201, 1225)) return 'noel';
    if (entre(1226, 1231) || entre(101, 106)) return 'nouvel-an';
    if (entre(107, 229)) return 'hiver';
    if (entre(301, 430)) return 'printemps';
    if (entre(502, 614)) return 'beaux-jours';
    if (entre(622, 825)) return 'ete';
    if (entre(826, 930)) return 'rentree';
    return 'automne';                                                    // du 1er au 14 octobre, puis du 3 au 30 novembre
  };
  try {
    let force = new URLSearchParams(location.search).get('saison');
    try {
      if (force === 'auto') { sessionStorage.removeItem('sa-saison'); force = null; }
      else if (force === 'aucune' || DECORS.includes(force)) sessionStorage.setItem('sa-saison', force);
      else force = sessionStorage.getItem('sa-saison');
    } catch (e) { /* stockage indisponible : l'aperçu ne vaut que pour cette page */ }
    const parts = new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', year: 'numeric', month: 'numeric', day: 'numeric' }).formatToParts(new Date());
    const lire = (type) => +parts.find((x) => x.type === type).value;
    let decor = ACTIF ? decorDu(lire('year'), lire('month'), lire('day')) : '';
    if (force === 'aucune') decor = '';
    else if (DECORS.includes(force)) decor = force;
    if (!decor) return;
    const racine = document.documentElement;
    racine.classList.add('saison', 's-' + decor);
    if (decor === 'noel') { racine.classList.add('noel'); return; }   // Noël : règles déjà dans styles.css
    const feuille = document.createElement('link');
    feuille.rel = 'stylesheet';
    feuille.href = '/saisons/' + decor + '.css';
    document.head.appendChild(feuille);
  } catch (e) { /* sans la date de Paris, pas de décor */ }
})();

// Logo animé de l'en-tête : le « A » tourne quand on fait défiler et revient toujours face à l'écran à l'arrêt,
// et le triangle orange (l'IA) s'échappe quand on fait défiler vite ou qu'on survole le logo.
(() => {
  const logo = document.querySelector('.entete .logo-anime');
  if (!logo || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const lien = logo.closest('a');
  logo.classList.add('arrive');
  logo.addEventListener('animationend', (e) => { if (e.target.classList.contains('la-t')) logo.classList.remove('arrive'); });
  let tour = 0, cibleTour = 0, ecart = 0, survol = 0, avant = scrollY, arret = 0, boucle = 0;
  const pas = () => {
    const dy = scrollY - avant; avant = scrollY;
    const vitesse = Math.abs(dy);
    cibleTour += dy * .5;                                   // il tourne dans le sens du défilement
    arret = vitesse ? 0 : arret + 1;
    if (arret > 10) {                                       // à l'arrêt : il finit son tour et se remet de face
      const sens = Math.sign(cibleTour - tour) || 1;
      cibleTour = (sens > 0 ? Math.ceil : Math.floor)(cibleTour / 360) * 360;
    }
    const cibleEcart = Math.max(survol, Math.min(1, vitesse / 40));
    tour += (cibleTour - tour) * .12;
    ecart += (cibleEcart - ecart) * (cibleEcart > ecart ? .3 : .08);
    logo.style.setProperty('--tour', tour.toFixed(1) + 'deg');
    logo.style.setProperty('--tx', (ecart * 5).toFixed(2) + 'px');
    logo.style.setProperty('--ty', (-ecart * 4).toFixed(2) + 'px');
    logo.style.setProperty('--tr', (ecart * 22).toFixed(1) + 'deg');
    logo.style.setProperty('--lueur', (ecart * 6).toFixed(1) + 'px');
    const calme = arret > 10 && cibleTour % 360 === 0 && Math.abs(cibleTour - tour) < .1 && Math.abs(cibleEcart - ecart) < .005 && vitesse === 0;
    boucle = calme ? 0 : requestAnimationFrame(pas);
  };
  const relance = () => { if (!boucle) boucle = requestAnimationFrame(pas); };
  addEventListener('scroll', relance, { passive: true });
  if (lien) {
    lien.addEventListener('pointerenter', () => { survol = 1; relance(); });
    lien.addEventListener('pointerleave', () => { survol = 0; relance(); });
  }
  relance();
})();
