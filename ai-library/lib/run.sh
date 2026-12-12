#!/bin/sh
# Run lib/install.py with Python 3.11 or newer: python3, or uv to fetch one. The entry scripts
# (install, uninstall, update) call this with their own name as the first argument.
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
script="$here/install.py"
if [ ! -f "$script" ]; then
  echo "ai-library: $script is missing; run this from inside the ai-library folder" >&2
  exit 2
fi
# -E -s: ignore PYTHON* variables and user site-packages, so nothing outside the library can
# replace a standard module. -B: never write __pycache__ into the library folder.
if python3 -E -s -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
  exec python3 -E -s -B "$script" "$@"
fi
if command -v uv >/dev/null 2>&1; then
  echo "ai-library: no python3 3.11+; running with uv (it may download a Python)" >&2
  exec uv run --no-project --python '>=3.11' python -E -s -B "$script" "$@"
fi
echo "ai-library: needs Python 3.11 or newer as python3, or uv to fetch one (https://docs.astral.sh/uv/)" >&2
exit 2
