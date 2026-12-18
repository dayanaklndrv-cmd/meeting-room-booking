"""Convenience invocation for the documented HTTP acceptance suite."""

import sys

import pytest


def main() -> int:
    return pytest.main(["tests/acceptance", "-q", "--tb=short", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
