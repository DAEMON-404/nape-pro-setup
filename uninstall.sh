#!/bin/bash
# Takes away what install.sh put on this Mac: the app that starts at login, and the command nape.
# This folder stays as it is, with your settings and the backups of the trackball in it.
#
#   ./uninstall.sh           asks whether the trackball should be as it was before
#   ./uninstall.sh --yes     puts it back without asking
#   ./uninstall.sh --keep    leaves the buttons on the trackball as they are
set -euo pipefail
unset CDPATH

say()   { printf '%s\n' "$*"; }
stop()  { printf 'Stopped: %s\n' "$*" >&2; exit 1; }
usage() { sed -n '2,7s/^# \{0,1\}//p' "$0"; }
quoted() { case "$1" in *[!A-Za-z0-9_./-]*) local q="'\\''"; printf %s "'${1//\'/$q}'" ;; *) printf %s "$1" ;; esac; }      # printf %q takes an Ü apart
typed() { case "$1" in "$HOME"/*) printf '~/'; quoted "${1#"$HOME"/}" ;; *) quoted "$1" ;; esac; }      # a path the way somebody types it

back=ask; [ -t 0 ] || back=no                             # nobody is there to ask
case "${1:-}" in
  "") ;;
  --yes) back=yes ;;
  --keep) back=no ;;
  --help) usage; exit ;;
  *) usage >&2; exit 2 ;;
esac
[ "$(id -u)" != 0 ] || stop "run this without sudo. It needs no special rights"
cd "$(dirname "$0")"; here="$(pwd -P)"
label=io.github.daemon-404.nape-pro-setup; item="$HOME/Library/LaunchAgents/$label.plist"
runs="$(plutil -extract ProgramArguments.0 raw "$item" 2>/dev/null || true)"
other=""; [ ! -e "$runs" ] || [ "$runs" -ef "$here/build/Nape.app/Contents/MacOS/Nape" ] || other="${runs%/build/*}"      # a newer copy of all this, say

# ---- the trackball ----
if [ ! -e backups/first.json ]; then back=nothing         # nothing from here is on it
elif [ -n "$other" ]; then back=no                        # what is on it now is from there
elif [ "$back" != no ] && ! why="$(build/napectl status 2>&1 >/dev/null)"; then
  say "What was on the trackball can't be put back now: ${why#napectl: }"; back=no
elif [ "$back" = ask ]; then
  printf 'Put back what was on the trackball before? [Y/n] '; read -r answer || { say ""; exit 1; }
  case "$answer" in [nN]*) back=no ;; *) back=yes ;; esac
fi
if [ "$back" = yes ]; then NAPE_LEAVING=1 bin/nape restore || stop "nothing was taken away. To go on without that: $(typed "$here/uninstall.sh") --keep"; fi

# ---- the app ----
if [ -n "$other" ]; then say "left      the trackball and the app as they are. They belong to $(typed "$other") now"
else
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  [ "$back" != no ] || build/napectl mode 1 >/dev/null 2>&1 || true      # or every app gets the buttons of this terminal from now on
  rm -f "$item"
  defaults delete "$label" >/dev/null 2>&1 || true        # where its windows were, and what you practised
  say "stopped   the app, and it doesn't start at login any more"
fi

# ---- the command nape ----
for place in "$(command -v nape || true)" "$HOME/.local/bin/nape" "$HOME/bin/nape" /opt/homebrew/bin/nape /usr/local/bin/nape; do
  # Ours. After this folder was moved the link leads nowhere, to the folder that the login item names.
  if [ -L "$place" ] && { [ "$place" -ef bin/nape ] || { [ ! -e "$place" ] && [ "$(readlink "$place")" = "${runs%/build/*}/bin/nape" ]; }; }; then rm -f "$place"; say "removed   $(typed "$place")"; fi
done

say ""
if [ "$back" = no ]; then
  [ -n "$other" ] || say "The buttons are still on the trackball. Those for the ring, the app switcher, the cheat sheet, the tabs on the wheel, and for opening or quitting something don't work without the app."
  say "To put back what was on it before: $(typed "$here/bin/nape") restore"
  say "Keep $(typed "$here") until then, because that is in it."
else say "You can throw away $(typed "$here") now. Your settings and the backups of the trackball are in it."; fi
