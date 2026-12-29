#!/bin/bash
# host.sh: the same Python for this computer, which the others need to be built with
set -e; . "$(dirname "$0")/../env.sh"; cd $WORK; mkdir -p host && cd host; ../src/cpython/configure -q --prefix=$WORK/hostpy --without-ensurepip --disable-test-modules > cfg.log 2>&1; make -j2 -s > make.log 2>&1; make -s install > inst.log 2>&1; echo done > ok
