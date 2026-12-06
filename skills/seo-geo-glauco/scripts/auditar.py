#!/usr/bin/env python3
"""
Auditoria de SEO tecnico e GEO (Generative Engine Optimization).

Le o sitemap, baixa cada pagina e verifica sinais de SEO tradicional e
visibilidade em buscas por IA (ChatGPT, Claude, Perplexity, Gemini, AIO):
- SEO tecnico: title, meta description, canonical, ordem dos cabecalhos,
  alt de imagem, volume de texto, links internos quebrados, robots.txt,
  redirect de www, Open Graph e headers de seguranca.
- GEO / IA: acesso de 17 crawlers de IA por Tier, Cloudflare Managed
  robots.txt, diretivas Content-Signal, llms.txt / llms-full.txt,
  renderizacao SSR vs SPA vazia, JSON-LD (@graph, sameAs, schemas
  aposentados) e citabilidade de blocos em PT-BR e EN.

Uso:
    python auditar.py https://exemplo.com.br
    python auditar.py http://localhost/site/ --local --limite 60
    python auditar.py https://exemplo.com.br --geo --json relatorio.json
    python auditar.py https://exemplo.com.br --gerar-llms llms.txt

Sem dependencias externas: usa apenas a biblioteca padrao do Python.
"""

import argparse
import html as html_lib
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; AuditoriaSEO-GEO/2.0)"
TIMEOUT = 25

# Onde o Google costuma cortar. Sao aproximacoes: o corte real e por largura
# em pixels, entao titulo com muitas maiusculas e cortado antes da contagem.
TITULO_MAX = 60
DESC_MIN, DESC_MAX = 70, 160
# Abaixo disto a pagina tende a nao ter conteudo suficiente para competir.
PALAVRAS_MIN = 300

# Crawlers de IA organizados por relevancia para busca generativa.
CRAWLERS_IA = [
    # Tier 1: busca e pedido do usuario. Tier 2: controle de uso e outros.
    # Tier 3: treinamento (bloquear e decisao do dono, nao gera aviso).
    ("OAI-SearchBot", "OpenAI", 1),
    ("ChatGPT-User", "OpenAI", 1),
    ("Claude-SearchBot", "Anthropic", 1),
    ("Claude-User", "Anthropic", 1),
    ("PerplexityBot", "Perplexity", 1),
    ("Perplexity-User", "Perplexity", 1),
    ("GPTBot", "OpenAI", 3),
    ("ClaudeBot", "Anthropic", 3),
    ("Google-Extended", "Google", 2),
    ("GoogleOther", "Google", 2),
    ("Applebot-Extended", "Apple", 2),
    ("Amazonbot", "Amazon", 2),
    ("FacebookBot", "Meta", 2),
    ("CCBot", "Common Crawl", 3),
    ("anthropic-ai", "Anthropic", 3),
    ("Bytespider", "ByteDance", 3),
    ("cohere-ai", "Cohere", 3),
]

CONTENT_SIGNAL_CHAVES = {"search", "ai-input", "ai-train"}
CONTENT_SIGNAL_VALORES = {"yes", "no"}

SCHEMAS_APOSENTADOS = {
    "howto": "rich results de HowTo foram aposentados pelo Google em set/2023",
    "specialannouncement": "SpecialAnnouncement foi depreciado pelo Google/Schema.org",
}

HEADERS_SEGURANCA = [
    "Strict-Transport-Security",
    "Content-Security-Policy",
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
]

CTX = ssl.create_default_context()  # --sem-verificar-tls desliga a verificacao


def erro_de_certificado(url):
    """Mensagem do erro se o certificado da URL for invalido; senao None."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        urllib.request.urlopen(req, timeout=TIMEOUT, context=CTX).close()
    except urllib.error.URLError as e:
        if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
            return str(e.reason)
    except Exception:
        pass
    return None


def buscar_detalhado(url, metodo="GET"):
    """Devolve (status, corpo, url_final, headers_lower). Nunca levanta excecao."""
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=CTX) as r:
            corpo = r.read().decode("utf-8", "ignore") if metodo == "GET" else ""
            headers = {k.lower(): v for k, v in r.headers.items()}
            return r.status, corpo, r.url, headers
    except urllib.error.HTTPError as e:
        headers = {k.lower(): v for k, v in e.headers.items()} if e.headers else {}
        return e.code, "", url, headers
    except Exception:
        return 0, "", url, {}


def buscar(url, metodo="GET"):
    """Devolve (status, corpo, url_final). Nunca levanta excecao."""
    st, corpo, final, _ = buscar_detalhado(url, metodo=metodo)
    return st, corpo, final


class SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def buscar_sem_seguir(url):
    """Status e Location sem seguir o redirect — para conferir 301/308."""
    op = urllib.request.build_opener(SemRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with op.open(req, timeout=TIMEOUT) as r:
            return r.status, r.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location", "")
    except Exception:
        return 0, ""


def sem_ruido(html):
    """HTML sem <script>, <style> e comentario.

    Marcacao de exemplo dentro de comentario de CSS ("o CSS dimensiona so
    <img>") era contada como imagem de verdade e virava achado "2 imagens sem
    alt" numa pagina onde toda imagem tem alt. Contar tag em zona morta e a
    forma mais rapida de a auditoria perder credibilidade.
    """
    h = re.sub(r"<script\b.*?</script>", " ", html, flags=re.S | re.I)
    h = re.sub(r"<style\b.*?</style>", " ", h, flags=re.S | re.I)
    return re.sub(r"<!--.*?-->", " ", h, flags=re.S)


def texto_visivel(html):
    return html_lib.unescape(re.sub(r"<[^>]+>", " ", sem_ruido(html)))


def _attr(tag, nome):
    m = re.search(rf'\b{nome}\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', tag, re.I)
    if not m:
        return None
    val = m.group(1) if m.group(1) is not None else m.group(2)
    return html_lib.unescape(val.strip())


def meta_conteudo(html, nome, attr="name"):
    """content= de um <meta name/property=NOME>, em qualquer ordem de atributo.

    A versao antiga exigia name antes de content. HTML gerado por Webflow
    escreve content primeiro, gerando falso negativo.
    """
    alvo = nome.lower()
    for tag in re.findall(r"<meta\b[^>]*>", html, re.I):
        val_attr = _attr(tag, attr)
        if val_attr and val_attr.lower() == alvo:
            return _attr(tag, "content")
    return None


def link_href(html, rel):
    """href= de um <link rel=REL>, em qualquer ordem de atributo."""
    alvo = rel.lower()
    for tag in re.findall(r"<link\b[^>]*>", html, re.I):
        val_rel = _attr(tag, "rel")
        if val_rel and alvo in [x.strip().lower() for x in val_rel.split()]:
            return _attr(tag, "href")
    return None


def extrair_jsonld(html):
    """Extrai blocos JSON-LD achatando @graph e arrays de topo.

    Next.js e CMSs costumam emitir {"@context": "...", "@graph": [...]} em um
    unico <script>; sem achatar, parece um bloco sem @type.
    """
    blocos, invalidos = [], 0
    padrao = re.compile(
        r'<script\b[^>]*type\s*=\s*(?:"application/ld\+json"|\'application/ld\+json\')[^>]*>(.*?)</script>',
        re.I | re.S,
    )
    for raw in padrao.findall(html):
        raw = raw.strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            invalidos += 1
            continue
        itens = data if isinstance(data, list) else [data]
        for node in itens:
            if isinstance(node, dict) and isinstance(node.get("@graph"), list):
                for sub in node["@graph"]:
                    if isinstance(sub, dict):
                        blocos.append(sub)
            elif isinstance(node, dict):
                blocos.append(node)
    return blocos, invalidos


def analisar_jsonld(blocos):
    """Resume tipos, sameAs, datas de frescor e schemas aposentados."""
    tipos, same_as, aposentados = [], [], []
    tem_data_pub, tem_data_mod = False, False

    def caminhar(obj):
        nonlocal tem_data_pub, tem_data_mod
        if isinstance(obj, dict):
            t = obj.get("@type")
            if isinstance(t, list):
                for x in t:
                    if isinstance(x, str):
                        tipos.append(x)
                        if x.lower() in SCHEMAS_APOSENTADOS:
                            aposentados.append(x)
            elif isinstance(t, str):
                tipos.append(t)
                if t.lower() in SCHEMAS_APOSENTADOS:
                    aposentados.append(t)

            sa = obj.get("sameAs")
            if isinstance(sa, list):
                same_as.extend([x for x in sa if isinstance(x, str) and x.strip()])
            elif isinstance(sa, str) and sa.strip():
                same_as.append(sa.strip())

            if obj.get("datePublished"):
                tem_data_pub = True
            if obj.get("dateModified"):
                tem_data_mod = True

            for v in obj.values():
                if isinstance(v, (dict, list)):
                    caminhar(v)
        elif isinstance(obj, list):
            for x in obj:
                caminhar(x)

    caminhar(blocos)
    return {
        "tipos": sorted(set(tipos)),
        "same_as": sorted(set(same_as)),
        "aposentados": sorted(set(aposentados)),
        "tem_date_published": tem_data_pub,
        "tem_date_modified": tem_data_mod,
    }


class _ExtratorBlocos(HTMLParser):
    """Parser stdlib para verificar SSR root e extrair blocos por cabecalho."""

    IGNORAR = {"script", "style", "nav", "footer", "header", "aside", "form", "noscript"}
    ROOT_IDS = {"app", "root", "__next", "__nuxt"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignorar_prof = 0
        self.root_stack = []
        self.root_textos = defaultdict(list)

        self.em_heading = None
        self.heading_buf = []
        self.em_bloco_txt = None
        self.bloco_buf = []

        self.heading_atual = "Introducao"
        self.paragrafos_atuais = []
        self.blocos = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        at = dict(attrs)
        el_id = (at.get("id") or "").strip()
        if el_id.lower() in self.ROOT_IDS:
            self.root_stack.append((t, el_id))

        if t in self.IGNORAR:
            self.ignorar_prof += 1
            return
        if self.ignorar_prof > 0:
            return

        if t in ("h1", "h2", "h3", "h4"):
            self._fechar_bloco_txt()
            self.em_heading = t
            self.heading_buf = []
        elif t in ("p", "li", "td", "th", "blockquote"):
            self.em_bloco_txt = t
            self.bloco_buf = []

    def handle_endtag(self, tag):
        t = tag.lower()
        if self.root_stack and self.root_stack[-1][0] == t:
            self.root_stack.pop()

        if t in self.IGNORAR:
            if self.ignorar_prof > 0:
                self.ignorar_prof -= 1
            return
        if self.ignorar_prof > 0:
            return

        if t == self.em_heading:
            titulo = " ".join("".join(self.heading_buf).split())
            if self.paragrafos_atuais:
                texto = "\n".join(self.paragrafos_atuais)
                if len(texto.split()) >= 20:
                    self.blocos.append({"heading": self.heading_atual, "content": texto})
            if titulo:
                self.heading_atual = titulo
            self.paragrafos_atuais = []
            self.em_heading = None
            self.heading_buf = []
        elif t == self.em_bloco_txt:
            self._fechar_bloco_txt()

    def _fechar_bloco_txt(self):
        if self.em_bloco_txt:
            txt = " ".join("".join(self.bloco_buf).split())
            if len(txt.split()) >= 5:
                self.paragrafos_atuais.append(txt)
            self.em_bloco_txt = None
            self.bloco_buf = []

    def handle_data(self, data):
        if self.root_stack and self.ignorar_prof == 0:
            _, rid = self.root_stack[-1]
            self.root_textos[rid].append(data)
        if self.ignorar_prof > 0:
            return
        if self.em_heading:
            self.heading_buf.append(data)
        elif self.em_bloco_txt:
            self.bloco_buf.append(data)

    def finalizar(self):
        self._fechar_bloco_txt()
        if self.paragrafos_atuais:
            texto = "\n".join(self.paragrafos_atuais)
            if len(texto.split()) >= 20:
                self.blocos.append({"heading": self.heading_atual, "content": texto})
        roots = {
            rid: len(" ".join("".join(partes).split()))
            for rid, partes in self.root_textos.items()
        }
        return roots, self.blocos


def pontuar_passagem(texto, heading=None):
    """Pontua um bloco (0-100) para citabilidade por IAs em PT-BR e EN."""
    palavras = texto.split()
    n_palavras = len(palavras)

    # 1. Qualidade de Bloco de Resposta (30 pts)
    abq = 0
    padroes_definicao = [
        r"\b\w+\s+(?:é|são|era|foram)\s+(?:um|uma|o|a|os|as)\s",
        r"\b\w+\s+refere-se\s+a\s",
        r"\b\w+\s+significa\s",
        r"\b(?:pode ser|é)\s+definid[oa]\s+como\s",
        r"\bem\s+(?:resumo|termos simples)\s*,",
        r"\b\w+\s+is\s+(?:a|an|the)\s",
        r"\b\w+\s+refers?\s+to\s",
        r"\b\w+\s+means?\s",
    ]
    if any(re.search(p, texto, re.I) for p in padroes_definicao):
        abq += 15

    primeiras_60 = " ".join(palavras[:60])
    if any(
        re.search(p, primeiras_60, re.I)
        for p in [
            r"\b(?:é|são|significa|refere-se|is|are|means?|refers?)\b",
            r"\d+(?:[.,]\d+)?%",
            r"(?:R\$|\$)[\s\d.,]+",
            r"\d+\s+(?:mil|milh[õo]es|bilh[õo]es|million|billion|thousand)",
        ]
    ):
        abq += 15

    if heading and heading.strip().endswith("?"):
        abq += 10

    sentencas = [s for s in re.split(r"[.!?]+", texto) if s.strip()]
    if sentencas:
        claras = sum(1 for s in sentencas if 5 <= len(s.split()) <= 25)
        abq += int((claras / len(sentencas)) * 10)

    if re.search(
        r"(?:segundo|de acordo com|conforme|pesquisas?\s+(?:mostram|indicam|apontam)|estudos?\s+(?:mostram|indicam)|dados\s+(?:mostram|indicam)|according to|research shows|studies?\s+(?:show|indicate|found))",
        texto,
        re.I,
    ):
        abq += 10
    abq = min(abq, 30)

    # 2. Autonomia do Bloco / Self-Containment (25 pts)
    sc = 0
    if 134 <= n_palavras <= 167:
        sc += 10
    elif 100 <= n_palavras <= 200:
        sc += 7
    elif 80 <= n_palavras <= 250:
        sc += 4
    elif 30 <= n_palavras <= 400:
        sc += 2

    pronomes = len(
        re.findall(
            r"\b(?:ele|ela|eles|elas|isso|isto|aquilo|esse|essa|este|esta|desse|dessa|nela|nele|it|they|them|their|this|that|these|those)\b",
            texto,
            re.I,
        )
    )
    if n_palavras > 0:
        ratio = pronomes / n_palavras
        if ratio < 0.02:
            sc += 8
        elif ratio < 0.04:
            sc += 5
        elif ratio < 0.06:
            sc += 3

    entidades = len(re.findall(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+(?:\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+)*\b", texto))
    if entidades >= 3:
        sc += 7
    elif entidades >= 1:
        sc += 4
    sc = min(sc, 25)

    # 3. Legibilidade Estrutural (20 pts)
    sr = 0
    if sentencas:
        media = n_palavras / len(sentencas)
        if 10 <= media <= 20:
            sr += 8
        elif 8 <= media <= 25:
            sr += 5
        else:
            sr += 2
    if re.search(r"\b(?:primeiro|segundo|terceiro|por fim|além disso|portanto|first|second|third|finally|moreover)\b", texto, re.I):
        sr += 4
    if re.search(r"(?:\d+[\.\)]\s|\b(?:etapa|passo|dica|step|tip)\s+\d+)", texto, re.I):
        sr += 4
    if "\n" in texto:
        sr += 4
    sr = min(sr, 20)

    # 4. Densidade Estatistica (15 pts)
    sd = 0
    sd += min(len(re.findall(r"\d+(?:[.,]\d+)?%", texto)) * 3, 6)
    sd += min(len(re.findall(r"(?:R\$|\$)\s?[\d.,]+(?:\s*(?:mil|milh[õo]es|bilh[õo]es|million|billion|M|B|K))?", texto, re.I)) * 3, 5)
    sd += min(len(re.findall(r"\b\d+(?:[.,]\d+)*\s+(?:usuários|clientes|páginas|sites|empresas|pessoas|vezes|dias|meses|anos|horas|users|customers|pages|sites|companies|people|times|x\b)", texto, re.I)) * 2, 4)
    if re.search(r"\b20(?:2[3-7]|1\d)\b", texto):
        sd += 2
    if re.search(r"(?:segundo|conforme|de acordo com|according to|per)\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ]", texto):
        sd += 2
    sd = min(sd, 15)

    # 5. Originalidade / Experiencia (10 pts)
    us = 0
    if re.search(r"(?:noss[oa]\s+(?:estudo|pesquisa|análise|levantamento|experiência|operação)|analisamos|testamos|medimos|our\s+(?:research|study|data|analysis)|we\s+(?:found|tested|analyzed))", texto, re.I):
        us += 5
    if re.search(r"(?:estudo de caso|por exemplo|na prática|caso real|case study|for example|in practice|real-world)", texto, re.I):
        us += 3
    if re.search(r"(?:usando|com|via|através de|using|with|via)\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-z]+", texto):
        us += 2
    us = min(us, 10)

    total = abq + sc + sr + sd + us
    return {
        "heading": heading,
        "palavras": n_palavras,
        "nota": total,
        "detalhe": {
            "resposta": abq,
            "autonomia": sc,
            "estrutura": sr,
            "estatisticas": sd,
            "originalidade": us,
        },
        "previa": " ".join(palavras[:24]) + ("..." if n_palavras > 24 else ""),
    }


def analisar_citabilidade_html(html):
    """Extrai blocos de conteudo da pagina e calcula o score medio de citabilidade."""
    parser = _ExtratorBlocos()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return {}, {"media": 0, "blocos": [], "cobertura_70": 0}

    roots, blocos = parser.finalizar()
    pontuados = [pontuar_passagem(b["content"], b["heading"]) for b in blocos]
    if not pontuados:
        return roots, {"media": 0, "blocos": [], "cobertura_70": 0}

    tops = sorted((b["nota"] for b in pontuados), reverse=True)[:5]
    media = round(sum(tops) / len(tops), 1)
    acima_70 = round(100 * sum(1 for b in pontuados if b["nota"] >= 70) / len(pontuados), 1)
    return roots, {"media": media, "blocos": pontuados, "cobertura_70": acima_70}


def analisar_pagina(url, html, headers=None):
    """Extrai os sinais de SEO e GEO de uma pagina."""
    def um(padrao):
        m = re.search(padrao, html, re.I | re.S)
        return html_lib.unescape(m.group(1).strip()) if m else None

    limpo = sem_ruido(html)
    headings = [h.lower() for h in re.findall(r"<(h[1-6])[\s>]", limpo, re.I)]

    imgs = re.findall(r"<img\b[^>]*>", limpo, re.I)
    sem_alt, alt_vazio = [], 0
    for tag in imgs:
        alt = _attr(tag, "alt")
        if alt is None:
            src = _attr(tag, "src")
            sem_alt.append(src[:80] if src else "?")
        elif not alt:
            alt_vazio += 1

    blocos_jsonld, jsonld_invalidos = extrair_jsonld(html)
    schema_info = analisar_jsonld(blocos_jsonld)

    roots, citabilidade = analisar_citabilidade_html(html)
    palavras_totais = len(texto_visivel(html).split())

    ssr_suspeito = [
        rid for rid, tam in roots.items()
        if tam < 50 and palavras_totais < 200
    ]

    # Metas especificas de bots / noai
    robots_meta = meta_conteudo(html, "robots")
    metas_ia = {}
    for bot in ("GPTBot", "OAI-SearchBot", "ClaudeBot", "Claude-SearchBot",
                "PerplexityBot", "Google-Extended"):
        val = meta_conteudo(html, bot)
        if val:
            metas_ia[bot] = val

    headers = headers or {}
    x_robots = headers.get("x-robots-tag")

    return {
        "url": url,
        "title": um(r"<title[^>]*>(.*?)</title>"),
        "description": meta_conteudo(html, "description"),
        "canonical": link_href(html, "canonical"),
        "robots": robots_meta,
        "x_robots_tag": x_robots,
        "metas_ia": metas_ia,
        "viewport": meta_conteudo(html, "viewport"),
        "lang": um(r'<html[^>]*\blang\s*=\s*(?:"([^"]*)"|\'([^\']*)\')') if re.search(r'<html[^>]*\blang\s*=', html, re.I) else None,
        "og_title": meta_conteudo(html, "og:title", attr="property"),
        "og_description": meta_conteudo(html, "og:description", attr="property"),
        "og_image": meta_conteudo(html, "og:image", attr="property"),
        "headings": headings,
        "n_imgs": len(imgs),
        "sem_alt": sem_alt,
        "alt_vazio": alt_vazio,
        "palavras": palavras_totais,
        "links": re.findall(r'<a\b[^>]+href\s*=\s*(?:"([^"#][^"]*)"|\'([^#\'][^\']*)\')', limpo, re.I),
        "jsonld": schema_info,
        "jsonld_invalidos": jsonld_invalidos,
        "ssr_suspeito": ssr_suspeito,
        "citabilidade": citabilidade,
    }


def _normalizar_links(links_raw):
    saida = []
    for item in links_raw:
        if isinstance(item, tuple):
            href = item[0] or item[1]
        else:
            href = item
        if href:
            saida.append(html_lib.unescape(href.strip()))
    return saida


def achar_salto(headings):
    """Devolve o primeiro salto de nivel, ex ('h2','h4'). None se estiver ok."""
    anterior = None
    for h in headings:
        n = int(h[1])
        if anterior is not None and n > anterior + 1:
            return (f"h{anterior}", h)
        anterior = n
    return None


def sufixo_comum(titulos):
    """Descobre o sufixo de marca compartilhado pelos titulos."""
    titulos = [t for t in titulos if t]
    if len(titulos) < 3:
        return ""
    menor = min(len(t) for t in titulos)
    suf = ""
    for i in range(1, menor):
        cand = titulos[0][-i:]
        if all(t.endswith(cand) for t in titulos):
            suf = cand
        else:
            break
    return suf.strip()


def _avaliar_regras_bot(regras, especifico=False):
    disallow = [p.strip() for p in regras.get("disallow", []) if p.strip()]
    allow = [p.strip() for p in regras.get("allow", []) if p.strip()]
    if any(p == "/" for p in disallow) and not any(p == "/" for p in allow):
        return "BLOQUEADO"
    if any(p == "/" for p in disallow):
        return "BLOQUEADO"
    # No bloco "*", Disallow em rotas pontuais (/admin, /api) e higiene padrao,
    # nao bloqueio de conteudo para IA; so marca PARCIAL em regra especifica do bot.
    if especifico and disallow:
        return "PARCIAL"
    return "PERMITIDO"


def checar_robots(base):
    """
    Verifica o robots.txt:
    - Armadilha do protocolo: user-agent nomeado ignora o bloco "*".
    - Cloudflare Managed robots.txt (# BEGIN Cloudflare Managed content).
    - Status dos crawlers de IA por Tier.
    - Diretivas Content-Signal (rascunho IETF).
    """
    st, corpo, _ = buscar(base.rstrip("/") + "/robots.txt")
    if st != 200:
        return {
            "ok": False,
            "erro": f"robots.txt respondeu {st}",
            "blocos": {},
            "cloudflare_managed": False,
            "ai_crawlers": {},
            "content_signals": [],
            "content_signal_avisos": [],
        }

    cloudflare_managed = "# begin cloudflare managed content" in corpo.lower()
    blocos = defaultdict(lambda: {"allow": [], "disallow": []})
    # linhas "User-agent" seguidas formam um grupo; as regras valem para todos
    grupo, grupo_com_regra = [], False
    content_signals, cs_avisos = [], []

    for linha in corpo.splitlines():
        sem_coment = linha.split("#")[0].strip()
        if not sem_coment or ":" not in sem_coment:
            continue
        chave, valor = [x.strip() for x in sem_coment.split(":", 1)]
        k = chave.lower()
        if k == "user-agent":
            if grupo_com_regra:
                grupo, grupo_com_regra = [], False
            grupo.append(valor)
            _ = blocos[valor]
        elif grupo and k in ("allow", "disallow"):
            grupo_com_regra = True
            for ua in grupo:
                blocos[ua][k].append(valor)
        elif k == "content-signal":
            pares = [p.strip() for p in valor.split(",") if p.strip()]
            for par in pares:
                if "=" not in par:
                    cs_avisos.append(f"diretiva Content-Signal malformada: {par}")
                    continue
                ck, cv = [x.strip().lower() for x in par.split("=", 1)]
                if ck not in CONTENT_SIGNAL_CHAVES:
                    cs_avisos.append(f"chave Content-Signal desconhecida: {ck}")
                if cv not in CONTENT_SIGNAL_VALORES:
                    cs_avisos.append(f"valor Content-Signal invalido para {ck}: {cv}")
                content_signals.append({"chave": ck, "valor": cv})

    geral = set(blocos.get("*", {}).get("disallow", []))
    frouxos = []
    for ua, regras in blocos.items():
        if ua == "*" or "/" in regras["disallow"]:
            continue
        faltando = geral - set(regras["disallow"])
        if faltando:
            frouxos.append({"user_agent": ua, "nao_bloqueia": sorted(faltando)})

    blocos_lower = {k.lower(): v for k, v in blocos.items()}
    ai_crawlers = {}
    for nome, operador, tier in CRAWLERS_IA:
        chave_ua = nome.lower()
        if chave_ua in blocos_lower:
            status = _avaliar_regras_bot(blocos_lower[chave_ua], especifico=True)
            origem = "regra especifica"
        elif "*" in blocos_lower:
            status = _avaliar_regras_bot(blocos_lower["*"], especifico=False)
            origem = "herdado de *"
        else:
            status = "PERMITIDO"
            origem = "sem restricao"
        ai_crawlers[nome] = {
            "operador": operador,
            "tier": tier,
            "status": status,
            "origem": origem,
        }

    return {
        "ok": True,
        "blocos": dict(blocos),
        "sitemap": "sitemap" in corpo.lower(),
        "bots_frouxos": frouxos,
        "cloudflare_managed": cloudflare_managed,
        "ai_crawlers": ai_crawlers,
        "content_signals": content_signals,
        "content_signal_avisos": cs_avisos,
    }


def checar_llmstxt(base):
    """Valida /llms.txt e verifica se /llms-full.txt existe."""
    base = base.rstrip("/")
    st, corpo, _ = buscar(base + "/llms.txt")
    st_full, _, _ = buscar(base + "/llms-full.txt", metodo="HEAD")
    if st_full in (405, 0):
        st_full, _, _ = buscar(base + "/llms-full.txt")

    res = {
        "existe": st == 200,
        "status": st,
        "llms_full_existe": st_full == 200,
        "formato_valido": False,
        "titulo": False,
        "descricao": False,
        "secoes": 0,
        "links": 0,
        "links_relativos": 0,
        "problemas": [],
        "nota": 0,
    }
    if st != 200:
        return res

    linhas = [l.rstrip() for l in corpo.splitlines()]
    nao_vazias = [l for l in linhas if l.strip()]
    res["titulo"] = bool(nao_vazias and nao_vazias[0].startswith("# "))
    res["descricao"] = any(l.startswith("> ") for l in linhas)
    res["secoes"] = sum(1 for l in linhas if l.startswith("## "))
    links = re.findall(r"-\s+\[[^\]]+\]\(([^)]+)\)", corpo)
    res["links"] = len(links)
    res["links_relativos"] = sum(1 for u in links if not u.startswith(("http://", "https://")))

    if not res["titulo"]:
        res["problemas"].append("llms.txt sem titulo H1 (# Nome) na primeira linha")
    if not res["descricao"]:
        res["problemas"].append("llms.txt sem resumo em blockquote (> Descricao)")
    if res["secoes"] == 0:
        res["problemas"].append("llms.txt sem secoes H2 (## Secao)")
    if res["links"] == 0:
        res["problemas"].append("llms.txt sem links no formato - [Titulo](URL)")
    if res["links_relativos"] > 0:
        res["problemas"].append(f"{res['links_relativos']} link(s) relativo(s) em llms.txt (use URL absoluta https://)")

    res["formato_valido"] = (
        res["titulo"] and res["descricao"] and res["secoes"] > 0 and res["links"] > 0
    )

    if not res["formato_valido"]:
        res["nota"] = 30
    elif res["links"] >= 10 and res["llms_full_existe"]:
        res["nota"] = 95
    elif res["links"] >= 5 and res["secoes"] >= 2:
        res["nota"] = 75
    else:
        res["nota"] = 55
    return res


def coletar_urls(base, limite, local=False):
    st, corpo, _ = buscar(base.rstrip("/") + "/sitemap.xml")
    urls = re.findall(r"<loc>([^<]+)</loc>", corpo) if st == 200 else []
    if urls and all(u.endswith(".xml") for u in urls[:3]):
        filhas = []
        for s in urls[:10]:
            _, c2, _ = buscar(s)
            filhas += re.findall(r"<loc>([^<]+)</loc>", c2)
        urls = filhas
    if not urls:
        urls = [base]

    alvo = urllib.parse.urlparse(base)
    fora = sorted({
        urllib.parse.urlparse(u).netloc for u in urls
        if urllib.parse.urlparse(u).netloc
        and urllib.parse.urlparse(u).netloc != alvo.netloc
    })
    if fora and local:
        trocadas = []
        for u in urls:
            parte = urllib.parse.urlparse(u)
            if parte.netloc and parte.netloc != alvo.netloc:
                caminho = parte.path if parte.path.startswith("/") else "/" + parte.path
                nova = base.rstrip("/") + caminho
                if parte.query:
                    nova += "?" + parte.query
                trocadas.append(nova)
            else:
                trocadas.append(u)
        urls = trocadas

    vistos, saida = set(), []
    for u in urls:
        if u not in vistos:
            vistos.add(u)
            saida.append(u)
    return saida[:limite], st == 200, fora


def _calcular_resumo_geo(paginas, rb, llms, headers_home, erros_criticos):
    """Calcula sub-scores tecnicos e de citabilidade observados por HTTP."""
    # 1. Crawlers de IA (0-100)
    ai_map = rb.get("ai_crawlers", {})
    if not rb.get("ok"):
        crawler_score = 50
    else:
        crawler_score = 100
        for nome, _, tier in CRAWLERS_IA:
            st_bot = ai_map.get(nome, {}).get("status")
            if st_bot == "BLOQUEADO":
                crawler_score -= 15 if tier == 1 else (5 if tier == 2 else 0)
            elif st_bot == "PARCIAL":
                crawler_score -= 5 if tier == 1 else (2 if tier == 2 else 0)
        if not rb.get("sitemap"):
            crawler_score -= 10
        crawler_score = max(0, crawler_score)

    # 2. Citabilidade media do site
    medias_cit = [p["citabilidade"]["media"] for p in paginas if p["citabilidade"]["blocos"]]
    cit_media = round(sum(medias_cit) / len(medias_cit), 1) if medias_cit else 0.0

    # 3. Structured Data (0-100)
    todos_tipos = sorted({t for p in paginas for t in p["jsonld"]["tipos"]})
    todos_same_as = sorted({s for p in paginas for s in p["jsonld"]["same_as"]})
    schema_score = 0
    tipos_low = {t.lower() for t in todos_tipos}
    if todos_tipos:
        schema_score += 30
    if any(t in tipos_low for t in ("organization", "localbusiness", "corporation")):
        schema_score += 25
    if "website" in tipos_low:
        schema_score += 10
    if any(t in tipos_low for t in ("article", "blogposting", "newsarticle", "product", "softwareapplication", "service")):
        schema_score += 15
    if len(todos_same_as) >= 3:
        schema_score += 20
    elif len(todos_same_as) >= 1:
        schema_score += 10
    schema_score = min(100, schema_score)

    # 4. Fundacao tecnica & SSR (0-100)
    tech_score = 100
    if any(p["ssr_suspeito"] for p in paginas):
        tech_score -= 35
    if erros_criticos > 0:
        tech_score -= min(30, erros_criticos * 10)
    if headers_home:
        if not headers_home.get("strict-transport-security"):
            tech_score -= 5
        if not headers_home.get("x-content-type-options"):
            tech_score -= 5
        if not headers_home.get("x-frame-options"):
            tech_score -= 5
    tech_score = max(0, tech_score)

    llms_nota = llms.get("nota", 0)
    visibilidade_ia = round(
        (cit_media * 0.40) + (crawler_score * 0.40) + (llms_nota * 0.20), 1
    )
    score_tecnico_geo = round(
        (visibilidade_ia * 0.45) + (tech_score * 0.35) + (schema_score * 0.20), 1
    )

    return {
        "score_tecnico_geo": score_tecnico_geo,
        "visibilidade_ia": visibilidade_ia,
        "citabilidade_media": cit_media,
        "crawler_score": crawler_score,
        "llms_score": llms_nota,
        "schema_score": schema_score,
        "fundacao_tecnica_score": tech_score,
        "schema_tipos": todos_tipos,
        "same_as": todos_same_as,
    }


def gerar_conteudo_llmstxt(base, paginas):
    """Monta um rascunho de llms.txt a partir das paginas auditadas."""
    parsed = urllib.parse.urlparse(base)
    host_url = f"{parsed.scheme}://{parsed.netloc}"

    home = paginas[0] if paginas else {}
    titulo_home = (home.get("title") or parsed.netloc).split("|")[0].split(" - ")[0].strip()
    desc_home = home.get("description") or f"Site oficial de {titulo_home}."
    if len(desc_home) > 200:
        desc_home = desc_home[:197].rstrip() + "..."

    secoes = {
        "Páginas Principais": [],
        "Serviços e Produtos": [],
        "Conteúdo e Blog": [],
        "Institucional": [],
    }

    for p in paginas[:30]:
        u = p["url"]
        path = urllib.parse.urlparse(u).path.lower()
        t = (p.get("title") or u).split("|")[0].strip()
        d = (p.get("description") or "").strip()
        linha = f"- [{t}]({u})" + (f": {d}" if d else "")

        if any(k in path for k in ("/servico", "/produto", "/soluc", "/plano", "/preco")):
            secoes["Serviços e Produtos"].append(linha)
        elif any(k in path for k in ("/blog", "/artigo", "/guia", "/ajuda", "/faq")):
            secoes["Conteúdo e Blog"].append(linha)
        elif any(k in path for k in ("/sobre", "/empresa", "/contato", "/quem-somos")):
            secoes["Institucional"].append(linha)
        else:
            secoes["Páginas Principais"].append(linha)

    linhas = [f"# {titulo_home}", "", f"> {desc_home}", ""]
    for nome_sec, itens in secoes.items():
        if itens:
            linhas.append(f"## {nome_sec}")
            linhas.extend(itens[:10])
            linhas.append("")

    linhas.extend([
        "## Fatos-Chave",
        f"- Site oficial: {host_url}",
        "- O que fazemos: [preencher com os serviços reais]",
        "- O que não fazemos: [preencher para evitar que IAs inventem serviços fora do escopo]",
        "",
        "## Contato",
        f"- Website: {host_url}",
        f"- E-mail: contato@{parsed.netloc.replace('www.', '')}",
        "",
    ])
    return "\n".join(linhas)


def auditar(base, limite, local=False):
    base = base.rstrip("/")
    host = urllib.parse.urlparse(base).netloc
    achados = []

    def add(sev, tipo, msg, urls=None):
        achados.append({"severidade": sev, "tipo": tipo, "mensagem": msg,
                        "urls": urls or []})

    urls, tem_sitemap, fora = coletar_urls(base, limite, local)
    if not tem_sitemap:
        add("aviso", "sitemap", "sitemap.xml nao encontrado ou inacessivel")
    if fora and not local:
        add("erro", "sitemap",
            "o sitemap aponta para outro host (" + ", ".join(fora) + "): as paginas"
            " auditadas nao sao as deste endereco. Use --local para auditar este endereco",
            [base])

    # www <-> apex
    outro = base.replace("://www.", "://") if "://www." in base else base.replace("://", "://www.")
    st_outro, _ = buscar_sem_seguir(outro)
    if st_outro == 200:
        add("aviso", "www", f"{outro} responde 200 em vez de redirecionar para a versao canonica")
    elif st_outro in (302, 307):
        add("info", "www", f"{outro} redireciona com {st_outro}; para host canonico use 301/308")

    rb = checar_robots(base)
    if not rb["ok"]:
        add("aviso", "robots", rb["erro"])
    else:
        for f in rb["bots_frouxos"]:
            add("erro", "robots",
                f'user-agent "{f["user_agent"]}" nao repete o Disallow do bloco "*" '
                f'e fica liberado para: {", ".join(f["nao_bloqueia"][:5])}'
                + (f' (e mais {len(f["nao_bloqueia"]) - 5})' if len(f["nao_bloqueia"]) > 5 else ""))
        if not rb["sitemap"]:
            add("info", "robots", "robots.txt nao declara a linha Sitemap:")
        if rb["cloudflare_managed"]:
            add("aviso", "geo-robots",
                "robots.txt contem '# BEGIN Cloudflare Managed content' bloqueando bots de IA na borda")
        for nome, info_bot in rb["ai_crawlers"].items():
            if info_bot["tier"] == 1 and info_bot["status"] == "BLOQUEADO":
                add("aviso", "geo-robots",
                    f'crawler de IA Tier 1 "{nome}" ({info_bot["operador"]}) esta BLOQUEADO no robots.txt ({info_bot["origem"]})')
        for cs_av in rb["content_signal_avisos"]:
            add("info", "geo-robots", cs_av)

    llms = checar_llmstxt(base)
    if not llms["existe"]:
        add("info", "geo-llmstxt", "llms.txt nao encontrado (opcional para orientar buscas por IA)")
    else:
        for prob in llms["problemas"]:
            add("info", "geo-llmstxt", prob, [base + "/llms.txt"])

    paginas, status = [], {}
    headers_home = {}
    for idx, u in enumerate(urls):
        st, html, _, hdrs = buscar_detalhado(u)
        status[u] = st
        if idx == 0:
            headers_home = hdrs
        if st != 200:
            add("erro", "pagina", f"pagina respondeu {st}", [u])
            continue
        p = analisar_pagina(u, html, hdrs)
        p["links"] = _normalizar_links(p["links"])
        paginas.append(p)

    # Checa headers de seguranca na pagina inicial (lendo valor, nao so presenca)
    if headers_home and base.startswith("https://"):
        csp = headers_home.get("content-security-policy", "")
        if csp and len(csp.strip()) < 15:
            add("info", "seguranca", f'Content-Security-Policy muito curta/vazia: "{csp}"', [base])
        faltantes = [h for h in ("Strict-Transport-Security", "X-Content-Type-Options", "X-Frame-Options")
                     if not headers_home.get(h.lower())]
        if faltantes:
            add("info", "seguranca", f"headers de seguranca ausentes na resposta: {', '.join(faltantes)}", [base])

    titulos = [p["title"] for p in paginas]
    suf = sufixo_comum(titulos)

    for p in paginas:
        u, t, d = p["url"], p["title"], p["description"]
        noindex = (p["robots"] and "noindex" in p["robots"].lower()) or (
            p["x_robots_tag"] and "noindex" in p["x_robots_tag"].lower()
        )
        noai = (p["robots"] and "noai" in p["robots"].lower()) or (
            p["x_robots_tag"] and "noai" in p["x_robots_tag"].lower()
        )

        if noai:
            add("info", "geo-robots", "pagina declara diretiva noai em meta/header", [u])
        if p["metas_ia"]:
            for bot, val in p["metas_ia"].items():
                if "noindex" in val.lower() or "none" in val.lower():
                    add("aviso", "geo-robots", f'meta especifica "{bot}" com "{val}"', [u])

        if p["ssr_suspeito"]:
            add("aviso", "geo-ssr",
                f'possivel SPA sem SSR: container #{", #".join(p["ssr_suspeito"])} com texto minimo no HTML cru ({p["palavras"]} palavras) — invisivel para bots de IA',
                [u])

        if p["jsonld_invalidos"] > 0:
            add("aviso", "schema", f'{p["jsonld_invalidos"]} bloco(s) JSON-LD invalido(s)', [u])
        if p["jsonld"]["aposentados"]:
            add("info", "schema",
                f'schema aposentado detectado: {", ".join(p["jsonld"]["aposentados"])}', [u])

        if not t:
            add("erro", "title", "sem tag <title>", [u])
        else:
            if len(t) > TITULO_MAX and not noindex:
                add("info", "title", f"title com {len(t)} caracteres (acima de {TITULO_MAX})", [u])
            if suf and len(suf) > 3 and t.count(suf) > 1:
                add("aviso", "title", f'marca "{suf}" repetida no title', [u])

        if not noindex:
            if not d:
                add("aviso", "description", "sem meta description", [u])
            elif len(d) > DESC_MAX:
                add("info", "description", f"description com {len(d)} caracteres (acima de {DESC_MAX})", [u])
            elif len(d) < DESC_MIN:
                add("info", "description", f"description com {len(d)} caracteres (abaixo de {DESC_MIN})", [u])

            if not p["canonical"]:
                add("aviso", "canonical", "sem link rel=canonical", [u])
            elif p["canonical"].rstrip("/") != u.rstrip("/"):
                add("aviso", "canonical",
                    f'canonical aponta para outra URL: {p["canonical"]}', [u])

            n_h1 = p["headings"].count("h1")
            if n_h1 == 0:
                add("aviso", "headings", "pagina sem <h1>", [u])
            elif n_h1 > 1:
                add("aviso", "headings", f"{n_h1} tags <h1> na mesma pagina", [u])

            if p["palavras"] < PALAVRAS_MIN:
                add("info", "conteudo", f'{p["palavras"]} palavras (abaixo de {PALAVRAS_MIN})', [u])

        salto = achar_salto(p["headings"])
        if salto:
            add("info", "headings", f"ordem de cabecalho pula de {salto[0]} para {salto[1]}", [u])

        if p["sem_alt"]:
            add("aviso", "imagem", f'{len(p["sem_alt"])} imagem(ns) sem atributo alt', [u])

        if not p["viewport"]:
            add("aviso", "mobile", "sem meta viewport", [u])
        if not p["lang"]:
            add("info", "idioma", "sem atributo lang no <html>", [u])

    if paginas and not any(p["jsonld"]["tipos"] for p in paginas):
        add("info", "schema", "nenhum bloco JSON-LD encontrado nas paginas auditadas")

    for campo, rotulo in (("title", "title"), ("description", "meta description")):
        grupos = defaultdict(list)
        for p in paginas:
            if p[campo] and not (p["robots"] and "noindex" in p["robots"].lower()):
                grupos[p[campo].strip()].append(p["url"])
        for valor, us in grupos.items():
            if len(us) > 1:
                add("aviso", "duplicado", f'{rotulo} repetido em {len(us)} paginas: "{valor[:60]}"', us)

    internos, com_www = set(), defaultdict(list)
    for p in paginas:
        for href in p["links"]:
            if href.startswith(("mailto:", "tel:", "javascript:", "data:")):
                continue
            alvo = urllib.parse.urljoin(p["url"], href)
            hh = urllib.parse.urlparse(alvo).netloc
            if hh and hh != host and hh.replace("www.", "") == host.replace("www.", ""):
                com_www[p["url"]].append(alvo)
            if hh == host:
                internos.add(alvo.split("#")[0])

    for origem, alvos in com_www.items():
        add("info", "link", f"{len(alvos)} link(ns) para o hostname nao canonico ({urllib.parse.urlparse(alvos[0]).netloc})", [origem])

    a_testar = [u for u in internos if u not in status]
    quebrados = []
    for u in sorted(a_testar)[:120]:
        st, _, _ = buscar(u, metodo="HEAD")
        if st in (405, 0):
            st, _, _ = buscar(u)
        status[u] = st
        if st >= 400:
            quebrados.append((u, st))
    for u, st in quebrados:
        origens = [p["url"] for p in paginas
                   if any(urllib.parse.urljoin(p["url"], h).split("#")[0] == u for h in p["links"])]
        add("erro", "link", f"link interno quebrado ({st}): {u}", origens[:4])

    erros_criticos = sum(1 for a in achados if a["severidade"] == "erro")
    resumo_geo = _calcular_resumo_geo(paginas, rb, llms, headers_home, erros_criticos)

    return {
        "base": base,
        "paginas": len(paginas),
        "sufixo_detectado": suf,
        "achados": achados,
        "detalhe": paginas,
        "geo": {
            "resumo": resumo_geo,
            "robots_ia": rb.get("ai_crawlers", {}),
            "cloudflare_managed": rb.get("cloudflare_managed", False),
            "content_signals": rb.get("content_signals", []),
            "llmstxt": llms,
        },
    }


def imprimir(rel, mostrar_geo=False):
    sev_ordem = {"erro": 0, "aviso": 1, "info": 2}
    achados = sorted(rel["achados"], key=lambda a: sev_ordem.get(a["severidade"], 3))
    cont = Counter(a["severidade"] for a in achados)

    print(f"\n{'='*70}")
    print(f"  Auditoria SEO + GEO — {rel['base']}")
    print(f"  {rel['paginas']} paginas | "
          f"{cont.get('erro',0)} erros, {cont.get('aviso',0)} avisos, {cont.get('info',0)} infos")
    if rel["sufixo_detectado"]:
        print(f"  sufixo de titulo detectado: \"{rel['sufixo_detectado']}\"")
    print(f"{'='*70}")

    if not achados:
        print("\n  Nenhum problema encontrado.")
    else:
        por_tipo = defaultdict(list)
        for a in achados:
            por_tipo[(a["severidade"], a["tipo"])].append(a)

        atual = None
        for (sev, tipo), lista in sorted(por_tipo.items(), key=lambda x: (sev_ordem[x[0][0]], x[0][1])):
            if sev != atual:
                print(f"\n{'-'*70}\n{sev.upper()}\n{'-'*70}")
                atual = sev
            print(f"\n  [{tipo}] {len(lista)} ocorrencia(s)")
            for a in lista[:6]:
                print(f"    - {a['mensagem']}")
                for u in a["urls"][:3]:
                    print(f"        {u}")
            if len(lista) > 6:
                print(f"    ... e mais {len(lista)-6}")

    if mostrar_geo:
        geo = rel.get("geo", {})
        res = geo.get("resumo", {})
        print(f"\n{'='*70}")
        print(f"  Diagnostico GEO (Visibilidade em Buscas por IA)")
        print(f"  Score Tecnico GEO/SEO: {res.get('score_tecnico_geo', 0)}/100 "
              f"(Citabilidade {res.get('citabilidade_media', 0)} | "
              f"Crawlers {res.get('crawler_score', 0)} | "
              f"llms.txt {res.get('llms_score', 0)} | "
              f"Schema {res.get('schema_score', 0)})")
        print(f"{'='*70}")

        tipos = res.get("schema_tipos", [])
        same_as = res.get("same_as", [])
        print(f"\n  JSON-LD (@type): {', '.join(tipos) if tipos else 'nenhum encontrado'}")
        print(f"  sameAs ({len(same_as)}): {', '.join(same_as[:5]) if same_as else 'nenhum'}")

        llms = geo.get("llmstxt", {})
        print(f"  llms.txt: {'presente' if llms.get('existe') else 'ausente'} "
              f"(nota {llms.get('nota', 0)}/100) | "
              f"llms-full.txt: {'presente' if llms.get('llms_full_existe') else 'ausente'}")

        if geo.get("content_signals"):
            sinais = ", ".join(f"{s['chave']}={s['valor']}" for s in geo["content_signals"])
            print(f"  Content-Signal: {sinais}")

        robots_ia = geo.get("robots_ia", {})
        if robots_ia:
            print("\n  Crawlers de IA (Tier 1 e Tier 2):")
            for nome, info_bot in robots_ia.items():
                if info_bot["tier"] <= 2 or info_bot["status"] != "PERMITIDO":
                    print(f"    - [Tier {info_bot['tier']}] {nome:<18} {info_bot['status']:<10} ({info_bot['origem']})")

        blocos_todos = []
        for p in rel.get("detalhe", []):
            for b in p.get("citabilidade", {}).get("blocos", []):
                blocos_todos.append((p["url"], b))
        if blocos_todos:
            blocos_todos.sort(key=lambda x: x[1]["nota"], reverse=True)
            print("\n  Melhores blocos citaveis:")
            for url_b, b in blocos_todos[:3]:
                print(f"    + [{b['nota']}/100] {b['heading']} ({b['palavras']}w) — {url_b}")
            piores = [x for x in reversed(blocos_todos) if x[1]["nota"] < 60]
            if piores:
                print("\n  Blocos com baixa citabilidade (prioridade de reescrita):")
                for url_b, b in piores[:3]:
                    print(f"    - [{b['nota']}/100] {b['heading']} ({b['palavras']}w) — {url_b}")
    print()


def main():
    ap = argparse.ArgumentParser(description="Auditoria de SEO tecnico e GEO")
    ap.add_argument("site", help="URL base, ex: https://exemplo.com.br")
    ap.add_argument("--limite", type=int, default=60, help="maximo de paginas (padrao 60)")
    ap.add_argument("--json", help="salva o relatorio completo neste arquivo")
    ap.add_argument("--local", action="store_true",
                    help="auditar este endereco mesmo que o sitemap aponte para producao")
    ap.add_argument("--sem-verificar-tls", action="store_true",
                    help="aceita certificado invalido (use so em ambiente seu)")
    ap.add_argument("--geo", action="store_true",
                    help="exibe o relatorio detalhado de GEO (crawlers IA, llms.txt, schema, citabilidade)")
    ap.add_argument("--gerar-llms", nargs="?", const="llms.txt", default=None,
                    help="gera rascunho de llms.txt a partir das paginas auditadas (padrao: llms.txt)")
    args = ap.parse_args()
    if args.sem_verificar_tls:
        CTX.check_hostname = False
        CTX.verify_mode = ssl.CERT_NONE
    site = args.site if args.site.startswith("http") else "https://" + args.site
    erro = erro_de_certificado(site) if site.startswith("https") else None
    if erro:
        if "local issuer" in erro:
            dica = ("Pode ser cadeia incompleta no servidor ou raiz ausente neste Python.\n"
                    "Confira com: curl -I " + site + "\n"
                    "Se o curl aceitar, repita com --sem-verificar-tls.")
        else:
            dica = ("Isso e um achado. Para auditar mesmo assim: "
                    "--sem-verificar-tls")
        sys.exit(f"Certificado TLS nao verificado: {erro}\n{dica}")

    rel = auditar(site, args.limite, args.local)
    imprimir(rel, mostrar_geo=args.geo)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(rel, f, ensure_ascii=False, indent=2)
        print(f"  Relatorio completo em {args.json}\n")

    if args.gerar_llms:
        conteudo = gerar_conteudo_llmstxt(rel["base"], rel["detalhe"])
        if args.gerar_llms == "-":
            print(conteudo)
        else:
            with open(args.gerar_llms, "w", encoding="utf-8") as f:
                f.write(conteudo)
            print(f"  Rascunho de llms.txt salvo em {args.gerar_llms}\n")

    return 1 if any(a["severidade"] == "erro" for a in rel["achados"]) else 0


if __name__ == "__main__":
    sys.exit(main())
