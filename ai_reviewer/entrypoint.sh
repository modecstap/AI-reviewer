#!/bin/sh
set -e
cd /app
alembic upgrade head
exec python -m ai_reviewer.cmd.http --host 0.0.0.0 --port 8000 "$@"