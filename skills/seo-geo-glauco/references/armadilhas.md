# Armadilhas de SEO que passam por revisão de código

Defeitos reais, encontrados em produção, que ferramentas de auditoria costumam
classificar mal ou não detectar. Cada um traz o sintoma, a causa e o comando que
confirma.

## Índice

1. [Canonical herdado do layout raiz](#1-canonical-herdado-do-layout-raiz)
2. [robots.txt: user-agent nomeado ignora o bloco `*`](#2-robotstxt-user-agent-nomeado-ignora-o-bloco-)
3. [Slug que apaga a vogal acentuada](#3-slug-que-apaga-a-vogal-acentuada)
4. [Sufixo de marca duplicado no title](#4-sufixo-de-marca-duplicado-no-title)
5. [Rotas privadas indexáveis](#5-rotas-privadas-indexáveis)
6. [O mesmo campo servindo a dois usos](#6-o-mesmo-campo-servindo-a-dois-usos)
7. [Cabeçalho usado como estilo](#7-cabeçalho-usado-como-estilo)
8. [Header do código que não chega em produção](#8-header-do-código-que-não-chega-em-produção)
9. [Link para página que nunca existiu](#9-link-para-página-que-nunca-existiu)
10. [Soft 404: página de erro que responde 200](#10-soft-404-página-de-erro-que-responde-200)
11. [Cloudflare gerenciando o `robots.txt` sem aparecer no repositório](#11-cloudflare-gerenciando-o-robotstxt-sem-aparecer-no-repositório)
12. [Conteúdo e JSON-LD montados só por JavaScript (SPA cega para IA)](#12-conteúdo-e-json-ld-montados-só-por-javascript-spa-cega-para-ia)
13. [`@graph` no JSON-LD enganando verificadores simples](#13-graph-no-json-ld-enganando-verificadores-simples)

---

## 1. Canonical herdado do layout raiz

**Sintoma:** uma página legítima declara a home como canônica e some da busca.

**Causa:** no Next.js App Router, `alternates: { canonical: "/" }` no
`app/layout.tsx` é herdado por toda rota que não declare o seu. A página diz ao
Google "sou cópia da home, não me indexe".

O que torna isso perverso: as rotas antigas costumam declarar canonical à mão, e
por isso o erro fica invisível — até alguém criar uma página nova e esquecer.
Num caso real, foi a listagem do blog inteiro que se anulou.

**Confirmar:**
```bash
curl -s https://site.com/pagina | grep -o '<link rel="canonical"[^>]*>'
```

**Corrigir:** tire o canonical do layout raiz e declare na home
(`app/page.tsx`). Depois audite todas as rotas públicas — as que ficarem sem
canonical passam a não emitir a tag, o que é aceitável, mas confira que nenhuma
página de conteúdo ficou de fora.

---

## 2. robots.txt: user-agent nomeado ignora o bloco `*`

**Sintoma:** nenhum. O `robots.txt` parece correto em leitura casual.

**Causa:** no protocolo, um bot obedece **apenas** ao bloco mais específico que
casa com seu nome, e ignora o bloco `*` por completo. Declarar um bot só com
`Allow: /`, na intenção de liberá-lo para o conteúdo, **anula todos os
`Disallow`** para ele.

```
User-agent: *
Allow: /
Disallow: /admin        <- não vale para o Googlebot abaixo

User-agent: Googlebot
Allow: /                <- liberado para /admin
```

Num caso real, sete bots — Googlebot, GPTBot, ClaudeBot entre eles — estavam
liberados para `/admin` e `/api` justamente por terem sido "liberados para o
conteúdo".

**Confirmar:** `curl -s https://site.com/robots.txt` e verifique se cada
user-agent nomeado repete os `Disallow`. O script `auditar.py` checa isso.

**Corrigir:** repita a lista de `Disallow` em cada bloco nomeado.

---

## 3. Slug que apaga a vogal acentuada

**Sintoma:** URLs com palavras mutiladas — `performance-mxima`, `guia-prtico`,
`10x-mais-rpido`. O título está correto; só o slug saiu errado.

**Causa:** ordem errada na normalização. `\w` é `[A-Za-z0-9_]`, então "á" não
casa e é **removido inteiro** em vez de virar "a":

```js
// errado — apaga a vogal
texto.toLowerCase().replace(/[^\w\s-]/g, "")

// certo — separa o acento e descarta só a marca
texto.toLowerCase()
  .normalize("NFD")
  .replace(/[\u0300-\u036f]/g, "")
  .replace(/[^a-z0-9\s_-]/g, "")
  .replace(/[\s_-]+/g, "-")
  .replace(/^-+|-+$/g, "")
```

Slug é sinal de relevância, e "rpido" não é palavra nenhuma.

**Confirmar:** `grep -rn "\[\^\\\\w" --include=*.ts --include=*.tsx .` e
verifique se há `normalize("NFD")` antes.

**Corrigir:** centralize a geração num módulo único com testes. Num projeto real
havia **seis** implementações espalhadas, e só a do painel estava errada — o que
explica o defeito aparecer em alguns conteúdos e não em outros.

**Não altere slugs já publicados**: quebra as URLs que o buscador indexou. A
correção vale para o que vier depois; para os antigos, só com redirect 301.

---

## 4. Sufixo de marca duplicado no title

**Sintoma:** títulos estourando o limite em todas as páginas, com a marca
aparecendo duas vezes: `Artigo | Blog Marca | Marca`.

**Causa:** o template do layout acrescenta o sufixo, e a página também traz a
marca no próprio título. Num caso real isso consumia 19 caracteres por página e
jogou 35 URLs acima do limite — sem nenhuma delas ter título longo de verdade.

**Confirmar:**
```bash
curl -s https://site.com/pagina | grep -o '<title>[^<]*</title>'
```
O script detecta o sufixo comum entre os títulos e sinaliza repetição.

**Corrigir:** deixe o sufixo só no template. Ao definir o tamanho alvo, subtraia
o sufixo do limite e ainda deixe folga — o corte do Google é por pixel, e
maiúsculas ocupam mais largura.

---

## 5. Rotas privadas indexáveis

**Sintoma:** nenhum, até um documento de cliente aparecer numa busca.

**Causa:** rotas de contrato, proposta, fatura e link de pagamento costumam
carregar um identificador na URL e ser enviadas por e-mail. Basta o destinatário
compartilhar em qualquer lugar rastreável.

`robots.txt` **não basta**: ele impede o rastreio, mas uma URL descoberta por
link externo ainda pode ser indexada sem ser rastreada. Só `noindex` no HTML
fecha a porta.

Se a página for Client Component e não puder exportar `metadata`, crie um
`layout.tsx` na pasta só para carregar o cabeçalho.

**Confirmar:**
```bash
curl -s https://site.com/contrato/abc | grep -o '<meta name="robots"[^>]*>'
```

---

## 6. O mesmo campo servindo a dois usos

**Sintoma:** você tenta usar um campo do banco para melhorar a busca e piora o
resultado.

**Causa:** campos com nome genérico viram depósito. Num caso real, `metaTitle`
não guardava título nenhum — a API de publicação usava aquela coluna para gravar
a palavra-chave (`"quanto custa um site"`). Usá-la como título teria trocado
títulos bons por fragmentos em minúscula.

Variante frequente: um campo de descrição que **também é renderizado no corpo da
página**. Encurtá-lo para caber na meta tag empobrece o texto que o visitante lê.
A saída é um campo separado só para busca, com fallback para o antigo.

**Confirmar:** antes de reaproveitar qualquer campo, leia uma amostra real do
banco e veja o que há dentro. Não confie no nome.

---

## 7. Cabeçalho usado como estilo

**Sintoma:** salto na ordem dos cabeçalhos em muitas páginas ao mesmo tempo.

**Causa:** `<h3>` ou `<h4>` escolhidos pelo tamanho da fonte, não pela função —
legenda de card, título de coluna de rodapé, destaque em caixa. Como esses
elementos ficam em componentes compartilhados, o defeito aparece no site inteiro.

Dois casos reais: o rodapé usava `<h4>` nos títulos de coluna, quebrando a ordem
em toda página; e a legenda de um carrossel usava `<h3>` quinze vezes seguidas
logo após o `<h1>`.

**Corrigir:** com Tailwind ou CSS de classe, o tamanho vem da classe e não da
tag — dá para trocar o nível sem mudar nada visualmente. Texto que não abre
seção deve ser `<p>` ou `<span>`.

**Confirmar:**
```bash
curl -s https://site.com/pagina | grep -o '<h[1-6]' | tr -d '<' | tr '\n' ' '
```

---

## 8. Header do código que não chega em produção

**Sintoma:** a configuração está correta no repositório, e o header servido é
outro.

**Causa:** a hospedagem sobrescreve. Num caso real, uma CSP completa em
`next.config.js` chegava ao navegador como `upgrade-insecure-requests` — o
servidor da hospedagem substituía só aquele header, enquanto todos os outros do
mesmo array passavam intactos.

Isso engana ferramentas de auditoria, que marcam "CSP presente" como aprovado.

**Confirmar:** compare o que o código declara com o que o servidor entrega:
```bash
curl -sI https://site.com | tr -d '\r'
```

**Corrigir:** normalmente é configuração de painel da hospedagem, não de código.
Vale registrar a divergência para não perder tempo procurando no lugar errado.

---

## 9. Link para página que nunca existiu

**Sintoma:** links internos apontando para uma rota plausível que dá 404.

**Causa:** quando conteúdo é gerado por agente ou por editor sem lista de rotas,
aparecem links para páginas que "deveriam existir" — `/contato` é o caso
clássico. E costumam vir com hostname absoluto e `www`, forçando redirect.

Num caso real eram 38 links em 23 artigos, e o crawler externo tinha encontrado
só 5 porque não varreu o blog inteiro.

**Confirmar:** o script testa todos os links internos. Para conteúdo em banco,
consulte direto — os links vivem no conteúdo, não no repositório.

**Corrigir:** entregue a quem escreve a lista fechada das rotas que existem, e
prefira validar no servidor a confiar que a regra será lembrada. Ao corrigir em
massa, faça simulação antes de gravar e confirme que a operação é idempotente.

---

## 10. Soft 404: página de erro que responde 200

**Sintoma:** o Search Console acusa "Soft 404", ou páginas com título "Página
não encontrada" aparecem indexadas no resultado de busca.

**Causa:** a página de erro existe e é bonita, mas devolve status **200**. Para o
Google é uma página comum com conteúdo pobre — ele indexa e mostra.

**Como confirmar:** só o cabeçalho HTTP responde; a tela não diz nada.

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://site.com.br/endereco-que-nao-existe
```

**Corrigir:** status 404 de verdade na página de erro (`http_response_code(404)`
antes de qualquer saída) e `<meta name="robots" content="noindex">`.

**Variante que engana a conferência:** o status vem 404, mas o corpo é a tela
crua do servidor — o `ErrorDocument` aponta para fora da pasta do site, o que é
comum em instalação de subpasta. O código está certo e o visitante vê lixo.
Confira o **corpo** procurando o nome do site, não só o código.

---

## 11. Cloudflare gerenciando o `robots.txt` sem aparecer no repositório

**Sintoma:** o `robots.txt` do projeto libera `OAI-SearchBot`,
`Claude-SearchBot` e `PerplexityBot`, mas em produção as IAs não conseguem rastrear o site.

**Causa:** a Cloudflare pode prepender automaticamente no topo da resposta HTTP
um bloco iniciado por `# BEGIN Cloudflare Managed content`, inserindo `Disallow: /`
para bots como `GPTBot`, `ClaudeBot`, `Google-Extended`, `Applebot-Extended`,
`Amazonbot`, `Bytespider`, `CCBot` e `meta-externalagent`. Como isso não existe no
arquivo do servidor/repositório, passa batido na revisão de código.

**Confirmar:**
```bash
curl -s https://site.com.br/robots.txt | head -n 30
```
O script `auditar.py` detecta esse bloco automaticamente.

**Corrigir:** no painel da Cloudflare, vá em *Security Settings* (ou *Bots*),
filtre por tráfego de bots e desative a opção de bloqueio automático de bots de
IA no `robots.txt` (caso o bloqueio não seja intencional).

---

## 12. Conteúdo e JSON-LD montados só por JavaScript (SPA cega para IA)

**Sintoma:** no navegador o site exibe catálogo, textos e schema normalmente, mas
ferramentas de IA e o `curl` veem uma página quase vazia.

**Causa:** crawlers de IA (`GPTBot`, `ClaudeBot`, `PerplexityBot`) em geral não
executam JavaScript (ou têm execução limitada), e mesmo o Google pode atrasar o
processamento de dados estruturados injetados via JS. Quando o HTML inicial vem
apenas com `<div id="root"></div>` ou `<div id="__next"></div>` vazio e o
conteúdo/JSON-LD só nasce no cliente, o site fica invisível para buscadores de IA.

**Confirmar:**
```bash
curl -s https://site.com.br | grep -iE 'application/ld\+json|<h1'
```
O script `auditar.py` compara o texto dentro do root de framework (`#__next`,
`#__nuxt`, `#root`, `#app`) e o volume total sem JS.

**Corrigir:** renderize conteúdo principal, metadados e JSON-LD no servidor
(SSR/SSG em Next.js/PHP) e deixe o JS apenas para interações (filtros, busca,
ordenação).

---

## 13. `@graph` no JSON-LD enganando verificadores simples

**Sintoma:** verificador ou script acusa que o JSON-LD não tem `@type` ou que
faltam `Organization`/`WebSite`, mesmo estando tudo lá.

**Causa:** Next.js, Yoast, RankMath e vários CMSs emitem um único bloco
`<script type="application/ld+json">` com `{"@context": "https://schema.org", "@graph": [...]}`.
Verificadores que leem apenas `data.get("@type")` na raiz encontram `None`.

**Confirmar:** inspecione o array `@graph` do JSON-LD retornado no HTML cru ou
use `python scripts/auditar.py <url> --geo`.

**Corrigir:** sempre achatar `@graph` e arrays de topo ao validar schemas — e ao
gerar o grafo, manter todas as entidades conectadas por `@id`.
