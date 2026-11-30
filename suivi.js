// Mesure d’audience : les deux prestataires restent inactifs jusqu’à l’accord.
(() => {
  const ID_GA4 = 'G-8MP20BDX7Y';
  const production = location.origin === 'https://www.start-academia.fr';
  const cle = 'sa-consentement-audience';
  const duree = 180 * 24 * 60 * 60 * 1000;
  const panneau = document.querySelector('.consentement');
  const ouvrir = document.querySelector('[data-ouvrir-consentement]');
  if (!panneau || !ouvrir) return;

  const canonical = document.querySelector('link[rel="canonical"]');
  const urlCanonique = canonical ? new URL(canonical.href) : null;
  const page = urlCanonique?.origin === location.origin ? urlCanonique.pathname : '/404.html';
  const pageURL = location.origin + page;
  const referent = document.referrer ? new URL(document.referrer) : null;
  const depuisBrevo = referent?.hostname === 'meet.brevo.com';
  const contexte = {
    page_location: pageURL,
    page_referrer: referent?.origin || '',
    ignore_referrer: depuisBrevo
  };
  // Les origines de campagne sont limitées à des libellés, jamais aux valeurs libres de l’URL.
  const parametres = new URLSearchParams(location.search);
  const source = parametres.get('utm_source')?.toLowerCase();
  const medium = parametres.get('utm_medium')?.toLowerCase();
  if (['google', 'bing', 'linkedin', 'facebook', 'instagram', 'brevo', 'newsletter'].includes(source) &&
      ['organic', 'social', 'email', 'referral', 'cpc', 'paid_social'].includes(medium)) {
    contexte.campaign_source = source;
    contexte.campaign_medium = medium;
  }
  let choix;
  let planifie = false;
  let demarre = false;
  let ouvertureManuelle = false;
  const enAttente = [];

  const lire = () => {
    try {
      const sauvegarde = JSON.parse(localStorage.getItem(cle));
      if (sauvegarde?.expiration > Date.now() && ['accepte', 'refuse'].includes(sauvegarde.choix)) return sauvegarde.choix;
    } catch {}
  };

  const autorise = () => production && choix === 'accepte';

  function envoyer(nom, donnees) {
    if (!autorise()) return;
    if (!demarre) {
      enAttente.push([nom, donnees]);
      return;
    }
    window.gtag('event', nom, { ...contexte, send_to: ID_GA4, ...donnees });
  }

  function script(src) {
    const balise = document.createElement('script');
    balise.async = true;
    balise.src = src;
    document.head.append(balise);
  }

  function demarrer() {
    planifie = false;
    if (!autorise() || demarre) return;
    demarre = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('consent', 'default', {
      analytics_storage: 'granted',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied'
    });
    window.gtag('set', 'ads_data_redaction', true);
    window.gtag('js', new Date());
    window.gtag('config', ID_GA4, {
      ...contexte,
      send_page_view: false,
      cookie_expires: duree / 1000,
      cookie_update: false,
      allow_google_signals: false,
      allow_ad_personalization_signals: false
    });
    envoyer('page_view');
    const navigation = performance.getEntriesByType('navigation')[0];
    if (page === '/merci-rendez-vous/' && depuisBrevo && navigation?.type === 'navigate') envoyer('brevo_return');
    for (const [nom, donnees] of enAttente.splice(0)) envoyer(nom, donnees);
    script('https://www.googletagmanager.com/gtag/js?id=' + ID_GA4);

    window.va = window.va || function (type) {
      if (type === 'beforeSend' || autorise()) (window.vaq = window.vaq || []).push(arguments);
    };
    window.va('beforeSend', evenement => autorise() && !referent?.search && !referent?.hash ? { ...evenement, url: pageURL } : null);
    script('/_vercel/insights/script.js');
  }

  function retirerCookiesGA() {
    for (const nom of ['_ga', '_ga_' + ID_GA4.slice(2)]) {
      const expiration = nom + '=; Max-Age=0; Path=/; Secure; SameSite=Lax';
      document.cookie = expiration;
      document.cookie = expiration + '; Domain=start-academia.fr';
      document.cookie = expiration + '; Domain=www.start-academia.fr';
    }
  }

  function appliquer(nouveauChoix) {
    const precedent = choix;
    choix = nouveauChoix;
    panneau.hidden = Boolean(choix);
    if (!production) return;
    window['ga-disable-' + ID_GA4] = !autorise();
    if (!autorise()) {
      enAttente.length = 0;
      if (window.vaq) window.vaq = window.vaq.filter(entree => entree[0] === 'beforeSend');
      if (choix === 'refuse' || precedent === 'accepte') retirerCookiesGA();
      return;
    }
    if (planifie || demarre) return;
    planifie = true;
    const apresChargement = () => {
      if ('requestIdleCallback' in window) window.requestIdleCallback(demarrer, { timeout: 1500 });
      else setTimeout(demarrer, 0);
    };
    if (document.readyState === 'complete') apresChargement();
    else window.addEventListener('load', apresChargement, { once: true });
  }

  ouvrir.hidden = false;
  ouvrir.addEventListener('click', () => {
    ouvertureManuelle = true;
    panneau.hidden = false;
    panneau.querySelector('[data-consentement]').focus();
  });
  panneau.addEventListener('keydown', evenement => {
    if (evenement.key === 'Escape' && ouvertureManuelle) {
      ouvertureManuelle = false;
      panneau.hidden = Boolean(choix);
      ouvrir.focus();
    }
  });
  for (const bouton of panneau.querySelectorAll('[data-consentement]')) {
    bouton.addEventListener('click', () => {
      const valeur = bouton.dataset.consentement;
      try { localStorage.setItem(cle, JSON.stringify({ choix: valeur, expiration: Date.now() + duree })); } catch {}
      appliquer(valeur);
      if (ouvertureManuelle) ouvrir.focus();
      ouvertureManuelle = false;
    });
  }
  window.addEventListener('storage', evenement => {
    if (evenement.key === cle || evenement.key === null) appliquer(lire());
  });
  window.addEventListener('pageshow', evenement => {
    if (evenement.persisted) appliquer(lire());
  });
  appliquer(lire());

  document.addEventListener('click', evenement => {
    if (!autorise()) return;
    const lien = evenement.target.closest?.('a[href]');
    if (!lien) return;
    if (lien.hostname === 'meet.brevo.com') {
      envoyer('brevo_click');
      window.va?.('event', { name: 'appel_decouverte', data: { page } });
    } else if (lien.dataset.suivi) {
      window.va?.('event', { name: 'clic', data: { cible: lien.dataset.suivi, page } });
    }
  }, { capture: true });

  window.mesureDemo = terminee => envoyer(terminee ? 'demo_complete' : 'demo_start');
})();
