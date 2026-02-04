#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
NS="orders"
IMAGE_TAG="order-service:latest"
SKIP_BUILD=0
REQUESTED_CONTEXT="${KUBE_CONTEXT:-}"
PORT_FORWARD=1

usage() {
  cat <<'EOF'
Usage: scripts/run_local.sh [--skip-build] [--context <name>] [--no-port-forward]

Build the order-service container image, apply Terraform to provision
dependencies (Postgres, Redis, Kafka, Filebeat, the service), then wait for the
deployment rollout and optionally port-forward the service to localhost:8100.

Options:
  --skip-build         Reuse existing container image.
  --context <name>     Force a specific kube context (overrides auto-detect).
  --no-port-forward    Skip kubectl port-forward.
  -h, --help           Show this help.
EOF
}

log() {
  echo "[run-local] $*"
}

fail() {
  echo "[run-local] ERROR: $*" >&2
  exit 1
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "$1 not found in PATH"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --skip-build)
      SKIP_BUILD=1
      shift
      ;;
    --context)
      [ $# -lt 2 ] && fail "--context requires a value"
      REQUESTED_CONTEXT="$2"
      shift 2
      ;;
    --no-port-forward)
      PORT_FORWARD=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      fail "Unknown option: $1"
      ;;
  esac
done

log "root directory: $ROOT_DIR"

require_cmd kubectl
require_cmd terraform

if [ "$SKIP_BUILD" -eq 0 ]; then
  log "building image $IMAGE_TAG"
  if command -v nerdctl >/dev/null 2>&1; then
    log "using nerdctl"
    nerdctl build -t "$IMAGE_TAG" "$ROOT_DIR"
  elif command -v docker >/dev/null 2>&1; then
    log "using docker"
    docker build -t "$IMAGE_TAG" "$ROOT_DIR"
  else
    fail "neither nerdctl nor docker is available to build the image"
  fi
else
  log "skipping image build (--skip-build)"
fi

KUBECONFIG_PATH="${KUBECONFIG:-$HOME/.kube/config}"
[ -f "$KUBECONFIG_PATH" ] || fail "kubeconfig not found at $KUBECONFIG_PATH"
export KUBECONFIG="$KUBECONFIG_PATH"

choose_context() {
  local requested="$REQUESTED_CONTEXT"
  if [ -n "$requested" ]; then
    echo "$requested"
    return
  fi

  local contexts
  contexts=$(kubectl config get-contexts -o name 2>/dev/null || true)
  [ -n "$contexts" ] || fail "no kubectl contexts found; configure your cluster"

  local detected
  detected=$(printf "%s\n" "$contexts" | grep -Ei 'rancher|docker-desktop|kind' | head -n1 || true)
  if [ -n "$detected" ]; then
    echo "$detected"
    return
  fi

  local count
  count=$(printf "%s\n" "$contexts" | sed -n '$=')
  if [ "$count" -eq 1 ]; then
    printf "%s\n" "$contexts"
    return
  fi

  echo "Available kube contexts:" >&2
  printf "%s\n" "$contexts" | cat -n >&2
  read -rp "Select context number to use: " selection
  if ! printf "%s" "$selection" | grep -Eq '^[0-9]+$'; then
    fail "invalid selection"
  fi
  if [ "$selection" -lt 1 ] || [ "$selection" -gt "$count" ]; then
    fail "selection out of range"
  fi
  printf "%s\n" "$contexts" | sed -n "${selection}p"
}

CONTEXT="$(choose_context)"
[ -n "$CONTEXT" ] || fail "unable to determine kube context"

log "using kube context: $CONTEXT"
kubectl config use-context "$CONTEXT" >/dev/null

pushd "$ROOT_DIR/terraform" >/dev/null

log "initializing terraform"
terraform init -input=false >/dev/null

log "applying terraform (databases, cache, kafka, filebeat, service)"
terraform apply -auto-approve -var "kubeconfig=$KUBECONFIG_PATH"

log "waiting for deployment rollout"
DEPLOY="$(kubectl -n "$NS" get deploy -l app.kubernetes.io/name=order-service -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || true)"
if [ -z "$DEPLOY" ]; then
  kubectl -n "$NS" get deploy >&2 || true
  fail "order-service deployment not found after terraform apply"
fi

kubectl -n "$NS" rollout status "deployment/$DEPLOY" --timeout=180s

SVC="$(kubectl -n "$NS" get svc -l app.kubernetes.io/name=order-service -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || true)"
if [ -z "$SVC" ]; then
  kubectl -n "$NS" get svc >&2 || true
  fail "order-service service not found"
fi

log "deployment ready. service: $SVC"

if [ "$PORT_FORWARD" -eq 1 ]; then
  log "port-forwarding http://localhost:8100 -> $SVC (Ctrl+C to stop)"
  kubectl -n "$NS" port-forward "svc/$SVC" 8100:8100
else
  log "port-forward skipped (--no-port-forward)"
fi

popd >/dev/null
