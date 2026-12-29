#!/bin/bash
# cross.sh ARCH: zstd and OpenSSL for Android, as static libraries
set -e; A=$1; . "$(dirname "$0")/../env.sh"; cd $WORK; R=$PWD; P=$R/$A/prefix; mkdir -p $A/bin $P/lib $P/include $A/ssl $A/py
case $A in arm64) H=aarch64-linux-android; O=linux-aarch64;; x86_64) H=x86_64-linux-android; O=linux-x86_64;; esac
cat > $A/bin/cc <<W
#!/bin/bash
l="-lm -ldl -llog -lc"; s=; for a in "\$@"; do case "\$a" in -c|-E|-S|-M|-MM|--version|-dumpmachine|-print-*|-v) l=;; -shared) s=1;; esac; done
[ -n "\$l" ] && [ -z "\$s" ] && l="-pie -Wl,-dynamic-linker,/system/bin/linker64 $R/$A/start.o $R/$A/crt.o $R/$A/emutls.o \$l"
[ \$# = 1 ] && l=
exec $CCA $A -D__BIONIC_NO_PAGE_SIZE_MACRO "\$@" \$l
W
chmod +x $A/bin/cc; $CCA $A -O2 -c -o $A/start.o $AND/toolchain/start.c
$CCA $A -O2 -fvisibility=hidden -c -o $A/crt.o $AND/python/crt.c; $CCA $A -std=gnu17 -D_GNU_SOURCE -O2 -fvisibility=hidden -c -o $A/emutls.o $AND/app/native/emutls.c
L=$LLVM; export AR=$L/llvm-ar RANLIB=$L/llvm-ranlib CC=$R/$A/bin/cc
if [ ! -e $P/lib/libzstd.a ]; then
  make -s -C src/zstd/lib clean > /dev/null; make -s -C src/zstd/lib -j2 libzstd.a CC=$CC AR=$AR ZSTD_LEGACY_SUPPORT=0 CFLAGS="-O3 -fPIC" > $A/zstd.log 2>&1
  cp src/zstd/lib/libzstd.a $P/lib/; cp src/zstd/lib/*.h $P/include/; make -s -C src/zstd/lib clean > /dev/null
fi
if [ ! -e $P/lib/libssl.a ]; then
  cd $A/ssl; ../../src/openssl/Configure $O no-shared no-tests no-apps no-docs no-module no-engine no-dso no-quic no-ui-console no-legacy no-async -D__ANDROID_API__=29 --prefix=$P --openssldir=/system/etc/security > cfg.log 2>&1
  make -s -j2 build_libs > make.log 2>&1; cp libssl.a libcrypto.a $P/lib/; mkdir -p $P/include/openssl; cp ../../src/openssl/include/openssl/*.h include/openssl/*.h $P/include/openssl/; cd $R
fi
echo "libs ok"
