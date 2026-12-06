#!/usr/bin/env node
// Auditoria de desempenho de uma página (skill seo-geo-glauco).
//
// Uso (numa pasta com o pacote `puppeteer` instalado):
//   node desempenho.mjs <url>
//
// Mede a página a frio (sem rolar) em celular (375) e computador (1440) e confere:
//   F1 compressão e cache · F2 fontes · F3 imagens · F4 vídeo · F5 LCP/FCP e peso.
// Em container rodando como root, defina SEM_SANDBOX=1.
// Sai com código 1 se houver algum ❌. Em servidor local os tempos não valem como os
// de produção: rode também com o endereço publicado.
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2).filter((a) => !a.startsWith('--'));
if (!args[0] || !/^https?:/.test(args[0])) {
  console.error('Uso: node desempenho.mjs <url>');
  process.exit(2);
}
const base = args[0];
const require = createRequire(path.join(process.cwd(), 'package.json'));
let puppeteer;
try { puppeteer = require('puppeteer'); } catch { console.error('puppeteer não encontrado em node_modules (instale com: npm i puppeteer).'); process.exit(2); }

const chromes = [process.env.CHROME_PATH, 'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].filter(Boolean);
const executablePath = chromes.find((c) => fs.existsSync(c));

const out = [];
const add = (nivel, id, msg) => out.push({ nivel, id, msg });
const kb = (n) => Math.round(n / 1024);
const TEXTO = /^(text\/|application\/(javascript|json|xml|manifest\+json)|image\/svg)/i;

async function medir(vp) {
  const browser = await puppeteer.launch({ executablePath, headless: 'new', args: process.env.SEM_SANDBOX ? ['--no-sandbox'] : [] });
  const page = await browser.newPage();
  await page.setViewport(vp);
  await page.evaluateOnNewDocument(() => {
    window.__m = { lcp: 0, el: '' };
    new PerformanceObserver((l) => {
      for (const e of l.getEntries()) { window.__m.lcp = Math.round(e.startTime); window.__m.el = e.element ? e.element.tagName + '.' + String(e.element.className).slice(0, 40) : ''; }
    }).observe({ type: 'largest-contentful-paint', buffered: true });
  });
  const res = [];
  page.on('response', async (r) => {
    let tam = 0;
    try { tam = (await r.buffer()).length; } catch { tam = Number(r.headers()['content-length'] || 0); }
    res.push({ url: r.url(), status: r.status(), tipo: r.request().resourceType(), h: r.headers(), tam });
  });
  await page.goto(base, { waitUntil: 'load', timeout: 90000 });
  await new Promise((r) => setTimeout(r, 3500));
  const dom = await page.evaluate(() => {
    const vh = innerHeight;
    const imgs = [...document.images].map((i) => { const r = i.getBoundingClientRect(); return { src: i.getAttribute('src') || '', w: i.getAttribute('width'), h: i.getAttribute('height'), lazy: i.getAttribute('loading') === 'lazy', fp: i.getAttribute('fetchpriority'), acima: r.top < vh && r.bottom > 0 && r.width > 0 }; });
    return { imgs, m: window.__m, fcp: Math.round((performance.getEntriesByName('first-contentful-paint')[0] || { startTime: 0 }).startTime), preloads: [...document.querySelectorAll('link[rel=preload][as=font]')].length };
  });
  const css = [];
  for (const r of res.filter((x) => x.tipo === 'stylesheet')) {
    try { css.push(await (await fetch(r.url)).text()); } catch { /* ignora */ }
  }
  await browser.close();
  return { res, dom, css };
}

const mobile = await medir({ width: 375, height: 812, isMobile: true, hasTouch: true });
const desk = await medir({ width: 1440, height: 900 });
const { res, dom, css } = desk;
const local = new URL(base).host;
const origem = new URL(base).origin;

// F1 — compressão e cache
const texto = res.filter((r) => r.status === 200 && TEXTO.test(r.h['content-type'] || '') && r.tam > 2048);
const semGzip = texto.filter((r) => !r.h['content-encoding']);
if (semGzip.length) add('erro', 'F1', `${semGzip.length} arquivo(s) de texto sem compressão (ex.: ${semGzip.slice(0, 3).map((r) => r.url.split('/').slice(-2).join('/')).join(', ')}). Ligue mod_deflate no .htaccess.`);
else add('ok', 'F1', `compressão ligada em ${texto.length} arquivo(s) de texto`);
const mid = res.filter((r) => r.status === 200 && r.url.startsWith(origem) && /\.(webp|jpe?g|png|svg|woff2?|ttf|mp4|webm)(\?|$)/i.test(r.url));
const semCache = mid.filter((r) => !/max-age=(\d+)/.test(r.h['cache-control'] || '') || Number((r.h['cache-control'].match(/max-age=(\d+)/) || [])[1]) < 604800);
if (semCache.length) add('aviso', 'F1', `${semCache.length} imagem/fonte/vídeo com cache menor que 7 dias (mod_expires).`);
else add('ok', 'F1', 'imagens, fontes e vídeo com cache longo');
const longos = res.filter((r) => /\.css(\?|$)/i.test(r.url) && // só CSS: é o que se edita; JS de motor/vendor quase não muda
 r.url.startsWith(origem) && Number(((r.h['cache-control'] || '').match(/max-age=(\d+)/) || [])[1]) >= 604800 && !/\?v=/.test(r.url));
if (longos.length) add('aviso', 'F1', `${longos.length} CSS com cache longo e sem "?v=" no link — o visitante pode ficar com o arquivo velho.`);

// F2 — fontes
const fontes = res.filter((r) => r.tipo === 'font' && r.status === 200);
const naoWoff2 = fontes.filter((r) => !/\.woff2(\?|$)/i.test(r.url));
if (naoWoff2.length) add('erro', 'F2', `fonte fora do WOFF2: ${naoWoff2.map((r) => r.url.split('/').pop()).join(', ')} (${kb(naoWoff2.reduce((a, r) => a + r.tam, 0))} KB). Converta com fonttools.`);
else add('ok', 'F2', fontes.length ? `${fontes.length} fonte(s), todas WOFF2 (${kb(fontes.reduce((a, r) => a + r.tam, 0))} KB)` : 'nenhuma fonte baixada (fonte do sistema)');
const semDisplay = css.flatMap((c) => [...c.matchAll(/@font-face\s*\{[^}]*\}/g)].map((m) => m[0])).filter((b) => !/font-display/.test(b) && !/webflow-icons|data:|src:\s*local\(/.test(b)); // fonte embutida (data:) e fonte de reserva (local) dispensam font-display
if (semDisplay.length) add('aviso', 'F2', `${semDisplay.length} @font-face sem font-display (use swap).`);
if (dom.preloads > 3) add('aviso', 'F2', `${dom.preloads} fontes pré-carregadas; deixe só os 2 pesos do primeiro quadro.`);

// F3 — imagens
const semDim = dom.imgs.filter((i) => !i.w || !i.h);
if (semDim.length) add('erro', 'F3', `${semDim.length} de ${dom.imgs.length} imagem(ns) sem width/height (salto de layout). Ex.: ${semDim.slice(0, 3).map((i) => i.src.split('/').pop()).join(', ')}`);
else add('ok', 'F3', `${dom.imgs.length} imagem(ns), todas com width/height`);
const lazyAcima = dom.imgs.filter((i) => i.lazy && i.acima);
if (lazyAcima.length) add('erro', 'F3', `${lazyAcima.length} imagem(ns) acima da dobra com loading="lazy": ${lazyAcima.slice(0, 3).map((i) => i.src.split('/').pop()).join(', ')}`);
const alta = dom.imgs.filter((i) => i.fp === 'high');
if (alta.length > 2) add('aviso', 'F3', `${alta.length} imagens com fetchpriority="high" (máximo 1 ou 2).`);
const abaixoEager = dom.imgs.filter((i) => !i.lazy && !i.acima && i.w && i.h);
if (abaixoEager.length > 4) add('aviso', 'F3', `${abaixoEager.length} imagens abaixo da dobra sem loading="lazy".`);

// F4 — vídeo
const videos = res.filter((r) => /video\//i.test(r.h['content-type'] || '') || /\.(mp4|webm)(\?|$)/i.test(r.url)).filter((r) => r.status === 200 || r.status === 206);
for (const v of videos) {
  const total = Number((v.h['content-range'] || '').split('/')[1]) || v.tam;
  const nome = v.url.split('/').pop();
  if (total > 2.5 * 1024 * 1024) add('erro', 'F4', `vídeo ${nome} com ${(total / 1048576).toFixed(1)} MB (alvo ~2 MB). Recomprima: ffmpeg -an -c:v libx264 -crf 30 -movflags +faststart.`);
  else add('ok', 'F4', `vídeo ${nome}: ${(total / 1048576).toFixed(1)} MB`);
}
if (!videos.length) add('ok', 'F4', 'sem vídeo na página inicial');

// F5 — LCP, FCP, peso, terceiros, erros
for (const [nome, d] of [['celular 375', mobile], ['computador 1440', desk]]) {
  const lcp = d.dom.m.lcp;
  const nivel = lcp <= 2500 ? 'ok' : lcp <= 4000 ? 'aviso' : 'erro';
  add(nivel, 'F5', `LCP ${nome}: ${(lcp / 1000).toFixed(2)} s (${d.dom.m.el || 'sem elemento'}) · FCP ${(d.dom.fcp / 1000).toFixed(2)} s`);
}
const peso = mobile.res.reduce((a, r) => a + r.tam, 0);
add(peso > 3.5 * 1048576 ? 'aviso' : 'ok', 'F5', `peso da carga inicial no celular (decodificado): ${(peso / 1048576).toFixed(1)} MB`);
const falhas = res.filter((r) => r.status >= 400);
if (falhas.length) add('erro', 'F5', `${falhas.length} requisição(ões) com erro: ${falhas.slice(0, 4).map((r) => `${r.status} ${r.url.split(local)[1] || r.url}`).join(' | ')}`);
const hosts = [...new Set(res.map((r) => new URL(r.url).host))].filter((h) => h && h !== local);
if (hosts.length) add('info', 'F5', `hosts de terceiros nesta página: ${hosts.join(', ')} (confira se são do cliente)`);

const icone = { ok: '✅', aviso: '⚠️ ', erro: '❌', info: 'ℹ️ ' };
console.log(`\nDesempenho de ${base}\n${'─'.repeat(60)}`);
for (const o of out) console.log(`${icone[o.nivel]} ${o.id}  ${o.msg}`);
const erros = out.filter((o) => o.nivel === 'erro').length;
const avisos = out.filter((o) => o.nivel === 'aviso').length;
console.log(`${'─'.repeat(60)}\n${erros ? '❌ REPROVADO' : '✅ APROVADO'} — ${erros} erro(s), ${avisos} aviso(s). Confira os números de produção no PageSpeed Insights.\n`);
process.exit(erros ? 1 : 0);
