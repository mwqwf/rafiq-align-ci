#!/usr/bin/env bash
# save.sh <مجلد> <اسم>: يشفّر المجلد ويودعه في ops/wide/out/<اسم>.tgz.enc
set -euo pipefail
tar -czf "$RUNNER_TEMP/o.tgz" -C "$1" .
openssl enc -aes-256-cbc -pbkdf2 -iter 100000 -pass file:"$RUNNER_TEMP/aes.key" -in "$RUNNER_TEMP/o.tgz" -out "$RUNNER_TEMP/o.enc"
git config user.name "github-actions[bot]"; git config user.email "github-actions[bot]@users.noreply.github.com"
for i in 1 2 3 4 5 6 7 8; do git fetch -q --depth=1 origin "$GITHUB_REF_NAME" && git reset -q --hard FETCH_HEAD && mkdir -p ops/wide/out && cp "$RUNNER_TEMP/o.enc" "ops/wide/out/$2.tgz.enc" && git add --sparse "ops/wide/out/$2.tgz.enc" && { [ ! -f "$RUNNER_TEMP/trial.apk.enc" ] || { cp "$RUNNER_TEMP/trial.apk.enc" ops/wide/trial.apk.enc; git add --sparse ops/wide/trial.apk.enc; }; } && git commit -q -m "wide-release: $2" && git push -q origin "HEAD:$GITHUB_REF_NAME" && break; sleep $((RANDOM % 9 + 3)); done
