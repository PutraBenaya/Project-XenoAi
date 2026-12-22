#!/usr/bin/env bash
set -euo pipefail
umask 077
stage=$(mktemp -d)
trap 'python -c "import shutil,sys; shutil.rmtree(sys.argv[1])" "$stage"' EXIT
curl -fLsS https://github.com/PutraBenaya/Project-XenoAi/releases/download/v1.9.3/xenoai-termux-v1.9.3.zip -o "$stage/package.zip"
(cd "$stage" && echo '3102d826cfe94906667025f51b0aa0bfffa1921c0e468a70d60dd5f140c6de6b  package.zip' | sha256sum -c -)
python -m zipfile -e "$stage/package.zip" "$stage"
python "$stage/update_termux.py"
