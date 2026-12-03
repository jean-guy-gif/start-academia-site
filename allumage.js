// Accueil, les 8 étapes de la vente : « on ne réinvente pas la roue, on la fait tourner plus vite ».
// Sans IA, la roue tourne déjà : le métier se fait, à la main et à son rythme.
// Le curseur « Sans IA / Avec l'IA » équipe les étapes une à une : la carte se retourne (outils, process,
// résultat), le quartier de roue s'allume et la roue accélère. La vitesse est une image, aucun chiffre n'en découle.
// À la première arrivée sur le bloc, les étapes s'équipent une à une pour montrer le geste.
// Sans script, les huit étapes restent affichées en entier (texte « sans IA » puis « avec l'IA »).
(() => {
  const bloc = document.querySelector('.allumage');
  if (!bloc) return;
  const curseur = bloc.querySelector('#al-curseur');
  const commande = bloc.querySelector('.al-commande');
  const etapes = [...bloc.querySelectorAll('.al-etape')];
  if (!curseur || !commande || !etapes.length) return;
  const total = etapes.length;
  const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const nEtapes = bloc.querySelector('#al-n'), nOutils = bloc.querySelector('#al-o'), motOutils = bloc.querySelector('#al-o-mot');
  const phrase = bloc.querySelector('#al-phrase');
  const phraseFin = phrase ? phrase.textContent : '';
  const quartiers = [...bloc.querySelectorAll('.rr-seg')];
  const etat = bloc.querySelector('.rr-etat'), sous = bloc.querySelector('.rr-sous');
  const tournants = [bloc.querySelector('.rr-tourne'), bloc.querySelector('.al-mini')].filter(Boolean);
  // Outils distincts cumulés jusqu'à chaque étape (les process ne sont pas comptés comme des outils).
  const cumul = [0];
  const vus = new Set();
  etapes.forEach((e, i) => {
    e.style.setProperty('--i', String(i));
    e.querySelectorAll('.al-outils li:not(.process)').forEach((li) => vus.add(li.textContent.trim()));
    cumul.push(vus.size);
  });
  let cran = -1, minuterie = 0, touche = false;

  const poser = (n) => {
    n = Math.max(0, Math.min(total, Math.round(n)));
    if (n === cran) return;
    cran = n;
    curseur.value = String(n);
    bloc.style.setProperty('--ia', (n / total).toFixed(3));
    bloc.dataset.cran = String(n);
    etapes.forEach((e, i) => {
      const on = i < n;
      e.classList.toggle('allumee', on);
      const sans = e.querySelector('.al-face-sans'), avec = e.querySelector('.al-face-avec');
      if (sans) sans.inert = on;
      if (avec) avec.inert = !on;
    });
    quartiers.forEach((q, i) => q.classList.toggle('rr-or', i < n));
    if (etat) etat.textContent = n === 0 ? 'à la main' : n === total ? 'avec l’IA' : n + ' / ' + total;
    if (sous) sous.textContent = n === 0 || n === total ? total + ' étapes' : n > 1 ? 'accélérées' : 'accélérée';
    if (nEtapes) nEtapes.textContent = String(n);
    if (nOutils) nOutils.textContent = String(cumul[n]);
    if (motOutils) motOutils.textContent = cumul[n] > 1 ? 'outils en main' : 'outil en main';
    curseur.setAttribute('aria-valuetext', n === 0 ? 'Sans IA : les ' + total + ' étapes se font à la main' : n === total ? 'Les ' + total + ' étapes accélérées avec l’IA' : n + (n > 1 ? ' étapes accélérées' : ' étape accélérée') + ' sur ' + total);
    if (phrase) phrase.textContent = n === 0 ? 'Sans IA, la roue tourne déjà : le métier se fait, à la main et à son rythme.'
      : n === total ? phraseFin
      : n + (n > 1 ? ' étapes accélérées' : ' étape accélérée') + ' sur ' + total + ' : la roue prend de la vitesse.';
  };

  // La roue : elle tourne toujours, sa vitesse suit le nombre d'étapes équipées (avec un peu d'inertie).
  let angle = 0, vitesse = 20, avant = 0, boucle = 0, visible = false;
  const tourner = (t) => {
    const dt = Math.min(.05, (t - avant) / 1000 || 0);
    avant = t;
    const cible = 20 + Math.max(0, cran) / total * 150;   // degrés par seconde : un tour en 18 s, puis jusqu'à un tour en 2 s
    vitesse += (cible - vitesse) * Math.min(1, dt * 1.8);
    angle = (angle + vitesse * dt) % 360;
    tournants.forEach((el) => { el.style.transform = 'rotate(' + angle.toFixed(2) + 'deg)'; });
    boucle = visible ? requestAnimationFrame(tourner) : 0;
  };
  const lancer = () => { if (!boucle && visible && !calme && tournants.length) { avant = performance.now(); boucle = requestAnimationFrame(tourner); } };

  const arreter = () => { clearInterval(minuterie); minuterie = 0; };
  // Va jusqu'à un cran en équipant (ou en déséquipant) les étapes une à une.
  const aller = (cible, pas) => {
    arreter();
    if (calme) { poser(cible); return; }
    minuterie = setInterval(() => {
      if (cran === cible) { arreter(); return; }
      poser(cran + (cible > cran ? 1 : -1));
    }, pas);
  };
  const suivre = (source) => { if (window.va) window.va('event', { name: 'allumage', data: { cran: cran, source: source } }); };

  curseur.addEventListener('input', () => { touche = true; arreter(); bloc.classList.add('al-touche'); poser(+curseur.value); });
  curseur.addEventListener('change', () => suivre('curseur'));
  bloc.querySelectorAll('.al-bouton').forEach((b) => b.addEventListener('click', () => {
    touche = true; bloc.classList.add('al-touche');
    aller(+b.dataset.vers, 90);
    setTimeout(() => suivre('bouton'), 900);
  }));
  // Une carte « sans IA » que l'on touche s'équipe, avec toutes celles qui la précèdent.
  etapes.forEach((e, i) => e.addEventListener('click', (ev) => {
    if (ev.target.closest('a') || e.classList.contains('allumee')) return;
    touche = true; bloc.classList.add('al-touche');
    aller(i + 1, 90);
    setTimeout(() => suivre('carte'), 900);
  }));

  bloc.classList.add('al-js');
  commande.hidden = false;
  if (calme || !('IntersectionObserver' in window)) { poser(total); return; }
  poser(0);
  new IntersectionObserver((entrees) => entrees.forEach((en) => { visible = en.isIntersecting; lancer(); })).observe(bloc);
  // Démonstration : on laisse voir la roue tourner « à la main », puis les étapes s'équipent une à une.
  const obs = new IntersectionObserver((entrees) => entrees.forEach((en) => {
    if (!en.isIntersecting) return;
    obs.disconnect();
    if (!touche) setTimeout(() => { if (!touche) aller(total, 420); }, 1500);
  }), { threshold: 0, rootMargin: '0px 0px -28% 0px' });
  obs.observe(bloc.querySelector('.al-etapes'));
})();
