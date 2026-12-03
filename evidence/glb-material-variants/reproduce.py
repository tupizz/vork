"""Usage: python3 reproduce.py /path/to/base/vork /path/to/head/vork /temporary/output"""
import argparse
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("base", type=Path)
parser.add_argument("head", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
fixtures = Path(__file__).resolve().parent
if args.output.resolve() == fixtures:
    parser.error("use a separate output directory to keep the reference files")
for side, executable in [("before", args.base), ("after", args.head)]:
    destination = args.output / side
    destination.mkdir(parents=True, exist_ok=True)
    binary = str(executable.resolve())
    subprocess.run([binary, "--version"], check=True)
    for case in ["one-sphere", "shared-material", "color-variants"]:
        scene = fixtures / (case + ".json")
        subprocess.run([binary, "export", str(scene), "--out", str(destination / (case + ".glb")),
                        "--allow-loss", "environment_lighting"], check=True)
subprocess.run([sys.executable, str(fixtures / "measure.py"), str(args.output)], check=True)
