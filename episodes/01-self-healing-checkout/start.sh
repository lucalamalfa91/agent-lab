#!/bin/bash
set -eu
cd "$(dirname "$0")"
export MODEL=${MODEL:-$PWD/model.gguf}
test -f "$MODEL" || curl -fL 'https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf' -o "$MODEL"
echo "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046  $MODEL" | sha256sum -c -
npm ci --ignore-scripts --no-audit --no-fund
bash launch.sh
