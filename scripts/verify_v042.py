"""Compatibility entry point for checkouts using the previous gate name."""

from scripts import verify_v060
from scripts.verify_v060 import verify_release_metadata

__all__ = ["main", "verify_release_metadata"]


def main() -> int:
    return verify_v060.main()


if __name__ == "__main__":
    raise SystemExit(main())
