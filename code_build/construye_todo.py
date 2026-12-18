"""Reconstruye clasificacion productor/consumidor y los dos choques de sequia,
ahora con agricola + pecuario (56 genericos)."""
import sys
import pandas as pd, numpy as np
sys.path.insert(0,"src")
from produccion_por_generico import tabla, pesos, lq_estatal
from clasifica_productor import poblacion_estados, ciudad_a_estado
from choques_sequia import panel_sequia, a_mensual, choque_local

tok=dict(l.strip().split("=",1) for l in open(".env") if "=" in l)["INEGI_TOKEN"]
pob=poblacion_estados(tok)
pobl=pd.DataFrame([{"Idestado":k,"poblacion":v[1]} for k,v in pob.items()])

t=tabla()
# --- riego solo aplica a agricola; para pecuario queda NA ---
from carga_siap import carga
agr=carga(2015,2024); agr["ent"]=agr.Idestado
rg=(agr.assign(r=lambda d:(d.Nommodalidad=="Riego")*d.Sembrada)
       .groupby("ent").agg(sup=("Sembrada","sum"),supr=("r","sum")).reset_index())
rg["pct_riego_estado"]=rg.supr/rg.sup

lq=lq_estatal(t,pobl)
# Producto cartesiano estado x generico: un estado SIN produccion de un bien no debe
# desaparecer -- es el caso consumidor mas puro (ej. CDMX y el trigo). LQ=0.
rejilla=pd.MultiIndex.from_product([sorted(lq.generico.unique()), sorted(pobl.Idestado)],
                                   names=["generico","ent"]).to_frame(index=False)
lq=rejilla.merge(lq,on=["generico","ent"],how="left")
lq["LQ"]=lq.LQ.fillna(0.0); lq["share"]=lq.share.fillna(0.0)
ciu=pd.read_csv("data/processed/catalogo_ciudades_pp.csv",dtype={"cod_ciudad":str})
ciu["ent"]=ciu.nombre.map(ciudad_a_estado)
cl=(ciu.merge(lq,on="ent",how="inner").merge(rg[["ent","pct_riego_estado"]],on="ent",how="left"))
cl["productora"]=(cl.LQ>1).astype(int)
tipo=t.groupby("generico").tipo.agg(lambda s:"|".join(sorted(set(s))))
cl["tipo"]=cl.generico.map(tipo)
cl.to_csv("data/processed/clasificacion_productor.csv",index=False)
print(f"CLASIFICACION: {len(cl):,} pares | {cl.cod_ciudad.nunique()} ciudades "
      f"| {cl.generico.nunique()} genericos | productoras {cl.productora.mean():.1%}")
print(cl.groupby("tipo").agg(n=("LQ","size"), pct_prod=("productora","mean")).round(3).to_string())

# --- choques ---
sev_m=a_mensual(panel_sequia())
loc=choque_local(sev_m); loc.to_csv("data/processed/choque_local_ciudad.csv")
w=pesos(t)
mp=pd.read_csv("data/processed/mapeo_ciudad_municipio.csv",dtype={"cod_ciudad":str})
est=mp.groupby("cod_ciudad").cve_ent.first().to_dict()
ent_mun=pd.Series(sev_m.index//1000,index=sev_m.index)
filas=[]
for g,sub in w.groupby("generico"):
    sub=sub[sub.cve.isin(sev_m.index)]
    if sub.empty: continue
    pz=sub.set_index("cve").w.reindex(sev_m.index).fillna(0.0)
    for cod,e in est.items():
        p=pz.where(ent_mun!=e,0.0)
        if p.sum()<=0: continue
        s=(sev_m.mul(p,axis=0)).sum()/p.sum()
        filas.append(pd.DataFrame({"fecha":s.index,"cod_ciudad":cod,"generico":g,
                                   "choque_nac_loo":s.values}))
nac=pd.concat(filas,ignore_index=True)
L=loc.reset_index().melt("fecha",var_name="cod_ciudad",value_name="choque_local")
L["fecha"]=pd.to_datetime(L.fecha); nac["fecha"]=pd.to_datetime(nac.fecha)
j=nac.merge(L,on=["fecha","cod_ciudad"]).merge(
    cl[["cod_ciudad","generico","LQ","productora","pct_riego_estado","tipo"]],
    on=["cod_ciudad","generico"],how="left")
j.to_csv("data/processed/choques_panel.csv",index=False)
print(f"\nPANEL DE CHOQUES: {len(j):,} filas | {j.generico.nunique()} genericos "
      f"| {j.fecha.nunique()} meses ({j.fecha.min():%Y-%m} a {j.fecha.max():%Y-%m})")
print(f"correlacion local vs nacional-LOO = {j.choque_local.corr(j.choque_nac_loo):.3f}")
print(f"cobertura de clasificacion en el panel: {j.LQ.notna().mean():.1%}")
