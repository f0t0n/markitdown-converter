#!/bin/sh
# Installs or updates convert-to-markdown (SPEC.md, Install, update, uninstall): downloads the
# newest release and hands over to that release's own installer. No GitHub login, no sudo, no
# options.
# README's install command runs this from main, so a push here is live at once, and this address
# must keep working: never move or rename this file.
set -eu

repo=https://github.com/f0t0n/markitdown-converter

fail() {
  echo "convert-to-markdown install: error: $*" >&2
  exit 1
}

main() {
  case ${HOME:-} in
    /*) ;;
    *) fail "HOME is not set to an absolute path" ;;
  esac

  # GitHub redirects this to the newest release's page, whose address ends in its tag.
  url=$(curl -fsSL --proto '=https' -o /dev/null -w '%{url_effective}' "$repo/releases/latest") ||
    fail "can't reach $repo"
  tag=${url##*/}
  printf '%s\n' "$tag" | grep -Eqx 'v[0-9]+\.[0-9]+\.[0-9]+' || fail "no release found at $repo"

  # The installer runs only from this folder. mkdir without -p: two installs can't share it.
  new=$HOME/.local/share/convert-to-markdown.new
  mkdir -p "${new%/*}"
  # Signals wait until the folder is known to be ours, and so ours to remove.
  trap '' INT TERM HUP
  mkdir "$new" ||
    fail "can't create the folder above; if it is left from an install that was cut off, and no other install is running, run this, then try again: rm -r '$new'"
  trap 'rm -rf "$new"; exit 130' INT TERM HUP

  # A download that is cut off can still hold install, so tar has to succeed too.
  if ! curl -fsSL --proto '=https' "$repo/archive/refs/tags/$tag.tar.gz" |
    tar -xz --strip-components=1 -C "$new" || [ ! -f "$new/install" ]; then
    rm -rf "$new"
    fail "downloading $tag failed: try again"
  fi

  # From here on the folder is the installer's. exec drops the trap above and leaves nothing of
  # this script running that could remove a folder another install creates later.
  exec "$new/install" "$tag" </dev/null
}

# The last line, so that a script cut off on the way here does nothing.
main
