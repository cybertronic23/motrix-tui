import argparse
from pathlib import Path

from motrix_tui.app import Workbench


def main():
    parser = argparse.ArgumentParser(description="Independent MotrixLab terminal workbench")
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd())
    args = parser.parse_args()
    Workbench(args.project).run()


if __name__ == "__main__":
    main()
