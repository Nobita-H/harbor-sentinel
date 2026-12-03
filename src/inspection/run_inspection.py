from pathlib import Path
import argparse
from .quality import run_inspection


def main():
    parser = argparse.ArgumentParser(description="技术4锚泊船图像质量判读")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_inspection(args.manifest.resolve(), args.output.resolve())
    print(report["summary"])


if __name__ == "__main__":
    main()
