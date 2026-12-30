"""Entrypoint Golden Gecko Momentum.

Default menjalankan bot live; `--selftest` memverifikasi import, env, dan
config lalu exit 0.
"""

import argparse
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

    return bot.run_live()


if __name__ == "__main__":
    sys.exit(main())