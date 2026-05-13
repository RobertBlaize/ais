#!/bin/bash
set -e

cd "$(dirname "$0")"
uv run ais

echo
read -r -p "AIS finished. Press Enter to close this window."
