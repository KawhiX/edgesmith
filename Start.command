#!/bin/zsh
cd "$(dirname "$0")" || exit 1
umask 077
python=.venv/bin/python
[[ -x "$python" ]] || python=python3
exec "$python" -m apps.dashboard --open
