#!/bin/sh
# Backend tests under the Firebase emulators (test project only). Extra arguments go to pytest.
cd "$(dirname "$0")"
if [ -x backend/.venv/Scripts/python.exe ]; then  # Windows: the script runs under cmd.exe
  PY='backend\.venv\Scripts\python.exe'
else
  PY='uv run --frozen --directory backend python'
fi
exec firebase emulators:exec --only auth,firestore --project demo-fid-affiliate-hub \
  "$PY -m pytest -q -p no:cacheprovider --rootdir backend -c backend/pyproject.toml $*"
