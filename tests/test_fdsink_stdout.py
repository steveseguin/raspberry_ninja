"""Exercise the descriptor helper without needing the GStreamer Python bindings."""
import ast
import subprocess
import sys
import unittest
from pathlib import Path

PUBLISH = Path(__file__).resolve().parents[1] / "publish.py"


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux file-descriptor test")
class FDSinkStdoutTest(unittest.TestCase):
    def test_stdout_pipe_contains_only_media(self):
        source = PUBLISH.read_text(encoding="utf-8")
        helper = next(node for node in ast.parse(source).body
                      if isinstance(node, ast.FunctionDef) and node.name == "reserve_media_stdout")
        code = (
            "import os, sys\n" + ast.get_source_segment(source, helper) + "\n"
            "fd = reserve_media_stdout()\n"
            "print('FD SINK OUT', flush=True)\n"
            "os.write(1, b'native diagnostic\\n')\n"
            "os.write(fd, bytes(range(256)))\n"
            "os.close(fd)\n"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, check=True)
        self.assertEqual(result.stdout, bytes(range(256)))
        self.assertEqual(result.stderr, b"FD SINK OUT\nnative diagnostic\n")


if __name__ == "__main__":
    unittest.main()
