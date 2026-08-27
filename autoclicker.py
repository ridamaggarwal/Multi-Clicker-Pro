"""
Multi-Clicker Pro — Entry Point
Launches the premium autoclicker application.
"""

import sys
import os

# Ensure the script's directory is on the path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui import run

if __name__ == "__main__":
    run()
