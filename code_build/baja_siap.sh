#!/bin/bash
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for y in $(seq 2010 2025); do
  f=data/raw/siap/cierre_agricola_mun_$y.csv
  [ -s "$f" ] && continue
  curl -sL -m 240 -A "$UA" -e "https://nube.agricultura.gob.mx/datosAbiertos/Agricola.php" \
    "https://nube.agricultura.gob.mx/index.php?view=10AE434F-A2158368-A120BC5A-EDF4AFAA&ANIO=$y" -o "$f"
  echo "$y $(wc -c <"$f") bytes"
  sleep 1
done
