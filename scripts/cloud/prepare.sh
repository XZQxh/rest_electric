#!/usr/bin/env bash
# Install only the isolated exporter. No timers, network calls or credentials.
set -euo pipefail
cd "$(dirname "$0")/../.."
dest=/opt/rest_electric_cloud
install -d -o root -g restelec -m 0750 "$dest" "$dest/src" "$dest/src/rest_electric"
for module in __init__ clock errors models store usage cloud_sync; do
    install -m 0640 -o root -g restelec "src/rest_electric/$module.py" "$dest/src/rest_electric/"
done
if [[ ! -e "$dest/cloud.toml" ]]; then
    install -m 0640 -o root -g restelec scripts/cloud/cloud.example.toml "$dest/cloud.toml"
fi
