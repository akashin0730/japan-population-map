#!/bin/bash
# usage: runall.sh <catalog> <outdir>
cd "$(dirname "$0")"
OUT=$2; mkdir -p $OUT
for c in $(cat codes.txt); do
  [ -s $OUT/$c.pmtiles ] && continue
  python3 -I extract.py $1 $c $OUT/$c.ndjson >> $OUT/log.txt 2>&1 || { echo "$c FAILED" >> $OUT/log.txt; continue; }
  tippecanoe -q -f -o $OUT/$c.pmtiles -l b -Z14 -z15 --no-tile-size-limit -y y -y s -y u $OUT/$c.ndjson >> $OUT/log.txt 2>&1
  rm -f $OUT/$c.ndjson
done
echo DONE >> $OUT/log.txt
