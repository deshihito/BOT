#!/usr/bin/env python3
"""AGO CODE HARNESS entry point. See DESIGN.md and README.md."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
