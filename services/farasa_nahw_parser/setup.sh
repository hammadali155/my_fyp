#!/usr/bin/env bash
# Install the Farasa Nahw parser sidecar's own Python environment.
#
# NOTE: Farasa and ArabicRBGParser artifacts are NOT vendored and NOT downloaded
# by this script. Research-purpose-only license (QCRI); non-research use requires
# contacting QCRI. Required manual artifacts are listed at the end.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HERE/.venv"

if command -v uv >/dev/null 2>&1; then
  uv venv --clear "$VENV"
  uv pip install --python "$VENV/bin/python" -r "$HERE/requirements.txt"
else
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install --upgrade pip
  "$VENV/bin/pip" install -r "$HERE/requirements.txt"
fi

echo
echo "Farasa Nahw parser sidecar environment ready."
echo "Start with: $VENV/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8766"
echo
echo "=============================================================="
echo "RESEARCH-PURPOSE-ONLY LICENSE"
echo "QCRI FARASA package for processing Arabic text is being made"
echo "public for research purpose only. For non-research use, contact"
echo "QCRI (Kareem M. Darwish <kdarwish@hbku.edu.qa>,"
echo "Hamdy Mubarak <hmubarak@hbku.edu.qa>,"
echo "Ahmed Abdelali <aabdelali@hbku.edu.qa>)."
echo "ArabicRBGParser inherits this constraint. Do NOT vendor jars/models."
echo "=============================================================="
echo
echo "Required manual artifacts (research license, not vendored):"
echo "# 1. Download FarasaSegmenterJar.jar and FarasaPOSJar.jar into dist/lib/"
echo "# 2. Download arabic.model.farasa.107 into src/data/"
echo "# 3. Build/download RBGParserWrapper.jar as documented by ArabicRBGParser"
echo
echo "Notes:"
echo "- QCRI jars may require free registration at https://farasa.qcri.org"
echo "  (no anonymous public mirror). Farasa: https://github.com/qcri/Farasa"
echo "- ArabicRBGParser: https://github.com/qcri/ArabicRBGParser (new_label branch);"
echo "  build RBGParserWrapper.jar as documented upstream."
echo "- Pretrained model: http://alt.qcri.org/resources/arabic_parser/arabic.model.farasa.107"
echo "- Java 8+ runtime required (JAVA_BIN)."
echo "- Point FARASA_JAR_PATH at dist/RBGParserWrapper.jar (default: $HERE/dist/RBGParserWrapper.jar)."
echo "- RBGParserWrapper resolves data/arabic.model.farasa.107 and unimap/arabic.uni.map"
echo "  relative to its working directory; set FARASA_WORK_DIR accordingly."
echo "- FARASA_TIMEOUT_SECONDS controls the per-request subprocess timeout."
