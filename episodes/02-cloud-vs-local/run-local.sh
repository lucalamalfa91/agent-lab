#!/usr/bin/env bash
# Linux x64. Requires Node.js 24, npm, Python 3, libseccomp.so.2, curl and sha256sum.
set -euo pipefail
cd "$(dirname "$0")"
# SIZE=3B bash run-local.sh selects the larger model. MODEL overrides only the path.
case "${SIZE:-0.5B}" in
    0.5B)
        model_path="${MODEL:-./model.gguf}"
        model_id=Qwen/Qwen2.5-0.5B-Instruct-GGUF
        revision=9217f5db79a29953eb74d5343926648285ec7e67
        file=qwen2.5-0.5b-instruct-q4_k_m.gguf
        hash=74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
        result=local-rerun.json
        ;;
    3B)
        model_path="${MODEL:-./model-3b.gguf}"
        model_id=Qwen/Qwen2.5-3B-Instruct-GGUF
        revision=7dabda4d13d513e3e842b20f0d435c732f172cbe
        file=qwen2.5-3b-instruct-q4_k_m.gguf
        hash=626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d
        result=local-3b-rerun.json
        ;;
    *)
        echo "SIZE must be 0.5B or 3B" >&2
        exit 2
        ;;
esac

if [[ "${OFFLINE_ONLY:-0}" != 1 ]]; then
    if [[ ! -f "$model_path" ]]; then
        curl -fsSL --retry 2 "https://huggingface.co/$model_id/resolve/$revision/$file" -o "$model_path.part"
        echo "$hash  $model_path.part" | sha256sum --check
        mv "$model_path.part" "$model_path"
    fi
    npm ci --omit=optional --ignore-scripts --no-audit --no-fund
fi
echo "$hash  $model_path" | sha256sum --check
export MODEL="$model_path" MODEL_ID="$model_id" MODEL_SHA256="$hash"

# Fail closed. The filter is inherited by Node, native libraries and their children.
# Keep package/weight downloads strictly separate from inference.
python3 - "${1:-prompts.json}" "${2:-$result}" <<'PY'
import ctypes as c
import errno
import os
import socket
import sys

sec = c.CDLL("libseccomp.so.2")
sec.seccomp_init.restype = c.c_void_p
ctx = c.c_void_p(sec.seccomp_init(0x7fff0000))  # SCMP_ACT_ALLOW
if not ctx:
    raise SystemExit("Cannot create seccomp filter")
for syscall in (b"socket", b"connect"):
    number = sec.seccomp_syscall_resolve_name(syscall)
    if number < 0 or sec.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, number, 0):
        raise SystemExit(f"Cannot block {syscall}")
if sec.seccomp_load(ctx):
    raise SystemExit("Cannot install network filter")
sec.seccomp_release(ctx)
for family in (socket.AF_INET, socket.AF_INET6):
    try:
        socket.socket(family)
    except PermissionError as e:
        if e.errno != errno.EPERM:
            raise
    else:
        raise SystemExit("Unexpected socket creation")
print("Offline preflight passed (IPv4/IPv6 socket creation denied)", flush=True)
os.execvp("node", ["node", "local.mjs", *sys.argv[1:]])
PY
