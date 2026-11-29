"""Standalone entry: python -m harness.web.app_main [port]"""
import sys

from .app import serve

if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
