#!/bin/bash
# build.sh OUTDIR: liblightkeeper.so for the phone (arm64) and for PCs and emulators (x86_64)
set -e; cd "$(dirname "$0")"; . ../../env.sh; O=${1:-$WORK/so}
for a in arm64 x86_64; do
  mkdir -p $O/$a
  $CCA $a -std=gnu17 -D_GNU_SOURCE -O3 -fno-math-errno -g -fno-omit-frame-pointer -fvisibility=hidden -femulated-tls -Wall -Wextra -Wno-unused-parameter -shared -Wl,-soname,liblightkeeper.so -Wl,-z,global -Wl,--no-undefined \
    -o $O/$a/liblightkeeper.so log.c net.c assets.c gatekey.c jni.c sdk.c text_input.c video.c activity.c emutls.c astc_enc.c vk_bc.c hooks.c -landroid -llog -ldl -lc
done
ls -la $O/*/liblightkeeper.so
