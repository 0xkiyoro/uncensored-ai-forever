#!/usr/bin/env python3
"""Run ark from a clone without installing anything: python ark.py"""
import sys

if sys.version_info < (3, 9):
    sys.exit("ark needs Python 3.9 or newer. You have %d.%d." % sys.version_info[:2])

from ark.cli import main

if __name__ == "__main__":
    sys.exit(main())
