# Infraestrutura, segredos, dependências, CI e IA

Vale para qualquer stack que vai para servidor próprio (VPS, Docker, Coolify,
nginx) ou que tem repositório no GitHub. Em hospedagem compartilhada sem Docker
só as seções 1, 3 e 6 se aplicam.

## 1. Segredos

```bash
# Arquivo de ambiente versionado (agora ou no passado)
git ls-files | grep -iE '(^|/)\.env' | grep -v example
git log --all --full-history --oneline -- '*.env*' '*.pem' '*.key'
# Varredura do histórico inteiro (instalar gitleaks ou trufflehog)
gitleaks git -v .            # versões antigas: gitleaks detect
trufflehog git file://. --only-verified
# Segredo escrito no código
git grep -nIiE '(api[_-]?key|secret|password|senha|token)\s*[:=]\s*["'\''][^"'\'' ]{8,}'
```

- Segredo que já foi commitado está vazado: **trocar a chave**. Reescrever o
  histórico não resolve, clones e forks guardam a cópia.
- `.gitignore` cobre `.env*` (menos `.env.example`), `*.pem`, `*.key`, dumps.
- Chave em variável que vai para o navegador (`NEXT_PUBLIC_*`, `VITE_*`,
  `REACT_APP_*`) é pública. Conferir também o build pronto:
  `grep -rlE 'sk_live|sk-ant-|postgres://|AKIA' .next/static dist build 2>/dev/null`
- Source map público entrega o código: `productionBrowserSourceMaps` desligado.
- Log de build (GitHub Actions, Coolify) não imprime segredo: nada de `echo`,
  `env` ou `set -x` em passo que tem segredo. Mascaramento não pega o valor em
  base64 ou em pedaços.

## 2. Docker e servidor

```bash
grep -n '^FROM' Dockerfile                       # :latest ou sem tag?
grep -nE '^(ARG|ENV).*(KEY|TOKEN|SECRET|PASS)' Dockerfile
grep -n '^USER' Dockerfile                       # vazio = roda como root
cat .dockerignore                                # tem .env*, .git, node_modules?
docker history --no-trunc IMAGEM | grep -iE 'key|token|secret|pass'
docker ps --format '{{.Names}} {{.Ports}}' | grep 0.0.0.0
docker ps -q | xargs docker inspect -f '{{.Name}} priv={{.HostConfig.Privileged}} caps={{.HostConfig.CapAdd}} {{range .Mounts}}{{.Source}} {{end}}' | grep -E 'priv=true|docker.sock|caps=\[[^]]'
```

- Imagem base com versão fixa (ideal: `@sha256:` + Renovate/Dependabot).
- Segredo **nunca** em `ARG`/`ENV` do Dockerfile: fica gravado na camada.
  Usar variável de runtime ou `RUN --mount=type=secret`.
- `COPY . .` sem `.dockerignore` leva o `.env` para dentro da imagem.
- Estágio final com `USER node` (ou uid não-root).
- **Porta publicada pelo Docker passa por cima do UFW.** Banco e Redis só na
  rede interna; testar a porta de fora da máquina.
- Socket do Docker montado no app = root na máquina. Só o orquestrador pode ter.
- Nada de `privileged`, rede ou PID do host; `cap_drop: [ALL]` quando der.
- Docker, runc e kernel atualizados (fuga de container é falha de versão).

## 3. Proxy, HTTPS e cabeçalhos

- HTTPS forçado (301) e HSTS.
- `server_tokens off` (nginx), `ServerTokens Prod` (Apache), sem `X-Powered-By`.
- Cabeçalhos: `X-Content-Type-Options: nosniff`, CSP com
  `frame-ancestors 'none'`, `Referrer-Policy: strict-origin-when-cross-origin`,
  `Permissions-Policy` mínima. Conferir com `curl -sI https://SITE`.
- Caminhos sensíveis respondendo 403/404 por URL: `/.env`, `/.git/HEAD`,
  `*.sql`, `*.zip`, `*.bak`, `phpinfo.php`, `*.map`.
- Verificação de certificado nunca desligada no código:
  `grep -rnE 'NODE_TLS_REJECT_UNAUTHORIZED|rejectUnauthorized:\s*false|CURLOPT_SSL_VERIFYPEER,\s*(false|0)'`

## 4. CORS

- Sem `origin: '*'` em rota com credencial; lista de origens explícita.
- Origem refletida do header (`Access-Control-Allow-Origin: <o que veio>`)
  com `credentials: true` é o mesmo que `*`.
- Só os métodos necessários.

## 5. Banco

- Role do app sem superusuário e com o mínimo de permissão; role de migration
  separado.
- Porta do banco fora da internet (só rede interna ou túnel).
- Conexão remota com TLS.
- Backup automático **com restauração testada** e cópia fora da máquina.
- Pool com teto e timeouts: [pool-conexoes-postgres.md](pool-conexoes-postgres.md).

## 6. Dependências (npm, composer, pip)

```bash
npm audit --omit=dev --audit-level=high
npm audit signatures
npx lockfile-lint --path package-lock.json --type npm --allowed-hosts npm --validate-https
npm query ':attr(scripts, [postinstall])'      # quem roda script ao instalar
cat .npmrc                                       # escopo interno mapeado?
grep -n 'npm install' Dockerfile .github/workflows/* 2>/dev/null   # deveria ser npm ci
composer audit                                   # PHP
```

- Build com `npm ci` e lockfile revisado no PR (`resolved` fora do registry
  oficial é alerta).
- Pacote interno sem escopo pode ser "sequestrado" por um pacote público de
  mesmo nome (`npm view <nome>`: se responder, o nome já existe lá fora).
- Dependência nova com nome parecido com uma famosa, criada há pouco, sem
  repositório ou com um só mantenedor: desconfiar.
- `ignore-scripts=true` no `.npmrc` quando possível, liberando só o necessário.

## 7. GitHub Actions

```bash
grep -rnE 'pull_request_target|workflow_run' .github/workflows
grep -rnE '\$\{\{ *github\.(event\.|head_ref)' .github/workflows
grep -rnE 'uses: [^@]+@(v?[0-9][^ ]*|main|master)$' .github/workflows
grep -L 'permissions:' .github/workflows/*.yml
grep -rn 'runs-on:.*self-hosted' .github/workflows
```

- `pull_request_target` com checkout do código do PR roda código de estranho
  com seus segredos. Usar `pull_request`.
- Título de PR, nome de branch ou comentário dentro de `run:` vira comando:
  passar por `env:` e usar `"$VAR"`.
- Action fixada por SHA de 40 caracteres, não por tag.
- `permissions: contents: read` no topo; escrita só no job que precisa.
- `persist-credentials: false` no checkout quando há upload de artefato.
- Branch principal protegida (sem force push, com revisão).

## 8. IA com entrada do usuário

- **Injeção indireta:** texto do banco, e-mail, PDF ou página web que chega ao
  modelo é dado, não instrução. Se o modelo tem ferramenta que grava, envia ou
  apaga, essa ação pede confirmação humana.
- Argumento de ferramenta escolhido pelo modelo é entrada hostil: Zod
  `.strict()`, e `empresaId`/usuário vêm da sessão, nunca do modelo.
- Saída do modelo não vira HTML cru, SQL, comando nem URL buscada. Markdown
  renderizado sem imagem externa (imagem com dado na URL vaza informação).
- Busca vetorial / memória filtrada pelo tenant na própria consulta.
- Teto de custo: `max_tokens`, limite de tamanho de entrada e rate limit.
- Prompt e resposta não vão para log com dado pessoal.
- Chave da API de IA só no servidor.
