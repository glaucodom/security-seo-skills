# Falhas que o checklist comum esquece

Destilado da leitura defensiva das skills ofensivas do Claude-Red (SnailSploit,
MIT, versão de 2026-11-17), adaptado para Next.js/TypeScript/Prisma e PHP. Só o
que serve para **achar e corrigir no próprio código**, sem payload.

Cada item: **falha** · como achar · correção. TS = `rg` no projeto Node; PHP =
`grep -rn` no site. Leia depois das varreduras básicas: aqui moram os achados
que passam numa revisão rápida.

## 1. Autorização: as variações do IDOR

- **Rota aninhada** (`/negocios/[id]/anexos/[anexoId]`) valida o pai e busca o
  filho só pelo id dele · `find app -path '*\]/*\[*' -name 'route.ts'` e actions
  com dois ids · `where: { id: filhoId, negocioId, negocio: { empresaId } }`.
- **Chave estrangeira de outro dono** (`responsavelId`, `etapaId`, `produtoId`,
  `connect: { id }`) · `rg 'connect:\s*\{\s*id'`, `rg '\w+Id:\s*(dados|input|body)\.'`
  · conferir que o referenciado é da mesma empresa antes de gravar, ou FK
  composta `(id, empresaId)`. **O RLS da linha nova não valida a linha apontada.**
- **Lote** (`ids[]`) · `rg 'in:\s*(ids|body\.|input\.|dados\.)'`; PHP `IN (` com
  `implode` · escopo no mesmo `where`, exigir `count === ids.length`, teto no array.
- **"Meu recurso" com id na URL** (`/usuarios/[id]/mfa`) · rotas `[usuarioId]`
  que não comparam com a sessão · usar o id da sessão, ignorar o da URL.
- **Lista auxiliar** (autocomplete, sugestão, export, mensagem de erro) com
  query própria sem escopo · reusar o serviço da tela principal.
- **URL pré-assinada** · `rg 'getSignedUrl|createPresigned'`; PHP `readfile(` com
  `$_GET` · buscar a key pelo id **filtrando o tenant**; TTL de até 5 min.
- **Id ofuscado (base64, hash) tratado como proteção** · só defesa extra; a
  query continua filtrando pelo dono.

## 2. Autorização por método, versão e etapa

- **Um método protegido e outro não** no mesmo `route.ts`; PHP com auth só no
  ramo `POST` · checar em cada handler, testar por método.
- **Override de método** · `rg -i 'x-http-method-override|_method'`; PHP
  `$_REQUEST` (mistura GET, POST e COOKIE) · não honrar override; ler da fonte certa.
- **Proteção só no middleware** (matcher por prefixo, maiúscula, barra final,
  `%2F`; CVE-2025-29927 no Next < 15.2.3) · repetir a autorização na action/handler.
- **Rota antiga viva** (`/api/v1` ao lado de `/v2`) · remover ou usar o mesmo serviço.
- **Dois content-types** no mesmo handler (`formData()` e `json()`) com
  validação diferente · um content-type por rota (415 para o resto).
- **Gate só no layout** (aceite de termos, MFA, empresa suspensa, troca de
  senha): POST de Server Action não passa pelo layout · checar o estado na action.
- **Permissão em cache** não invalidada quando o usuário é rebaixado ou
  inativado · invalidar na mutação e checar `ativo` em cada requisição.

## 3. Campos de confiança e mass assignment fino

- **Zod com `.passthrough()`/`z.any()`/`z.record()`** em entrada · `.strict()`.
- **Escrita aninhada** (`contatos: { create: body.contatos }`, `connectOrCreate`,
  `upsert`) · schema estrito nos filhos e `empresaId` da sessão em cada um.
- **Preço, total, desconto, comissão vindos do cliente** · recalcular no servidor.
- **Número fora da faixa** (negativo, zero, fração, `1e309`, NaN) · `rg -P
  'z\.(coerce\.)?number\(\)(?!\.)'`; PHP `(int)$_` · `.int().positive().max(N)`;
  dinheiro em Decimal/centavos.
- **Status ou etapa livres** (rascunho direto para ganho, reabrir venda fechada)
  · tabela de transições + `updateMany({ where: { id, empresaId, status: esperado } })`
  exigindo `count === 1`.
- **Data do cliente usada em regra** (validade, prazo) · hora do servidor/banco.
- **Zod `.url()` aceita `javascript:`** · `refine` com `new URL(x).protocol` em
  `https:`/`http:`.
- **PHP: chaves do POST viram colunas** (`array_keys($_POST)`, `extract($_POST)`)
  · allowlist fixa de colunas.

## 4. Parâmetro duplicado e parser

- **Mesmo campo em duas fontes** (query + body, rota + body): checado numa,
  usado na outra · uma fonte por campo; id do recurso só da rota.
- **Array onde se espera string** (`id[]=`, `?id=1&id=2`) · PHP: `==`/`strcmp`
  com array passam; validar tipo (`is_string`, `filter_input`).
- **Webhook validado sobre um corpo e usado com outro parse** · assinar e
  validar o corpo cru e usar o parse desse mesmo corpo.
- **`X-Forwarded-For` do cliente** como chave de rate limit ou auditoria ·
  `rg -i 'x-forwarded-for|x-real-ip|HTTP_X_FORWARDED_FOR'` · só o valor posto
  pelo seu proxy; sem proxy, `REMOTE_ADDR`.

## 5. Corrida (duas requisições ao mesmo tempo)

O ataque é mandar 20 requisições no mesmo milissegundo. Checar e gravar em
passos separados deixa as 20 passarem na checagem.

- **Ler, checar, gravar** (saldo, limite do plano, cupom, estoque, "um por
  usuário") · `rg -U '(count|findFirst)\(.*\n(.*\n){0,8}.*(create|update)\('`;
  PHP `SELECT` seguido de `UPDATE` com valor calculado · update atômico
  condicional: `updateMany({ where: { id, usos: { lt: max } }, data: { usos: { increment: 1 } } })`
  exigindo `count === 1`; SQL `UPDATE ... WHERE id=? AND usos<?` + linhas afetadas.
- **Unicidade só no código** (`findFirst` antes de `create`) · `UNIQUE` no banco
  e tratar `P2002`/23000.
- **Token de uso único** (convite, reset, OTP, link mágico) · `updateMany({ where:
  { token, usadoEm: null, expiraEm: { gt: agora } }, data: { usadoEm: agora } })`
  e só seguir com `count === 1`.
- **Transação que não trava** (READ COMMITTED é o padrão) · `FOR UPDATE`,
  `Serializable` com retry ou `pg_advisory_xact_lock`; SQLite `BEGIN IMMEDIATE`.
- **Rate limit não atômico** (`get` e depois `set` no Redis) · `INCR` + `EXPIRE`
  numa operação; chave por usuário **e** por IP.
- **Sem idempotência** (duplo clique, retry de webhook, job reenfileirado) · id
  do evento com `UNIQUE`.
- **Troca de e-mail concorrente com envio** · valor novo fica pendente; o token
  de confirmação fica amarrado a ele.

## 6. Lógica de negócio

- **Pular etapa** (venda sem proposta aceita) · a action final relê o estado no banco.
- **Objeto finalizado ainda editável** · `where` com estado editável.
- **Efeito duplo** (estorno 2x, convite que dá assento extra) · trava atômica (§5).
- **Rebaixou o plano/perfil e manteve o recurso** · reler do banco ou derrubar a sessão.
- **Cota contada por usuário quando o plano é por empresa** · contar por tenant, com trava.
- **Unicidade burlada por variação** (maiúscula, `+alias`, espaço, CNPJ com
  máscara) · normalizar antes de gravar **e** de comparar.

## 7. Listas, ordenação e exportação

- **`take` sem teto** · `rg 'take:\s*(Number|parseInt|\+)'`; PHP `LIMIT $_` · `Math.min(x, 100)`.
- **Ordenar ou filtrar por campo que o perfil não vê** (ordenar por valor revela
  a ordem dos valores) · allowlist de campos por permissão.
- **Cursor forjável ou `count` sem escopo** · o mesmo `where` de escopo.
- **Exportação (CSV/PDF) com query própria** · reusar o serviço da lista.
  CSV: neutralizar célula que começa com `= + - @` (injeção de fórmula).
- **Cache sem tenant na chave** (`unstable_cache`, `'use cache'`, Redis,
  `Cache-Control: public` em rota autenticada) · tenant e escopo na chave;
  `private, no-store`.

## 8. JWT e sessão (auth própria ou verificação manual)

- **`decode` no lugar de `verify`** · `rg 'jwt\.decode\(|decodeJwt\('` decidindo acesso.
- **Algoritmo não fixado** (`alg: none`, HS256 com chave pública RSA) · passar
  `algorithms` fixo.
- **`kid`/`jku`/`x5u`/`jwk` do header escolhendo a chave** · `kid` só como índice
  de mapa fixo; URL do JWKS na config.
- **Claims não validadas** (`exp`, `nbf`, `iss`, `aud`, `azp`) · passar as opções;
  no Clerk, `authorizedParties` com os domínios do app.
- **Segredo com fallback** · `rg "SECRET\w*\s*(\|\||\?\?)\s*['\"]"` · falhar no boot se faltar.
- **Token em URL ou `localStorage`** · cookie `__Host-`, HttpOnly, Secure, SameSite.
- **Sem revogação** (logout, troca de senha e inativação não derrubam) ·
  expiração curta + revogação.
- **Autorização em campo que o usuário edita** (Clerk `unsafeMetadata`) · só
  `publicMetadata`/`privateMetadata`, conferidos com o banco.

## 9. OAuth (login social, Google Agenda e afins)

- **`state` ausente, previsível, reutilizável ou não amarrado à sessão** ·
  aleatório, em cookie HttpOnly, uso único, carregando quem iniciou.
- **Vínculo forçado** (conta do atacante ligada à vítima) · o callback confere
  que quem termina é quem iniciou.
- **Sem PKCE** · S256 sempre.
- **`redirect_uri` montado do Host da requisição** · constante por ambiente.
- **Vincular por e-mail sem `email_verified`** · vincular pelo `sub`.
- **Refresh token em texto puro, escopo amplo** · cifrar; escopo mínimo.

## 10. SSRF: os desvios da validação ingênua

- **Valida o texto da URL, não o IP** · resolver o DNS (todos os IPs) e
  **conectar no IP validado** (lookup próprio no undici; `CURLOPT_RESOLVE`).
  Validar e conectar em passos separados abre o DNS rebinding.
- **Bloqueio por regex (`localhost|127.0.0.1`)** · parsear e bloquear por
  faixa (`ipaddr.js`): 0/8, 10/8, 100.64/10, 127/8, 169.254/16, 172.16/12,
  192.168/16, ::1, fc00::/7, fe80::/10, ::ffff:0:0/96. Pega decimal, octal,
  hex, `127.1` e IPv4 dentro de IPv6.
- **Redirect seguido** (fetch segue 20, axios 5, `file_get_contents` segue) ·
  `redirect: "manual"`, revalidar cada `Location`, no máximo 3.
- **Esquema livre** (`file://`, `php://`, `phar://`, `data:`) · só `https:`.
- **Host comparado por substring** (`.includes`, `.startsWith`, `.endsWith` sem
  o ponto) · `hostname === x` ou `endsWith("." + x)`.
- **Numa VPS sem nuvem**, o alvo é a rede do Docker (172.16/12), o painel do
  orquestrador e o banco/Redis em localhost.
- **URL salva e buscada depois** (job, cron) · uma função única
  `buscarUrlSegura()` para toda saída HTTP.
- **Puppeteer** · `setRequestInterception(true)` abortando tudo fora de `data:` e
  da allowlist; `setJavaScriptEnabled(false)` no PDF; nunca
  `--allow-file-access-from-files`; `evaluate(fn, arg)`, nunca string montada.

## 11. Upload além do magic bytes

- **Polyglot** (cabeçalho válido + carga anexada) · reencodar (sharp; GD) e
  gravar só a versão reencodada (tira o EXIF junto).
- **SVG/HTML/XML servido inline** · recusar SVG ou rasterizar; servir com
  `Content-Disposition: attachment`, `nosniff`, CSP `sandbox`. **Subdomínio é
  same-site**: isolar de verdade exige outro domínio registrável.
- **`ContentType` do objeto vindo do cliente** · definir pelo tipo detectado;
  URL pré-assinada assinando tipo e tamanho.
- **Nome original no `Content-Disposition`** · `filename*=UTF-8''` +
  `encodeURIComponent`, sem `"`, CR, LF.
- **ZIP** (DOCX e XLSX também são): Zip Slip e zip bomb · validar destino de
  cada entrada, limitar quantidade e tamanho descompactado.
- **Pixel flood** · `sharp` com `limitInputPixels`; `getimagesize` antes do GD.
- **Arquivo público antes de validar** · quarentena privada, mover depois.
- **PHP: upload executável** · fora do `public_html`; senão `php_flag engine off`
  + `RemoveHandler`; recusar `.phtml .phar .php5 .pht`, `.htaccess`, `.user.ini`
  e nome que começa com ponto.

## 12. XSS fora do óbvio

- **JSON dentro de `<script>`** · escapar `<` como `<`; PHP
  `JSON_HEX_TAG|JSON_HEX_AMP|JSON_HEX_APOS|JSON_HEX_QUOT`.
- **HTML de e-mail com template string** (`` html: `...${lead.nome}` ``) ·
  escapar cada campo; e-mail também é HTML.
- **PHP `htmlspecialchars($x)` sem flags** (antes do 8.1 não escapa `'`) ·
  helper `e()` com `ENT_QUOTES|ENT_SUBSTITUTE, 'UTF-8'`, atributo entre aspas.
- **`postMessage` sem conferir `event.origin`.**
- **Blind XSS em telas internas** (auditoria, superadmin, log mostrando
  user-agent, referer, nome de arquivo) · mesmo escape.
- **CSP frouxa** (`unsafe-inline`/`unsafe-eval` em `script-src`, sem
  `object-src 'none'` e `base-uri 'none'`) · nonce + `strict-dynamic`.

## 13. Redirect, XXE, desserialização, template

- **`new URL(next, base)` como sanitizador**: se `next` for absoluto, a base é
  ignorada · comparar `.origin` com a origem esperada.
- **Allowlist por prefixo** (`startsWith("https://app.dominio")` aceita
  `app.dominio.evil.com`) · origin exato.
- **URL de e-mail/reset montada pelo Host da requisição** · URL base do ambiente.
- **XXE** · PHP: **nunca** `LIBXML_NOENT` (ela *liga* a substituição de
  entidades; o próprio Claude-Red erra isso), nem `LIBXML_DTDLOAD`/`XINCLUDE`;
  recusar `<!DOCTYPE`. Libs de planilha (PhpSpreadsheet, SheetJS, exceljs)
  atualizadas.
- **PHP `unserialize` em dado do cliente** (cookie "lembrar-me", carrinho) ·
  `json_decode`; senão `['allowed_classes' => false]` + HMAC antes.
- **`phar://` em PHP < 8** com `file_exists`/`getimagesize` e caminho do usuário.
- **Node: `node-serialize`, `vm` como sandbox, `js-yaml` < 4** · `JSON.parse` + Zod.
- **Fila/Redis tratados como confiáveis** · validar com Zod no consumidor.
- **Modelo de e-mail/proposta editável compilado numa engine** (Handlebars,
  EJS, Nunjucks, Twig `createTemplate`) · placeholders trocados por `replace`
  com mapa fixo, sem engine; nunca `render(t, req.body)`.

## 14. GraphQL (se existir)

Introspection e sugestões desligadas em produção; autorização e tenant em
**cada** resolver aninhado e no DataLoader; limite de profundidade, custo,
aliases e batching (furam rate limit de login); mutation só por JSON com
`Origin` conferido; WebSocket revalida o token.
