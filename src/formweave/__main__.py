import argparse
import asyncio
import json

from . import __version__


def main():
    parser = argparse.ArgumentParser(prog="formweave")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--doctor",
        action="store_true",
        help="Report available CAD connections without launching applications",
    )
    args = parser.parse_args()
    from .server import cad_status, mcp

    if args.doctor:
        print(json.dumps(asyncio.run(cad_status()), ensure_ascii=False, indent=2))
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
