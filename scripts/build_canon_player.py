#!/usr/bin/env python3
"""Build the offline interactive player after the book components are rendered."""

import argparse
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from canon_player.build import BuildError, build_player


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=REPO)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        manifest = build_player(args.repo, args.output)
    except BuildError as exc:
        parser.exit(1, f"[canon-player] ERROR: {exc}\n")
    destination = (args.output or args.repo / "binding" / "out" / "canon-player").resolve()
    print(f"[canon-player] Built {len(manifest['canons'])} canons in {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
