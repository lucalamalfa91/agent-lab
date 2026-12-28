#!/bin/bash
set -eu
python make.py
bash launch.sh python capture.py
python edit.py
