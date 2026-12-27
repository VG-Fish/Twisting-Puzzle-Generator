import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import subprocess, re
from concurrent.futures import ThreadPoolExecutor
import os

src = Path(__file__).with_name("go.sh").read_text()
os.makedirs(WORK + "/cura6", exist_ok=True)
os.chdir(WORK + "/cura6")
extra = {}
good = {"roofing_layer_count": "0", "flooring_layer_count": "0"}
for n in range(60):
    open("go2.sh", "w").write(src.replace(" -e0 ", " " + " ".join(f"-s {k}={v}" for k, v in extra.items()) + " -e0 "))
    subprocess.run(["bash", "go2.sh", "s3"], capture_output=True, timeout=60)
    m = re.findall(r"no value given: (\w+)", open("s3.log").read())
    if not m:
        break
    extra[m[-1]] = good.get(m[-1], "0")
print(n, extra)
print(open("s3.log").read()[-400:])
with ThreadPoolExecutor(3) as p:
    print(
        [
            r.stdout
            for r in p.map(
                lambda i: subprocess.run(["bash", "go2.sh", f"s{i}"], capture_output=True, text=True, timeout=120),
                (1, 2, 3),
            )
        ]
    )
