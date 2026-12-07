"""Compatibility entry point for checkouts using the previous gate name."""

from scripts import verify_v050
from scripts.verify_v050 import verify_release_metadata

__all__ = ["main", "verify_release_metadata"]


def main() -> int:
    return verify_v050.main()


if __name__ == "__main__":
    raise SystemExit(main())
