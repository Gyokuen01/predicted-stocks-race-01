"""Sandbox entrypoint for predicted-stocks-race-01.

Copies the bind-by-receipt file PREDICTED.json from the repository root
(/bot in the grader sandbox) to /output/PREDICTED.json, byte for byte.
Nothing else is scored from the sandbox run; the live bot is bot.py.
"""

import os
import shutil
import sys


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "PREDICTED.json")
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, "PREDICTED.json")
    with open(src, "rb") as f:
        data = f.read()
    with open(dst, "wb") as f:
        f.write(data)
    print(f"copied {len(data)} bytes to {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
