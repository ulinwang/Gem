#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export GEM_OPEN=1
exec ./start_server.sh
