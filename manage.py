#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import multiprocessing
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Activate the project's .venv before "
            "running manage.py."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    # freeze_support + the __main__ guard keep the GA's ProcessPoolExecutor
    # safe under Windows spawn (child processes re-import this module).
    multiprocessing.freeze_support()
    main()
