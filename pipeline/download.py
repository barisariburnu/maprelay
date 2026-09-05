"""Download an HTTPS PBF to the mounted data directory, optionally verify SHA-256."""

import argparse
import hashlib
import urllib.parse
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("output", type=Path)
    parser.add_argument("--sha256")
    args = parser.parse_args()
    if urllib.parse.urlsplit(args.url).scheme != "https":
        parser.error("Use an HTTPS data source.")
    if args.output.exists():
        parser.error("Output already exists; choose another filename.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    part = args.output.with_suffix(args.output.suffix + ".part")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(args.url, timeout=60) as response, part.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
        if args.sha256 and digest.hexdigest() != args.sha256.lower():
            raise ValueError("SHA-256 mismatch.")
        part.replace(args.output)
    finally:
        part.unlink(missing_ok=True)
    print("SHA-256:", digest.hexdigest())


if __name__ == "__main__":
    main()
