#!/usr/bin/env bash
# Release-based deploy of the API (native: venv + systemd). See docs/deploy_production_manual.md.
#
#   sudo hydro-deploy <staging|production> <branch|tag>   build a release and switch to it
#   sudo hydro-deploy <staging|production> rollback       switch back to the previous release
#
# Layout, per environment:
#   /srv/hydro/<env>/
#     repo.git/          bare mirror of the repository
#     releases/<name>/   one folder per release, at most 2 (current + previous)
#     current ->         symlink to the live release
#     shared/.env        settings, linked into every release
#     shared/storage/    reports, pictures and logs, linked into every release
set -euo pipefail

APP_USER=hydro
APP_HOME=/srv/hydro
UV="$APP_HOME/.local/bin/uv"
PYTHON_VERSION=3.14

die() { echo "error: $*" >&2; exit 1; }
log() { echo "[$(date '+%F %T')] $*"; }
# Build steps run as the app user, never as root. HOME for uv's cache and managed Python
as_app() { runuser -u "$APP_USER" -- env HOME="$APP_HOME" "$@"; }

[[ $# -eq 2 ]] || die "usage: hydro-deploy <staging|production> <branch|tag|rollback>"
ENV_NAME=$1
REF=$2
[[ $ENV_NAME == staging || $ENV_NAME == production ]] || die "environment must be staging or production"
[[ $EUID -eq 0 ]] || die "run with sudo"

BASE="$APP_HOME/$ENV_NAME"
REPO="$BASE/repo.git"
RELEASES="$BASE/releases"
SHARED="$BASE/shared"
CURRENT="$BASE/current"
SERVICE="hydro-api@$ENV_NAME"

[[ -d $REPO ]] || die "$REPO missing; run the one-time setup in docs/deploy_production_manual.md"
[[ -f $SHARED/.env ]] || die "$SHARED/.env missing"

# One deploy at a time per environment
exec 9>"$BASE/.deploy.lock"
flock -n 9 || die "another deploy of $ENV_NAME is running"

# Every run is also appended to shared/storage/logs/deploy.log
mkdir -p "$SHARED/storage/logs"
chown "$APP_USER:$APP_USER" "$SHARED/storage/logs"
exec > >(tee -a "$SHARED/storage/logs/deploy.log") 2>&1
log "=== hydro-deploy $ENV_NAME $REF (by ${SUDO_USER:-root}) ==="

PORT=$(grep -E '^PORT=' "$SHARED/.env" | tail -1 | cut -d= -f2 | tr -d '"'"'"' ')
PORT=${PORT:-8000}

current_release() { [[ -L $CURRENT ]] && basename "$(readlink -f "$CURRENT")" || true; }

# Atomic: a request never sees a missing or half-written symlink
switch_to() {
    ln -sfn "releases/$1" "$BASE/current.tmp"
    mv -Tf "$BASE/current.tmp" "$CURRENT"
}

restart_and_check() {
    systemctl restart "$SERVICE"
    for _ in $(seq 1 30); do
        if curl -fsS -o /dev/null "http://127.0.0.1:$PORT/"; then
            log "$SERVICE is up on port $PORT, serving $(current_release)"
            return 0
        fi
        sleep 1
    done
    log "$SERVICE did not answer on port $PORT within 30s. Check $SHARED/storage/logs/api.log"
    log "To go back: sudo hydro-deploy $ENV_NAME rollback"
    return 1
}

alembic_in() { (cd "$RELEASES/$1" && as_app .venv/bin/alembic "${@:2}"); }

# ---------------------------------------------------------------- rollback
if [[ $REF == rollback ]]; then
    CUR=$(current_release)
    [[ -n $CUR ]] || die "nothing deployed yet"
    PREV=$(find "$RELEASES" -mindepth 1 -maxdepth 1 -type d ! -name "$CUR" -printf '%f\n' | head -1)
    [[ -n $PREV ]] || die "no previous release to roll back to"

    # The database must match the code: undo migrations the current release added, with the current release's
    # migration files (the previous release doesn't have them). Downgrades can drop columns, so ask first.
    PREV_HEAD=$(alembic_in "$PREV" heads | awk '{print $1}' | head -1)
    DB_REV=$(alembic_in "$CUR" current 2>/dev/null | awk '{print $1}' | tail -1)
    if [[ -n $PREV_HEAD && $DB_REV != "$PREV_HEAD" ]]; then
        log "database is at $DB_REV, release $PREV expects $PREV_HEAD"
        read -r -p "Downgrade the database to $PREV_HEAD? This can delete data. [y/N] " answer </dev/tty
        [[ $answer == y || $answer == Y ]] || die "rollback cancelled"
        alembic_in "$CUR" downgrade "$PREV_HEAD"
    fi

    log "switching $CUR -> $PREV"
    switch_to "$PREV"
    restart_and_check
    exit
fi

# ---------------------------------------------------------------- deploy
log "fetching"
as_app git --git-dir="$REPO" remote update --prune >/dev/null
SHA=$(as_app git --git-dir="$REPO" rev-parse --verify --quiet "$REF^{commit}") || die "unknown branch or tag: $REF"

# Tags keep their name (0.0.2); branches get a sortable timestamp and the commit
if as_app git --git-dir="$REPO" show-ref --verify --quiet "refs/tags/$REF"; then
    NAME=$REF
else
    NAME="$(date +%Y%m%d%H%M%S)-${SHA:0:7}"
fi
[[ $NAME =~ ^[A-Za-z0-9._-]+$ ]] || die "release name '$NAME' has unsafe characters"
NEW="$RELEASES/$NAME"
[[ ! -e $NEW ]] || die "release $NAME already exists. Tags are immutable: tag a new version"

PREV=$(current_release)

# Remove a half-built release if any step below fails, so it's never left behind or switched to
BUILT=0
trap '[[ $BUILT == 1 ]] || { log "deploy failed, removing $NEW"; rm -rf "$NEW"; }' EXIT

log "building release $NAME from $SHA"
mkdir -p "$RELEASES"
chown "$APP_USER:$APP_USER" "$RELEASES"
as_app mkdir "$NEW"
# A clean export of the commit: no .git, no untracked files
as_app sh -c "git --git-dir='$REPO' archive '$SHA' | tar -x -C '$NEW'"
echo "$SHA" | as_app tee "$NEW/REVISION" >/dev/null

# Shared files: settings, uploaded/generated files and logs survive every release
as_app mkdir -p "$SHARED/storage/reports" "$SHARED/storage/pictures"
rm -rf "$NEW/storage" "$NEW/.env"
as_app ln -s "$SHARED/.env" "$NEW/.env"
as_app ln -s "$SHARED/storage" "$NEW/storage"

log "installing dependencies"
(cd "$NEW" && as_app "$UV" venv --quiet --python "$PYTHON_VERSION" .venv)
(cd "$NEW" && as_app "$UV" pip install --quiet --python .venv/bin/python -r requirements.txt)

# Before the switch, while the previous release still serves: migrations must work with both releases
log "migrating"
alembic_in "$NAME" upgrade head

BUILT=1

log "switching ${PREV:-(none)} -> $NAME"
switch_to "$NAME"

# Keep exactly two releases: the new one and the one it replaced
for dir in "$RELEASES"/*/; do
    name=$(basename "$dir")
    if [[ $name != "$NAME" && $name != "$PREV" ]]; then
        log "removing old release $name"
        rm -rf "$dir"
    fi
done

restart_and_check
