"""Compatibility entry point for checkouts using the previous gate name."""

from scripts.verify_v050 import main, verify_release_metadata

__all__ = ["main", "verify_release_metadata"]

if __name__ == "__main__":
    raise SystemExit(main())
