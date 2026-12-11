#!/usr/bin/env bash
# Verify the Oracle Models WebUI tool is registered and callable inside the container.
set -Eeuo pipefail
sg docker -c "docker exec oracle-open-webui python -c \"
import sys; sys.path.insert(0,'/app/backend/data/functions/oracle_models')
import asyncio, tool
print(asyncio.run(tool.Tools().list_models()))
\"" | grep -q qwen4 && echo 'WebUI oracle_models tool OK'