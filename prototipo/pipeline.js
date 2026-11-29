// Prototipo Corte 3 — priorización de glosas (Clínica Caribe Salud Integral, datos ficticios)
// Etapas: descarga -> (OCR externo para escaneadas) -> reglas del "modelo pequeño" -> envío.
// Uso (Node 18+):
//   CLINICA_TOKEN=xxxx node prototipo/pipeline.js            # calcula y guarda predicciones.json
//   CLINICA_TOKEN=xxxx ENVIAR=1 node prototipo/pipeline.js   # además envía a /priorizacion
// Requiere ocr/ocr_escaneadas_resumen.json (campos extraídos por scripts/ocr_escaneadas.py).
// El token NO se guarda en el repositorio.

const fs = require('fs');
const BASE = 'https://labs.proyectoasur.org';
const H = { Authorization: 'Bearer ' + process.env.CLINICA_TOKEN };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getJ(path) {
  for (let k = 0; k < 8; k++) {
    const r = await fetch(BASE + path, { headers: H });
    const t = await r.text();
    if (r.ok && t.trim().startsWith('{')) return JSON.parse(t);
    await sleep(1500 * (k + 1)); // la API limita la tasa (responde HTML cuando se excede)
  }
  throw new Error('fallo ' + path);
}

// Motivo de consulta -> CIE-10 esperado por el cuadro clínico
const MOTIVO_CIE = {
  'deposiciones líquidas': 'A09', 'poliuria': 'E11.9', 'pérdida de conciencia': 'G40.9',
  'cefalea occipital': 'I10', 'tos productiva': 'J18.9', 'aumento de disnea': 'J44.1',
  'periumbilical': 'K35.80', 'deposiciones negras': 'K92.1', 'disuria': 'N39.0',
  'contracciones uterinas': 'O80', 'dolor torácico': 'R07.9', 'caída en el hogar': 'S72.001',
};
const SOPORTE_NEG = /sin nota|no se encuentra soporte|no registra|no se anexa|sin que el expediente/;
const SECCIONES_RUIDO = /^(NOTA DE )?EVOLUCIÓN|^DATOS FICTICIOS/; // notas repetidas: no aportan señal

// Tokens: medidos con el tokenizador Tekken (Mistral NeMo) — ver scripts/calculos.py
const RATIO = 2.241, SYS = 185, META = 59, OUT = 31, CORE_ESC = 248;

const seccion = (t, n) => {
  const s = t.split(/\n\n/).find((x) => x.startsWith(n));
  return s ? s.split('\n').slice(1).join(' | ') : '';
};

(async () => {
  const ids = [];
  for (let p = 1; p <= 3; p++) (await getJ(`/api/clinica/historias?pagina=${p}&tam=100`)).historias.forEach((h) => ids.push(h.id));
  const tarifas = (await getJ('/api/clinica/tarifas')).eps;
  const ocr = JSON.parse(fs.readFileSync('ocr/ocr_escaneadas_resumen.json', 'utf8'));

  const pred = [];
  for (const id of ids) {
    const d = await getJ('/api/clinica/historias/' + id);
    await sleep(120);
    const tarifa = tarifas[d.eps]?.[d.procedimiento]?.valor_cop ?? null;
    let cieDoc, descartado, sopNeg, palabras;
    if (d.escaneada) {
      const o = ocr[String(id)];
      cieDoc = o.cie_dx || o.cie_motivo; descartado = o.dx_descartado; sopNeg = o.soporte_incompleto;
      palabras = CORE_ESC;
    } else {
      const core = d.texto.split(/\n\n/).filter((s) => !SECCIONES_RUIDO.test(s)).join('\n\n');
      const motivo = seccion(core, 'MOTIVO DE CONSULTA');
      const dx = seccion(core, 'DIAGNÓSTICO');
      cieDoc = Object.entries(MOTIVO_CIE).find(([k]) => motivo.includes(k))?.[1];
      descartado = /descart/i.test(dx);
      sopNeg = SOPORTE_NEG.test(seccion(core, 'PROCEDIMIENTOS Y SOPORTES'));
      palabras = (core.match(/\S+/g) || []).length;
    }
    const causas = [];
    if ((cieDoc && cieDoc !== d.cie10_facturado) || descartado) causas.push('cie10_no_coincide');
    if (sopNeg) causas.push('falta_soporte');
    if (tarifa != null && d.valor_cop !== tarifa) causas.push('tarifa_contrato');
    pred.push({
      id, riesgo: causas.length ? 'revisar' : 'bajo', causa: causas[0] || null,
      confianza: causas.length ? 0.9 : 0.85,
      modelo: 'reglas-ocr-v1 (tesseract spa + reglas CIE10/soporte/tarifa)',
      tokens_entrada: SYS + META + Math.round(palabras * RATIO), tokens_salida: OUT,
    });
  }
  fs.writeFileSync('prototipo/predicciones.json', JSON.stringify(pred, null, 1));
  console.log('revisar:', pred.filter((p) => p.riesgo === 'revisar').length, '/', pred.length);

  if (process.env.ENVIAR === '1') {
    const r = await fetch(BASE + '/api/clinica/priorizacion', {
      method: 'POST', headers: { ...H, 'Content-Type': 'application/json' }, body: JSON.stringify(pred),
    });
    console.log(r.status, await r.text());
  }
})();
