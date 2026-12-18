"""Carga SIAP pecuario y concordancia especie-producto -> generico INPC.

Canal climatico distinto al agricola. Para pecuarios la sequia opera por agostadero y
costo de forraje, y el efecto de corto plazo es LIQUIDACION DE HATO: ante falta de
pasto y agua se sacrifica ganado antes de tiempo, la oferta de carne SUBE y el precio
BAJA; meses despues el inventario reducido contrae la oferta y el precio SUBE.
Es decir, se predice un perfil de respuesta con cambio de signo en el tiempo
-- una firma dinamica distinta a la de los cultivos, y por tanto contrastable.
"""
import pandas as pd, glob, re

# OJO: excluir "Ganado en Pie" (duplica a "Carne"); usar solo producto final.
CONCORDANCIA_PEC = {
    ("Ave","Carne"):        ["022"],                       # Pollo
    ("Ave","Huevo plato"):  ["031"],                       # Huevo
    ("Bovino","Carne"):     ["018","025"],                 # Carne de res, Visceras
    ("Porcino","Carne"):    ["017","043"],                 # Carne de cerdo, Manteca
    ("Bovino","Leche"):     ["034","032","033","030",      # leches y crema
                             "036","037","038","039","040",# quesos
                             "041","044"],                 # yogurt, mantequilla
}
# mapeo mas debil: embutidos vienen de cerdo y ave mezclados. Se marca aparte para
# poder estimar con y sin ellos.
CONCORDANCIA_PEC_DEBIL = {
    ("Porcino","Carne"): ["019","020","021","023","024"],  # secas, chorizo, jamon, salchicha, tocino
}

def carga_pec(desde=2015, hasta=2024):
    out=[]
    for f in sorted(glob.glob("data/raw/siap_pec/*.csv")):
        y=int(re.search(r'(\d{4})',f).group(1))
        if not (desde<=y<=hasta): continue
        d=pd.read_csv(f,encoding="latin-1",low_memory=False)
        d.columns=[c.strip() for c in d.columns]
        for c in ["Volumen","Valor","Peso","Precio"]:
            if c in d.columns: d[c]=pd.to_numeric(d[c],errors="coerce")
        d["cve"]=d.Cveestado*1000+d.Cvempio
        out.append(d[["Anio","Cveestado","cve","Nommunicipio","Nomespecie","Nomproducto",
                      "Volumen","Valor"]])
    return pd.concat(out,ignore_index=True)
