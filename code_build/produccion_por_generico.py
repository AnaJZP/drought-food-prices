"""Produccion por municipio x generico INPC, combinando SIAP agricola y pecuario.

Un generico puede alimentarse de varias fuentes (ej. panes <- trigo; embutidos <- cerdo).
Cuando eso pasa, cada fuente contribuye ponderada por su VALOR nacional de produccion,
no por igual: si el 90% del valor viene de un cultivo, ese cultivo debe dominar el peso.
"""
import sys
import pandas as pd
sys.path.insert(0,"src")
from carga_siap import carga
from carga_siap_pec import carga_pec, CONCORDANCIA_PEC, CONCORDANCIA_PEC_DEBIL
from clasifica_productor import CONCORDANCIA as CONCORDANCIA_AGR

def tabla(desde=2015, hasta=2024, incluir_debil=True):
    """Devuelve DataFrame: cve (municipio) x generico x volumen x valor, fuente."""
    agr=carga(desde,hasta); agr["cve"]=agr.Idestado*1000+agr.Idmunicipio
    a=(agr.groupby(["cve","Nomcultivo"])
          .agg(vol=("Volumenproduccion","sum"), val=("Valorproduccion","sum")).reset_index()
          .rename(columns={"Nomcultivo":"fuente"}))
    a["tipo"]="agricola"
    pec=carga_pec(desde,hasta)
    p=(pec.groupby(["cve","Nomespecie","Nomproducto"])
          .agg(vol=("Volumen","sum"), val=("Valor","sum")).reset_index())
    p["fuente"]=p.Nomespecie+"|"+p.Nomproducto; p["tipo"]="pecuario"
    p=p[["cve","fuente","vol","val","tipo"]]
    base=pd.concat([a[["cve","fuente","vol","val","tipo"]],p],ignore_index=True)

    mapa=[]
    for cultivo,gens in CONCORDANCIA_AGR.items():
        for g in gens: mapa.append({"fuente":cultivo,"generico":g,"calidad":"directa"})
    for (e,pr),gens in CONCORDANCIA_PEC.items():
        for g in gens: mapa.append({"fuente":f"{e}|{pr}","generico":g,"calidad":"directa"})
    if incluir_debil:
        for (e,pr),gens in CONCORDANCIA_PEC_DEBIL.items():
            for g in gens: mapa.append({"fuente":f"{e}|{pr}","generico":g,"calidad":"debil"})
    mapa=pd.DataFrame(mapa).drop_duplicates(["fuente","generico"])
    return base.merge(mapa,on="fuente",how="inner")

def pesos(t):
    """w[municipio,generico]: participacion del municipio, con fuentes ponderadas por valor."""
    # participacion del municipio DENTRO de su fuente
    t=t.copy()
    t["sh_fuente"]=t.vol/t.groupby("fuente").vol.transform("sum").replace(0,pd.NA)
    # peso de cada fuente dentro del generico, por VALOR nacional
    vf=t.groupby(["generico","fuente"]).val.sum().reset_index()
    vf["w_fuente"]=vf.val/vf.groupby("generico").val.transform("sum").replace(0,pd.NA)
    t=t.merge(vf[["generico","fuente","w_fuente"]],on=["generico","fuente"])
    t["w"]=t.sh_fuente*t.w_fuente
    w=t.groupby(["generico","cve"]).w.sum().reset_index()
    w["w"]=w.w/w.groupby("generico").w.transform("sum")
    return w.dropna(subset=["w"])

def lq_estatal(t, pobl):
    """Cociente de localizacion por estado x generico."""
    t=t.copy(); t["ent"]=t.cve//1000
    t["sh_fuente"]=t.vol/t.groupby("fuente").vol.transform("sum").replace(0,pd.NA)
    vf=t.groupby(["generico","fuente"]).val.sum().reset_index()
    vf["w_fuente"]=vf.val/vf.groupby("generico").val.transform("sum").replace(0,pd.NA)
    t=t.merge(vf[["generico","fuente","w_fuente"]],on=["generico","fuente"])
    t["share"]=t.sh_fuente*t.w_fuente
    s=t.groupby(["generico","ent"]).share.sum().reset_index()
    s["share"]=s.share/s.groupby("generico").share.transform("sum")
    pb=pobl.rename(columns={"Idestado":"ent"}).copy()
    pb["sh_pob"]=pb.poblacion/pb.poblacion.sum()
    s=s.merge(pb[["ent","sh_pob"]],on="ent",how="left")
    s["LQ"]=s.share/s.sh_pob
    return s

if __name__=="__main__":
    t=tabla()
    print(f"tabla combinada: {len(t):,} filas | {t.generico.nunique()} genericos "
          f"| {t.cve.nunique():,} municipios")
    print(t.groupby("tipo").generico.nunique().rename("genericos por tipo").to_string())
    print(f"mapeos debiles: {t[t.calidad=='debil'].generico.nunique()} genericos")
    w=pesos(t); w.to_csv("data/processed/pesos_produccion_generico.csv",index=False)
    print(f"\npesos: {w.generico.nunique()} genericos x {w.cve.nunique():,} municipios "
          f"-> data/processed/pesos_produccion_generico.csv")
