#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $(basename "$0") INPUT.txt [OUTPUT.pdf]" >&2
}

if [[ $# -lt 1 || $# -gt 2 ]]; then
  usage
  exit 2
fi

input=$1
if [[ ! -f "$input" || ! -r "$input" ]]; then
  echo "Error: input file does not exist or is not readable: $input" >&2
  exit 1
fi

output=${2:-"${input%.*}.pdf"}
if [[ "$output" == "$input" || ( -e "$output" && "$input" -ef "$output" ) ]]; then
  echo "Error: output must not be the same file as the input." >&2
  exit 1
fi

for command in enscript ps2pdf; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Error: $command is required. Install dependencies with: sudo apt install enscript ghostscript" >&2
    exit 1
  fi
done

output_dir=$(dirname "$output")
if [[ ! -d "$output_dir" || ! -w "$output_dir" ]]; then
  echo "Error: output directory does not exist or is not writable: $output_dir" >&2
  exit 1
fi

temporary_dir=$(mktemp -d "${TMPDIR:-/tmp}/txt-to-pdf.XXXXXX")
trap 'rm -rf "$temporary_dir"' EXIT

enscript --quiet --output="$temporary_dir/input.ps" -- "$input"
ps2pdf "$temporary_dir/input.ps" "$temporary_dir/output.pdf"
mv -- "$temporary_dir/output.pdf" "$output"

echo "Created $output"
