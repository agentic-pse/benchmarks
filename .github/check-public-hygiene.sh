#!/usr/bin/env bash
# Reject local home paths and references to non-public repositories in tracked files.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

found=0
check() {
  local message="$1" status=0
  shift
  git grep -nIP "$@" || status=$?
  (( status <= 1 )) || exit "$status"
  if (( status == 0 )); then
    printf '%s\n' "$message" >&2
    found=1
  fi
}

check 'Local home path found; use ~, $HOME, or a repository-relative path.' \
  -e '(?<![\w.~-])/(home|Users)/\w' -e '(?i)(\b[a-z]:|/mnt/[a-z])[\\/]+Users[\\/]+\w'
# Listing the public repositories keeps private names out of this file.
check 'Reference to a repository outside the public list found; remove it, or list it here once it is public.' \
  -i -e '(tannerpolley|agentic-pse)/(?!(agentic-pse|pse-visualize|pse-sources|benchmarks|\.github|epcsaft)\b)'

(( found == 0 )) || exit 1
printf 'Public hygiene check passed.\n'
