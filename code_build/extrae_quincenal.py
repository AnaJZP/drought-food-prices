"""Extraccion del indice INPC QUINCENAL por ciudad x generico, 1988-2024.

Esta es la fuente larga: quincenal desde 1Q enero 1988 hasta 2Q julio 2024 (la app de
indices desagregados esta congelada ahi; para 2024-2026 usamos precios promedio
mensuales, que es la otra fuente). Incluye las sequias de 2011 y 2021, ausentes del
panel mensual 2018-2026. Es la prueba mas exigente disponible.

Mecanica descubierta (no documentada por INEGI):
  - Catalogo de series por ciudad: POST a
    /app/indicesdeprecios/servicios/ArbolAjaxInteraccion.asmx/EstructuraInicial
    con {"idEstructura":..., "esquemaBD":"", "paramFuente":"inp", "notas":[]}
    OJO: `notas` debe ser LISTA; si va como cadena el servicio devuelve 500.
    La respuesta trae pares (id de serie, etiqueta) dentro de ShowMoreInformation(...).
  - Exportacion: POST a /app/indicesdeprecios/Exportacion.aspx?INPtipoExporta=CSV
    con _series="c|id1,id2,...," (prefijo c| para lista; e| seria la estructura entera,
    pero esa variante falla con 500), _tipo="Niveles", _info="Indices".
  - Respuesta en latin-1, con preambulo antes de la fila 'Fecha'.
"""
import json, os, re, subprocess, sys, time
import pandas as pd

BASE = "https://www.inegi.org.mx/app/indicesdeprecios"
SVC = f"{BASE}/servicios/ArbolAjaxInteraccion.asmx/EstructuraInicial"
EXP = f"{BASE}/Exportacion.aspx?INPtipoExporta=CSV"
UA = "Mozilla/5.0"
D = "data/raw/inpc_quincenal"

def _curl(args, timeout=240):
    return subprocess.run(args, capture_output=True, timeout=timeout).stdout

def catalogo_series(id_estructura):
    """Devuelve DataFrame con id de serie y etiqueta para una estructura de ciudad."""
    ref = f"{BASE}/Estructura.aspx?idEstructura={id_estructura}"
    body = json.dumps({"idEstructura": id_estructura, "esquemaBD": "",
                       "paramFuente": "inp", "notas": []})
    out = _curl(["curl","-s","-m","120","-A",UA,"-e",ref,
                 "-H","Content-Type: application/json; charset=utf-8",
                 "-d",body,SVC])
    try:
        html_s = json.loads(out)["d"]
    except Exception:
        return pd.DataFrame()
    pares = re.findall(r"ShowMoreInformation\('(\d+)','[^']*','([^']*)'", str(html_s))
    df = pd.DataFrame(pares, columns=["serie","etiqueta"]).drop_duplicates("serie")
    # el codigo de generico de 3 digitos abre la etiqueta: "006 Maiz"
    df["generico"] = df.etiqueta.str.extract(r"^(\d{3})\s")[0]
    return df

def exporta(id_estructura, series, anio_i=1988, anio_f=2024):
    ref = f"{BASE}/Estructura.aspx?idEstructura={id_estructura}"
    ser = "c|" + "".join(f"{s}," for s in series)
    args = ["curl","-s","-m","300","-A",UA,"-e",ref,
            "-d",f"idEstructura={id_estructura}","-d","_formato=CSV",
            "-d",f"_anioI={anio_i}","-d",f"_anioF={anio_f}",
            "-d","_meta=0","-d","_tipo=Niveles","--data-urlencode","_info=Índices",
            "-d","_orient=vertical","-d","esquema=",
            "-d",f"cvEstructura={id_estructura}","-d","pf=inp",
            "-d",f"cuadro={id_estructura}","--data-urlencode",f"_series={ser}",EXP]
    return _curl(args, timeout=360)

MES = {m: i+1 for i, m in enumerate(
    ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"])}

def parsea(raw, mapa):
    """CSV ancho (fechas en filas, series en columnas) -> panel largo."""
    import csv, io
    rows = list(csv.reader(io.StringIO(raw.decode("latin-1"))))
    hdr = next((i for i, r in enumerate(rows) if r and r[0].strip() == "Fecha"), None)
    if hdr is None: return pd.DataFrame()
    ids = [c.strip() for c in rows[hdr][1:]]
    rec = []
    for r in rows[hdr+1:]:
        if not r or not re.match(r"^[12]Q ", r[0]): continue
        q, mes, anio = r[0].split()
        f = (pd.Timestamp(int(anio), MES[mes], 15) if q == "1Q"
             else pd.Timestamp(int(anio), MES[mes], 1) + pd.offsets.MonthEnd(0))
        for sid, v in zip(ids, r[1:]):
            g = mapa.get(sid)
            if not g: continue
            v = v.strip()
            if v in ("N/E", ""): continue
            try: rec.append({"fecha": f, "generico": g, "indice": float(v)})
            except ValueError: pass
    return pd.DataFrame(rec)

if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    est = pd.read_csv("data/processed/catalogo_estructuras_quincenal.csv", dtype=str)
    ciudades = est[est.nivel == "ciudad"]
    # solo genericos que tienen clasificacion productor/consumidor + grupo placebo
    cl = pd.read_csv("data/processed/clasificacion_productor.csv", dtype={"generico": str})
    clasificados = set(cl.generico.unique())
    print(f"{len(ciudades)} ciudades | {len(clasificados)} genericos clasificados", flush=True)

    for k, (_, c) in enumerate(ciudades.iterrows(), 1):
        f = f"{D}/{c.id}.csv"
        if os.path.exists(f) and os.path.getsize(f) > 5000:
            continue
        try:
            cat = catalogo_series(c.id)
            if cat.empty:
                print(f"  [{k}/{len(ciudades)}] {c.nombre[:24]}: SIN CATALOGO", flush=True)
                continue
            sel = cat.dropna(subset=["generico"])
            # clasificados + hasta 60 no clasificados como placebo
            pri = sel[sel.generico.isin(clasificados)]
            pla = sel[~sel.generico.isin(clasificados)].head(60)
            use = pd.concat([pri, pla])
            mapa = dict(zip(use.serie, use.generico))
            raw = exporta(c.id, use.serie.tolist())
            d = parsea(raw, mapa)
            if d.empty:
                print(f"  [{k}/{len(ciudades)}] {c.nombre[:24]}: EXPORT VACIO", flush=True)
                continue
            d["cod_estructura"] = c.id
            d["ciudad_nombre"] = c.nombre
            d.to_csv(f, index=False)
            print(f"  [{k}/{len(ciudades)}] {c.nombre[:24]:24} series={len(use):>3} "
                  f"filas={len(d):>7} {d.fecha.min():%Y-%m}→{d.fecha.max():%Y-%m}", flush=True)
        except Exception as e:
            print(f"  [{k}/{len(ciudades)}] {c.nombre[:24]}: FALLO {str(e)[:50]}", flush=True)
        time.sleep(2)
    print("QUINCENAL TERMINADO", flush=True)
