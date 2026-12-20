#!/usr/bin/env bash
# Exercise the release control flow without a Docker daemon or production credentials.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sed -e "s|^cd /var/www/cad-platform|cd $work|" -e "s|/run/lock/cad-release.lock|$work/lock|" infra/cad-release > "$work/run"
export LOG="$work/log" PATH="$work:$PATH"
cat > "$work/docker" <<'MOCK'
#!/bin/bash
echo "$CAD_REGISTRY $CAD_RELEASE $*" >> "$LOG"
case " $* " in
  *" pull "*) [[ $MODE != pull-failure ]] ;;
  *" ps -q "*) echo example ;;
  *" inspect "*) echo sha256:example ;;
  *" up "*) [[ $MODE == success || ( $MODE == unhealthy && $CAD_RELEASE == previous ) ]] ;;
esac
MOCK
chmod +x "$work/docker"
sha=$(printf 'a%.0s' {1..64})
check() {
  local status=0
  : > "$LOG"
  MODE=$1 bash "$work/run" <<<"$2" > "$work/result" 2>&1 || status=$?
  [[ $status == "$3" ]]
}
check success 'bad-id' 2
[[ ! -s $LOG ]]
check pull-failure "$sha" 1
! grep -q ' up ' "$LOG" || exit 1
check success "$sha" 0
[[ $(grep -c 'image tag' "$LOG") == 5 && $(grep -c ' up ' "$LOG") == 1 ]]
check unhealthy "$sha" 1
grep -q '^cad-rollback previous .* up ' "$LOG"
grep -q 'images restored' "$work/result"
check failed-rollback "$sha" 2
grep -q 'Rollback failed' "$work/result"
echo "Release simulation passed"
