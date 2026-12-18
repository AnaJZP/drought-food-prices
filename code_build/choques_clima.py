"""Choques de temperatura y precipitacion, construidos en paralelo a los de sequia.

Motivo del rediseno: Arellano Gonzalez, Juarez-Torres y Zazueta Borboa (2023b, Banxico
WP 2023-02) encuentran una relacion en U entre TEMPERATURA y precios de hortalizas, y
senalan que la horticultura mexicana, al ser 93.6% de riego, es "more susceptible to
temperature shocks and less susceptible to precipitation shocks". Nunca estiman el canal
de precipitacion. Nuestra hipotesis vive justo en esa celda vacia.

Por eso temperatura y sequia deben entrar como choques SEPARADOS, no la temperatura como
control lineal: son canales economicos distintos (rendimiento vs. calendario de cosecha)
con predicciones distintas.

Anomalias: desviacion respecto a la normal del propio estado para ese mes del ano,
estandarizada. Asi un coeficiente se lee "por desviacion estandar", comparable con los
choques de 2 d.e. que reporta Banxico.

Versiones LOCAL (estado propio de la ciudad) y NACIONAL ponderada por produccion con
leave-one-out (excluye el estado propio), igual que para la sequia.
"""
import sys
import pandas as pd, numpy as np
sys.path.insert(0,"src")

def anomalias_estatales():
    c=pd.read_csv("data/processed/clima_estatal_mensual.csv",parse_dates=["fecha"])
    c["moy"]=c.fecha.dt.month
    for v in ["TMED","PREC"]:
        g=c.groupby(["Idestado","moy"])[v]
        c[f"{v}_anom"]=(c[v]-g.transform("mean"))/g.transform("std").replace(0,np.nan)
    return c[["Idestado","fecha","TMED","PREC","TMED_anom","PREC_anom"]]

def pesos_estatales():
    """Pasa las ponderaciones municipales de produccion a nivel estado."""
    w=pd.read_csv("data/processed/pesos_produccion_generico.csv",dtype={"generico":str})
    w["Idestado"]=w.cve//1000
    s=w.groupby(["generico","Idestado"]).w.sum().reset_index()
    return s

def construye():
    an=anomalias_estatales()
    we=pesos_estatales()
    mp=pd.read_csv("data/processed/mapeo_ciudad_municipio.csv",dtype={"cod_ciudad":str})
    est=mp.groupby("cod_ciudad").cve_ent.first().rename("ent_ciudad").reset_index()

    # --- LOCAL: anomalia del estado propio de la ciudad ---
    loc=(est.merge(an,left_on="ent_ciudad",right_on="Idestado")
            .rename(columns={"TMED_anom":"t_loc","PREC_anom":"p_loc"})
            [["cod_ciudad","fecha","t_loc","p_loc"]])

    # --- NACIONAL ponderada por produccion, leave-one-out ---
    piv_t=an.pivot(index="Idestado",columns="fecha",values="TMED_anom")
    piv_p=an.pivot(index="Idestado",columns="fecha",values="PREC_anom")
    filas=[]
    for g,sub in we.groupby("generico"):
        sub=sub[sub.Idestado.isin(piv_t.index)]
        if sub.empty: continue
        pz=sub.set_index("Idestado").w.reindex(piv_t.index).fillna(0.0)
        for _,r in est.iterrows():
            p=pz.where(pz.index!=r.ent_ciudad, 0.0)
            if p.sum()<=0: continue
            st=(piv_t.mul(p,axis=0)).sum()/p.sum()
            sp=(piv_p.mul(p,axis=0)).sum()/p.sum()
            filas.append(pd.DataFrame({"fecha":st.index,"cod_ciudad":r.cod_ciudad,
                                       "generico":g,"t_nac":st.values,"p_nac":sp.values}))
    nac=pd.concat(filas,ignore_index=True)
    out=nac.merge(loc,on=["cod_ciudad","fecha"],how="left")
    for c in ["t_loc","t_nac"]: out[c+"2"]=out[c]**2      # cuadratico -> forma en U
    return out

if __name__=="__main__":
    d=construye()
    d.to_csv("data/processed/choques_clima.csv",index=False)
    print(f"choques clima: {len(d):,} filas | {d.cod_ciudad.nunique()} ciudades "
          f"| {d.generico.nunique()} genericos | {d.fecha.nunique()} meses")
    print("\ncorrelaciones entre choques (deben ser bajas para identificar por separado):")
    sq=pd.read_csv("data/processed/choques_panel.csv",parse_dates=["fecha"],
                   dtype={"cod_ciudad":str,"generico":str})
    j=d.merge(sq[["fecha","cod_ciudad","generico","choque_local","choque_nac_loo"]],
              on=["fecha","cod_ciudad","generico"],how="inner")
    cols=["t_loc","t_nac","p_loc","p_nac","choque_local","choque_nac_loo"]
    print(j[cols].corr().round(3).to_string())
