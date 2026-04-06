#!/usr/bin/env python3
"""CLI entry point for Data Hunter skill."""

import sys
import os

# Add scripts/ to path so data_hunter package is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_hunter.main import main

if __name__ == "__main__":
    sys.exit(main())
