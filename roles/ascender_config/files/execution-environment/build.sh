#!/bin/bash
# Build the execution environment image with ansible-builder.
# Usage: build.sh <work-dir> <image-tag> [collections-file]
# Every input is pinned in this directory (base image digest, ansible-core, sops, Python packages, collections.yml);
# the optional third argument replaces the collections file of the build.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
work=$1
tag=$2
collections=${3:-$here/collections.yml}

ctx="$work/context"
rm -rf "$ctx"
mkdir -p "$ctx"
cp "$here/execution-environment.yml" "$here/requirements.txt" "$ctx/"
# ansible-builder reads the collections from requirements.yml inside the context.
cp "$collections" "$ctx/requirements.yml"

cd "$ctx"
ansible-builder build \
  --file "$ctx/execution-environment.yml" \
  --context "$ctx/_build" \
  --container-runtime podman \
  --tag "$tag" \
  --verbosity 2
