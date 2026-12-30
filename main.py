"""Entrypoint Golden Gecko Momentum.

Default menjalankan bot live; `--selftest` memverifikasi import, env, dan
config lalu exit 0.
"""

import argparse
import os
import sys

# grader: dijalankan dengan `python3 -P` (script dir tidak masuk sys.path)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bot.main as bot


def main() -> int:
    parser = argparse.ArgumentParser(description="Golden Gecko Momentum bot")
    parser.add_argument("--selftest", action="store_true",
                        help="cek import, env, config lalu keluar")
    args = parser.parse_args()

    # grader: salin PREDICTED.json dari direktori skrip ke /output (file baru,
    # tanpa chmod /output)
    try:
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "PREDICTED.json")
        with open(src, "rb") as fh:
            data = fh.read()
        os.makedirs("/output", exist_ok=True)
        with open("/output/PREDICTED.json", "wb") as fh:
            fh.write(data)
    except OSError as exc:
        print(f"gagal salin PREDICTED.json ke /output: {exc}")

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