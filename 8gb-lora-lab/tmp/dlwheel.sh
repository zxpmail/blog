#!/usr/bin/env bash
# 16 路分段并行下载 torch/torchvision CUDA wheel
set -u
BASE="https://download.pytorch.org/whl/cu128"
DIR="$(dirname "$0")/dl"
mkdir -p "$DIR"

dl() {
  local url="$1" size="$2" out="$3" n=16
  local chunk=$(( (size + n - 1) / n ))
  for ((i=0; i<n; i++)); do
    local start=$((i*chunk)) end=$(( (i+1)*chunk - 1 ))
    [ $end -ge $size ] && end=$((size-1))
    curl -s --retry 5 --retry-delay 2 -r "$start-$end" -o "$DIR/$out.part$i" "$url" &
  done
  wait
  cat "$DIR/$out".part* > "$DIR/$out"
  rm -f "$DIR/$out".part*
  echo "done: $out $(stat -c%s "$DIR/$out" 2>/dev/null || wc -c < "$DIR/$out") / $size"
}

dl "$BASE/torch-2.9.1%2Bcu128-cp312-cp312-win_amd64.whl" 2862033275 "torch-2.9.1+cu128-cp312-cp312-win_amd64.whl"
dl "$BASE/torchvision-0.24.1%2Bcu128-cp312-cp312-win_amd64.whl" 9630268 "torchvision-0.24.1+cu128-cp312-cp312-win_amd64.whl"
echo ALL_DONE
