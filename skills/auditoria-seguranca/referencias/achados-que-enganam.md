# Achados que enganam

Cinco defeitos reais que passaram batido numa primeira leitura, todos pela mesma
razão: **nada aparece na tela**. Leia antes de dar qualquer item como OK.

## 1. A raiz servia o clone antigo, não o site

O pior achado que já saiu desta auditoria — e não estava em lista nenhuma.

Sem `DirectoryIndex` declarado, o Apache entrega `index.html` antes de
`index.php`. O site tinha os dois na raiz: o `.php` era o CMS, o `.html` era o
clone congelado do dia da clonagem. Todo mundo que digitava o endereço via o
clone. **O cliente editava pelo painel e nada mudava no endereço principal.**

Não dá para ver conferindo o código, e olhando a tela também não — as duas
páginas são visualmente idênticas. O que provou foi comparar um texto que o
cliente **tinha editado**:

```bash
curl -s "$BASE/"          | grep -o 'href="[^"]*produtos[^"]*"' | sort -u
curl -s "$BASE/index.php" | grep -o 'href="[^"]*produtos[^"]*"' | sort -u
```

Um respondia `produtos.html`, o outro `produtos.php`. Sempre compare **a raiz
com o arquivo PHP explícito**: se divergirem em qualquer coisa, quem atende a
raiz não é quem você pensa.

## 2. A CSP quebrou o site em silêncio

Cabeçalho de segurança é fácil de colar e difícil de acertar. A primeira versão
da CSP bloqueou **o mapa do Google** (iframe) e **o carregador de fontes** — e o
site "continuou funcionando" aos olhos de quem não abriu o inspetor. CSP que
bloqueia não pinta nada de vermelho: o recurso simplesmente não chega.

Levante as origens **do site rodando**, não de palpite: abra as páginas com o
navegador ouvindo `console` e `requestfailed`, e só feche a regra quando o
contador de violações estiver em zero — nas páginas públicas, no painel e na
404.

De quebra, a CSP acha defeito antigo: aqui ela revelou que o carregador pedia a
folha de fontes por **`http://`**, que um site em HTTPS recusaria como conteúdo
misto. A correção foi tirar o carregador e linkar a fonte direto em https —
menos um script de terceiro, uma origem a menos na regra, e zero diferença
visual.

## 3. Atraso fixo parecia proteção de força bruta

`usleep(150000)` no caminho do login **parece** rate limiting numa leitura
rápida, e é o que a maioria dos sites tem. Ele resolve outro problema (não vazar
pelo tempo de resposta se o perfil existe) e não resolve este: 6 tentativas por
segundo por conexão, e quem ataca abre dezenas em paralelo.

O teste que separa os dois casos está em `varredura-http.md`: seis POSTs com
senha errada. Seis `401` significa sem trava, por mais `usleep` que exista.

## 4. `X-Powered-By` sobreviveu ao `.htaccess`

`Header always unset X-Powered-By` estava lá, e o cabeçalho continuava saindo.
O `unset` do `mod_headers` roda **antes** de o PHP acrescentar o dele. Confira
sempre com `curl -I` depois de escrever a regra, e remova pelo PHP
(`header_remove`) no include que toda página carrega.

Moral maior: **regra de `.htaccess` escrita não é regra em vigor.** Toda linha
que você acrescenta precisa de uma resposta HTTP provando o efeito.

## 5. O teste passou por estar errado

Três vezes um teste desta suíte quebrou não por bug de código, e sim por
expectativa cravada no teste — contagem de produtos, extensão de imagem, e o
texto de um botão que **o cliente tinha editado pelo painel**. O último é o mais
traiçoeiro: o teste vermelho estava anunciando que a funcionalidade funcionou.

Teste de site com CMS lê o valor esperado **do banco**, na hora de rodar. Nada
de valor cravado, porque o conteúdo é justamente a parte que muda.

E o inverso também aconteceu: uma asserção de posição passava com `-1206` porque
faltava `Math.abs()`. **Teste que passa não é prova de que o teste presta** —
antes de confiar num teste novo, faça-o falhar de propósito uma vez.
