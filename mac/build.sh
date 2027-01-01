#!/bin/bash
# Compiles what is in mac/ into build/: napectl (talks to the trackball), paint (draws the cheat sheet) and Nape.app.
# Only what has changed since the last time, and what can't be compiled stays as it was.
#
#   mac/build.sh             compile what is behind
#   mac/build.sh --check     only say what that is. Exit code 1 if there is something
#
# NAPE_JOBS is how many compilers run at once (2). NAPE_SWIFT takes the place of the compiler's flags: with -Onone it is quicker.
# NAPE_NO_APP=1 leaves the app out.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/.."
export LC_ALL=C                                           # so that mac/app/*.swift always comes in the same order
flags="${NAPE_SWIFT:--O -suppress-warnings}"
names="napectl paint"; [ -n "${NAPE_NO_APP:-}" ] || names="Nape.app $names"      # the app first, it takes the longest

sources() { if [ "$1" = Nape.app ]; then echo mac/app/*.swift; else echo "mac/$1.swift"; fi; }
mark()    { echo "$1 $(cat mac/build.sh $(sources "$1") | shasum -a 256 | cut -d' ' -f1)"; }      # its line in build/.built
ready()   { [ -e "build/$1" ] && grep -qsxF "$(mark "$1")" build/.built; }

app() {
  local new=build/Nape.app.new/Nape.app said
  rm -rf build/Nape.app.new; mkdir -p "$new/Contents/MacOS"
  cat > "$new/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>io.github.daemon-404.nape-pro-setup</string>
  <key>CFBundleName</key><string>Nape</string>
  <key>CFBundleExecutable</key><string>Nape</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>LSUIElement</key><true/>
</dict></plist>
PLIST
  swiftc $flags -wmo mac/app/*.swift -o "$new/Contents/MacOS/Nape" || return 1
  said="$(NAPE_DIR="$PWD" "$new/Contents/MacOS/Nape" --self-test 2>&1)" || { echo "$said" >&2; echo "Nape.app didn't pass its own test" >&2; return 1; }
  codesign --force --sign - "$new" 2>/dev/null || { echo "Nape.app can't be signed" >&2; return 1; }
  rm -rf build/Nape.app; mv "$new" build/Nape.app; rmdir build/Nape.app.new
}

one() {
  local mark; mark="$(mark "$1")"                         # taken now: a source may be saved again while it compiles
  if [ "$1" = Nape.app ]; then app; else swiftc $flags "mac/$1.swift" -o "build/$1.new" && mv -f "build/$1.new" "build/$1"; fi ||
    { rm -rf "build/$1.new"; echo "failed    build/$1" >&2; return 1; }
  echo "$mark" >> build/.built
  echo "built     build/$1"
}

case "${1:-}" in
  "")
    mkdir -p build; behind=""
    for name in $names; do
      if ready "$name"; then echo "ready     build/$name"; continue; fi
      behind="$behind $name"
      { grep -v "^$name " build/.built 2>/dev/null || true; } > build/.built.new; mv build/.built.new build/.built
    done
    [ -z "$behind" ] || printf '%s\n' $behind | xargs -P "${NAPE_JOBS:-2}" -n 1 mac/build.sh --one ;;
  --one) one "$2" ;;
  --check)
    behind=""
    for name in $names; do ready "$name" || behind="$behind build/$name"; done
    [ -z "$behind" ] || { printf '%s\n' $behind; exit 1; } ;;
  *) sed -n '2,9s/^# \{0,1\}//p' mac/build.sh >&2; exit 2 ;;
esac
