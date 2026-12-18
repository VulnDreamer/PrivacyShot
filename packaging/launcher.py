"""Frozen entry point. Reserve the loopback port before opening the browser."""
import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from privacyshot.cli import main

    for stream in (sys.stdout, sys.stderr):
        if stream is not None and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:] or ["serve", "--port", "0", "--open-browser"]))
