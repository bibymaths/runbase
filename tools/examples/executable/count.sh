#!/bin/sh
# Example "executable" tool: count the lines, words and characters of a text.
# Any program works the same way, in any language: a Rust or Go binary, a
# Fortran program, a script with a shebang. It runs in the job's folder and
# writes its result there.
#
#   count.sh --text "some text" [--label name]
set -eu
text=""
label="count"
while [ $# -gt 0 ]; do
  case "$1" in
    --text) text="$2"; shift 2 ;;
    --label) label="$2"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
lines=$(printf '%s\n' "$text" | wc -l | tr -d ' ')
words=$(printf '%s' "$text" | wc -w | tr -d ' ')
chars=$(printf '%s' "$text" | wc -c | tr -d ' ')
printf '{"label": "%s", "lines": %s, "words": %s, "chars": %s}\n' \
  "$label" "$lines" "$words" "$chars" > count.json
echo "$label: $words words"
