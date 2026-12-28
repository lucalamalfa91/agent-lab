#!/bin/bash
set -eu
export MODEL=${MODEL:-$PWD/model.gguf}
export DOTNET_CLI_TELEMETRY_OPTOUT=1
dotnet build -o bin/run
dotnet bin/run/Checkout.dll >run.log 2>&1 &
pid=$!
trap 'kill "$pid" || true' EXIT
for n in {1..300};do if curl -sf http://127.0.0.1:5182/checkout >/dev/null;then break;fi;sleep .3;done
curl -sf http://127.0.0.1:5182/checkout
if [ "$#" -gt 0 ];then "$@";else echo "Open http://127.0.0.1:5182/";wait $pid;fi
