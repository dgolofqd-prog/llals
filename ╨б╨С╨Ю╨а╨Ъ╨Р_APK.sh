#!/usr/bin/env bash
set -euo pipefail
python3 -m pip install --user "buildozer>=1.5.0" "cython<3"
~/.local/bin/buildozer android debug
printf '\nAPK создан в папке bin/\n'
