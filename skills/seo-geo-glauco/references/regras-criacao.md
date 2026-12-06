# Regras de criação (valem ao escrever a página)

Os números são alvos de trabalho, não limites publicados pelo Google.

## A1. Title com 45 a 50 caracteres
Um por página, sem repetir. O corte no resultado é por largura em pixels:
maiúsculas cortam antes. Se o template acrescenta a marca, desconte o sufixo e
não repita a marca no texto. Não comece com "Início", "Home" ou "Bem-vindo".

## A2. Description acionável, 120 a 160 caracteres
Uma por página, escrita como chamada, não como a primeira frase copiada. O
Google pode trocar por um trecho da página.

## A3. Canonical único e auto-referenciado
URL absoluta, no endereço canônico que o site usa de verdade (se é `www`, tudo
é `www`).

## A4. Um `<h1>` por página, sem pular nível
`h2` não pula para `h4`. Texto decorativo que não abre seção é `<p>` com a mesma
classe visual.

## A5. Endereço (slug) limpo
Minúsculas, sem acento, palavras separadas por hífen, até 60 caracteres.
Normalize com NFD **antes** de remover caracteres, senão a vogal acentuada some.
Não troque slug publicado sem redirect 301.

## A6. `lang`, `charset` e viewport em toda página

## A7. Open Graph e Twitter completos
Imagem 1200×630, URL absoluta, respondendo 200.

## A8. Arquivos de raiz
`robots.txt`, `sitemap.xml` e, como complemento, `llms.txt` e `humans.txt`.
O sitemap lista só URLs canônicas que respondem 200
([modelo](../modelos/sitemap.xml)).

## A9. `robots.txt`: bloco nomeado repete os bloqueios
Robô que encontra um bloco com o próprio nome ignora o bloco `*` inteiro. Cada
bloco nomeado repete todos os `Disallow`. Nunca escreva caminho secreto no
arquivo: ele é público.

## A10. `llms.txt` descreve o negócio e aponta as páginas
Inclui o que a empresa **não** faz. É opcional: o Google declara que não precisa
dele para aparecer nos resultados (ver [geo.md](geo.md)).

## A11. Dados estruturados coerentes com o que a página mostra
Negócio com atendimento local: `LocalBusiness` (ou subtipo) com endereço,
telefone, `geo`, `areaServed` e `sameAs`. Listagem: `ItemList`. Artigo:
`Article` com autor e datas. Não declare nada que o visitante não veja.

## A12. Página 404 própria
No layout do site, com status 404 e `noindex`.

## A13. A primeira dobra diz o que o negócio vende
Sem rolar, em computador e celular, o visitante lê o que é vendido, para quem e
por que escolher esta empresa, e vê o botão de ação. O serviço aparece no `<h1>`
ou, quando o `<h1>` é uma chamada, no `<title>` **e** no texto logo abaixo.
Frase que serviria para qualquer empresa não ocupa o lugar do serviço.
Conferência na regra B14.

## Texto da página

- Imagem que comunica tem `alt` descritivo; decorativa tem `alt=""`.
- Link interno com texto que descreve o destino.
- Cada seção abre respondendo à pergunta que o título promete.
- Compare três ou mais itens em tabela.
- Evite travessão e frases de enchimento: o texto fica com cara de gerado.
- Nada de palavra-chave forçada.
