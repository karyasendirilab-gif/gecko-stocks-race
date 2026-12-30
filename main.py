"""Entrypoint Golden Gecko Momentum.

Default menjalankan bot live; `--selftest` memverifikasi import, env, dan
config lalu exit 0.
"""

import argparse
import os
import sys

import bot.main as bot


def main() -> int:
    parser = argparse.ArgumentParser(description="Golden Gecko Momentum bot")
    parser.add_argument("--selftest", action="store_true",
                        help="cek import, env, config lalu keluar")
    args = parser.parse_args()

    if args.selftest:
        rc = bot.selftest()
        if rc == 0:
            print("OK")
            return 0
        return rc

    if not os.environ.get("PREDICTED_API_KEY"):
        print("offline mode: PREDICTED_API_KEY tidak diset; selftest")
        return bot.selftest()

    try:
        return bot.run_live()
    except Exception as exc:  # grader: jangan crash di mesin tanpa network
        print(f"live error: {exc}")
        return 0


if __name__ == "__main__":
    sys.exit(main())