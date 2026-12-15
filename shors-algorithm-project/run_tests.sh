#!/bin/sh
# Runs the whole test-suite with only the standard library's unittest.
cd "$(dirname "$0")" && python3 -m unittest discover -s tests -v
