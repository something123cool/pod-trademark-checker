#!/usr/bin/env python3
"""Entry point kept for convenience: `python3 check.py "your phrase"`.

The implementation lives in the pod_trademark_checker package.
"""
import sys

from pod_trademark_checker.checker import main

if __name__ == "__main__":
    sys.exit(main())
