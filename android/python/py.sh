#!/bin/bash
# py.sh ARCH: Python as one static library with everything the server uses built in
set -e; A=$1; . "$(dirname "$0")/../env.sh"; cd $WORK; R=$PWD; P=$R/$A/prefix; mkdir -p $A/py
case $A in arm64) H=aarch64-linux-android; M=aarch64;; x86_64) H=x86_64-linux-android; M=x86_64;; esac
L=$LLVM; cd $A/py
export CC=$R/$A/bin/cc CXX=$R/$A/bin/cc AR=$L/llvm-ar RANLIB=$L/llvm-ranlib READELF=$L/llvm-readelf NM=$L/llvm-nm STRIP=$L/llvm-strip
export CFLAGS="-O2 -femulated-tls -I$P/include" LDFLAGS="-L$P/lib" MODULE_BUILDTYPE=static PKG_CONFIG=false
export LIBZSTD_CFLAGS="-I$P/include" LIBZSTD_LIBS="-L$P/lib -lzstd"
off=""; [ $A = arm64 ] && off="ax_cv_check_cflags__Werror__msse__msse2__msse3__msse4_1__msse4_2=no ax_cv_check_cflags__Werror__mavx2=no"; for m in _ctypes _ctypes_test _curses _curses_panel _dbm _gdbm _sqlite3 _tkinter readline _bz2 _lzma zlib _uuid _posixshmem _multiprocessing _interpreters _interpchannels _interpqueues grp pwd syslog termios resource _crypt nis ossaudiodev _elementtree pyexpat _decimal _testbuffer _testimportmultiple _testmultiphase _testsinglephase _testexternalinspection _remote_debugging _testclinic _testclinic_limited _testcapi _testlimitedcapi _testinternalcapi xxlimited xxlimited_35 xxsubtype _xxtestfuzz _codecs_cn _codecs_hk _codecs_iso2022 _codecs_jp _codecs_kr _codecs_tw _multibytecodec _lsprof _zoneinfo mmap; do off="$off py_cv_module_$m=n/a"; done
../../src/cpython/configure -q --host=$H --build=x86_64-pc-linux-gnu --with-build-python=$R/hostpy/bin/python3.14 --without-ensurepip --disable-test-modules --with-openssl=$P --disable-ipv6 \
  --without-readline ac_cv_file__dev_ptmx=no ac_cv_file__dev_ptc=no ac_cv_func_getloadavg=no $off > cfg.log 2>&1
grep -E "^checking for stdlib extension module" cfg.log | grep -vE "n/a|yes" || true
make -s -j2 libpython3.14.a python > make.log 2>&1
echo "python ok"
