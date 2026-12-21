"""Allow ``python -m tinyvm`` as an alias for the ``tinyvm`` command."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
