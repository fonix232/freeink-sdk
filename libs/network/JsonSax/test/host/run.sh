#!/bin/sh
# Builds and runs the JsonSax host tests.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT HUP INT TERM
for test in test_json_sax test_prefix; do
  "${CXX:-c++}" -std=c++17 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer \
    -I"$root/include" "$root/src/StreamingJsonParser.cpp" "$root/test/host/$test.cpp" -o "$build/$test"
  "$build/$test"
done
printf 'JsonSax host tests passed\n'
