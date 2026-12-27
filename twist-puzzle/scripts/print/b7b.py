import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *
import pickle

b = pickle.load(open(W / "body99.pkl", "rb"))
project(W / "base.3mf", b, config((165, 216), {}))
rc, d = slice_(W / "base.3mf", "base")
print(rc, os.listdir(d))
print((d / "log").read_text()[-1500:])
if rc == 0:
    subprocess.run(["unzip", "-qo", str(d / "out.3mf"), "Metadata/*", "-d", str(d)])
    print(os.listdir(d / "Metadata"))
    print((d / "Metadata/slice_info.config").read_text()[:2500])
    print(usage(d))
