# run inside the clone that pushed the phone-probe branch
H=$(git rev-parse HEAD)
until R=$(gh run list -R VG-Fish/Twisting-Puzzle-Generator --branch phone-probe --limit 3 --json databaseId,headSha -q ".[]|select(.headSha==\"$H\")|.databaseId") && [ -n "$R" ]; do sleep 4; done
seen=""; while :; do gh run view $R -R VG-Fish/Twisting-Puzzle-Generator --json jobs -q '.jobs[]|select(.status=="completed")|[.databaseId,.name,.conclusion]|@tsv' > ../done.txt
 while read J N; do case "$seen" in *$J*) ;; *) seen="$seen $J"; echo "== $N"; gh api --allow-escape-sequences repos/VG-Fish/Twisting-Puzzle-Generator/actions/jobs/$J/logs 2>/dev/null | grep -E "TRY|FAILED|Error|rror:" | cut -c30-600;; esac; done < ../done.txt
 grep -q success ../done.txt && break; [ $(wc -l < ../done.txt) -ge ${1:-4} ] && break; sleep 10; done
