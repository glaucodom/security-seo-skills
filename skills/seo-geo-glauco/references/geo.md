# GEO: aparecer nas respostas de IA

Conferido nas fontes oficiais em 05/12/2026. Isso muda rápido: confira o link
antes de decidir algo caro.

## O que é certo e o que é hipótese

**Documentado:**
- Para aparecer no AI Overviews e no AI Mode, a página precisa estar indexada e
  apta a mostrar trecho na busca. O Google declara que não é preciso criar
  arquivos legíveis por máquina, arquivos de texto para IA, marcação ou
  Markdown para aparecer
  ([guia oficial](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)).
- Cada empresa tem robôs separados para treinar, para buscar e para atender um
  pedido do usuário.

**Heurística (boa prática, sem garantia):** tamanho de bloco citável, notas de
0 a 100, `llms.txt`, preferências de cada assistente.

GEO não substitui SEO: página bloqueada ou vazia sem JavaScript não aparece.

## Robôs de IA no `robots.txt`

| Robô | Empresa | Para que serve | Bloquear custa |
|---|---|---|---|
| `OAI-SearchBot` | OpenAI | busca | sair das respostas de busca do ChatGPT |
| `ChatGPT-User` | OpenAI | pedido do usuário | o `robots.txt` pode não se aplicar |
| `GPTBot` | OpenAI | treinamento | nada na busca |
| `Claude-SearchBot` | Anthropic | busca | menos presença nos resultados do Claude |
| `Claude-User` | Anthropic | pedido do usuário | o Claude não abre a página quando pedem |
| `ClaudeBot` | Anthropic | treinamento | nada na busca |
| `PerplexityBot` | Perplexity | busca (não treina modelo) | sair dos resultados do Perplexity |
| `Perplexity-User` | Perplexity | pedido do usuário | em geral ignora o `robots.txt` |
| `Google-Extended` | Google | controle de uso: treino do Gemini e apoio fora da Busca | nada na Busca nem no ranking |
| `Applebot-Extended` | Apple | controle de uso: treino | nada na busca |
| `CCBot` | Common Crawl | base aberta, usada em treinos | nada na busca |

Fontes: [OpenAI](https://developers.openai.com/api/docs/bots),
[Anthropic](https://support.claude.com/en/articles/8896518),
[Perplexity](https://docs.perplexity.ai/guides/bots),
[Google](https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers),
[Apple](https://support.apple.com/en-us/119829).

**Recomendação:** libere busca e pedido do usuário. Treinamento é decisão do
dono do site: pergunte.

**AI Overviews e AI Mode** não se controlam por `Google-Extended`. Os controles
são o ajuste de recursos generativos no Search Console, `nosnippet`,
`max-snippet`, `data-nosnippet` e `noindex`.

**Bloco nomeado ignora o `*`:** repita os `Disallow` em cada bloco e nunca liste
caminho secreto.

### Cloudflare
Pode acrescentar um bloco `# BEGIN Cloudflare Managed content` que não existe no
seu arquivo. Confira o que está no ar:

```bash
curl -s https://exemplo.com.br/robots.txt | head -n 30
```

### Content-Signal
Proposta da Cloudflare para declarar preferência de uso. Sinais: `search`,
`ai-input` e `ai-train`, com `yes` ou `no`. É um pedido, não um bloqueio, e há
quem ignore ([fonte](https://blog.cloudflare.com/content-signals-policy/)).

```text
User-agent: *
Content-Signal: search=yes, ai-train=no
Allow: /
```

## Conteúdo que pode ser citado (heurística)

- Abra a seção com a resposta, em 40 a 60 palavras.
- Nomeie o sujeito: o parágrafo precisa fazer sentido recortado.
- Parágrafos curtos; passo a passo em lista; comparação em tabela.
- Título em forma de pergunta quando é assim que as pessoas perguntam.
- Número com unidade, data e fonte nomeada. Nunca invente dado.
- Experiência própria: caso real, resultado medido, limite do que você faz.

## Quem é a empresa (entidade)

- Mesmo nome, endereço e telefone no site, no Perfil da Empresa no Google e nos
  perfis sociais.
- JSON-LD no HTML do servidor com `Organization` ou `LocalBusiness` e `sameAs`
  para os perfis reais ([modelo](../modelos/jsonld-negocio-local.html)).
- Autor identificado e datas de publicação e atualização nos artigos.
- Página "Sobre" que diz quem faz, onde e desde quando.
- Menções em lugares independentes (imprensa, diretórios do setor, vídeos).

## `llms.txt` (opcional)

Resumo em Markdown na raiz, com URLs absolutas
([modelo](../modelos/llms.txt)). Serve para ferramentas que o leem. Não substitui
conteúdo e não é requisito do Google.

## Como acompanhar

Faça as mesmas perguntas de um cliente em cada assistente, registre data,
pergunta, se a marca apareceu e qual link foi citado. Repita todo mês. Confira
também o tráfego vindo desses serviços na sua ferramenta de análise e os
registros do servidor para ver quais robôs passaram.
