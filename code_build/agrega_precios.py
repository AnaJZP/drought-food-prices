"""Indice elemental de modelo pareado, por ciudad x generico x mes.

Por que no el promedio simple de precios: cada celda trae ~6.7 especificaciones
(marca, presentacion, empaque) y la canasta de especificaciones ROTA mes a mes. Un
promedio simple confunde cambio de precio con cambio de composicion -- si este mes
desaparece la marca barata, el "precio promedio" sube sin que nada haya subido.

Solucion estandar en indices de precios: comparar solo especificaciones presentes en
t y en t-1, y promediar geometricamente los cambios (indice de Jevons):

    pi[c,g,t] = media( log P[s,t] - log P[s,t-1] )  sobre s pareadas

`Consecutivo` NO sirve para parear: se renumera cada mes. Se parea por el texto de
`Especificacion`, que es la identidad real del producto.

Se excluyen las filas con Estatus = DESENCADENADO: es la marca del propio INEGI de que
la serie de esa especificacion se rompio y no es comparable con el periodo anterior.
"""
import glob, numpy as np, pandas as pd

def carga_lotes(patron="data/raw/pp_lotes/*.csv"):
    fs=sorted(glob.glob(patron))
    if not fs: raise RuntimeError("no hay lotes")
    d=pd.concat([pd.read_csv(f,low_memory=False) for f in fs],ignore_index=True)
    d.columns=[c.strip() for c in d.columns]
    d["bs"]=d["bs"].astype(str)
    return d

def indice(d, min_pareadas=2):
    d=d.copy()
    d["precio"]=pd.to_numeric(d["Precio promedio"],errors="coerce")
    d=d[(d.precio>0) & d.precio.notna()]
    n0=len(d)
    d=d[d.Estatus.fillna("")!="DESENCADENADO"]          # quiebres marcados por INEGI
    d["fecha"]=pd.to_datetime(dict(year=d["Año"],month=d.Mes,day=1))+pd.offsets.MonthEnd(0)
    d["ciudad"]=d["Clave ciudad"].astype(int).astype(str).str.zfill(2)
    # OJO: 'Clave generico' viene como ENTERO sin ceros a la izquierda (6 = "006").
    # Extraer con regex de 3 digitos descartaba en silencio todo codigo < 100 (68% de
    # las filas). Hay que rellenar con ceros, no parsear texto.
    d["generico"]=pd.to_numeric(d["Clave genérico"],errors="coerce")
    n_sin=d.generico.isna().sum()
    if n_sin: print(f"  AVISO: {n_sin:,} filas sin clave de generico, descartadas")
    d=d.dropna(subset=["generico"])
    d["generico"]=d.generico.astype(int).astype(str).str.zfill(3)
    d["spec"]=d["Especificación"].astype(str).str.strip().str.upper()
    # promediar duplicados exactos (misma spec repetida en el mes)
    g=(d.groupby(["ciudad","generico","spec","fecha"],observed=True)
         .precio.mean().reset_index())
    g["lp"]=np.log(g.precio)
    g=g.sort_values(["ciudad","generico","spec","fecha"])
    # cambio solo si el mes anterior es exactamente t-1
    g["lp_prev"]=g.groupby(["ciudad","generico","spec"],observed=True).lp.shift(1)
    g["f_prev"]=g.groupby(["ciudad","generico","spec"],observed=True).fecha.shift(1)
    esperado=(g.fecha - pd.offsets.MonthEnd(1))
    g["dlp"]=np.where(g.f_prev.eq(esperado), g.lp-g.lp_prev, np.nan)
    out=(g.dropna(subset=["dlp"])
           .groupby(["ciudad","generico","fecha"],observed=True)
           .agg(pi=("dlp","mean"), n_pareadas=("dlp","size")).reset_index())
    out=out[out.n_pareadas>=min_pareadas]
    out["pi"]=100*out.pi                                 # puntos porcentuales
    # outliers: cambios mensuales absurdos (|pi|>50pp) suelen ser cambio de unidad o
    # error de captura. Se recortan y se REPORTA cuantos, nunca en silencio.
    ext=(out.pi.abs()>50)
    print(f"  recortados por |pi|>50pp: {ext.sum():,} ({ext.mean():.3%})")
    out=out[~ext]
    print(f"  filas precio validas: {n0:,} -> tras quitar DESENCADENADO: {len(d):,}")
    print(f"  celdas ciudad-generico-mes con indice: {len(out):,} "
          f"(mediana {out.n_pareadas.median():.0f} specs pareadas)")
    return out

if __name__=="__main__":
    d=carga_lotes()
    print(f"lotes cargados: {len(d):,} filas, canastas {sorted(d.bs.unique())}")
    ix=indice(d)
    ix.to_csv("data/processed/inflacion_ciudad_generico.csv",index=False)
    print(f"\nrango: {ix.fecha.min():%Y-%m} a {ix.fecha.max():%Y-%m}")
    print(f"ciudades {ix.ciudad.nunique()} | genericos {ix.generico.nunique()}")
    print("\ndistribucion de la inflacion mensual (pp):")
    print(ix.pi.describe(percentiles=[.01,.25,.5,.75,.99]).round(2).to_string())
