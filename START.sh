#!/usr/bin/env sh
VENV_ACTIVATE=".AudioBookMapsVenv/bin/activate"

if [ ! -f "$VENV_ACTIVATE" ]; then
    echo "  Venv not found. Run ./SETUP_VENV.sh first."
    exit 1
fi

echo ""
echo "  AudioBook Maps"
echo "  Activating .AudioBookMapsVenv ..."
. "$VENV_ACTIVATE"

echo "  Starting server at http://localhost:5000"
echo "  Press Ctrl+C to stop."
echo ""

python app.py
