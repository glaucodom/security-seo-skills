# Desempenho

`node scripts/desempenho.mjs <url>` mede F1 a F5 em celular (375) e computador
(1440), a frio e sem rolar. Os limites de peso e cache são escolha desta skill;
o de LCP (até 2,5 s) é o do Google para "bom".

## F1. O servidor comprime e guarda em cache
Compressão em HTML, CSS, JS, SVG e JSON. Cache longo para imagem, fonte e vídeo.
CSS e JS com cache longo precisam de versão no link (`estilo.css?v=<hash>`),
senão o visitante fica com o arquivo velho. Exemplo para Apache em
[modelos/apache.htaccess](../modelos/apache.htaccess).

```bash
curl -sI -H "Accept-Encoding: gzip" <url>/<arquivo>.css | grep -iE "content-encoding|cache-control"
```

## F2. Fonte em WOFF2, em subconjunto
Só os caracteres usados. Pré-carregue no máximo os dois pesos do primeiro
quadro. `font-display: swap` com fonte de reserva ajustada (`size-adjust`,
`ascent-override`), medida no navegador.

## F3. Imagem
`width` e `height` sempre, com `:where(img[width][height]){height:auto}`.
`lazy` abaixo da dobra e **nunca** no maior elemento visível (LCP).
`fetchpriority="high"` só se o LCP for imagem.

## F4. Vídeo de fundo leve
Sem áudio, H.264, `-movflags +faststart`, com `poster`, perto de 2 MB.

```bash
ffmpeg -i original.mp4 -an -c:v libx264 -crf 30 -movflags +faststart leve.mp4
```

## F5. Medir sem se enganar
LCP e FCP com a página fria e **sem rolar**. Número local não é número de
produção: confira no PageSpeed Insights, que também mostra dados de usuários
reais quando existem (LCP, INP e CLS).
