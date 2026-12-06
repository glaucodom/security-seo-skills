# Varredura estática — o código

Grep por padrão. Ler arquivo por arquivo num site com dezenas de PHP é lento e
erra por cansaço; o grep não cansa. O que interessa é **a lista de lugares para
olhar de perto**, não o resultado do grep em si.

## Injeção de SQL

```bash
# Consulta montando string em vez de usar parâmetro
grep -rn "query(\|exec(" --include="*.php" . | grep -v "prepare"
grep -rn '\$_\(GET\|POST\|REQUEST\|COOKIE\)' --include="*.php" . | grep -i "select\|insert\|update\|delete\|where"

# Interpolação dentro do SQL
grep -rn "SELECT .*\$\|INSERT .*\$\|UPDATE .*\$\|DELETE .*\$" --include="*.php" .
```

Cada acerto é suspeito, não é culpa. O que precisa ser verdade:

- Valor **sempre** por `prepare` + `execute([...])`.
- **Nome de coluna ou tabela nunca vem de entrada**, nem validado. Se o código
  precisa escolher a coluna em tempo de execução, a escolha sai de uma **lista
  fixa no código** (`COLUNAS_PERMITIDAS`), e o que veio do usuário só serve para
  procurar dentro dessa lista. Validar com regex não basta: regex boa hoje vira
  regex furada quando alguém acrescentar um caso amanhã.

## XSS

```bash
# Saída sem escape
grep -rn "echo \$_\|print \$_" --include="*.php" .
grep -rn "echo \$" --include="*.php" . | grep -v "Escape\|htmlspecialchars\|(int)\|intval"

# No JavaScript do painel
grep -rn "innerHTML\|outerHTML\|insertAdjacentHTML\|document.write" --include="*.js" .
grep -rn "eval(\|new Function(" --include="*.js" .
```

Regra: **texto do cliente entra como nó de texto** (`textContent`), nunca como
HTML. Um `innerHTML` sozinho no runtime derruba toda a defesa de XSS armazenado,
porque o conteúdo dele vem do banco — e o banco vem do cliente.

## CSRF e sessão

```bash
grep -rn "csrf\|token" --include="*.php" includes/ lib/ api/ painel/
grep -rn "session_start\|session_regenerate_id\|session_set_cookie_params" --include="*.php" .
grep -rn "hash_equals" --include="*.php" .
```

- Toda rota de escrita confere o token — **com `hash_equals`**, nunca `==`.
- `session_regenerate_id(true)` no login, senão a sessão de antes do login
  continua valendo (fixação de sessão).
- Cookie `HttpOnly`, `SameSite=Lax`, `Secure` quando houver HTTPS.

## Senha

```bash
grep -rn "md5(\|sha1(" --include="*.php" .
grep -rn "password_hash\|password_verify" --include="*.php" .
```

`password_hash` + `password_verify`. Comparar hash com `==` é falha em si.

## Upload

```bash
grep -rn "move_uploaded_file\|\$_FILES" --include="*.php" .
grep -rn "finfo\|mime_content_type\|getimagesize" --include="*.php" .
```

O que precisa estar lá, junto: extensão numa lista branca, **MIME real** por
`finfo` (não o que o navegador mandou), tamanho, megapixels, e **reencode da
imagem** — reencodar mata payload escondido dentro do arquivo. E o nome salvo é
gerado pelo servidor; o nome enviado pelo cliente não encosta no disco.

## Caminho e execução

```bash
grep -rn "include \|require \|file_get_contents(\|fopen(\|unlink(" --include="*.php" . | grep '\$_'
grep -rn "shell_exec(\|passthru(\|popen(\|proc_open(" --include="*.php" .
grep -rn "\.\./" --include="*.php" .
```

Zero acerto com `$_` ao lado de caminho é o alvo. Nenhuma chamada de shell.

## Erro, versão e segredo

```bash
grep -rn "display_errors\|phpinfo(\|var_dump(\|print_r(" --include="*.php" .
grep -rn "senha\|password\|secret\|api_key" --include="*.js" . | grep -v "placeholder\|label\|rotulo"
grep -rn "error_log\|file_put_contents" --include="*.php" . | grep -i "senha\|password\|token"
```

Nenhum segredo no front. Nenhuma senha em log. Nenhum `var_dump` esquecido.

## Terceiros herdados

```bash
grep -rhon "https\?://[a-zA-Z0-9.-]*" --include="*.php" --include="*.html" --include="*.js" . \
  | cut -d: -f2- | sort -u
```

Toda origem externa que sobrar é um lugar onde **outra pessoa executa código no
site do seu cliente**. Em site clonado quase sempre sobra o CDN do dono anterior.
Liste, e decida por origem: hospedar localmente ou remover.

Essa lista também é o rascunho da CSP — mas só o rascunho. A CSP de verdade sai
do site rodando, ver `correcoes.md`.

## Formulários, escrita por GET e permissões

```bash
grep -rn "mail(\|PHPMailer\|addReplyTo\|setFrom" --include="*.php" .
grep -rnE "\$_(GET|REQUEST)\[" --include="*.php" .      # algum grava ou apaga?
find . -type f -perm -o+w -o -type d -perm -o+w           # no servidor
```

- Em e-mail, remova quebras de linha de todo valor do visitante antes de usá-lo
  no cabeçalho. O destinatário vem da configuração, não do formulário.
- Anti-spam: campo armadilha e limite por IP no mínimo.

