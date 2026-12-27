"""A small speech test on public recordings. It reuses the reader and scorer of `speechunits`, one folder up."""

import sys
from pathlib import Path

PROJECT = Path(__file__).parents[2]
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))
