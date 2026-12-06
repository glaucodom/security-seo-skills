# Regras de entrega (o que a auditoria reprova)

Cada regra traz como conferir. Achado sem a saída colada não vale.

## B1. O conteúdo existe no HTML, sem JavaScript
O Googlebot renderiza JavaScript, mas muitos robôs de IA não. Lista, catálogo,
produto, depoimento e FAQ têm de estar no HTML servido.

```bash
curl -s <url> | grep -c '<marca-do-card-da-lista>'
```
Compare com a quantidade real (banco ou tela). Filtro, busca e ordenação podem
ser JavaScript: eles reorganizam o que já está na página.

## B2. Nenhum terceiro herdado
Site refeito a partir de tema, construtor ou site antigo costuma continuar
puxando script, fonte e ícone da conta do dono anterior.

```bash
curl -s <url> | grep -o 'src="https\?://[^"]*"' | sort -u
```
Cada domínio de fora precisa de um motivo e de um dono conhecido.

## B3. A área administrativa não é conteúdo do site
Protegida por login, com `X-Robots-Tag: noindex, nofollow`, e sem o caminho
escrito no `robots.txt`. Painel antigo desativado devolve 410.

```bash
curl -sI <url>/<painel>/ | grep -i x-robots
```

## B4. Código de edição não é entregue ao visitante
Script de editor, depuração ou administração só carrega para quem está
autenticado.

## B5. Todo link responde 200 no endereço canônico
Inclui PDF e anexo. Link sem `www` em site que canoniza `www` é divergência,
mesmo respondendo. Arquivo em pasta bloqueada é link quebrado.

## B6. Imagem: `alt`, `lazy` e dimensão
`alt` no que comunica, `loading="lazy"` abaixo da dobra, `width` e `height` para
a página não saltar. Ao acrescentar dimensão em layout pronto, garanta
`height: auto` no CSS e compare a tela antes e depois.

## B7. Conteúdo editável nunca entra cru no HTML
Escape no servidor e no navegador. Quem edita é entrada não confiável. É também
um achado de segurança.

## B8. Nenhum texto de espaço reservado
"Título do produto", "Lorem ipsum", "Categoria". Se o script preenche depois, o
elemento nasce vazio.

## B9. Página de listagem declara o que lista
`ItemList` com os itens. Não espere resultado enriquecido: serve para o buscador
entender que há um catálogo.

## B10. Nenhuma página se anulando
Canonical para URL inexistente, `noindex` indevido, bloqueio no `robots.txt`,
duplicidade por parâmetro sem canonical. É a classe mais grave: a página vale
zero.

## B11. Arquivo de bastidor não é servido
Anotações (`.md`), scripts de teste, backups, capturas e dados de outro cliente.
`robots.txt` não impede de abrir, só anuncia o caminho. Bloqueie no servidor ou
não publique.

```bash
curl -s -o /dev/null -w "%{http_code}\n" <url>/README.md     # 403 ou 404
```

## B12. `robots.txt` não bloqueia o que desenha a página
Pasta de JavaScript, CSS, fonte e imagem não entra em `Disallow`: sem eles o
Google renderiza outra página.

```bash
curl -s <url>/robots.txt | grep -iE 'Disallow: /(scripts|js|css|assets|images|fonts)'
```

## B13. Cópia de site ou tema não herda a identidade anterior
`sitemap.xml`, `robots.txt`, `llms.txt`, canonical, `og:*` e JSON-LD saem das
configurações do site novo e são gerados de novo.

```bash
curl -s <url> | grep -o '<link rel="canonical"[^>]*>'
curl -s <url>/llms.txt | head -5
```

## B14. Primeira dobra clara
Vale para a home e para cada página de entrada. O `auditar.py` não mede isso.

1. **Clareza imediata.** Capture a tela sem rolar em 1440 e 375 px. Dá para dizer
   o que é vendido e por que escolher a empresa? O botão de ação aparece? Aponte
   as frases genéricas.
2. **Distrações.** Reprove só o que atrapalha ler ou clicar: carrossel que avança
   sozinho, botão fora da primeira dobra, texto sobre vídeo sem contraste,
   animação que atrasa o texto ou o botão.
3. **Tags.** Mostre `<title>`, description e `<h1>` como estão no HTML servido.

```bash
curl -s <url> | tr '\n' ' ' | grep -oiE '<title>[^<]*</title>|<meta[^>]+name="description"[^>]*>|<h1[^>]*>.*</h1>'
```
4. **Teste do Resumo.** Leia o texto visível como visitante e resuma em uma frase
   o que a empresa vende e qual o diferencial. Reprova se a frase não sai sem
   inventar, ou se serve para qualquer concorrente. A frase abre o relatório.

Quando houver Perfil da Empresa no Google, recomende que a descrição dele siga a
mesma linha.
