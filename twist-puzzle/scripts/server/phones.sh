# waits for the newest Phones run of HEAD, prints each job's result
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; S="${TWIST_WORK:-$ROOT/../print-files/work}"; mkdir -p "$S"
cd "$ROOT/.."; H=$(git rev-parse HEAD)
until R=$(gh run list --workflow phones.yml --branch release-app --limit 5 --json databaseId,headSha -q ".[]|select(.headSha==\"$H\")|.databaseId" | head -1) && [ -n "$R" ]; do sleep 5; done
until [ "$(gh run view $R --json status -q .status)" = completed ]; do sleep 10; done
gh run view $R --json jobs -q '.jobs[]|[.name,.conclusion,.databaseId]|@tsv' | while read N C J; do echo "== $N $C"; gh api --allow-escape-sequences repos/VG-Fish/Twisting-Puzzle-Generator/actions/jobs/$J/logs > "$S/$N.log" 2>/dev/null; grep -nE -A45 "Error: |^[^ ]+ (Safari|Mozilla)|whole app works" "$S/$N.log" | cut -c1-330 | cut -d: -f2- | head -90; done
rm -rf "$S/art"; gh run download $R -D "$S/art"; ls "$S"/art/*
