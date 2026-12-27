C="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"; D="${TWIST_WORK:-$(cd "$(dirname "$0")/../../.." && pwd)/print-files/work}/render"
"$C" --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files --user-data-dir="$D/ch-$1" --window-size=$2,$3 --virtual-time-budget=6000 $5 --screenshot="$D/$1.png" "file://$D/$4" >"$D/chrome.log" 2>&1 &
P=$!; for i in $(seq 25); do sleep 1; [ -s "$D/$1.png" ] && break; done; sleep 1; kill $P 2>/dev/null
