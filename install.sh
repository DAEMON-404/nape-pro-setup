#!/bin/bash
# Sets up a Keychron Nape Pro on this Mac. Safe to run again: after `git pull` it puts the newer version to use.
#
#   ./install.sh                asks a few questions, and once more before it writes to the trackball
#   ./install.sh --yes          takes the usual answers
#   ./install.sh --no-device    leaves the trackball alone
#
# It compiles the programs in mac/, links the command nape, and starts the app now and at every login.
# ./uninstall.sh takes all of that away again.
set -euo pipefail
unset CDPATH

say()   { printf '%s\n' "$*"; }
stop()  { printf 'Stopped: %s\n' "$*" >&2; exit 1; }
usage() { sed -n '2,9s/^# \{0,1\}//p' "$0"; }
quoted() { case "$1" in *[!A-Za-z0-9_./-]*) local q="'\\''"; printf %s "'${1//\'/$q}'" ;; *) printf %s "$1" ;; esac; }      # printf %q takes an Ü apart
typed() { case "$1" in "$HOME"/*) printf '~/'; quoted "${1#"$HOME"/}" ;; *) quoted "$1" ;; esac; }      # a path the way somebody types it

yes="" leave=""
for option in "$@"; do
  case "$option" in
    --yes) yes=--yes ;;
    --no-device) leave=--no-device ;;
    --help) usage; exit ;;
    *) usage >&2; exit 2 ;;
  esac
done
[ -n "$yes" ] || [ -t 0 ] || leave=--no-device            # nobody is there to ask
[ -z "$leave" ] || yes=--yes

# ---- what it needs ----
[ "$(id -u)" != 0 ] || stop "run this without sudo. It needs no special rights"
[ "$(uname)" = Darwin ] || stop "this is for a Mac"
version="$(sw_vers -productVersion)"
[ "${version%%.*}" -ge 14 ] || stop "this needs macOS 14 or newer, and you have $version"
# This comes first: as long as they are missing, swiftc and python3 only open a window.
xcode-select -p >/dev/null 2>&1 || stop "Apple's command line tools are missing. Run  xcode-select --install  and then this again"
for tool in swiftc /usr/bin/python3; do
  said="$("$tool" --version 2>&1)" || stop "$tool doesn't work. It says: $said"
done

cd "$(dirname "$0")"; here="$(pwd -P)"; home="$(cd "$HOME" && pwd -P)"
shopt -s nocasematch                                      # after `cd ~/downloads` that is what the folder is called
case "$here/" in
  "$home/Desktop/"*|"$home/Documents/"*|"$home/Downloads/"*|"$home/Library/Mobile Documents/"*|"$home/Library/CloudStorage/"*)
    to="$HOME/nape-pro-setup"; n=2
    while [ -e "$to" ]; do to="$HOME/nape-pro-setup-$n"; n=$((n + 1)); done
    stop "macOS keeps programs in the background out of this folder, so the app wouldn't work here. Move it and start again there:
  mv $(typed "$here") $(typed "$to") && $(typed "$to/install.sh")" ;;
esac
shopt -u nocasematch

# ---- the programs ----
mac/build.sh --check >/dev/null || say "Compiling the programs. That takes half a minute or so."
mac/build.sh || stop "the programs can't be compiled, and the lines above say why. Nothing else was changed"

# ---- the command nape ----
# Another project has a command of that name too, and that one stays. Is this one here ours, or that of another copy of this folder?
ours() { local to; to="$(readlink "$1" || echo "$1")"; [ -e "${to%/*}/../settings.default.toml" ]; }
nape="$(typed "$here/bin/nape")"; there="$(command -v nape || true)"; hint=""
if [ "$there" = "$here/bin/nape" ]; then nape=nape
elif [ -n "$there" ] && ! ours "$there"; then say "left      $(typed "$there"). That is another program, so the one for the trackball is $nape"
else
  hint="To type only nape, put $(typed "$here/bin") into your PATH"
  case "${SHELL:-}" in */zsh) hint="To type only nape, run the next line once and open a new window:
echo $(quoted "export PATH=$(typed "$here/bin"):\$PATH") >> ~/.zshrc" ;; esac
  for place in ${there:+"$there"} "$HOME/.local/bin/nape" "$HOME/bin/nape" /opt/homebrew/bin/nape /usr/local/bin/nape; do
    case ":$PATH:" in *":${place%/nape}:"*) ;; *) continue ;; esac
    if [ -w "${place%/nape}" ] && { [ ! -e "$place" ] || { [ -L "$place" ] && ours "$place"; }; }; then
      ln -sfn "$here/bin/nape" "$place"; say "linked    $(typed "$place")"
      nape=nape hint=""; break
    fi
  done
fi

# ---- the settings, and the trackball ----
ready=yes
if [ ! -e settings.toml ]; then
  bin/nape setup $yes $leave || ready=no
  [ -e settings.toml ] || exit 1                          # it has said why
elif [ -z "$leave" ]; then
  answer=y
  if [ -z "$yes" ] && [ ! -e made/app.json ] && build/napectl status >/dev/null 2>&1; then      # settings.toml isn't in use, and somebody may want that
    printf 'Put settings.toml on the trackball now? What is on it is saved first. [Y/n] '; read -r answer || { say ""; exit 1; }
  fi
  case "$answer" in [nN]*) ready=later ;; *) bin/nape apply || ready=no ;; esac
fi

# ---- the app, now and at every login ----
label=io.github.daemon-404.nape-pro-setup; me="gui/$(id -u)"; item="$HOME/Library/LaunchAgents/$label.plist"
mkdir -p "${item%/*}"
cat > "$item" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array><string>$(printf %s "$here" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')/build/Nape.app/Contents/MacOS/Nape</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ProcessType</key><string>Interactive</string>
</dict></plist>
PLIST
launchctl bootout "$me/$label" 2>/dev/null || true
for try in 1 2 3 4 5; do                                  # the one that ran before may need a moment to go
  if launchctl bootstrap "$me" "$item" 2>/dev/null; then break; fi
  [ "$try" != 5 ] || stop "the app doesn't start. This may say why: launchctl bootstrap $me $(typed "$item")"
  sleep 0.5
done
say "started   build/Nape.app, and it starts at every login. macOS may show a note about that"

# ---- what to do first ----
where() { plutil -extract "where.$1" raw made/app.json 2>/dev/null || say "$nape $1"; }
say ""
if [ "$ready" = yes ] && [ -e made/app.json ]; then
  say "Ready. For the cheat sheet: $(where sheet). For the ring: $(where ring)."
  say "A + means: press both at the same moment."
elif [ "$ready" = no ] && build/napectl status >/dev/null 2>&1; then say "One thing is left. The line with the ✗ above says what. After that, run  $nape apply"
else say "One thing is left. The buttons aren't on the trackball yet: make sure its cable is in and run  $nape apply"; fi
say "Your settings are in $(typed "$here/settings.toml"). Change them there and save."
say "If something seems wrong: $nape"
say "To take all of this away again: $(typed "$here/uninstall.sh")"
[ -z "$hint" ] || say "$hint"
