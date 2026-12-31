#!/usr/bin/env bash
# Starts the add-on, a throwaway Home Assistant and a pretend Supervisor, all in containers. Never touches a real house.
#   bash tests/start.sh         needs the image: docker build -t booklogr-addon booklogr
#   bash tests/start.sh stop
set -euo pipefail
cd "$(dirname "$0")/.."
home="homeassistant/home-assistant:${HOME_ASSISTANT:-2026.12.4}"
work=/tmp/booklogr_test

docker rm -f test-booklogr test-pretend test-home >/dev/null 2>&1 || true
docker volume rm -f test-booklogr-data >/dev/null 2>&1 || true
docker network rm test-hassio >/dev/null 2>&1 || true
[ "${1:-}" = stop ] && exit 0

[ -d "$work" ] && docker run --rm --entrypoint sh -v /tmp:/t "$home" -c "rm -rf /t/booklogr_test"
mkdir -p "$work/shared" "$work/config/custom_components"
cp -r custom_components/booklogr "$work/config/custom_components/"
printf 'homeassistant:\n  name: Test\n  time_zone: America/Detroit\nfrontend:\nconfig:\nlogger:\n  default: warning\n' > "$work/config/configuration.yaml"

docker network create --subnet 172.30.32.0/23 test-hassio >/dev/null
docker run -d --name test-pretend --network test-hassio --ip 172.30.32.2 --network-alias supervisor --entrypoint python \
    -v "$PWD/tests/pretend_house.py:/pretend_house.py:ro" -v "$work/shared:/shared" "$home" /pretend_house.py >/dev/null
docker run -d --name test-booklogr --hostname test-booklogr --network test-hassio -v test-booklogr-data:/data --init \
    -e SUPERVISOR_TOKEN=pretend-supervisor -e DATA_PROVIDER=http://supervisor -e DATA_PROVIDER_FALLBACK=http://supervisor booklogr-addon >/dev/null
docker run -d --name test-home --network test-hassio --ip 172.30.32.10 -v "$work/config:/config" "$home" >/dev/null
for _ in $(seq 90); do
    [ -f "$work/shared/discovery.json" ] && curl -sf --noproxy '*' http://172.30.32.10:8123/api/onboarding >/dev/null && cp "$work/shared/discovery.json" "$work/config/" && echo "Ready" && exit 0
    [ -n "$(docker ps -q -f name=test-booklogr)" ] || break
    sleep 1
done
docker logs test-booklogr | tail -40
docker logs test-home | tail -40
exit 1
