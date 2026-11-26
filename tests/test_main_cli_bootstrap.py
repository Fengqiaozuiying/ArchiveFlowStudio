import subprocess
import sys
import unittest
from pathlib import Path


class MainCliBootstrapTests(unittest.TestCase):

    def test_help_does_not_import_gui_or_qt_modules(self):
        project_root = Path(__file__).resolve().parents[1]
        script = (
            "import runpy, sys; "
            "sys.argv = ['src/main.py', '--help']; "
            "runpy.run_path('src/main.py', run_name='__main__'); "
            "print('PYSIDE_LOADED=' + str('PySide6' in sys.modules))")
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=project_root,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Auto Archive Manager - 命令行模式", result.stdout)
        self.assertIn("PYSIDE_LOADED=False", result.stdout)


if __name__ == "__main__":
    unittest.main()
