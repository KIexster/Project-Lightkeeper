#!/bin/bash
# get.sh: downloads the sources of Python, OpenSSL and zstd, and the public headers of Android and Vulkan, and makes the sysroot for cc.sh
set -e; export GIT_TERMINAL_PROMPT=0; . "$(dirname "$0")/../env.sh"; mkdir -p $WORK/src $WORK/sysroot/inc; cd $WORK
at() { [ -e $2/.git ] || git -c advice.detachedHead=false clone -q --depth 1 --branch $3 https://github.com/$1 $2; }
part() {  # REPOSITORY FOLDER COMMIT_OR_BRANCH PATHS...: only some folders of a big repository
  local r=$1 d=$2 c=$3; shift 3; [ -e $d/.git ] && return
  git clone -q --filter=blob:none --no-checkout https://github.com/$r $d; git -C $d sparse-checkout set --no-cone "$@"; git -C $d -c advice.detachedHead=false checkout -q $c
}
at python/cpython src/cpython v3.14.11
at openssl/openssl src/openssl openssl-3.5.10
at facebook/zstd src/zstd v1.5.7
at KhronosGroup/Vulkan-Headers src/vulkan v1.4.372
part aosp-mirror/platform_bionic bionic a7a2fc457b18bfda9abc5994dd83714e541b49b3 /libc/include /libc/kernel /libc/arch-common /libc/platform '/libc/*.map.txt' '/libm/*.map.txt' '/libdl/*.map.txt'
part LineageOS/android_frameworks_native src/frameworks_native lineage-22.2 /include/android /libs/nativewindow/include/android /libs/arect/include/android
I=$WORK/sysroot/inc
cp -r src/vulkan/include/vulkan src/vulkan/include/vk_video $I/; cp -r src/frameworks_native/include/android src/frameworks_native/libs/{nativewindow,arect}/include/android $I/; cp "$AND/toolchain/jni.h" $I/
cp "$AND/toolchain/log.h" $I/android/log.h
python3 "$AND/toolchain/sysroot.py"
