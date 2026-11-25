"""Compatibility entry point for the unified configuration window."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name('setup_credentials_gui.py')), run_name='__main__')
