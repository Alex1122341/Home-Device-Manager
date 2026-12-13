"""Interactive desktop bench. Refuse elevated launches before any task runs."""

import os, sys, unittest
from pathlib import Path
from onecontrol.core.windows_check import standard_user


def main():
    log = Path("data")
    log.mkdir(exist_ok=True)
    with (log / "diagnostics.txt").open("w") as output:
        if not standard_user():
            print("REFUSED: requires non-elevated Windows user", file=output)
            return 1
        print("Non-elevated Windows process, isolated test DB", file=output, flush=True)
        os.environ["HDM_WINDOWS_LAB"] = "1"
        suite = unittest.defaultTestLoader.loadTestsFromName(
            "onecontrol.deployment.test_dual"
        )
        result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
        return int(not result.wasSuccessful() or bool(result.skipped))


if __name__ == "__main__":
    sys.exit(main())
