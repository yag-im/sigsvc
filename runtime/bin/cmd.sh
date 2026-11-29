#!/usr/bin/env bash

# defaults for APP_* env vars live in sigsvc/settings.py
exec python -m sigsvc.main
