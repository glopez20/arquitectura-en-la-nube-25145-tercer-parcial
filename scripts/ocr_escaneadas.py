"""OCR de las 60 historias escaneadas (Tesseract 5, idioma spa).

Entrada: capturas PNG/JPG renderizadas desde /api/clinica/historias/{id}/imagen
(una historia completa o tiras de 2-3 historias por captura).
Salida: ocr/ocr_escaneadas.json con texto OCR y campos extraídos por historia.
"""
import json, re, subprocess, sys, glob, os

BASE = sys.argv[1]          # carpeta con las capturas
OUT = sys.argv[2]           # ruta del JSON de salida

# Orden de las historias en cada captura (según el orden de renderizado)
MAPA = {
    "955e9077": [1], "7cd4f93b": [2], "6ace433b": [13],
    "b535ea79": [18], "ddc64716": [21], "c5ebef27": [33], "ad5db082": [40],
    "a196014f": [45, 49, 53], "646101ad": [64, 66, 69],
    "f53e9e5c": [70, 75, 83], "3493b033": [86, 88, 90], "a54c9d85": [91, 102, 107],
    "5cdd7550": [108, 111, 123], "a92bd28c": [127, 130, 133],
    "2b7da670": [138, 142, 144], "dab73ad5": [146, 155, 158],
    "22a39ca7": [165, 172, 173], "035045c6": [177, 186, 192],
    "28d1f034": [198, 205, 218], "3cf37c88": [245, 247, 248],
    "19cdb190": [253, 255, 256], "48cec4c7": [267, 269, 271],
    "21749d60": [272, 278, 282], "c1b5b545": [285, 286, 287],
    "549983f1": [296, 297],
}

import unicodedata
def norm(t):
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()

# Motivo de consulta -> CIE-10 esperado (cuadro clínico)
MOTIVOS = {
    "deposiciones liquidas": "A09", "poliuria": "E11.9", "perdida de conciencia": "G40.9",
    "cefalea occipital": "I10", "tos productiva": "J18.9", "aumento de disnea": "J44.1",
    "periumbilical": "K35.80", "deposiciones negras": "K92.1", "disuria": "N39.0",
    "contracciones uterinas": "O80", "toracico atipico": "R07.9", "caida en el hogar": "S72.001",
}
# Nombre del diagnóstico documentado -> CIE-10 (más robusto que leer el código por OCR)
NOMBRES = {
    "diarrea": "A09", "diabetes": "E11.9", "epilepsia": "G40.9", "hipertension": "I10",
    "neumonia": "J18.9", "epoc": "J44.1", "apendicitis": "K35.80", "melena": "K92.1",
    "vias urinarias": "N39.0", "parto": "O80", "dolor en el pecho": "R07.9", "fractura": "S72.001",
}
NEG_SOPORTE = re.compile(r"sin nota|no se encuentra soporte|no registra|no se anexa|sin que el expediente", re.I)
COD = re.compile(r"\b([A-Z]\d{2}(?:\.\d{1,3})?)\b")


def ocr(path):
    return subprocess.run(["tesseract", path, "-", "-l", "spa", "--psm", "4"],
                          capture_output=True, text=True).stdout


def bloque(txt, titulo, siguiente):
    m = re.search(titulo + r"\s*\n(.*?)(?:\n\s*" + siguiente + r"|\Z)", txt, re.S)
    return " ".join(m.group(1).split()) if m else ""


res = {}
for f in sorted(glob.glob(os.path.join(BASE, "*.jpg"))):
    clave = os.path.basename(f).rsplit("-", 1)[-1].split(".")[0]
    if clave not in MAPA:
        continue
    txt = ocr(f)
    partes = re.split(r"MOTIVO DE CONSULTA", txt)[1:]
    for hid, parte in zip(MAPA[clave], partes):
        parte = "MOTIVO DE CONSULTA" + parte
        motivo = bloque(parte, "MOTIVO DE CONSULTA", r"(?:ENFERMEDAD|DIAGN)")
        dx = bloque(parte, r"DIAGN[ÓO]STICO", r"PROCEDIMIENTOS")
        sop = bloque(parte, r"PROCEDIMIENTOS Y SOPORTES", r"PLAN")
        cod_motivo = next((c for k, c in MOTIVOS.items() if k in norm(motivo)), None)
        cod_nombre = next((c for k, c in NOMBRES.items() if k in norm(dx)), None)
        res[hid] = {
            "id": hid, "motivo": motivo, "dx": dx, "soporte": sop,
            "cie_dx_ocr": (COD.findall(dx) or [None])[0],
            "cie_dx": cod_nombre,
            "cie_motivo": cod_motivo,
            "dx_descartado": bool(re.search(r"descart", dx, re.I)),
            "soporte_incompleto": bool(NEG_SOPORTE.search(sop)),
            "ocr_chars": len(parte),
        }

json.dump(dict(sorted(res.items())), open(OUT, "w"), ensure_ascii=False, indent=1)
print(len(res), "historias OCR")
