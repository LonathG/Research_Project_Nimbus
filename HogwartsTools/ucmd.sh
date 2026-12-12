#!/bin/bash
# usage: ucmd.sh "<command>" [timeout_seconds]
cd /c/Users/LONATH/Research_Project
rm -f Temp/hogwarts_result.txt
echo "$1" > Temp/hogwarts_cmd.txt
T=${2:-300}
for i in $(seq 1 $((T*2))); do
  if [ -f Temp/hogwarts_result.txt ]; then sleep 0.3; cat Temp/hogwarts_result.txt; exit 0; fi
  sleep 0.5
done
echo "TIMEOUT waiting for Unity"
