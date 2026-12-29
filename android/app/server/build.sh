#!/bin/bash
# build.sh OUTDIR: liblkserver.so (and the same as a program, for tests), and python.zip
set -e; cd "$(dirname "$0")"; . ../../env.sh; O=${1:-$WORK/srv}; R=$WORK; mkdir -p $O
for a in ${ARCHS:-x86_64 arm64}; do
  mkdir -p $O/$a; I="-I$R/src/cpython/Include -I$R/src/cpython/Include/internal -I$R/$a/py -I$R/$a/prefix/include"; L="-Wl,--start-group $R/$a/py/libpython3.14.a $(ls $R/$a/py/Modules/*/*.a 2>/dev/null | tr '\n' ' ') -Wl,--end-group -L$R/$a/prefix/lib -lssl -lcrypto -lzstd -lm -ldl -llog -lc"
  $CCA $a -O2 -femulated-tls -fvisibility=hidden $I -shared -Wl,-soname,liblkserver.so -Wl,--no-undefined -Wl,--gc-sections -Wl,--exclude-libs,ALL -Wl,-s -o $O/$a/liblkserver.so main.c $R/$a/crt.o $R/$a/emutls.o $L
  $R/$a/bin/cc -O2 -femulated-tls -DPROGRAM $I -Wl,--gc-sections -Wl,-s -o $O/$a/server main.c $L
done
S=$(mktemp -d); rsync -a --exclude test --exclude __pycache__ --exclude idlelib --exclude tkinter --exclude turtledemo --exclude ensurepip --exclude pydoc_data --exclude venv --exclude sqlite3 --exclude curses --exclude dbm --exclude wsgiref --exclude unittest --exclude xml --exclude _pyrepl --exclude multiprocessing $R/src/cpython/Lib/ $S/
$R/hostpy/bin/python3.14 - $S $O/python.zip <<'P'
import sys, os, zipfile, py_compile
src, out = sys.argv[1:]
with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
    for d, _, fs in sorted(os.walk(src)):
        for f in sorted(fs):
            if not f.endswith(".py"): continue
            p = os.path.join(d, f); r = os.path.relpath(p, src)
            c = py_compile.compile(p, p + "c", dfile="python/" + r, optimize=0, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH, doraise=True)
            i = zipfile.ZipInfo(r + "c", (2026, 1, 1, 0, 0, 0)); z.writestr(i, open(p + "c", "rb").read())
P
rm -r $S; ls -la $O $O/*/
