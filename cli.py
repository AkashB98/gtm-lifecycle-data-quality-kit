#!/usr/bin/env python3
"""Root CLI shim: `python3 cli.py table|findings|metrics`."""
import sys

from gtm_lifecycle_dq.cli import main

if __name__ == "__main__":
    sys.exit(main())
