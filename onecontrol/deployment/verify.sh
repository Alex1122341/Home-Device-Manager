set -eu
node --test test/connect.test.mjs test/rc.test.mjs
python -m unittest onecontrol.core.test_discovery onecontrol.deployment.test_rc -v
