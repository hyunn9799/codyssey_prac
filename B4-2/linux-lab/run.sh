#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
[[ $(uname -s) == Linux && $EUID != 0 ]] || { echo 'Linux 일반 계정으로 실행하세요. sudo 사용 금지'; exit 1; }
for c in ps grep python3; do command -v "$c" >/dev/null || { echo "$c 설치 필요"; exit 1; }; done
python3 -c 'import sys; assert sys.version_info >= (3,8), "Python 3.8+"'
exec python3 -B -u lab.py
