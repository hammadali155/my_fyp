#!/usr/bin/env bash
# Install the CamelParser2.0 sidecar dependencies and models.
# Everything large (venv, clone, models) is git-ignored.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CAMEL_REPO="${CAMEL_REPO:-https://github.com/CAMeL-Lab/camel_parser.git}"
CAMEL_PIN="${CAMEL_PIN:-66f29f7e34e3b5b38780d08bd56cf481635bf1c6}"
VENDOR="$HERE/vendor/camel_parser"
VENV="$HERE/.venv"
MODEL_FILE="$VENDOR/models/CAMeLBERT-CATiB-biaffine.model"

# Slow links time out on individual chunks; give the download room to breathe.
export HF_HUB_DOWNLOAD_TIMEOUT="${HF_HUB_DOWNLOAD_TIMEOUT:-300}"

uv python install 3.11

if [ ! -d "$VENDOR/.git" ]; then
  mkdir -p "$HERE/vendor"
  git clone "$CAMEL_REPO" "$VENDOR"
fi
git -C "$VENDOR" fetch --quiet origin "$CAMEL_PIN" || true
git -C "$VENDOR" checkout --quiet "$CAMEL_PIN"

# Re-installing from scratch wipes a working environment; only build it when
# the imports the sidecar needs are missing.
if ! "$VENV/bin/python" -c 'import torch, camel_tools, fastapi' >/dev/null 2>&1; then
  uv venv --clear --python 3.11 "$VENV"

  # Install a CPU-only torch first: the default PyPI wheel pulls ~2 GB of CUDA
  # packages this 3.8 GB machine cannot afford, and the CPU build satisfies the
  # pinned `torch==2.0.1` requirement.
  uv pip install --python "$VENV/bin/python" \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    "torch==2.0.1+cpu"

  # The pinned camel-kenlm (2025.4.8) has no cp311 wheel and needs Boost headers;
  # a newer release ships manylinux wheels and satisfies camel_tools.
  uv pip install --python "$VENV/bin/python" "camel-kenlm==2026.2.7"

  grep -v '^camel-kenlm==' "$VENDOR/requirements.txt" > "$HERE/vendor/requirements-no-kenlm.txt"
  uv pip install --python "$VENV/bin/python" -r "$HERE/vendor/requirements-no-kenlm.txt"
  uv pip install --python "$VENV/bin/python" fastapi "uvicorn[standard]" pytest httpx
fi

if ! "$VENV/bin/python" -c 'from camel_tools.morphology.database import MorphologyDB; MorphologyDB.builtin_db()' >/dev/null 2>&1; then
  "$VENV/bin/camel_data" -i morphology-db-msa-r13
fi

# Only the CATiB parser model is needed; download_models.py would also fetch
# the 445 MB UD model. hf_hub_download resumes partial files, and the loop
# survives a dropped connection.
if [ ! -f "$MODEL_FILE" ]; then
  for attempt in $(seq 1 20); do
    if "$VENV/bin/python" - "$VENDOR/models" <<'PY'
import sys
from huggingface_hub import hf_hub_download

hf_hub_download(
    repo_id="CAMeL-Lab/camelbert-catib-parser",
    filename="CAMeLBERT-CATiB-biaffine.model",
    local_dir=sys.argv[1],
)
PY
    then
      break
    fi
    echo "model download attempt $attempt failed; retrying..." >&2
    sleep 5
  done
fi
if [ ! -f "$MODEL_FILE" ]; then
  echo "CATiB model download failed after retries." >&2
  exit 1
fi

echo "CamelParser sidecar environment ready."
echo "Start with: $VENV/bin/python $HERE/app.py"
