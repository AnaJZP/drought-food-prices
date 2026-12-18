"""Carga SIAP normalizando encabezados (2015-2020 usan 'Nomcultivo Sin Um')."""
import pandas as pd, glob, re
COLS=["Anio","Idestado","Nomestado","Idmunicipio","Nommunicipio","Nomcicloproductivo",
      "Nommodalidad","Nomcultivo","Sembrada","Cosechada","Siniestrada",
      "Volumenproduccion","Valorproduccion"]
def carga(desde=2010, hasta=2025):
    out=[]
    for f in sorted(glob.glob("data/raw/siap/*.csv")):
        y=int(re.search(r'(\d{4})',f).group(1))
        if not (desde<=y<=hasta): continue
        d=pd.read_csv(f,encoding="latin-1",low_memory=False)
        d.columns=[c.strip().replace(" Sin Um","") for c in d.columns]
        d=d[[c for c in COLS if c in d.columns]].copy()
        for c in ["Sembrada","Cosechada","Siniestrada","Volumenproduccion","Valorproduccion"]:
            if c in d.columns:
                d[c]=pd.to_numeric(d[c].astype(str).str.replace(",","",regex=False)
                                        .str.strip(), errors="coerce")
        out.append(d)
    return pd.concat(out,ignore_index=True)
