#!/usr/bin/env bash
# Server side of the Docker deploy. deploy/docker/deploy.sh installs it as /srv/hydro-simulation-api/hydro-deploy and runs it.
#
#   hydro-deploy deploy <release> <commit>   migrate with the loaded image hydro-api:<release>, then switch to it
#   hydro-deploy rollback                    switch to the other release
#
# Layout, per environment (like a Laravel deploy):
#   /srv/hydro-simulation-api/
#     hydro-deploy                   this script
#     current -> releases/<release>  the live release
#     releases/<release>/            at most 2: the live one and the previous one
#       docker-compose.yaml          from the repository (docker-compose.production.yaml)
#       .env                         IMAGE_TAG and SHARED for docker compose, written here
#       REVISION                     the deployed commit
#     shared/.env                    app settings
#     shared/storage/                reports, pictures, logs/api.log, logs/deploy.log
# Each release folder has its image, hydro-api:<release>; they are created and removed together.
set -euo pipefail

BASE=$(dirname "$(readlink -f "$0")")
cd "$BASE"
umask 002 # files stay writable by the hydro group: deploy.log for logrotate, release folders for the next deploy

die() { echo "error: $*" >&2; exit 1; }
log() { echo "[$(date '+%F %T')] $*"; }
# docker compose inside a release folder, which holds the compose file and its .env
compose_in() { (cd "releases/$1" && docker compose "${@:2}"); }
current_release() { [[ -L current ]] && basename "$(readlink -f current)" || true; }

# Atomic: a request never sees a missing or half-written symlink
switch_to() {
    ln -sfn "releases/$1" current.tmp
    mv -Tf current.tmp current
}

restart_and_check() {
    compose_in "$(current_release)" up -d --remove-orphans
    for _ in $(seq 1 60); do
        if curl -fsS -o /dev/null http://127.0.0.1:8000/; then
            log "api is up, serving $(current_release)"
            return 0
        fi
        sleep 1
    done
    log "api did not answer within 60s. Check shared/storage/logs/api.log (and 'docker compose logs api' in current/ if it is empty)"
    log "To go back: deploy/docker/deploy.sh <env> rollback"
    return 1
}

[[ -f shared/.env ]] || die "$BASE/shared/.env missing"
[[ -d shared/storage/logs ]] || die "$BASE/shared/storage/logs missing"

exec 9> .deploy.lock
flock -n 9 || die "another deploy is running"
exec > >(tee -a shared/storage/logs/deploy.log) 2>&1
log "=== hydro-deploy $* (by ${USER:-unknown}) ==="

CUR=$(current_release)

case ${1:-} in
deploy)
    NAME=${2:?release name missing}
    SHA=${3:?commit missing}
    [[ -f releases/$NAME/docker-compose.yaml ]] || die "releases/$NAME/docker-compose.yaml missing"
    docker image inspect "hydro-api:$NAME" >/dev/null 2>&1 || die "image hydro-api:$NAME is not loaded"

    # Until the switch, a failure removes the new release and its image; the live release keeps serving
    SWITCHED=0
    trap '[[ $SWITCHED == 1 ]] || { log "deploy failed, removing release $NAME"; rm -rf "releases/$NAME"; docker image rm "hydro-api:$NAME" >/dev/null 2>&1 || true; }' EXIT

    printf 'IMAGE_TAG=%s\nSHARED=%s\n' "$NAME" "$BASE/shared" > "releases/$NAME/.env"
    echo "$SHA" > "releases/$NAME/REVISION"

    # Runs while the previous release still serves: migrations must work with both releases
    log "migrating"
    compose_in "$NAME" run --rm -T api alembic upgrade head

    log "switching ${CUR:-(none)} -> $NAME"
    switch_to "$NAME"
    SWITCHED=1

    # Keep exactly two releases, each with its image: the new one and the one it replaced
    for dir in releases/*/; do
        old=$(basename "$dir")
        if [[ $old != "$NAME" && $old != "$CUR" ]]; then
            log "removing old release $old"
            rm -rf "releases/$old"
            docker image rm "hydro-api:$old" >/dev/null 2>&1 || true
        fi
    done
    docker image prune -f >/dev/null

    restart_and_check
    ;;

rollback)
    [[ -n $CUR ]] || die "nothing deployed yet"
    PREV=$(find releases -mindepth 1 -maxdepth 1 -type d ! -name "$CUR" -printf '%f\n' | head -1)
    [[ -n $PREV ]] || die "no previous release to roll back to"
    docker image inspect "hydro-api:$PREV" >/dev/null 2>&1 || die "image hydro-api:$PREV is gone"

    # The database must match the code of the release we switch to
    PREV_HEAD=$(compose_in "$PREV" run --rm -T api alembic heads 2>/dev/null | awk 'NR==1 {print $1}')
    DB_REV=$(compose_in "$CUR" run --rm -T api alembic current 2>/dev/null | awk '{print $1}' | tail -1)
    if [[ -n $PREV_HEAD && $DB_REV != "$PREV_HEAD" ]]; then
        log "database is at $DB_REV, release $PREV expects $PREV_HEAD"
        if compose_in "$PREV" run --rm -T api alembic show "$DB_REV" >/dev/null 2>&1; then
            # The target release knows the database's revision, so it is the newer one (rolling back a rollback):
            # upgrade with its own migration files. Upgrades don't delete data, no question needed
            log "upgrading the database to $PREV_HEAD"
            compose_in "$PREV" run --rm -T api alembic upgrade head
        else
            # The target release is older: undo the newer migrations with the current release's migration files
            # (the older release doesn't have them). Downgrades can drop columns, so ask first
            read -r -p "Downgrade the database to $PREV_HEAD? This can delete data. [y/N] " answer </dev/tty
            [[ $answer == y || $answer == Y ]] || die "rollback cancelled"
            compose_in "$CUR" run --rm -T api alembic downgrade "$PREV_HEAD"
        fi
    fi

    # Both releases stay: rolling back again returns to the newer one
    log "switching $CUR -> $PREV"
    switch_to "$PREV"
    restart_and_check
    ;;

*)
    die "usage: hydro-deploy deploy <release> <commit> | hydro-deploy rollback"
    ;;
esac
