"""The hosted app with warm shapes, as on the Space: warm.py PORT DATA [DIST]"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys, os

from pathlib import Path
import uvicorn
from server import release

app = release.create_app(Path(sys.argv[2]), hosted=True, warm=True, page=Path(sys.argv[3]))
uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
