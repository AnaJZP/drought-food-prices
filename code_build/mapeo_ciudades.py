"""Mapeo ciudad INPC -> municipio(s) INEGI, para cruzar con el monitor de sequia.

49 de 55 ciudades empatan por nombre con su municipio. Las 6 excepciones son ciudades
cuyo nombre diferia del municipio; asignadas a mano y verificadas contra el catalogo
del monitor de sequia:
  AMCM        -> las 16 demarcaciones de la CDMX (promedio)
  Villahermosa-> Centro, Tab.
  Chetumal    -> Othon P. Blanco, Q.R.
  Cancun      -> Benito Juarez, Q.R.
  Esperanza   -> Cajeme, Son. (Esperanza es localidad de Cajeme)
  Iguala      -> Iguala de la Independencia (no Igualapa)
"""
import pandas as pd, unicodedata, re
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z ]','',s).strip()
ABR={"Ags.":1,"B.C.":2,"B.C.S.":3,"Camp.":4,"Coah.":5,"Col.":6,"Chis.":7,"Chih.":8,
 "Dgo.":10,"Gto.":11,"Gro.":12,"Hgo.":13,"Jal.":14,"Edo. de Méx.":15,"Méx.":15,
 "Mich.":16,"Mor.":17,"Nay.":18,"N.L.":19,"Oax.":20,"Pue.":21,"Qro.":22,"Q. Roo.":23,
 "Q.R.":23,"S.L.P.":24,"Sin.":25,"Son.":26,"Tab.":27,"Tamps.":28,"Tlax.":29,
 "Ver.":30,"Yuc.":31,"Zac.":32}
MANUAL={"Villahermosa":("Centro",27), "Chetumal":("Othón P. Blanco",23),
        "Cancún":("Benito Juárez",23), "Esperanza":("Cajeme",26),
        "Iguala":("Iguala de la Independencia",12)}

def construye():
    sq=pd.read_excel("data/raw/MunicipiosSequia.xlsx",sheet_name="MUNICIPIOS",usecols="A:E")
    sq["k"]=sq.NOMBRE_MUN.map(norm)
    ciu=pd.read_csv("data/processed/catalogo_ciudades_pp.csv",dtype={"cod_ciudad":str})
    out=[]
    for _,c in ciu.iterrows():
        n=c.nombre
        if "Met." in n or "Cd. de México" in n:            # AMCM = 16 demarcaciones
            for _,m in sq[sq.CVE_ENT==9].iterrows():
                out.append({"cod_ciudad":c.cod_ciudad,"ciudad":n,"cve_mun":int(m.CVE_CONCATENADA),
                            "municipio":m.NOMBRE_MUN,"cve_ent":9,"metodo":"manual_amcm"})
            continue
        ent=next((v for k,v in ABR.items() if n.strip().endswith(k)), None)
        base=re.sub(r'^(Cd\.|Ciudad)\s+','',re.sub(r',.*$','',n)).strip()
        hit=None; met="auto"
        if base in MANUAL:
            mn,me=MANUAL[base]; hit=sq[(sq.CVE_ENT==me)&(sq.NOMBRE_MUN==mn)]; met="manual"
        if hit is None or len(hit)==0:
            cand=sq[sq.CVE_ENT==ent]
            hit=cand[cand.k==norm(base)]
            if len(hit)==0: hit=cand[cand.k.str.contains(norm(base),na=False)]
        if len(hit)==0: raise RuntimeError(f"sin match: {n}")
        m=hit.iloc[0]
        out.append({"cod_ciudad":c.cod_ciudad,"ciudad":n,"cve_mun":int(m.CVE_CONCATENADA),
                    "municipio":m.NOMBRE_MUN,"cve_ent":int(m.CVE_ENT),"metodo":met})
    return pd.DataFrame(out)

if __name__=="__main__":
    m=construye(); m.to_csv("data/processed/mapeo_ciudad_municipio.csv",index=False)
    print(f"{m.cod_ciudad.nunique()} ciudades -> {len(m)} municipios")
    print(m.metodo.value_counts().to_string())
    print("\nmanuales y AMCM:")
    print(m[m.metodo!="auto"].groupby(["ciudad"]).size().rename("n_municipios").to_string())
