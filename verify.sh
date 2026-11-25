#!/usr/bin/env bash
# Proves namecheck's pure parts behave, then that every live control answers correctly.
# This script uses POSIX shell syntax.
#   ./verify.sh            # unit tests + live selftest
#   ./verify.sh --offline  # tests only, for a machine with no network
#
# Every test_*.py file runs. Fewer than 30 cases, a failing case or a skipped case fails.
set -u
here=$(cd "$(dirname "$0")" && pwd)
fail=0
offline=0
min_cases=30
[ "${1:-}" = "--offline" ] && offline=1

tmpdir=$(mktemp -d "${TMPDIR:-/tmp}/namecheck.XXXXXX") || {
  echo "FAIL could not create a temporary directory"
  echo "RESULT fail"
  exit 1
}
trap 'rm -rf "$tmpdir"' EXIT

cases=0
ran=0
for test_file in "$here"/test_*.py; do
  [ -f "$test_file" ] || continue
  ran=$((ran + 1))
  log="$tmpdir/tests.log"
  if python3 "$test_file" >"$log" 2>&1; then
    n=$(grep -c ' ok$' "$log")
    echo "ok   unit tests $(basename "$test_file") ($n cases)"
  else
    echo "FAIL unit tests $(basename "$test_file")"
    tail -n 20 "$log"
    fail=1
    n=0
  fi
  cases=$((cases + n))
done

if [ "$ran" = 0 ]; then
  echo "FAIL no test files found in $here"
  fail=1
elif [ "$cases" -lt "$min_cases" ]; then
  echo "FAIL only $cases unit cases ran, expected $min_cases"
  fail=1
fi

if [ "$offline" = 0 ]; then
  cache="$tmpdir/cache"
  selftest_log="$tmpdir/selftest.log"
  NAMECHECK_CACHE="$cache" "$here/namecheck" --selftest >"$selftest_log" 2>&1
  st=$?
  # Count every line the run stood behind: a passing label, a failing label, or a README
  # note that the remote refused the answer. A run whose controls never ran is a failure.
  lines=$(grep -c '^\(ok\|FAIL\|--\)' "$selftest_log")
  good=$(grep -c '^ok' "$selftest_log")
  bad=$(grep -c '^FAIL' "$selftest_log")
  echo "ok   live selftest ($good controls ok, $bad failed, $lines answers)"
  if [ "$st" != 0 ] || [ "$bad" != 0 ] || [ "$lines" = 0 ]; then
    grep '^FAIL' "$selftest_log"
    fail=1
  fi
fi

if [ "$fail" = 0 ]; then
  echo "RESULT pass"
else
  echo "RESULT fail"
  exit 1
fi
