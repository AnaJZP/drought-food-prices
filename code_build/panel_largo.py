"""Panel largo: indice INPC quincenal 1995-2024, llevado a frecuencia mensual.

Por que mensual y no quincenal: el monitor de sequia es MENSUAL de 2003 a enero 2014 y
quincenal solo desde febrero 2014. Para usar toda la historia hay que trabajar en
mensual. La muestra efectiva queda 2003-2024, limitada por el inicio del monitor, e
incluye las sequias de 2011, 2021 y 2023-24 -- ninguna de las cuales esta en el panel
de precios promedio (2018-2026).

Inflacion mensual a partir del indice quincenal: se promedian las dos quincenas del mes
y se toma la diferencia logaritmica. Promediar antes de diferenciar es lo estandar para
pasar de quincenal a mensual y evita que el ruido de una sola quincena domine.
"""
import glob, sys
import numpy as np, pandas as pd
sys.path.insert(0, "src")

def carga_indice():
    fs = sorted(glob.glob("data/raw/inpc_quincenal/*.csv"))
    if not fs: raise RuntimeError("no hay extracciones quincenales")
    d = pd.concat([pd.read_csv(f, parse_dates=["fecha"],
                               dtype={"generico": str, "cod_estructura": str})
                   for f in fs], ignore_index=True)
    # estructura de ciudad -> clave de ciudad del INPC, via el nombre
    est = pd.read_csv("data/processed/catalogo_estructuras_quincenal.csv", dtype=str)
    ciu = pd.read_csv("data/processed/catalogo_ciudades_pp.csv", dtype={"cod_ciudad": str})
    import unicodedata, re
    def norm(s):
        s = unicodedata.normalize("NFKD", str(s)).encode("ascii","ignore").decode().lower()
        return re.sub(r"[^a-z]", "", s)
    est["k"] = est.nombre.map(norm); ciu["k"] = ciu.nombre.map(norm)
    # variantes de nombre entre las dos apps
    ALIAS = {"areametdelacddemexico": "areametropolitanadelacddemexico",
             "cdjimenezchih": "jimenezchih",
             "cancunqr": "cancunqroo", "chetumalqr": "chetumalqroo"}
    ciu["k"] = ciu.k.replace(ALIAS); est["k"] = est.k.replace(ALIAS)
    m = est.merge(ciu[["cod_ciudad","k"]], on="k", how="left")
    mapa = dict(zip(m.id, m.cod_ciudad))
    d["cod_ciudad"] = d.cod_estructura.map(mapa)
    sin = d[d.cod_ciudad.isna()].ciudad_nombre.unique()
    if len(sin): print(f"  AVISO: {len(sin)} ciudades sin clave: {list(sin)[:5]}")
    return d.dropna(subset=["cod_ciudad"])

def a_mensual(d):
    d = d.copy()
    d["mes"] = d.fecha.values.astype("datetime64[M]")
    m = (d.groupby(["cod_ciudad","generico","mes"], observed=True)
           .agg(indice=("indice","mean"), nq=("indice","size")).reset_index())
    m = m[(m.nq == 2) & (m.indice > 0)]     # dos quincenas y nivel positivo
    m["fecha"] = m.mes + pd.offsets.MonthEnd(0)
    m = m.sort_values(["cod_ciudad","generico","fecha"])
    g = m.groupby(["cod_ciudad","generico"], observed=True)
    m["pi"] = 100 * (np.log(m.indice) - np.log(g.indice.shift(1)))
    # continuidad: solo si el mes previo es exactamente t-1
    prev = g.fecha.shift(1)
    m.loc[prev.ne(m.fecha - pd.offsets.MonthEnd(1)), "pi"] = np.nan
    return m.dropna(subset=["pi"])[["cod_ciudad","generico","fecha","indice","pi"]]

def construye():
    print("cargando indice quincenal...")
    d = carga_indice()
    print(f"  {len(d):,} filas | {d.cod_ciudad.nunique()} ciudades | "
          f"{d.generico.nunique()} genericos | {d.fecha.min():%Y-%m} a {d.fecha.max():%Y-%m}")
    m = a_mensual(d)
    ext = (m.pi.abs() > 50)
    print(f"  mensual: {len(m):,} celdas | recortados |pi|>50pp: {ext.sum():,} ({ext.mean():.3%})")
    m = m[~ext]
    sq = pd.read_csv("data/processed/choques_panel.csv", parse_dates=["fecha"],
                     dtype={"cod_ciudad":str,"generico":str})
    cl = pd.read_csv("data/processed/choques_clima.csv", parse_dates=["fecha"],
                     dtype={"cod_ciudad":str,"generico":str})
    mp = pd.read_csv("data/processed/mapeo_ciudad_municipio.csv", dtype={"cod_ciudad":str})
    ent = mp.groupby("cod_ciudad").cve_ent.first().rename("Idestado").reset_index()
    p = (m.merge(sq, on=["cod_ciudad","generico","fecha"], how="inner")
           .merge(cl, on=["cod_ciudad","generico","fecha"], how="inner")
           .merge(ent, on="cod_ciudad", how="left"))
    p["celda"] = p.cod_ciudad + "_" + p.generico
    p = p.sort_values(["celda","fecha"])
    for k in (1,2,3):
        p[f"pi_l{k}"] = p.groupby("celda", observed=True).pi.shift(k)
    p["gen_fecha"] = p.generico + "_" + p.fecha.astype(str)
    p["ciu_fecha"] = p.cod_ciudad + "_" + p.fecha.astype(str)
    return m, p

if __name__ == "__main__":
    m, p = construye()
    m.to_csv("data/processed/inflacion_mensual_desde_quincenal.csv", index=False)
    p.to_csv("data/processed/panel_largo.csv", index=False)
    print(f"\nPANEL LARGO: {len(p):,} filas | {p.celda.nunique():,} celdas")
    print(f"  {p.fecha.min():%Y-%m} a {p.fecha.max():%Y-%m} | "
          f"{p.cod_ciudad.nunique()} ciudades | {p.generico.nunique()} genericos")
    print(f"  sequias cubiertas: {sorted(set(p[p.choque_nac_loo > p.choque_nac_loo.quantile(.95)].fecha.dt.year))}")
