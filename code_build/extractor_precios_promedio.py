"""Extractor de precios promedio del INPC (INEGI), por ciudad x generico x mes.

Hallazgos que lo hacen funcionar (NO documentados por INEGI):
  - endpoint: /app/preciospromedio/Exportacion.aspx  (Descarga.aspx redirige, no sirve)
  - `series` = codigos de GENERICO de 3 digitos, con coma inicial y final: ",006,061,"
               (son los digitos 12:15 del codigo de 15 del arbol de productos)
  - `ent`    = ciudades con prefijo "01_", coma inicial y final: ",01_09,"
  - `bs`     = generacion de canasta; determina la ventana temporal disponible:
                 ""    -> 2011/01 - 2018/07
                 "18"  -> 2018/08 - 2024/07
                 "18a" -> 2024/08 - 2026/08   (vigente)
  - `pi`/`pf` = periodo AAAAMM ; `tipo` = CSV
  - respuesta en latin-1, con 5 lineas de preambulo antes del encabezado
  - limite de exportacion: 200,000 registros por consulta
"""
import io, time, subprocess
import pandas as pd

URL = "https://www.inegi.org.mx/app/preciospromedio/Exportacion.aspx"
UA  = "Mozilla/5.0"
VENTANAS = {"": ("201101","201807"), "18": ("201808","202407"), "18a": ("202408","202608")}

def _lista(xs, pref=""):
    return "," + "".join(f"{pref}{x}," for x in xs)

def extrae(genericos, ciudades, bs="18a", pi=None, pf=None, timeout=240):
    """genericos: codigos de 3 digitos (str). ciudades: codigos de 2 digitos (str)."""
    d0, d1 = VENTANAS[bs]
    # transporte por curl: el Python de python.org en macOS no trae CA bundle
    args=["curl","-s","-m",str(timeout),"-A",UA,
          "-e",f"https://www.inegi.org.mx/app/preciospromedio/?bs={bs}",
          "-d","series="+_lista(genericos), "-d","ent="+_lista(ciudades,"01_"),
          "-d","tipo=CSV", "-d","pi="+(pi or d0), "-d","pf="+(pf or d1),
          "-d","bs="+bs, URL]
    raw=subprocess.run(args,capture_output=True,check=True).stdout
    txt = raw.decode("latin-1")
    try:
        df = pd.read_csv(io.StringIO(txt), skiprows=5)
        df.attrs["filas_descartadas"] = 0
    except Exception:
        # algunas Especificacion traen comas sin escapar -> parser tolerante,
        # contando lo descartado para que quede auditable (nunca en silencio)
        total = sum(1 for _ in io.StringIO(txt)) - 6
        df = pd.read_csv(io.StringIO(txt), skiprows=5,
                         engine="python", on_bad_lines="skip")
        df.attrs["filas_descartadas"] = max(total - len(df), 0)
        print(f"    AVISO: {df.attrs['filas_descartadas']} filas mal formadas descartadas", flush=True)
    df.columns = [c.strip() for c in df.columns]
    df["bs"] = bs
    return df

def extrae_todo(genericos, ciudades, bss=("18","18a"), pausa=2.0):
    """Encadena generaciones de canasta. OJO: hay quiebres de definicion de producto
    entre canastas; no empalmar series sin revisar la columna Especificacion."""
    out = []
    for bs in bss:
        out.append(extrae(genericos, ciudades, bs=bs))
        time.sleep(pausa)
    return pd.concat(out, ignore_index=True)

if __name__ == "__main__":
    gen = pd.read_csv("data/processed/catalogo_genericos_pp.csv", dtype=str)
    ciu = pd.read_csv("data/processed/catalogo_ciudades_pp.csv", dtype=str)
    print(f"catalogo: {len(gen)} genericos, {len(ciu)} ciudades")
    # prueba de escala: 3 genericos agricolas x TODAS las ciudades, canasta vigente
    df = extrae(["006","061","071"], ciu.cod_ciudad.tolist(), bs="18a")
    lo, hi = df.Año.min(), df.Año.max()
    print(f"filas={len(df)}  ciudades={df['Nombre ciudad'].nunique()}  "
          f"genericos={df['Genérico'].nunique()}  "
          f"rango={lo}/{df[df.Año==lo].Mes.min()} -> {hi}/{df[df.Año==hi].Mes.max()}")
    df.to_csv("data/interim/pp_55ciudades_3genericos_18a.csv", index=False)
    print("guardado en data/interim/pp_55ciudades_3genericos_18a.csv")
