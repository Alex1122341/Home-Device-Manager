set -eu
cd "$(dirname "$0")/../.."
python3.12 -m venv .venv
npm ci --ignore-scripts --no-audit --no-fund
.venv/bin/python -m pip install -r onecontrol/core/requirements.txt -r onecontrol/integrations/requirements.txt
