"""Compatibility entry point for the authoritative connected release validator."""

from validate_connected_release import main, validate

__all__ = ["main", "validate"]

if __name__ == "__main__":
    raise SystemExit(main())
