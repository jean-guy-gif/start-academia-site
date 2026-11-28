// Page Guides : la constellation (chaque point orange est un guide), les situations qui l'orientent,
// le filtre par étape et l'effet de relief des fiches. Sans script, tout reste lisible et cliquable.
(() => {
  const donnees = JSON.parse(document.getElementById('gx-donnees')?.textContent || '[]');
  const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const survolable = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const fleche = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h9M8.5 4.5 12 8l-3.5 3.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

  /* ---------- 1. La constellation ---------- */
  const ciel = document.querySelector('.gx-ciel canvas');
  const zone = document.querySelector('.gx-carte-zone');
  const liens = [...document.querySelectorAll('.gx-situations a')];
  let choisi = -1, montrer = () => {};

  if (ciel && donnees.length) {
    const ctx = ciel.getContext('2d');
    const nbRub = Math.max(...donnees.map((d) => d.ri));
    // Les guides d'une même étape sont voisins sur la sphère ; les autres points tissent le réseau.
    const pts = donnees.map((d, i) => {
      const memes = donnees.filter((x) => x.ri === d.ri), k = memes.indexOf(d);
      const lon = (d.ri - 1) / nbRub * Math.PI * 2 + (k - (memes.length - 1) / 2) * .42;
      const lat = (k % 2 ? -.38 : .3) + (k - (memes.length - 1) / 2) * .12;
      return { lon, lat, g: i };
    });
    const nbDeco = 42;
    for (let i = 0; i < nbDeco; i++) {                     // répartition de Fibonacci
      const y = 1 - (i + .5) / nbDeco * 2, r = Math.sqrt(1 - y * y), phi = i * 2.39996;
      pts.push({ lon: Math.atan2(Math.cos(phi) * r, Math.sin(phi) * r), lat: Math.asin(y), g: -1 });
    }
    pts.forEach((p) => { p.x = Math.cos(p.lat) * Math.sin(p.lon); p.y = Math.sin(p.lat); p.z = Math.cos(p.lat) * Math.cos(p.lon); });
    const aretes = new Set();
    pts.forEach((p, i) => {
      pts.map((q, j) => [j, (p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2]).filter(([j]) => j !== i)
        .sort((a, b) => a[1] - b[1]).slice(0, 3).forEach(([j]) => aretes.add(i < j ? `${i}-${j}` : `${j}-${i}`));
    });
    const paires = [...aretes].map((s) => s.split('-').map(Number));

    let lacet = -.4, tangage = -.22, cibleL = null, cibleT = null, vL = .0016, l = 0, ht = 0, dpr = 1, rayon = 0;
    let tire = null, dernierGeste = Date.now(), boucle = 0, visible = true, t0 = performance.now(), auto = 0;
    const proj = [];
    const taille = () => {
      const r = ciel.parentElement.getBoundingClientRect();
      dpr = Math.min(2, devicePixelRatio || 1); l = r.width; ht = r.height;
      ciel.width = l * dpr; ciel.height = ht * dpr; rayon = Math.min(l, ht) * .43;
    };
    const dessine = (t) => {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, l, ht);
      const cl = Math.cos(lacet), sl = Math.sin(lacet), ct = Math.cos(tangage), st = Math.sin(tangage);
      const cx = l / 2, cy = ht / 2, f = 3.2;
      pts.forEach((p, i) => {
        const x1 = p.x * cl + p.z * sl, z1 = -p.x * sl + p.z * cl;
        const y2 = p.y * ct - z1 * st, z2 = p.y * st + z1 * ct;
        const k = f / (f - z2);
        proj[i] = { x: cx + x1 * rayon * k, y: cy - y2 * rayon * k, z: z2, k };
      });
      ctx.lineWidth = 1;
      paires.forEach(([a, b]) => {
        const p = proj[a], q = proj[b], prof = (p.z + q.z) / 2;
        const lie = choisi >= 0 && (pts[a].g === choisi || pts[b].g === choisi);
        ctx.strokeStyle = lie ? `rgba(254,85,0,${.35 + prof * .3})` : `rgba(185,205,255,${.07 + (prof + 1) * .12})`;
        ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke();
      });
      const ordre = proj.map((p, i) => i).sort((a, b) => proj[a].z - proj[b].z);
      ordre.forEach((i) => {
        const p = proj[i], g = pts[i].g, prof = (p.z + 1) / 2;
        if (g < 0) {
          ctx.fillStyle = `rgba(185,205,255,${.25 + prof * .55})`;
          ctx.beginPath(); ctx.arc(p.x, p.y, (1.3 + prof * 1.4) * p.k, 0, 7); ctx.fill(); return;
        }
        const actif = g === choisi, r = (actif ? 7 : 4.2) * p.k;
        if (actif) {
          const pulse = calme ? .5 : (Math.sin(t / 380) + 1) / 2;
          ctx.fillStyle = `rgba(254,85,0,${.12 + pulse * .1})`;
          ctx.beginPath(); ctx.arc(p.x, p.y, r * (2.6 + pulse * 1.2), 0, 7); ctx.fill();
          ctx.strokeStyle = 'rgba(254,85,0,.55)'; ctx.lineWidth = 1.2;
          ctx.beginPath(); ctx.arc(p.x, p.y, r * 1.9, 0, 7); ctx.stroke();
        } else {
          ctx.fillStyle = `rgba(254,85,0,${.08 + prof * .12})`;
          ctx.beginPath(); ctx.arc(p.x, p.y, r * 2.2, 0, 7); ctx.fill();
        }
        ctx.fillStyle = actif ? '#fe5500' : `rgba(254,${110 + Math.round(prof * 40)},${40 + Math.round(prof * 40)},${.45 + prof * .55})`;
        ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.fill();
      });
    };
    const ecart = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));
    const pas = (t) => {
      boucle = 0;
      if (tire) { /* le visiteur tient la sphère */ }
      else if (cibleL !== null) {
        lacet += ecart(lacet, cibleL) * .08; tangage += (cibleT - tangage) * .08;
        if (Math.abs(ecart(lacet, cibleL)) < .002) { cibleL = null; }
      } else if (!calme) { lacet += vL; vL += (.0016 - vL) * .02; }
      dessine(t);
      if (!calme && Date.now() - dernierGeste > 7000 && t - auto > 5200) {   // à l'arrêt, elle présente les guides un à un
        auto = t; montrer((choisi + 1) % donnees.length, false);
      }
      if (visible && !calme && !boucle) boucle = requestAnimationFrame(pas);
    };
    const relance = () => { if (!boucle && visible) boucle = requestAnimationFrame(pas); };

    montrer = (i, geste = true) => {
      if (i === choisi) return;
      choisi = i;
      if (geste) dernierGeste = Date.now();
      const p = pts[i];
      cibleL = -p.lon; cibleT = Math.max(-.5, Math.min(.5, p.lat * .9));
      liens.forEach((a, j) => a.classList.toggle('actif', j === i));
      const d = donnees[i], carte = document.createElement('a');
      carte.className = 'gx-carte entre'; carte.href = d.u;
      carte.innerHTML = `<span class="gc-etape">${esc(d.r)}</span><strong>${esc(d.t)}</strong><span class="gx-promesse">${esc(d.p)}</span><span class="gx-lire">${d.l} min · Lire le guide ${fleche}</span>`;
      const ancienne = zone.querySelector('.gx-carte:not(.sort)');
      if (ancienne) { ancienne.classList.add('sort'); setTimeout(() => ancienne.remove(), 420); }
      zone.append(carte);
      requestAnimationFrame(() => requestAnimationFrame(() => carte.classList.remove('entre')));
      if (calme) dessine(performance.now()); else relance();
    };

    // Situations : survol ou focus = aperçu ; au doigt, le 1er toucher montre, le 2e ouvre le guide.
    liens.forEach((a, i) => {
      a.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') montrer(i); });
      a.addEventListener('focus', () => montrer(i));
      a.addEventListener('click', (e) => {
        if (matchMedia('(hover: none)').matches && choisi !== i) {
          e.preventDefault(); montrer(i);
          document.querySelector('.gx-scene').scrollIntoView({ behavior: calme ? 'auto' : 'smooth', block: 'center' });
        }
      });
    });

    // La sphère se fait tourner à la main ; un clic sur un point orange ouvre son guide en aperçu.
    const proche = (x, y) => {
      let best = -1, dmin = 22 * 22;
      proj.forEach((p, i) => { if (pts[i].g < 0 || p.z < -.25) return; const d = (p.x - x) ** 2 + (p.y - y) ** 2; if (d < dmin) { dmin = d; best = pts[i].g; } });
      return best;
    };
    ciel.addEventListener('pointerdown', (e) => {
      const r = ciel.getBoundingClientRect();
      tire = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, rx: r.left, ry: r.top };
      cibleL = null; dernierGeste = Date.now(); ciel.setPointerCapture(e.pointerId); relance();
    });
    ciel.addEventListener('pointermove', (e) => {
      const r = ciel.getBoundingClientRect();
      if (!tire) { ciel.style.cursor = proche(e.clientX - r.left, e.clientY - r.top) >= 0 ? 'pointer' : 'grab'; return; }
      const dx = e.clientX - tire.x, dy = e.clientY - tire.y;
      lacet += dx * .006; tangage = Math.max(-.9, Math.min(.9, tangage - dy * .004)); vL = dx * .0012;
      tire.x = e.clientX; tire.y = e.clientY; dernierGeste = Date.now();
      if (calme) dessine(performance.now());
    });
    const lache = (e) => {
      if (!tire) return;
      const bouge = Math.hypot(e.clientX - tire.sx, e.clientY - tire.sy) > 6;
      if (!bouge) { const g = proche(e.clientX - tire.rx, e.clientY - tire.ry); if (g >= 0) montrer(g); }
      tire = null; relance();
    };
    ciel.addEventListener('pointerup', lache);
    ciel.addEventListener('pointercancel', () => { tire = null; });

    new ResizeObserver(() => { taille(); dessine(performance.now()); }).observe(ciel.parentElement);
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) relance(); }).observe(ciel);
    document.addEventListener('visibilitychange', () => { visible = !document.hidden; if (visible) relance(); });
    taille();
    const iUne = donnees.findIndex((d) => d.u === zone.querySelector('.gx-carte')?.getAttribute('href'));
    choisi = iUne; liens.forEach((a, j) => a.classList.toggle('actif', j === iUne));
    if (iUne >= 0) { lacet = -pts[iUne].lon + .6; cibleL = -pts[iUne].lon; cibleT = pts[iUne].lat * .9; }
    document.querySelector('.gx-tete').classList.add('vivant');
    if (calme) { lacet = cibleL ?? lacet; tangage = cibleT ?? tangage; dessine(t0); } else relance();
  }

  /* ---------- 2. Filtre par étape (avec transition fluide quand le navigateur le permet) ---------- */
  const barre = document.querySelector('.guides-chaine');
  if (barre) {
    const boutons = [...barre.querySelectorAll('button')], sections = [...document.querySelectorAll('.guides-rubrique')];
    const applique = (k) => {
      boutons.forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.rubrique === k)));
      sections.forEach((s) => { s.hidden = !!k && s.getAttribute('aria-label') !== k; });
    };
    boutons.forEach((b) => b.addEventListener('click', () => {
      const k = b.dataset.rubrique;
      if (document.startViewTransition && !calme) document.startViewTransition(() => applique(k)); else applique(k);
      if (k) document.querySelector('.gx-rail-zone').scrollIntoView({ behavior: calme ? 'auto' : 'smooth', block: 'start' });
    }));
  }

  /* ---------- 3. Fiches : apparition et relief qui suit la souris ---------- */
  const fiches = [...document.querySelectorAll('.fiche, .gx-une-lien')];
  if (!calme && 'IntersectionObserver' in window) {
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('vu'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' });
    fiches.forEach((f, i) => { f.style.setProperty('--d', `${(i % 3) * 70}ms`); f.classList.add('attend'); io.observe(f); });
  }
  if (survolable && !calme) {
    fiches.forEach((f) => {
      const max = f.classList.contains('gx-une-lien') ? 4 : 7;
      f.addEventListener('pointermove', (e) => {
        const r = f.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
        f.style.setProperty('--rx', `${((.5 - y) * max).toFixed(2)}deg`);
        f.style.setProperty('--ry', `${((x - .5) * max).toFixed(2)}deg`);
        f.style.setProperty('--mx', `${(x * 100).toFixed(1)}%`);
        f.style.setProperty('--my', `${(y * 100).toFixed(1)}%`);
      });
      f.addEventListener('pointerleave', () => { f.style.setProperty('--rx', '0deg'); f.style.setProperty('--ry', '0deg'); });
    });
  }
})();
