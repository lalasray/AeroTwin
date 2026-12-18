import argparse
from pathlib import Path

from aerotwin.flightgear import probe

parser = argparse.ArgumentParser()
parser.add_argument("run", type=Path)
parser.add_argument("out", type=Path)
args = parser.parse_args()
probe(args.run, args.out)
