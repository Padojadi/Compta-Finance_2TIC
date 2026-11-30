import os
import tempfile

_root = tempfile.mkdtemp(prefix="compta-2tic-")
os.environ["COMPTA_ROOT"] = _root
os.environ["COMPTA_DATA"] = os.path.join(_root, "data")
os.environ["COMPTA_PASSWORD"] = ""
os.environ["COMPTA_TODAY"] = "2026-11-28"
