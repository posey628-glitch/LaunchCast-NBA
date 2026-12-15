#!/usr/bin/env bash
# Executed only after the previous application passes the regression suite.
set -euo pipefail
: "${BEFORE:?missing prior revision}" "${GITHUB_SHA:?missing tested revision}"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$GITHUB_SHA"
git merge-base --is-ancestor "$BEFORE" "$GITHUB_SHA"
git restore --source="$BEFORE" --staged --worktree -- app.py data core ui requirements.txt ':!**/test_*.py'
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
  commit -m "Restore last passing app after repeated regression on $GITHUB_SHA"
git push origin HEAD:refs/heads/main
