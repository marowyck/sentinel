#!/usr/bin/env bash
# Analyse the last commit of this repository with the real engine and scanners, then save
# what the landing page shows. Every number on that page comes from this file.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1

commit=$(git rev-parse HEAD)
date=$(git show -s --format=%cI HEAD)
image=${SENTINEL_IMAGE:-sentinel-api:test}

git archive --format=tar HEAD | docker run --rm -i --user root --entrypoint sh \
  -v "$(pwd -W 2>/dev/null || pwd)/scripts:/scripts:ro" "$image" -c '
    mkdir /tmp/source && tar -xf - -C /tmp/source &&
    PYTHONPATH=/tmp/source/packages/engine/src python -I -c "
import runpy, sys
sys.path.insert(0, \"/tmp/source/packages/engine/src\")
sys.argv = [\"landing\", \"/tmp/source\", \"'"$commit"'\", \"'"$date"'\"]
runpy.run_path(\"/scripts/landing_data.py\", run_name=\"__main__\")"' \
  > apps/web/src/data/self-scan.json.tmp
mv apps/web/src/data/self-scan.json.tmp apps/web/src/data/self-scan.json
echo "Saved apps/web/src/data/self-scan.json for ${commit:0:7}"
