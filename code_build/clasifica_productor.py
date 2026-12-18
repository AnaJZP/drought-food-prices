"""Clasificacion productor/consumidor por ciudad INPC x generico.

CONGELADA ANTES DE VER ESTIMACIONES POR CIUDAD. Esto es deliberado: la hipotesis
productor/consumidor surgio de observar un signo negativo en Culiacan, asi que la
clasificacion debe fijarse con datos externos (SIAP) antes de estimar, o el ejercicio
degenera en ajustar la historia al resultado.

Medida: cociente de localizacion (location quotient)
    LQ[s,g] = (produccion_[s,g] / produccion_nacional_[g]) / (poblacion_s / poblacion_nacional)
    LQ > 1  -> el estado produce mas del cultivo g que su participacion poblacional
               => region PRODUCTORA de g
    LQ < 1  -> region CONSUMIDORA de g
Variable de mecanismo: participacion de superficie de RIEGO (prueba la hipotesis de
que el riego protege el volumen pero no el calendario de cosecha).
"""
import json, subprocess, sys, re
import pandas as pd
sys.path.insert(0,"src")
from carga_siap import carga

# ---------- concordancia cultivo SIAP -> generico INPC (codigo de 3 digitos) ----------
# Solo mapeo donde la relacion insumo-producto es directa y defendible.
CONCORDANCIA = {
    # fresco, mapeo 1:1
    "Aguacate":["045"], "Durazno":["046"], "Guayaba":["047"], "Limón":["048"],
    "Manzana":["049"], "Melón":["050"], "Naranja":["051"], "Papaya":["052"],
    "Pera":["053"], "Piña":["054"], "Plátano":["055"], "Sandía":["056"], "Uva":["057"],
    "Calabacita":["060"], "Cebolla":["061"], "Chayote":["062"], "Tomate rojo (jitomate)":["070"],
    "Lechuga":["071"], "Col (repollo)":["071"], "Nopalitos":["072"], "Ejote":["067"],
    "Chile verde":["063","065"],          # poblano y serrano
    # granos: el cultivo alimenta varios genericos procesados
    "Maíz grano":["006","007","014","016"],        # maiz, masa/harina, tortilla, tostadas
    "Trigo grano":["005","015","011","008","009","010","004"],  # harina, tortilla trigo, pasta, panes, galletas
    "Arroz palay":["001"],
    # cerrados despues de revisar el catalogo completo de genericos (antes faltaban)
    "Frijol":["068","069"],               # frijol, frijol procesado
    "Papa":["073","074"],                 # papa y otros tuberculos, papas fritas
    "Pepino":["075"],
    "Tomate verde":["076"],
    "Caña de azúcar":["082"],             # azucar
    "Café cereza":["096","097"],          # cafe soluble, cafe tostado
}
# ---------- ciudades INPC -> estado (clave INEGI) ----------
ABR = {"Ags.":1,"B.C.":2,"B.C.S.":3,"Camp.":4,"Coah.":5,"Col.":6,"Chis.":7,"Chih.":8,
 "Dgo.":10,"Gto.":11,"Gro.":12,"Hgo.":13,"Jal.":14,"Edo. de Méx.":15,"Méx.":15,
 "Mich.":16,"Mor.":17,"Nay.":18,"N.L.":19,"Oax.":20,"Pue.":21,"Qro.":22,"Q. Roo.":23,
 "Q.R.":23,"S.L.P.":24,"Sin.":25,"Son.":26,"Tab.":27,"Tamps.":28,"Tlax.":29,
 "Ver.":30,"Yuc.":31,"Zac.":32}

def ciudad_a_estado(nombre):
    if "Cd. de México" in nombre or "Met." in nombre: return 9
    m=re.search(r',\s*(.+?)\.?$', nombre.strip())
    if not m: return None
    key=m.group(1).strip()
    for k,v in ABR.items():
        if key==k.rstrip('.') or key==k or nombre.strip().endswith(k): return v
    return None

def poblacion_estados(token):
    out={}
    for ent in range(1,33):
        url=(f"https://www.inegi.org.mx/app/api/indicadores/desarrolladores/jsonxml/"
             f"INDICATOR/1002000001/es/{ent:02d}/false/BISE/2.0/{token}?type=json")
        r=subprocess.run(["curl","-s","-m","30","-A","Mozilla/5.0",url],capture_output=True)
        try:
            obs=json.loads(r.stdout)["Series"][0]["OBSERVATIONS"]
            ult=max(obs,key=lambda o:int(o["TIME_PERIOD"]))
            out[ent]=(int(ult["TIME_PERIOD"]), float(ult["OBS_VALUE"]))
        except Exception: out[ent]=(None,None)
    return out

if __name__=="__main__":
    tok=dict(l.strip().split("=",1) for l in open(".env") if "=" in l)["INEGI_TOKEN"]
    pob=poblacion_estados(tok)
    pdf=pd.DataFrame([{"Idestado":k,"anio_pob":v[0],"poblacion":v[1]} for k,v in pob.items()])
    print("poblacion: anios usados =", sorted(set(pdf.anio_pob.dropna())), "| faltantes =", pdf.poblacion.isna().sum())

    siap=carga(2015,2024)
    prod=(siap.groupby(["Idestado","Nomcultivo"])
              .agg(vol=("Volumenproduccion","sum"), val=("Valorproduccion","sum")).reset_index())
    rieg=(siap.assign(r=lambda d:(d.Nommodalidad=="Riego")*d.Sembrada)
              .groupby(["Idestado","Nomcultivo"]).agg(sup=("Sembrada","sum"),supr=("r","sum")).reset_index())
    rieg["pct_riego"]=rieg.supr/rieg.sup.replace(0,pd.NA)

    filas=[]
    nac_pob=pdf.poblacion.sum()
    for cultivo,gens in CONCORDANCIA.items():
        if not gens: continue
        sub=prod[prod.Nomcultivo==cultivo]
        if sub.empty: print(f"  AVISO: cultivo sin datos en SIAP -> {cultivo}"); continue
        nac=sub.vol.sum()
        for _,x in sub.iterrows():
            p=pdf.loc[pdf.Idestado==x.Idestado,"poblacion"]
            if p.empty or pd.isna(p.iloc[0]) or nac==0: continue
            lq=(x.vol/nac)/(p.iloc[0]/nac_pob)
            pr=rieg[(rieg.Idestado==x.Idestado)&(rieg.Nomcultivo==cultivo)].pct_riego
            for g in gens:
                filas.append({"Idestado":int(x.Idestado),"cultivo":cultivo,"generico":g,
                              "vol":x.vol,"LQ":lq,"pct_riego":float(pr.iloc[0]) if len(pr) and pd.notna(pr.iloc[0]) else None})
    cl=pd.DataFrame(filas)
    # una ciudad puede mapear a varios cultivos por generico -> promedio ponderado por volumen
    cl=(cl.groupby(["Idestado","generico"])
          .apply(lambda d: pd.Series({
              "LQ": (d.LQ*d.vol).sum()/d.vol.sum() if d.vol.sum()>0 else None,
              "pct_riego": (d.pct_riego*d.vol).sum()/d[d.pct_riego.notna()].vol.sum() if d.pct_riego.notna().any() else None,
              "cultivos": "|".join(sorted(set(d.cultivo)))}), include_groups=False)
          .reset_index())
    ciu=pd.read_csv("data/processed/catalogo_ciudades_pp.csv",dtype={"cod_ciudad":str})
    ciu["Idestado"]=ciu.nombre.map(ciudad_a_estado)
    print("ciudades sin estado asignado:", ciu[ciu.Idestado.isna()].nombre.tolist())
    out=ciu.merge(cl,on="Idestado",how="inner")
    out["productora"]=(out.LQ>1).astype(int)
    out.to_csv("data/processed/clasificacion_productor.csv",index=False)
    print(f"\nclasificacion: {len(out):,} pares ciudad x generico, "
          f"{out.cod_ciudad.nunique()} ciudades, {out.generico.nunique()} genericos")
    print(f"productoras (LQ>1): {out.productora.mean():.1%} de los pares")
