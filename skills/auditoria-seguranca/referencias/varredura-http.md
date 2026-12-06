# Varredura por HTTP — o site rodando

O código diz uma coisa; o servidor entrega outra. Metade dos achados desta
auditoria só aparece pedindo a URL. Rode com o site no ar (local ou publicado,
ex.: `http://localhost/<pasta>/`) e **cole a saída** no
relatório — resposta HTTP é a evidência mais barata que existe.

## Arquivos e pastas sensíveis

Todos devem responder **403** (ou 404). Qualquer 200 é achado.

```bash
BASE=http://localhost/<nome-da-pasta>
for p in .env .git/config .htaccess db/site.db db/site.db-wal db/site.db-shm \
         db/seed-defaults.json tests/ lib/ includes/ docs/ scripts/ originais/ \
         composer.json package.json; do
  printf '%-28s %s\n' "$p" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/$p")"
done
```

**`-wal` e `-shm` entram na lista.** Bloquear só o `.db` deixa o conteúdo
recente do banco baixável pelo arquivo de journal — o erro clássico com SQLite.

## Backup esquecido

```bash
for p in backup.zip site.zip banco.sql dump.sql index.php.bak index.php~ .DS_Store; do
  printf '%-20s %s\n' "$p" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/$p")"
done
```

## Listagem de pasta

Peça uma pasta sem `index`. Se vier a lista dos arquivos, `Options -Indexes`
está faltando:

```bash
curl -s "$BASE/assets/uploads/" | head -20
```

## Cabeçalhos

```bash
curl -sI "$BASE/" | grep -i "x-content-type\|x-frame\|referrer\|permissions\|content-security\|strict-transport\|x-powered-by\|server"
```

Os cinco presentes; **`X-Powered-By` ausente**. `Server:` reduzido é
configuração do provedor (`ServerTokens Prod`) — vira ressalva, não correção.

## A área autenticada

```bash
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' "$BASE/painel/"
curl -s -o /dev/null -w '%{http_code}\n' "$BASE/admin/"             # painel anterior, sem sessão
curl -s -o /dev/null -w '%{http_code}\n' "$BASE/api/salvar.php"      # sem sessão
```

Nos exemplos a área administrativa é `painel/`; troque pelo caminho do seu projeto. Painel sem sessão redireciona para
o login; rota de escrita sem sessão nem token recusa. Se a API responder 200 sem
sessão, é 🔴. E `admin/` — o caminho do painel anterior, e o primeiro que qualquer
scanner tenta — devolve **410** se já existiu ali, ou 404 se nunca existiu; nunca
o painel, nunca listagem de pasta.

## Trava de força bruta

Seis tentativas com senha errada. A sequência esperada termina em 429:

```bash
for i in 1 2 3 4 5 6; do
  curl -s -o /dev/null -w '%{http_code} ' -X POST "$BASE/painel/login.php" \
    -d "perfil=admin&senha=errada$i"
done; echo
```

`401 401 401 401 429 429` é o certo. Seis `401` seguidos significam **sem
trava** — e atraso fixo (`usleep`) não muda esse resultado, porque não muda nada
mesmo.

Depois do teste, **limpe a tabela de tentativas**, senão você tranca a si mesmo.

## Todo arquivo que a página pede

Auditoria costuma olhar só o que **não** deveria responder. Olhe também o que
**deveria**: imagem, ícone, CSS e fonte. Já subiu site com a pasta de ícones
faltando e todo mundo deu por bom, porque a home abria e o layout estava certo.

```bash
php scripts/conferir-publicacao.php "$BASE"
```

Duas falhas diferentes, e a segunda engana: **404** é arquivo que não subiu;
**200 com o tipo errado** (`text/plain` num `.svg`) é servidor sem `AddType` — o
arquivo está lá, responde certo, e o navegador se recusa a desenhar.

## CSP de verdade

Curl mostra que o cabeçalho existe. Só o navegador mostra se ele **quebrou o
site**. Abra cada página com o navegador ouvindo `console` e `requestfailed` e
conte as violações — o alvo é **zero**, nas páginas públicas, no painel e na 404.

CSP que bloqueia não muda nada na tela. Por isso este passo não é opcional: sem
ele você entrega um mapa quebrado e descobre pelo cliente.

## 404 e a raiz

```bash
curl -s -o /dev/null -w '%{http_code}\n' "$BASE/pagina-que-nao-existe"
curl -s "$BASE/" | grep -o 'href="[^"]*\.html"' | sort -u | head
```

O 404 deve ser **do site** (com menu e rodapé) e trazer `noindex`. E se a raiz
mostrar links `.html` num site que virou `.php`, quem está atendendo é o clone
antigo — ver `achados-que-enganam.md`.
