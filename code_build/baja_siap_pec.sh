#!/bin/bash
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for y in $(seq 2010 2025); do
  f=data/raw/siap_pec/cierre_pecuario_mun_$y.csv
  [ -s "$f" ] && continue
  curl -sL -m 240 -A "$UA" -e "https://nube.agricultura.gob.mx/datosAbiertos/Pecuario.php" \
    "https://nube.agricultura.gob.mx/index.php?view=E370DEBE-390827E8-72838350-94616860&ANIO=$y" -o "$f"
  echo "$y $(wc -c <"$f") bytes"; sleep 1
done
