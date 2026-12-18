"""Clima mensual por entidad federativa (SMN/CONAGUA), 2003-2026.

Cuatro variables: TMED, TMAX, TMIN (grados C) y PREC (mm acumulados).
Publicadas como un PDF por variable y año, con tabla 32 estados x 12 meses.

Por que SMN y no ERA5: ERA5 exige cuenta en Copernicus, descargas en cola y todo el
stack geoespacial (xarray/netCDF/GDAL), nada de lo cual esta instalado. SMN da el dato
ya agregado a entidad federativa, que es el nivel al que ya opera la clasificacion.
LIMITACION: es estatal, no de rejilla. Sirve como control lineal/cuadratico de
temperatura, pero NO permite el enfoque de bins no lineales tipo Schlenker-Roberts,
que necesita rejilla diaria.
"""
import os, re, subprocess, unicodedata
import pandas as pd, pdfplumber

BASE=("https://smn.conagua.gob.mx/tools/DATA/Climatolog%C3%ADa/"
      "Pron%C3%B3stico%20clim%C3%A1tico/Temperatura%20y%20Lluvia")
VARS=["TMED","TMAX","TMIN","PREC"]
MES={m:i+1 for i,m in enumerate(["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"])}
D="data/raw/smn"

def norm(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z]","",s)

def baja(var,anio):
    f=f"{D}/{var}_{anio}.pdf"
    if os.path.exists(f) and os.path.getsize(f)>20000: return f
    subprocess.run(["curl","-sL","-m","90","-A","Mozilla/5.0",
                    f"{BASE}/{var}/{anio}.pdf","-o",f],check=True)
    return f if os.path.getsize(f)>20000 else None

def parsea(f,var,anio):
    with pdfplumber.open(f) as pdf:
        t=pdf.pages[0].extract_table()
    if not t: return None
    hdr=[str(c).strip() for c in t[0]]
    cols={}
    for j,h in enumerate(hdr):
        if h in MES: cols[MES[h]]=j
    out=[]
    for r in t[1:]:
        est=str(r[0]).strip()
        if not est or norm(est) in ("nacional",""): continue
        for m,j in cols.items():
            v=str(r[j]).replace(",","").strip()
            try: val=float(v)
            except ValueError: val=None
            out.append({"estado":est,"anio":anio,"mes":m,"var":var,"valor":val})
    return pd.DataFrame(out)

def construye(desde=2003,hasta=2026):
    partes=[]
    for var in VARS:
        for y in range(desde,hasta+1):
            try:
                f=baja(var,y)
                if not f: print(f"  {var} {y}: sin archivo"); continue
                d=parsea(f,var,y)
                if d is None: print(f"  {var} {y}: sin tabla"); continue
                partes.append(d)
            except Exception as e:
                print(f"  {var} {y}: FALLO {str(e)[:50]}")
    return pd.concat(partes,ignore_index=True)

if __name__=="__main__":
    os.makedirs(D,exist_ok=True)
    df=construye()
    # mapear nombre de estado -> clave INEGI usando los nombres de SIAP
    import sys; sys.path.insert(0,"src")
    from carga_siap import carga
    cat=carga(2020,2020)[["Idestado","Nomestado"]].drop_duplicates()
    cat["k"]=cat.Nomestado.map(norm)
    df["k"]=df.estado.map(norm)
    # SMN usa algunas variantes
    ALIAS={"ciudaddemexico":"distritofederal","estadodemexico":"mexico",
           "michoacandeocampo":"michoacan","veracruzdeignaciodelallave":"veracruz",
           "coahuiladezaragoza":"coahuila"}
    df["k"]=df.k.replace(ALIAS)
    cat["k"]=cat.k.replace(ALIAS)
    m=df.merge(cat[["Idestado","k"]],on="k",how="left")
    falt=sorted(m[m.Idestado.isna()].estado.unique())
    print(f"\nfilas: {len(m):,} | estados sin clave: {len(falt)} {falt[:6]}")
    w=(m.dropna(subset=["Idestado"])
         .pivot_table(index=["Idestado","anio","mes"],columns="var",values="valor")
         .reset_index())
    w["fecha"]=pd.to_datetime(dict(year=w.anio,month=w.mes,day=1))+pd.offsets.MonthEnd(0)
    w.to_csv("data/processed/clima_estatal_mensual.csv",index=False)
    print(f"panel clima: {len(w):,} filas | {w.Idestado.nunique()} estados | "
          f"{w.fecha.min():%Y-%m} a {w.fecha.max():%Y-%m}")
    print(w[VARS].describe().round(2).to_string())
