"""Extraccion completa 290 genericos x 55 ciudades. Reanudable: guarda cada lote
por separado, asi un fallo no tira el trabajo previo y se puede relanzar."""
import sys, time, os
import pandas as pd
sys.path.insert(0,"src")
from extractor_precios_promedio import extrae

gen=pd.read_csv("data/processed/catalogo_genericos_pp.csv",dtype=str)
ciu=pd.read_csv("data/processed/catalogo_ciudades_pp.csv",dtype=str)
GEN=sorted(set(gen.cod_export_3)); CIU=ciu.cod_ciudad.tolist()
LOTE={"18a":10,"18":5}
D="data/raw/pp_lotes"

for bs in ("18a","18"):
    n=LOTE[bs]; lotes=[GEN[i:i+n] for i in range(0,len(GEN),n)]
    print(f"[{bs}] {len(GEN)} genericos en {len(lotes)} lotes", flush=True)
    for k,lote in enumerate(lotes,1):
        f=f"{D}/{bs}_{k:03d}.csv"
        if os.path.exists(f) and os.path.getsize(f)>1000:
            continue
        for intento in (1,2,3):
            try:
                df=extrae(lote,CIU,bs=bs)
                df.to_csv(f,index=False)
                nd=df.attrs.get("filas_descartadas",0)
                print(f"  [{bs}] {k}/{len(lotes)} filas={len(df):>7}"
                      + (f"  (descartadas {nd})" if nd else ""), flush=True)
                break
            except Exception as e:
                print(f"  [{bs}] {k} intento {intento} FALLO: {str(e)[:60]}", flush=True)
                time.sleep(10*intento)
        time.sleep(2)
    fs=sorted(f for f in os.listdir(D) if f.startswith(bs+"_"))
    print(f"[{bs}] lotes completos: {len(fs)}/{len(lotes)}", flush=True)
print("EXTRACCION TERMINADA", flush=True)
