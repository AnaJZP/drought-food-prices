"""Participacion de riego en la produccion de los cultivos que alimentan cada generico."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "src")
from carga_siap import carga
from produccion_por_generico import tabla

def riego_por_generico():
    """share de riego en la produccion de los cultivos que alimentan cada generico."""
    agr = carga(2015, 2024)
    agr["es_riego"] = (agr.Nommodalidad == "Riego").astype(float)
    r = (agr.assign(vr=lambda d: d.es_riego * d.Volumenproduccion)
            .groupby("Nomcultivo")
            .agg(vol=("Volumenproduccion", "sum"), vr=("vr", "sum")).reset_index())
    r["pct_riego"] = r.vr / r.vol.replace(0, np.nan)
    t = tabla()
    t = t[t.tipo == "agricola"].merge(r[["Nomcultivo","pct_riego"]],
                                      left_on="fuente", right_on="Nomcultivo", how="left")
    # ponderar por valor de la fuente dentro del generico
    vf = t.groupby(["generico","fuente"]).agg(val=("val","sum"),
                                              pct=("pct_riego","first")).reset_index()
    vf["w"] = vf.val / vf.groupby("generico").val.transform("sum").replace(0, np.nan)
    g = (vf.dropna(subset=["pct"])
           .groupby("generico")
           .apply(lambda d: (d.pct * d.w).sum() / d.w.sum(), include_groups=False)
           .rename("pct_riego_gen").reset_index())
    return g

if __name__ == "__main__":
    g = riego_por_generico()
    gn = pd.read_csv("data/processed/catalogo_genericos_pp.csv", dtype=str).set_index("cod_export_3").nombre
    g["nombre"] = g.generico.map(gn)
    g.sort_values("pct_riego_gen").to_csv("data/processed/riego_por_generico.csv", index=False)
