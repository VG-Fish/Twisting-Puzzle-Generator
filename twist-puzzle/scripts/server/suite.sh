ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; S="${TWIST_WORK:-$ROOT/../print-files/work}"; mkdir -p "$S"
cd "$ROOT"
run() { n=$1; shift; .venv/bin/python -m pytest -q -p no:cacheprovider "$@" > "$S/f-$n.log" 2>&1; echo "$n: $(tail -1 "$S/f-$n.log")"; }
run release tests/test_release.py tests/test_release_models.py tests/test_phone.py
run lid tests/test_lid.py & run motion tests/test_motion.py & run ridges tests/test_ridges.py tests/test_batch.py &
run rest --ignore=tests/test_lid.py --ignore=tests/test_motion.py --ignore=tests/test_ridges.py --ignore=tests/test_batch.py --ignore=tests/test_viewer.py --ignore=tests/test_viewer_filament.py --ignore=tests/test_release.py --ignore=tests/test_release_models.py --ignore=tests/test_phone.py &
wait
run viewer tests/test_viewer.py tests/test_viewer_filament.py
