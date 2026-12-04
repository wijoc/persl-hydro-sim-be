#!/usr/bin/env bash
# Release-based Docker deploy, run on your machine or in GitHub Actions (.github/workflows/deploy-production.yml).
# See docs/deploy_production_docker.md.
#
#   deploy/docker/deploy.sh <staging|production> <branch|tag>   build the image here, load it on the server, switch to it
#   deploy/docker/deploy.sh <staging|production> rollback       switch the server back to the previous release
#
# The server is reached as the SSH host "hydro-<env>" (an alias in ~/.ssh/config).
# The image is built here because building on a 1 GB server is slow and starves the running app.
set -euo pipefail

die() { echo "error: $*" >&2; exit 1; }
log() { echo "[$(date '+%F %T')] $*"; }

# A terminal on the server only when there is one here: the rollback question needs it, CI has none
TTY=
[[ -t 0 ]] && TTY=-t

[[ $# -eq 2 ]] || die "usage: deploy/docker/deploy.sh <staging|production> <branch|tag|rollback>"
ENV_NAME=$1
REF=$2
[[ $ENV_NAME == staging || $ENV_NAME == production ]] || die "environment must be staging or production"

HOST="hydro-$ENV_NAME"
# Same folder on every server: staging and production run on separate servers, told apart by HOST
BASE="/srv/hydro-simulation-api"

if [[ $REF == rollback ]]; then
    # The server may ask before downgrading the database: run rollback from a terminal
    exec ssh $TTY "$HOST" "$BASE/hydro-deploy rollback"
fi

cd "$(git rev-parse --show-toplevel)"

# Deploy what is pushed, never local uncommitted or unpushed work
log "fetching origin"
git fetch --quiet --tags --force --prune origin
if git show-ref --verify --quiet "refs/tags/$REF"; then
    SHA=$(git rev-parse "refs/tags/$REF^{commit}")
    NAME=$REF
elif git show-ref --verify --quiet "refs/remotes/origin/$REF"; then
    SHA=$(git rev-parse "refs/remotes/origin/$REF^{commit}")
    NAME="$(date +%Y%m%d%H%M%S)-${SHA:0:7}"
else
    die "unknown branch or tag on origin: $REF"
fi
# A docker tag and a folder name: letters, digits, . _ - and not starting with . or -
[[ $NAME =~ ^[A-Za-z0-9_][A-Za-z0-9._-]{0,127}$ ]] || die "release name '$NAME' is not a valid docker tag"
IMAGE="hydro-api:$NAME"

# Check SSH and Docker access first: the checks below would read a failure as "no" and go on
ARCH=$(ssh "$HOST" 'docker info >/dev/null && uname -m') \
    || die "can't run docker on $HOST over SSH (see the ssh/docker error above)"

if ssh "$HOST" "docker image inspect $IMAGE" >/dev/null 2>&1; then
    die "release $NAME already exists on $HOST. Tags are immutable: tag a new version"
fi

# Build for the server's CPU, which may differ from this machine's
case $ARCH in
    x86_64) PLATFORM=linux/amd64 ;;
    aarch64 | arm64) PLATFORM=linux/arm64 ;;
    *) die "unsupported server architecture: $ARCH" ;;
esac

# A clean export of the commit: no local changes, no untracked files
EXPORT=$(mktemp -d)
trap 'rm -rf "$EXPORT"' EXIT
git archive "$SHA" | tar -x -C "$EXPORT"

log "building $IMAGE ($PLATFORM) from $SHA"
docker build --platform "$PLATFORM" \
    --label "org.opencontainers.image.revision=$SHA" \
    -f "$EXPORT/docker/production/Dockerfile" -t "$IMAGE" "$EXPORT"

log "sending $IMAGE to $HOST"
docker save "$IMAGE" | gzip | ssh "$HOST" 'gunzip | docker load'

# The release folder gets its compose file; the server script comes from the release being deployed
ssh "$HOST" "mkdir -p $BASE/releases/$NAME && cat > $BASE/releases/$NAME/docker-compose.yaml" < "$EXPORT/docker-compose.production.yaml"
ssh "$HOST" "cat > $BASE/hydro-deploy.tmp && chmod 755 $BASE/hydro-deploy.tmp && mv -f $BASE/hydro-deploy.tmp $BASE/hydro-deploy" < "$EXPORT/deploy/docker/server.sh"

ssh $TTY "$HOST" "$BASE/hydro-deploy deploy $NAME $SHA"
