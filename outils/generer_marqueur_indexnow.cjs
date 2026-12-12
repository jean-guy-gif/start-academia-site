'use strict';

const fs = require('node:fs');
const path = require('node:path');

const racine = path.resolve(__dirname, '..');
const sortie = path.join(racine, 'indexnow-public');
const exclus = new Set([
  'AGENTS.md', 'README.md', '__indexnow-version.txt', 'api', 'data', 'indexnow-public',
  'node_modules', 'outils', 'vercel.json',
]);
const publicable = (nom) => !nom.startsWith('.') && !exclus.has(nom);

function copier(source, destination) {
  const type = fs.lstatSync(source);
  if (type.isDirectory()) {
    fs.mkdirSync(destination);
    for (const nom of fs.readdirSync(source).filter(publicable)) {
      copier(path.join(source, nom), path.join(destination, nom));
    }
  } else if (type.isFile()) {
    fs.copyFileSync(source, destination);
  } else {
    throw new Error(`Ressource statique non régulière : ${path.relative(racine, source)}`);
  }
}

fs.rmSync(sortie, { recursive: true, force: true });
copier(racine, sortie);
