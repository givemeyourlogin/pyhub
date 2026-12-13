#!/bin/bash
# PyHub - buduje PyHub.app (launcher do kliknięcia, bez kompilacji).
#
# Użycie:
#   bash make_app.sh                  -> ~/Applications/PyHub.app
#   bash make_app.sh /Applications    -> /Applications/PyHub.app
set -e

HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="${1:-$HOME/Applications}"
APP="$DEST/PyHub.app"

if [ ! -f "$HERE/pyhub.py" ]; then
  echo "Nie znaleziono pyhub.py obok make_app.sh" >&2
  exit 1
fi

VERSION="$(grep -m1 '^__version__' "$HERE/pyhub.py" | sed -E 's/.*"([^"]+)".*/\1/')"
VERSION="${VERSION:-1.0.0}"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$HERE/pyhub.py" "$APP/Contents/Resources/pyhub.py"

# --- launcher ---------------------------------------------------------------
# Aplikacje uruchamiane z Docka/Findera nie dziedziczą PATH z terminala,
# więc launcher sam szuka Pythona i wybiera ten z NAJNOWSZYM Tk
# (stare Tk 8.5 z systemowego python3 rysuje puste okno).
cat > "$APP/Contents/MacOS/PyHub" <<'EOF'
#!/bin/bash
DIR="$(cd "$(dirname "$0")/../Resources" && pwd)"
mkdir -p "$HOME/.pyhub"
LOG="$HOME/.pyhub/launch.log"
echo "=== $(date) ===" >> "$LOG"

BEST=""
BESTV="0"

# 1) Ręcznie wskazany Python:  echo /opt/homebrew/bin/python3.13 > ~/.pyhub/python
if [ -f "$HOME/.pyhub/python" ]; then
  FORCED="$(head -1 "$HOME/.pyhub/python")"
  if [ -x "$FORCED" ]; then
    BEST="$FORCED"
    BESTV="wymuszony"
  else
    echo "  ~/.pyhub/python wskazuje nieistniejący plik: $FORCED" >> "$LOG"
  fi
fi

# 2) Automatyczny wybór: Python z najnowszym Tk
if [ -z "$BEST" ]; then
  for PY in \
    /Library/Frameworks/Python.framework/Versions/*/bin/python3 \
    /opt/homebrew/bin/python3 \
    /opt/homebrew/bin/python3.1[0-9] \
    /usr/local/bin/python3 \
    /usr/local/bin/python3.1[0-9] \
    /usr/bin/python3; do
    [ -x "$PY" ] || continue
    # systemowy python3 tylko gdy są Command Line Tools (inaczej wyskoczy okno instalacji)
    if [ "$PY" = "/usr/bin/python3" ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
    V="$("$PY" -c 'import tkinter; print(tkinter.Tcl().eval("info patchlevel"))' 2>/dev/null)"
    echo "  kandydat: $PY -> Tk ${V:-brak tkintera}" >> "$LOG"
    [ -n "$V" ] || continue
    NEWEST="$(printf '%s\n%s\n' "$BESTV" "$V" | sort -V | tail -1)"
    if [ "$NEWEST" = "$V" ] && [ "$V" != "$BESTV" ]; then
      BEST="$PY"
      BESTV="$V"
    fi
  done
fi

if [ -z "$BEST" ]; then
  osascript -e 'display dialog "Nie znaleziono Pythona z tkinterem.\nZainstaluj: brew install python@3.13 python-tk@3.13\n(lub Pythona z python.org)." buttons {"OK"} with icon stop'
  exit 1
fi

echo "  wybrano: $BEST (Tk $BESTV)" >> "$LOG"
exec "$BEST" "$DIR/pyhub.py" >> "$LOG" 2>&1
EOF
chmod +x "$APP/Contents/MacOS/PyHub"

cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>PyHub</string>
  <key>CFBundleDisplayName</key><string>PyHub</string>
  <key>CFBundleIdentifier</key><string>local.pyhub</string>
  <key>CFBundleExecutable</key><string>PyHub</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF

touch "$APP"
echo "Gotowe: $APP  (PyHub $VERSION)"
echo "Log startu: ~/.pyhub/launch.log"
echo "Po aktualizacji pyhub.py uruchom ten skrypt ponownie."
