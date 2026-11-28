import os
import tempfile

os.environ["COMPTA_DATA"] = tempfile.mkdtemp(prefix="compta-2tic-")
os.environ["COMPTA_PASSWORD"] = ""
