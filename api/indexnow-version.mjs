export default function versionIndexNow(requete, reponse) {
  for (const nom of ['Cache-Control', 'CDN-Cache-Control', 'Vercel-CDN-Cache-Control']) {
    reponse.setHeader(nom, 'no-store');
  }
  reponse.setHeader('X-Robots-Tag', 'noindex, nofollow');
  reponse.setHeader('Content-Type', 'text/plain; charset=utf-8');

  if (requete.method !== 'GET' && requete.method !== 'HEAD') {
    reponse.statusCode = 405;
    reponse.setHeader('Allow', 'GET, HEAD');
    return reponse.end('Méthode non autorisée');
  }

  const { searchParams } = new URL(requete.url, 'http://version.local');
  const verifications = searchParams.getAll('verification');
  const verification = verifications[0];
  if (verifications.length > 1 ||
      (verification !== undefined && (verification.length !== 32 || !/^[0-9a-f]{32}$/.test(verification)))) {
    reponse.statusCode = 400;
    return reponse.end('Identifiant de vérification invalide');
  }

  const sha = process.env.VERCEL_GIT_COMMIT_SHA || '';
  if (sha.length !== 40 || !/^[0-9a-f]{40}$/.test(sha)) {
    reponse.statusCode = 503;
    return reponse.end('SHA Git du déploiement indisponible');
  }

  if (verification !== undefined) {
    reponse.setHeader('X-IndexNow-Verification', verification);
  }
  reponse.statusCode = 200;
  return reponse.end(sha);
}
