"""python -m check_layout（scripts/ で）。"""
import sys

from check_layout import cli

sys.exit(cli(sys.argv[1:]))
