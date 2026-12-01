#!/usr/bin/env bash
# Build the image and roll it out to the cluster (kubectl context must already be set).
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:-$(git rev-parse --short HEAD 2>/dev/null || date +%s)}"
IMAGE="${IMAGE:-payments-api-gateway}:$TAG"
docker build -t "$IMAGE" .
sed "s#IMAGE_PLACEHOLDER#$IMAGE#" k8s/deployment.yaml | kubectl apply -f -
kubectl apply -f k8s/service.yaml
kubectl rollout status deployment/payments-api --timeout=120s
