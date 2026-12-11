#!/usr/bin/env bash
# Appelé par le workflow main. Le checkout initial reste le lanceur, le candidat vit dans un worktree éphémère.
set -Eeuo pipefail

depot=$(git rev-parse --show-toplevel)
temporaire=$(mktemp -d)
candidat="$temporaire/site"
etape='préparation'
publication='aucun push validé'

signaler() {
    local message
    message="$(date -u +%FT%TZ) · CaliOF · $*"
    printf '%s\n' "$message"
    if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
        printf '%s\n\n' "$message" >> "$GITHUB_STEP_SUMMARY" || true
    fi
}

echec() {
    local code=$?
    trap - ERR
    signaler "Échec pendant $etape ($code). État : $publication. Le candidat invalide est écarté. Consulter le diagnostic de l’étape, vérifier la source, puis relancer."
    if [[ ${GITHUB_ACTIONS:-} == true ]]; then
        printf '::error title=Synchronisation CaliOF::Échec pendant %s. Consulter le diagnostic et relancer après correction.\n' "$etape"
    fi
    exit "$code"
}

nettoyer() {
    if [[ -d "$candidat" ]]; then
        git -C "$depot" worktree remove --force "$candidat" >/dev/null 2>&1 || true
    fi
    rm -rf -- "$temporaire"
}
notifier_publication() {
    publication='candidat validé publié'
    signaler "Candidat validé présent sur main (${revision:0:12})."
    # GitHub n'enchaîne pas le workflow IndexNow après le push du robot.
    python3 -B "$candidat/outils/indexnow.py" "$base" "$revision" ||
        signaler 'Publication terminée. Vérifier la notification IndexNow.'
}

trap echec ERR
trap nettoyer EXIT

for tentative in 1 2 3; do
    etape='lecture de main et préparation isolée'
    git -C "$depot" fetch --no-tags origin refs/heads/main
    base=$(git -C "$depot" rev-parse FETCH_HEAD)
    git -C "$depot" worktree add --quiet --detach "$candidat" "$base"
    signaler "Début de la tentative $tentative sur ${base:0:12}."

    etape='lecture et validation de l’export'
    python3 -B "$candidat/outils/sync_qualiof.py" --sortie "$temporaire/qualiof.json" \
        --retraits-confirmes="${CALIOF_RETRAITS_CONFIRMES:-}"
    etape='vérification des approbations pédagogiques'
    python3 -B "$candidat/outils/approbations_qualiof.py" "$temporaire/qualiof.json"
    mv -- "$temporaire/qualiof.json" "$candidat/data/qualiof.json"

    etape='génération isolée'
    PYTHONDONTWRITEBYTECODE=1 python3 -B "$candidat/outils/build.py"

    etape='mise à jour des dates lastmod'
    date_preparation=${LASTMOD_DATE_PREPARATION:?La date explicite de préparation est requise}
    (cd "$candidat" && python3 -B outils/sitemap_lastmod.py --base "$base" --date "$date_preparation" --prepare --publication)

    etape='vérification du candidat'
    python3 -B "$candidat/outils/verifier_publication_qualiof.py" --date-preparation "$date_preparation"
    git -C "$candidat" add -A -- data/qualiof.json index.html ':(glob)**/index.html' sitemap.xml
    if ! git -C "$candidat" diff --quiet || [[ -n $(git -C "$candidat" ls-files --others --exclude-standard) ]]; then
        signaler 'Des fichiers hors du périmètre de génération ont changé.'
        false
    fi
    git -C "$candidat" diff --cached --check

    etape='vérification de la base distante'
    git -C "$depot" fetch --no-tags origin refs/heads/main
    if [[ $(git -C "$depot" rev-parse FETCH_HEAD) == "$base" ]]; then
        if git -C "$candidat" diff --cached --quiet; then
            signaler 'Candidat identique, aucune publication nécessaire.'
            exit 0
        fi
        etape='validation de la date avant publication'
        (cd "$candidat" && python3 -B outils/sitemap_lastmod.py --base "$base" --date "$date_preparation" --check --publication)
        etape='commit et push en avance rapide'
        git -C "$candidat" -c user.name='qualiof-sync[bot]' -c user.email='qualiof-sync[bot]@users.noreply.github.com' \
            commit -qm 'sync: catalogue et indicateurs CaliOF' -m "Lastmod-Date: $date_preparation"
        revision=$(git -C "$candidat" rev-parse HEAD)
        if git -C "$depot" push origin "$revision:refs/heads/main"; then
            notifier_publication
            exit 0
        fi
        git -C "$depot" fetch --no-tags origin refs/heads/main
        distant=$(git -C "$depot" rev-parse FETCH_HEAD)
        if [[ "$distant" == "$revision" ]]; then
            notifier_publication
            exit 0
        fi
        if [[ "$distant" == "$base" ]]; then
            false
        fi
    fi
    signaler 'Main a changé. Candidat abandonné, nouvelle validation et génération requises.'
    git -C "$depot" worktree remove --force "$candidat"
done

etape='concurrence persistante sur main'
false
