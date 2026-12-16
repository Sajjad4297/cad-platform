#!/usr/bin/env bash
# Run only against a local stack that can be interrupted.
set -euo pipefail
cd "$(dirname "$0")/.."
base=http://127.0.0.1:${CAD_PORT:-8731}/jobs
submit() {
    curl -fsS -H 'Content-Type: application/octet-stream' --data-binary @examples/plan.dxf "$base/dxf/$1" |
        python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])'
}
wait_for() {
    for _ in {1..120}; do
        state=$(curl -fsS "$base/$1" | python3 -c 'import json,sys;print(json.load(sys.stdin)["state"])')
        if [[ "$state" == "$2" ]]; then return; fi
        if [[ "$state" == failed ]]; then return 1; fi
        sleep .5
    done
    return 1
}
prior=$(submit parser)
wait_for "$prior" complete
before=$(curl -fsS "$base/$prior/result" | sha256sum)
trap 'docker compose up -d --wait' EXIT
docker compose stop geometry
pending=$(submit geometry)
wait_for "$pending" geometry
docker compose up -d --force-recreate --wait
trap - EXIT
wait_for "$pending" complete
curl -fsS "$base/$pending/result" | python3 -c 'import json,sys; assert json.load(sys.stdin)["faces"][0]["area"] == 20'
test "$before" = "$(curl -fsS "$base/$prior/result" | sha256sum)"
echo "Queued job recovered and previous result unchanged"
docker compose ps
