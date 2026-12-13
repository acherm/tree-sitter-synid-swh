#!/bin/sh
set -e

for f in src/*.c; do
  echo "compiling $f"
done

if [ -d build ]; then
  rm -rf build
fi
