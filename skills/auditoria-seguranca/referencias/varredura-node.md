# Varredura estática — Node, Next.js e TypeScript

Mesmo princípio da varredura PHP: grep gera **a lista de lugares para olhar de
perto**. Cada acerto é suspeito, não culpado. Ajuste os nomes das funções de
autorização (`requirePermissao`, `auth()`, `getUsuarioAtual`) aos do projeto.

Use `rg` (ripgrep) quando houver; os padrões valem igual no `grep -rnE`.

## 1. Autorização em toda porta de entrada

Server Action e Route Handler são **endpoints públicos**: qualquer um faz POST
para eles, com o argumento que quiser. Ocultar o botão não protege nada.

```bash
# Arquivos de Server Action sem nenhuma checagem de autorização
rg -l '"use server"' app lib | xargs rg -L 'requirePermissao|auth\(\)|getUsuarioAtual|currentUser'
# Route Handlers: liste e confira um por um
rg --files -g '**/route.ts' app
# O middleware/proxy deixa /api de fora do matcher?
rg -n 'matcher' middleware.ts proxy.ts
```

- Toda função exportada de arquivo `"use server"` começa checando sessão **e**
  permissão. Inclusive as que nenhuma tela usa mais: continuam chamáveis.
- Argumento da action e campo `hidden` vêm do cliente. `empresaId`, `usuarioId`,
  `perfil`, preço: **nunca** do argumento, sempre da sessão ou do banco.
- Rota de mutação fora de Server Action confere o header `Origin` (CSRF).

## 2. Isolamento entre usuários e empresas (IDOR / BOLA)

```bash
# Busca por id puro: o escopo do dono ficou de fora?
rg -n 'findUnique\(\{\s*where:\s*\{\s*id' lib app
rg -n '(update|delete)\(\{\s*where:\s*\{\s*id' lib app
# Lote: ids vindos do cliente
rg -n 'id:\s*\{\s*in:' lib app
```

- A query carrega o escopo: `where: { id, empresaId, responsavelId }`. Nunca
  buscar por id e conferir o dono depois (a janela entre os dois é o bug, e o
  "depois" costuma ser esquecido num caminho).
- Rota aninhada (`/negocios/[id]/anexos/[anexoId]`) confere o vínculo
  **das duas pontas**: o anexo é daquele negócio **e** o negócio é do usuário.
- Operação em lote filtra cada id pelo escopo, não só o primeiro.
- Id na URL é aleatório (cuid/uuid), nunca sequencial.

## 3. Mass assignment

```bash
rg -n 'data:\s*(body|input|dados|formData|parsed|req\.body)\b' lib app
rg -n 'data:\s*\{\s*\.\.\.(body|input|dados|parsed)' lib app
rg -n 'Object\.fromEntries\(.*formData' lib app
rg -n '\.passthrough\(\)|z\.any\(\)|z\.record\(' lib app
```

- Zod valida, e o objeto de escrita é montado **campo a campo**.
- Escrita aninhada do Prisma (`connect`, `create`, `set` em relação) vinda da
  entrada deixa o cliente religar registros de outro dono.
- Campo "não editável" é bloqueado no servidor, não só desabilitado na tela.

## 4. SQL

```bash
rg -n 'queryRawUnsafe|executeRawUnsafe|Prisma\.raw\(|\.raw\(`' lib app
rg -n 'sql`[^`]*\$\{' lib app     # conferir: é parâmetro ou trecho de SQL?
```

Nome de coluna, tabela ou direção de ordenação vindo da URL sai de **lista fixa**
no código (`ORDENACOES_PERMITIDAS[param] ?? padrao`).

## 5. XSS no React

```bash
rg -n 'dangerouslySetInnerHTML|innerHTML|insertAdjacentHTML|document\.write' app components lib
rg -n 'href=\{' app components | rg -v 'href=\{`/|href=\{"/'
rg -n 'rehype-raw|allowDangerousHtml|marked\(|sanitize:\s*false' app components lib
```

- React escapa texto, **não escapa URL**: `href={link}` com `javascript:` executa.
  Link vindo do usuário passa por `new URL()` e só aceita `http:`/`https:`/`mailto:`/`tel:`.
- Markdown do usuário renderizado sem HTML cru, ou sanitizado com DOMPurify.
- `JSON.stringify` dentro de `<script>` precisa escapar `<` (`<`).

## 6. Redirecionamento aberto

```bash
rg -n 'redirect\(|router\.push\(|location\.(href|assign|replace)' app lib components \
  | rg -i 'next|returnTo|callback|redirect|url|destino'
```

Destino vindo da URL só é aceito se começar com `/` e **não** com `//` nem `/\`.
Melhor ainda: lista de rotas permitidas.

## 7. SSRF e Puppeteer

```bash
rg -n 'fetch\(|axios\.|got\(|undici' lib app | rg -v 'fetch\(["`]https://'
rg -n 'page\.goto\(|setContent\(' lib app
```

- URL externa informada pelo usuário: só `https`, domínio em allowlist, resolver
  o DNS e **recusar IP privado, loopback, link-local (169.254.x, metadados de
  nuvem) e IPv6 local**, sem seguir redirect (`redirect: "manual"`) ou
  revalidando cada salto.
- Puppeteer gerando PDF com HTML que tem dado do usuário: interceptar
  requisições (`setRequestInterception`) e bloquear tudo que não for o próprio
  conteúdo, inclusive `file://` e a rede interna.

## 8. Segredo e dado demais indo para o navegador

```bash
rg -n 'NEXT_PUBLIC_\w*(SECRET|TOKEN|KEY|PASS|PRIVATE)' . -g '!node_modules'
# Módulos que leem segredo sem a trava "server-only"
rg -l --pcre2 'process\.env\.(?!NEXT_PUBLIC_)' lib | xargs rg -L 'server-only'
```

- Módulo que lê segredo importa `"server-only"`: se um componente cliente
  importar por engano, o build quebra em vez de vazar.
- Server Component passando o registro inteiro do banco como prop para
  componente `"use client"`: **tudo vira JSON no HTML**, inclusive o que a tela
  não mostra. Usar `select` só com o necessário.
- Erro do banco devolvido ao cliente (`error.message`) entrega nome de tabela e
  coluna. Mensagem genérica para fora, detalhe só no log.

## 9. Cripto, token e comparação

```bash
rg -n 'Math\.random\(' lib app        # token, código, nome de arquivo?
rg -n '(signature|assinatura|token|secret|hmac)\w*\s*(===|!==|==)' lib app
rg -n "createHash\(['\"](md5|sha1)|aes-\d+-ecb|createCipheriv" lib app
```

- Token, código de convite e nome de arquivo: `crypto.randomUUID()` ou
  `randomBytes`, nunca `Math.random()`.
- Assinatura de webhook comparada com `crypto.timingSafeEqual`, calculada sobre o
  **corpo cru**, com janela de tempo contra replay.
- Senha própria: argon2 ou bcrypt. Cifra: AES-GCM com IV aleatório por mensagem.

## 10. Caminho, comando e objeto

```bash
rg -n 'path\.(join|resolve)\(.*(params|query|body|nome|filename)' lib app
rg -n 'exec\(|execSync\(|spawn\(.*shell:\s*true|eval\(|new Function\(' lib app scripts
rg -n 'new RegExp\(' lib app           # entrada do usuário vira regex? (ReDoS)
rg -n 'merge\(|deepMerge|Object\.assign\(' lib app   # JSON do usuário mesclado? (__proto__)
```

- Caminho montado com entrada: `resolve` e conferir que começa com a pasta base.
- Nada de shell com string montada; `execFile` com array de argumentos.

## 11. Cookie, sessão e limite

```bash
rg -n 'cookies\(\)\.set|setCookie|res\.cookie' lib app
rg -n 'ratelimit|rateLimit|limiteTaxa' lib app
```

- Cookie próprio: `httpOnly`, `secure`, `sameSite: "lax"`.
- Rate limit (contagem no Redis) em login, busca, exportação, importação, envio
  de e-mail e qualquer rota que custe dinheiro (IA, SMS).

## 12. Upload

```bash
rg -n 'formData\(\)|\.arrayBuffer\(\)|multer|PutObjectCommand|upload' lib app
rg -n 'bodySizeLimit' next.config.*
```

Tipo real pelos **magic bytes** (`file-type`), tamanho e quantidade limitados,
nome gerado pelo servidor, fora da pasta pública. SVG e HTML nunca servidos
inline do mesmo domínio do app (`Content-Disposition: attachment` ou domínio
separado de arquivos).

## 13. Cabeçalhos e configuração do Next

```bash
rg -n 'headers\(\)|Content-Security-Policy|poweredByHeader' next.config.*
```

HSTS, CSP com `frame-ancestors 'none'`, `nosniff`, `Referrer-Policy`,
`Permissions-Policy` mínima e `poweredByHeader: false`. Conferir com `curl -I`
no app rodando, não só no arquivo.

## 14. Postgres com RLS (multiempresa)

- O app conecta com um role **sem** `SUPERUSER` e **sem** `BYPASSRLS`; o role
  admin fica só para migration.
- Contexto do tenant gravado com `set_config(..., true)` **dentro** da
  transação; fora dela, vaza para a próxima requisição que pegar a conexão.
- Tabela com dado de tenant e sem policy, ou dona da tabela sem
  `FORCE ROW LEVEL SECURITY`, passa direto.
- Teste automatizado: usuário da empresa A não lê, não altera e não apaga nada
  da empresa B, nem passando o id certo.
- Pool de conexões: ver a skill `pool-conexoes-postgres`.

## 15. Log

```bash
rg -n 'console\.(log|error|warn)\(.*(password|senha|token|secret|authorization|cookie|cpf|cnpj)' -i lib app
```

Nunca logar corpo de requisição, header `Authorization`, cookie ou dado pessoal.
