"""Dos choques de sequia, con predicciones de signo OPUESTO.

La logica: un choque climatico llega a una ciudad por dos canales distintos.

  1) LOCAL  - sequia en el municipio de la propia ciudad.
     Canal de oferta local: adelanto de cosecha, desvio de producto de exportacion
     al mercado nacional, degradacion de calidad. Predice precio a la BAJA en
     regiones productoras.

  2) NACIONAL PONDERADO POR PRODUCCION - para cada generico g,
        choque[g,t] = sum_m  w[m,g] * severidad[m,t]
     donde w[m,g] = participacion del municipio m en la produccion nacional del
     cultivo que alimenta a g (promedio 2015-2024).
     Canal de escasez agregada. Predice precio al ALZA, sobre todo en consumidoras.

Separarlos importa: un solo choque con interaccion los confunde. Con dos choques los
dos canales se identifican por separado y los signos opuestos son contrastables.
"""
import sys, re
import pandas as pd, numpy as np
sys.path.insert(0,"src")
from carga_siap import carga
from clasifica_productor import CONCORDANCIA

SEV={'D0':1,'D1':2,'D2':3,'D3':4,'D4':5}

def panel_sequia():
    sq=pd.read_excel("data/raw/MunicipiosSequia.xlsx",sheet_name="MUNICIPIOS")
    dt=[c for c in sq.columns if not isinstance(c,str)]
    s=sq[dt].replace(SEV).apply(pd.to_numeric,errors="coerce").fillna(0.0)
    s.index=sq.CVE_CONCATENADA.values
    s.columns=pd.DatetimeIndex(dt)
    return s                                   # municipios x fechas

def a_mensual(df):
    """Monitor es mensual 2003-2013 y quincenal desde feb-2014 -> promedio mensual."""
    m=df.T.copy(); m.index=pd.DatetimeIndex(m.index)
    return m.resample("ME").mean().T

def choque_local(sev_m):
    mp=pd.read_csv("data/processed/mapeo_ciudad_municipio.csv",dtype={"cod_ciudad":str})
    filas=[]
    for cod,g in mp.groupby("cod_ciudad"):
        munis=[c for c in g.cve_mun if c in sev_m.index]
        if not munis: continue
        filas.append(sev_m.loc[munis].mean().rename(cod))
    out=pd.DataFrame(filas)                     # ciudades x meses
    return out.T.rename_axis("fecha")           # meses x ciudades

def pesos_produccion():
    """w[municipio, generico] = participacion en la produccion nacional del cultivo."""
    s=carga(2015,2024)
    s["cve"]=s.Idestado*1000+s.Idmunicipio
    v=s.groupby(["cve","Nomcultivo"]).Volumenproduccion.sum().reset_index()
    filas=[]
    for cultivo,gens in CONCORDANCIA.items():
        if not gens: continue
        sub=v[v.Nomcultivo==cultivo]
        tot=sub.Volumenproduccion.sum()
        if tot<=0: continue
        for g in gens:
            for _,x in sub.iterrows():
                filas.append({"cve":int(x.cve),"generico":g,"w":x.Volumenproduccion/tot})
    w=pd.DataFrame(filas).groupby(["generico","cve"]).w.sum().reset_index()
    # renormalizar: un generico puede venir de varios cultivos (trigo+maiz -> panes)
    w["w"]=w.w/w.groupby("generico").w.transform("sum")
    return w

def choque_nacional_loo(sev_m, w):
    """Leave-one-out: para cada ciudad se EXCLUYE la produccion de su propio estado.

    Sin esto el choque nacional y el local estan correlacionados 0.78-0.88, porque
    una ciudad productora pesa en su propio choque nacional. Excluyendo el estado
    propio, el choque nacional queda genuinamente externo a la ciudad: es la
    correccion estandar de los disenos shift-share (Borusyak-Hull).
    Devuelve panel largo: fecha x ciudad x generico.
    """
    mp=pd.read_csv("data/processed/mapeo_ciudad_municipio.csv",dtype={"cod_ciudad":str})
    est_de_ciudad=mp.groupby("cod_ciudad").cve_ent.first().to_dict()
    ent_de_mun=pd.Series(sev_m.index//1000, index=sev_m.index)
    filas=[]
    for g,sub in w.groupby("generico"):
        sub=sub[sub.cve.isin(sev_m.index)]
        if sub.empty: continue
        pesos=sub.set_index("cve").w.reindex(sev_m.index).fillna(0.0)
        for cod,ent in est_de_ciudad.items():
            p=pesos.where(ent_de_mun!=ent, 0.0)      # excluye el estado propio
            if p.sum()<=0: continue
            serie=(sev_m.mul(p,axis=0)).sum()/p.sum()
            filas.append(pd.DataFrame({"fecha":serie.index,"cod_ciudad":cod,
                                       "generico":g,"choque_nac_loo":serie.values}))
    return pd.concat(filas,ignore_index=True)

if __name__=="__main__":
    sev=panel_sequia(); sev_m=a_mensual(sev)
    print(f"monitor: {sev.shape[0]:,} municipios x {sev.shape[1]} periodos -> "
          f"{sev_m.shape[1]} meses ({sev_m.columns.min():%Y-%m} a {sev_m.columns.max():%Y-%m})")
    loc=choque_local(sev_m); loc.to_csv("data/processed/choque_local_ciudad.csv")
    print(f"choque LOCAL: {loc.shape[0]} meses x {loc.shape[1]} ciudades")
    w=pesos_produccion()
    print(f"pesos de produccion: {w.generico.nunique()} genericos, "
          f"{w.cve.nunique():,} municipios con peso>0")
    nac=choque_nacional_loo(sev_m,w)
    nac.to_csv("data/processed/choque_nacional_loo.csv",index=False)
    print(f"choque NACIONAL leave-one-out: {len(nac):,} filas "
          f"({nac.cod_ciudad.nunique()} ciudades x {nac.generico.nunique()} genericos x "
          f"{nac.fecha.nunique()} meses)")
    print("\n--- concentracion de la produccion (top municipio por generico, muestra) ---")
    gn=pd.read_csv("data/processed/catalogo_genericos_pp.csv",dtype=str).set_index("cod_export_3").nombre
    for g in ["070","045","049","006","061"]:
        if g not in set(w.generico): continue
        t=w[w.generico==g].nlargest(3,"w")
        print(f"  {str(gn.get(g))[:16]:16} top3 concentra {t.w.sum():.1%} de la produccion nacional")
    print("\n--- correlacion local vs nacional-LOO (antes era 0.78-0.88) ---")
    L=loc.reset_index().melt("fecha",var_name="cod_ciudad",value_name="choque_local")
    L["fecha"]=pd.to_datetime(L.fecha); nac["fecha"]=pd.to_datetime(nac.fecha)
    j=nac.merge(L,on=["fecha","cod_ciudad"])
    j.to_csv("data/processed/choques_panel.csv",index=False)
    print(f"  panel unido: {len(j):,} filas -> data/processed/choques_panel.csv")
    print(f"  correlacion global = {j.choque_local.corr(j.choque_nac_loo):.3f}")
    for g,ciudad,et in [("070","09","Culiacan/jitomate"),("045","03","Morelia/aguacate"),
                        ("006","09","Culiacan/maiz"),("070","01","AMCM/jitomate")]:
        k=j[(j.generico==g)&(j.cod_ciudad==ciudad)]
        if len(k)>10:
            print(f"  {et:22} corr = {k.choque_local.corr(k.choque_nac_loo):.3f}")
