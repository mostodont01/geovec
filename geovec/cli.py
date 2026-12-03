import argparse
import sys
from pathlib import Path

from .engine import GeoError

EXAMPLES = Path(__file__).parent / "examples"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="geovec", description="Geometry with vectors, explained.")
    parser.add_argument("file", nargs="?", help="a .geo file; without --text it opens in the app")
    parser.add_argument("--text", action="store_true", help="print the explanation here")
    args = parser.parse_args(argv)
    if args.text:
        if not args.file:
            parser.error("--text needs a file")
        from .explain import Report, to_text
        try:
            report = Report(Path(args.file).read_text(encoding="utf-8"))
        except (GeoError, OSError) as error:
            print(f"geovec: {error}", file=sys.stderr)
            return 2
        print(to_text(report))
        return 0 if all(report.proofs) else 1
    from .app import run
    return run(args.file)


if __name__ == "__main__":
    sys.exit(main())
