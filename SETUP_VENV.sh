#!/usr/bin/env sh
set -e

VENV_DIR=".AudioBookMapsVenv"

echo ""
echo "  AudioBook Maps - venv setup"
echo "  -----------------------------------------"

# If the venv exists but its Python isn't a working Linux binary (e.g. it was
# created by Windows Python), blow it away and start fresh.
if [ -d "$VENV_DIR" ]; then
    if ! "$VENV_DIR/bin/python" --version > /dev/null 2>&1; then
        echo "  [warn] Existing venv is not usable from WSL — recreating it ..."
        rm -rf "$VENV_DIR"
    else
        echo "  [skip] $VENV_DIR already exists and is usable"
    fi
fi

if [ ! -d "$VENV_DIR" ]; then
    echo "  [1/3] Creating $VENV_DIR ..."
    python3 -m venv "$VENV_DIR"
    echo "        done."
else
    echo "  [1/3] Skipped (already exists)"
fi

echo "  [2/3] Upgrading pip ..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip --quiet
echo "        done."

echo "  [3/3] Installing requirements.txt ..."
"$VENV_DIR/bin/pip" install -r requirements.txt --quiet
echo "        done."

echo ""
echo "  Setup complete."
echo "  Activate:  source .AudioBookMapsVenv/bin/activate"
echo "  Launch:    ./START.sh"
echo ""
