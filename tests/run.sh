#!/usr/bin/env bash
# Runs the tests in a container. No handheld is needed or used.
set -euo pipefail
PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
docker build -q --platform linux/arm64 -t ktr2-lite-test - >/dev/null <<'D'
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
RUN apt-get update && apt-get install -y --no-install-recommends busybox-static e2fsprogs python3 && rm -rf /var/lib/apt/lists/*
D
# --privileged: the simulated handheld remounts its root.
exec docker run --rm --privileged --platform linux/arm64 -e PYTHONDONTWRITEBYTECODE=1 \
    -v "$repo:/repo:ro" ktr2-lite-test python3 -m unittest discover -s /repo/tests "$@"
