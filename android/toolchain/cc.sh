#!/bin/bash
# cc.sh ARCH args...: clang for Android (arm64 or x86_64) with the sysroot that get.sh and sysroot.py make, without the NDK
A=$1; shift; W=${LK_WORK:-$(cd "$(dirname "$0")/../.." && pwd)/build/android}; B=$W/bionic/libc; T=$W/sysroot
case $A in arm64) t=aarch64-linux-android29; k=arm64; x="-mno-outline-atomics";; x86_64) t=x86_64-linux-android29; k=x86; x="-mcx16";; esac
exec clang --target=$t -nostdinc -nostdlib $x -fPIC -isystem $(clang -print-resource-dir)/include -isystem $B/include -isystem $B/kernel/uapi/asm-$k -isystem $B/kernel/uapi -isystem $B/kernel/android/uapi -isystem $B/kernel/android/scsi -isystem $T/inc -fuse-ld=lld -L$T/$A -Qunused-arguments -Wno-nullability-completeness -Wl,-z,max-page-size=16384 "$@"
