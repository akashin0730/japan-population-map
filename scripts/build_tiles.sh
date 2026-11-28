#!/bin/bash
# usage: build_tiles.sh OUT_DIR SITE_DIR
set -e
O=$1; S=$2
tippecanoe -q -f -o $S/tiles/muni.pmtiles -l muni -Z3 -z12 --detect-shared-borders --no-tile-size-limit --simplification=4 $O/muni.geojsonl
tippecanoe -q -f -o $S/tiles/mesh10.pmtiles -l m10 -Z3 -z8 --no-tile-size-limit --no-feature-limit $O/mesh_10km.geojsonl
tippecanoe -q -f -o $S/tiles/mesh1k.pmtiles -l m1k -Z7 -z11 --no-tile-size-limit --no-feature-limit --no-tiny-polygon-reduction $O/mesh_1km_a.geojsonl
tippecanoe -q -f -o $S/tiles/mesh500.pmtiles -l m500 -Z10 -z13 --no-tile-size-limit --no-feature-limit --no-tiny-polygon-reduction $O/mesh_500m_a.geojsonl
