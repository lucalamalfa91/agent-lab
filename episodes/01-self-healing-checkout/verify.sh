#!/bin/bash
set -eu
dotnet run --project audit/Audit.csproj
python replay.py
python check.py
