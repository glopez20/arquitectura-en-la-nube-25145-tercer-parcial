"""Cálculos de los capítulos 2, 3 y 5 (tokens, memoria, costo y ROI).

Todas las entradas están en el diccionario E con su fuente. Ejecutar:
    python3 scripts/calculos.py > calculos.json
"""
import json

E = {
    # --- Datos del caso (página del proyecto, sección 4) ---
    "atenciones_cortas": 12000, "palabras_corta": 1500,
    "atenciones_hosp": 3000, "palabras_hosp": 15000,
    "pct_escaneadas": 0.20, "pct_fin_mes": 0.60, "dias_pico": 5,
    "facturacion_mes_cop": 18_000_000_000, "pct_glosa": 0.10, "pct_perdida": 0.04,
    "causa_cie": 0.45, "causa_soporte": 0.30, "causa_tarifa": 0.25,
    "auditores": 6, "costo_auditor_cop": 6_000_000, "historias_dia_auditor": 120,
    # --- Medido en este trabajo ---
    "tokens_por_palabra": 2.241,     # Tekken (Mistral NeMo) sobre 3 historias del caso: 1.723 tok / 769 palabras
    "tokens_prompt_sistema": 185,    # scripts/prompt_llm.txt medido con Tekken
    "tokens_metadatos": 59,          # JSON de facturación por historia, medido con Tekken
    "tokens_salida_json": 31,        # respuesta JSON del prototipo, medido con Tekken
    "tokens_salida_llm": 150,        # supuesto: JSON + justificación breve para el auditor
    "tokens_razonamiento": 2000,     # supuesto: razonamiento extendido por caso
    # --- Flujo (decisiones de diseño, cap. 1) ---
    "pct_revisar_modelo_pequeno": 0.30,  # ~3x la tasa de glosa para recall alto
    "pct_llm": 0.20,                     # dudosos que requieren lectura clínica
    "pct_razonamiento_hosp": 0.05,       # hospitalizaciones dudosas de alto valor
    "pct_muestra_control_bajo": 0.02,    # control de calidad sobre "bajo"
    # --- Precios (fuentes con fecha en el informe) ---
    "usd_ministral8b_in": 0.15, "usd_ministral8b_out": 0.15,   # docs.mistral.ai/inference/pricing
    "usd_small4_in": 0.15, "usd_small4_out": 0.60,             # docs.mistral.ai/inference/pricing
    "usd_h_g6xl_use1": 0.8048, "usd_h_g6xl_sae1": 1.3680,      # AWS (publicación 2026-11-24)
    "usd_h_g6exl_use1": 1.8610, "usd_h_g4dnxl_use1": 0.5260,
    "usd_l4_compra": 2644.99,                                  # CDW, PNY NVIDIA L4 24 GB
    "trm": 3309.55,                                            # TRM 18-nov-2026 (Superfinanciera, vía Portafolio)
    # --- Supuestos de operación ---
    "prefill_tok_s": 2000, "decode_tok_s_lote": 300,
    "horas_gpu_dia_normal": 2, "dias_habiles": 22, "horas_gpu_dia_pico": 10,
    "margen_aws": 0.20, "meses_amortizacion": 36,
    # --- Modelo (config.json de Mistral-Nemo-Instruct-2407) ---
    "capas": 40, "hidden": 5120, "heads": 32, "kv_heads": 8, "head_dim": 128,
    "intermedio": 14336, "vocab": 131072,
    "overhead_gb": 1.5, "vram_l4_gb": 24.0,
    # --- ROI (supuestos explícitos) ---
    "prev_cie": 0.60, "prev_soporte": 0.30, "prev_tarifa": 0.80,
    "recall_prod": 0.75, "efectividad_auditor": 0.70,
    "fte_ti": 0.25, "implementacion_cop": 80_000_000,
}


def r(x, n=0):
    return round(x, n) if n else int(round(x))


S = {}
# ---------------- Capítulo 1: flujo ----------------
tot = E["atenciones_cortas"] + E["atenciones_hosp"]
S["flujo"] = {
    "total": tot,
    "ocr": r(tot * E["pct_escaneadas"]),
    "modelo_pequeno": tot,
    "revisar": r(tot * E["pct_revisar_modelo_pequeno"]),
    "bajo": r(tot * (1 - E["pct_revisar_modelo_pequeno"])),
    "llm": r(tot * E["pct_llm"]),
    "llm_cortas": r(E["atenciones_cortas"] * E["pct_llm"]),
    "llm_hosp": r(E["atenciones_hosp"] * E["pct_llm"]),
    "razonamiento": r(E["atenciones_hosp"] * E["pct_razonamiento_hosp"]),
}
S["flujo"]["control_bajo"] = r(S["flujo"]["bajo"] * E["pct_muestra_control_bajo"])
S["flujo"]["humano"] = S["flujo"]["revisar"] + S["flujo"]["control_bajo"]
cap_dia = E["auditores"] * E["historias_dia_auditor"]
S["capacidad"] = {
    "auditores_dia": cap_dia,
    "auditores_mes_22d": cap_dia * 22,
    "sin_sistema_pico_dia": r(tot * E["pct_fin_mes"] / E["dias_pico"]),
    "con_sistema_pico_dia": r(S["flujo"]["humano"] * E["pct_fin_mes"] / E["dias_pico"]),
}

# ---------------- Capítulo 2: tokens ----------------
tpw = E["tokens_por_palabra"]
fijo = E["tokens_prompt_sistema"] + E["tokens_metadatos"]
tok_corta = r(E["palabras_corta"] * tpw)
tok_hosp = r(E["palabras_hosp"] * tpw)
ent_corta = fijo + tok_corta
ent_hosp = fijo + tok_hosp
f = S["flujo"]
ent = f["llm_cortas"] * ent_corta + f["llm_hosp"] * ent_hosp
sal = f["llm"] * E["tokens_salida_llm"] + f["razonamiento"] * E["tokens_razonamiento"]
# referencia: si un LLM grande leyera el 100 % (diseño descartado)
ent_todo = E["atenciones_cortas"] * ent_corta + E["atenciones_hosp"] * ent_hosp
sal_todo = tot * E["tokens_salida_llm"]
pico_ent = ent * E["pct_fin_mes"]
pico_sal = sal * E["pct_fin_mes"]
S["tokens"] = {
    "tok_texto_corta": tok_corta, "tok_texto_hosp": tok_hosp,
    "entrada_por_corta": ent_corta, "entrada_por_hosp": ent_hosp,
    "entrada_mes": ent, "salida_mes": sal,
    "entrada_dia_prom": r(ent / 30), "salida_dia_prom": r(sal / 30),
    "entrada_pico_5d": r(pico_ent), "salida_pico_5d": r(pico_sal),
    "entrada_dia_pico": r(pico_ent / E["dias_pico"]), "salida_dia_pico": r(pico_sal / E["dias_pico"]),
    "factor_pico": round((pico_ent / E["dias_pico"]) / (ent / 30), 2),
    "entrada_mes_si_todo_llm": ent_todo, "salida_mes_si_todo_llm": sal_todo,
}
M = 1e6
api_min = ent / M * E["usd_ministral8b_in"] + sal / M * E["usd_ministral8b_out"]
api_small = ent / M * E["usd_small4_in"] + sal / M * E["usd_small4_out"]
api_min_todo = ent_todo / M * E["usd_ministral8b_in"] + sal_todo / M * E["usd_ministral8b_out"]
h_comp = ent / E["prefill_tok_s"] / 3600 + sal / E["decode_tok_s_lote"] / 3600
h_pico = pico_ent / E["prefill_tok_s"] / 3600 + pico_sal / E["decode_tok_s_lote"] / 3600
h_prog = E["horas_gpu_dia_normal"] * E["dias_habiles"] + E["horas_gpu_dia_pico"] * E["dias_pico"]
aws_prog = h_prog * E["usd_h_g6xl_use1"] * (1 + E["margen_aws"])
aws_247 = 730 * E["usd_h_g6xl_use1"] * (1 + E["margen_aws"])
aws_sae1 = h_prog * E["usd_h_g6xl_sae1"] * (1 + E["margen_aws"])
propia = E["usd_l4_compra"] / E["meses_amortizacion"]
S["costo_usd_mes"] = {
    "api_ministral3_8b": round(api_min, 2),
    "api_mistral_small4": round(api_small, 2),
    "api_ministral_si_todo_llm": round(api_min_todo, 2),
    "horas_gpu_computo_mes": round(h_comp, 2),
    "horas_gpu_computo_pico": round(h_pico, 2),
    "horas_gpu_programadas": h_prog,
    "aws_g6xl_use1_programada": round(aws_prog, 2),
    "aws_g6xl_use1_24x7": round(aws_247, 2),
    "aws_g6xl_sae1_programada": round(aws_sae1, 2),
    "gpu_propia_l4_amortizada": round(propia, 2),
}
S["costo_cop_mes"] = {k: r(v * E["trm"]) for k, v in S["costo_usd_mes"].items() if not k.startswith("horas")}

# ---------------- Capítulo 3: memoria ----------------
h, L = E["hidden"], E["capas"]
q = h * E["heads"] * E["head_dim"]
kv = h * E["kv_heads"] * E["head_dim"]
o = E["heads"] * E["head_dim"] * h
mlp = 3 * h * E["intermedio"]
por_capa = q + 2 * kv + o + mlp
emb = E["vocab"] * h
params = por_capa * L + 2 * emb  # embeddings y lm_head no atados
kv_tok = 2 * L * E["kv_heads"] * E["head_dim"] * 2  # bytes FP16
ctx_hosp = ent_hosp + E["tokens_salida_llm"] + E["tokens_razonamiento"]
kv_hosp = ctx_hosp * kv_tok / 1e9
mem = {}
for nombre, b in [("BF16", 2), ("FP8/INT8", 1), ("INT4", 0.5)]:
    w = params * b / 1e9
    mem[nombre] = {"pesos_gb": round(w, 2), "kv_hosp_gb": round(kv_hosp, 2),
                   "total_gb": round(w + kv_hosp + E["overhead_gb"], 2),
                   "cabe_l4_24gb": (w + kv_hosp + E["overhead_gb"]) <= E["vram_l4_gb"]}
S["memoria"] = {
    "parametros": params, "parametros_b": round(params / 1e9, 3),
    "kv_bytes_por_token_fp16": kv_tok, "contexto_hosp_tokens": ctx_hosp,
    "cuantizaciones": mem,
    "decode_max_tok_s_l4_fp8": round(300 / (params / 1e9), 1),  # 300 GB/s de ancho de banda del L4
}

# ---------------- Capítulo 5: ROI ----------------
perd = E["facturacion_mes_cop"] * E["pct_perdida"]
frac = E["causa_cie"] * E["prev_cie"] + E["causa_soporte"] * E["prev_soporte"] + E["causa_tarifa"] * E["prev_tarifa"]
atac = perd * frac
base = atac * E["recall_prod"] * E["efectividad_auditor"]
pes = atac * (E["recall_prod"] / 2) * E["efectividad_auditor"]
costo_plat = S["costo_cop_mes"]["aws_g6xl_use1_programada"] + E["fte_ti"] * E["costo_auditor_cop"]
S["roi"] = {
    "glosa_mes": E["facturacion_mes_cop"] * E["pct_glosa"],
    "perdida_definitiva_mes": perd,
    "fraccion_atacable": round(frac, 4), "perdida_atacable_mes": r(atac),
    "ahorro_base_mes": r(base), "ahorro_pesimista_mes": r(pes),
    "costo_plataforma_mes": r(costo_plat),
    "neto_base_mes": r(base - costo_plat), "neto_pesimista_mes": r(pes - costo_plat),
    "implementacion": E["implementacion_cop"],
    "payback_base_meses": round(E["implementacion_cop"] / (base - costo_plat), 2),
    "payback_pesimista_meses": round(E["implementacion_cop"] / (pes - costo_plat), 2),
    "roi_anual_base": round((12 * (base - costo_plat) - E["implementacion_cop"]) / (E["implementacion_cop"] + 12 * costo_plat), 2),
    "roi_anual_pesimista": round((12 * (pes - costo_plat) - E["implementacion_cop"]) / (E["implementacion_cop"] + 12 * costo_plat), 2),
    "recall_equilibrio_mensual": round(costo_plat / (atac * E["efectividad_auditor"]), 4),
}
print(json.dumps({"entradas": E, "resultados": S}, ensure_ascii=False, indent=1))
