# IA privada contra las glosas — Prototipo (Proyecto de Aula, Corte 3)

Arquitectura en la Nube · Universidad de la Costa (CUC) · 2026-2 · Equipo **Gian's Team** (Gian López, grupo 25145).
Caso ficticio: Clínica Caribe Salud Integral. Datos ficticios servidos por la API académica del curso.

## Resultado del mejor envío

| Campo | Valor |
|---|---|
| Equipo en la API | Gian's Team (equipo_id 62) |
| envio_id | 115 |
| recibido_en | 2026-11-29T00:31:09.878061+00:00 |
| código de verificación | CLX-115-09C8-A228 |
| precisión / recall / F1 de "revisar" | 1.0 / 1.0 / 1.0 |
| matriz de confusión | VP 30 · FP 0 · FN 0 · VN 270 |
| acierto de causa | 1.0 |
| tokens declarados | 240.084 entrada · 9.300 salida |

Evidencia: `evidencias/envio_115.json` (respuesta completa de la API). La captura de pantalla está en el informe PDF (figura 3).

## Pipeline

1. **Descarga** de las 300 historias (`GET /api/clinica/historias`, detalle por id) y de las tarifas (`GET /api/clinica/tarifas`).
2. **OCR** de las 60 historias escaneadas (`GET /historias/{id}/imagen`) con Tesseract 5 (`spa`): `scripts/ocr_escaneadas.py`.
   Las imágenes se renderizaron y capturaron desde el navegador (la API exige el token); el script lee las capturas y extrae motivo, diagnóstico y soportes.
3. **Modelo pequeño** (reglas deterministas, CPU): `prototipo/pipeline.js`
   - `cie10_no_coincide`: el CIE-10 facturado no corresponde al cuadro (motivo de consulta) o al diagnóstico documentado, o la historia declara que el diagnóstico de admisión fue descartado.
   - `falta_soporte`: la sección de soportes indica cargo sin orden, nota o resultado.
   - `tarifa_contrato`: el valor facturado difiere de la tarifa pactada con la EPS para el procedimiento.
4. **Envío** de las 300 predicciones juntas a `POST /api/clinica/priorizacion` con tokens declarados.

El prototipo **no llamó a un LLM**: las reglas resolvieron todos los casos de la muestra. Los tokens declarados son el volumen
de entrada/salida que procesaría el LLM de la etapa 3, medido con el tokenizador Tekken de Mistral NeMo
(`mistral-common`, archivo `tekken_240718.json`): 2,241 tokens por palabra en texto clínico del caso, más 185 tokens del prompt
(`scripts/prompt_llm.txt`) y 59 de metadatos por historia.

## Cálculos del informe

`python3 scripts/calculos.py > calculos.json` reproduce las cifras de los capítulos 2 (tokens y costo), 3 (memoria y cuantización) y 5 (ROI).

## Ejecutar

```bash
pip install mistral-common            # solo para medir tokens
python3 scripts/ocr_escaneadas.py ocr/img ocr/ocr_escaneadas_resumen.json   # ocr/img = capturas de las imágenes de la API
CLINICA_TOKEN=<token> node prototipo/pipeline.js          # ENVIAR=1 para enviar (máx. 20 envíos/día)
```

El token del equipo no se publica en este repositorio.

## Uso de IA

El código, los cálculos y el informe se elaboraron con apoyo de Claude (Anthropic), y el equipo revisó el resultado. Se declara también en el informe PDF.
