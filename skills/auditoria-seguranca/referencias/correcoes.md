# Correções prontas

Código já testado em produção para os defeitos que aparecem em todo site PHP com
painel próprio. Adapte nomes, não a lógica — cada decisão aqui tem um motivo escrito.

**Toda correção nasce com teste.** Sem teste, ela some no próximo ajuste.

## 1. Uma entrada só

Sem `DirectoryIndex` declarado, o Apache serve `index.html` antes de
`index.php`: o clone antigo continua atendendo na raiz e **tudo que o cliente
edita fica invisível no endereço principal**.

```apache
DirectoryIndex index.php index.html
```

E tire os `.html` do caminho: mova para uma pasta bloqueada (`originais/`) e
redirecione os endereços antigos com 301, para não perder quem chega por busca.

**O 301 vai no PHP, não no `.htaccess`.** Uma `RewriteRule` relativa com
`[R=301]` sem `RewriteBase` monta a URL a partir do **caminho de disco** e
publica um endereço com o caminho da máquina dentro. E pôr `RewriteBase` fixa a
pasta, o que quebra quando o site subir para a raiz do domínio.

```php
$equivalentes = ['index.html' => 'index.php', 'produtos.html' => 'produtos.php'];
foreach ($equivalentes as $antigo => $novo) {
    if (str_ends_with($caminho, '/' . $antigo)) {
        header('Location: ' . $base . '/' . $novo, true, 301);
        exit;
    }
}
```

## 2. Trava de força bruta

`usleep(150000)` antes de responder serve para não vazar pelo tempo se o perfil
existe. **Não é trava**: dá 6 tentativas por segundo em cada conexão, e quem
ataca abre várias em paralelo. Com senha fraca, cai em minutos.

Tabela própria, e quatro decisões que importam:

1. **A chave é (IP + perfil).** Só por perfil, qualquer um tranca o painel do
   cliente de fora. Só por IP, quem troca de rede passa.
2. **Trancado recusa até a senha certa** — e sem chegar a conferi-la. Se a
   correta passasse, o atacante saberia que acertou justamente pela resposta
   diferente.
3. **Login certo zera a contagem**, senão o cliente legítimo vai se trancando ao
   longo do dia.
4. **Nunca guarde a senha tentada.** A tabela tem perfil, IP e hora. Só.

```sql
CREATE TABLE IF NOT EXISTS login_tentativas (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  perfil     TEXT NOT NULL,
  ip         TEXT NOT NULL,
  criado_em  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_login_tentativas ON login_tentativas (perfil, ip, criado_em);
```

```php
const LOGIN_MAX_TENTATIVAS = 5;
const LOGIN_JANELA_SEGUNDOS = 900;   // 15 minutos

/** IP de quem pede, sem confiar em cabeçalho que o cliente controla. */
function enderecoDeOrigem(): string
{
    // X-Forwarded-For não entra: sem um proxy confiável na frente, qualquer um
    // manda o cabeçalho que quiser e escapa da trava trocando o valor a cada
    // tentativa.
    return (string) ($_SERVER['REMOTE_ADDR'] ?? 'desconhecido');
}

function tentativasRecentes(PDO $pdo, string $perfil, string $ip): int
{
    $consulta = $pdo->prepare(
        "SELECT COUNT(*) AS total FROM login_tentativas
          WHERE perfil = :perfil AND ip = :ip
            AND criado_em > datetime('now', :janela)"
    );
    $consulta->execute([
        'perfil' => $perfil,
        'ip' => $ip,
        'janela' => '-' . LOGIN_JANELA_SEGUNDOS . ' seconds',
    ]);
    return (int) ($consulta->fetch()['total'] ?? 0);
}

function registrarFalhaDeLogin(PDO $pdo, string $perfil, string $ip): void
{
    $pdo->prepare('INSERT INTO login_tentativas (perfil, ip) VALUES (:perfil, :ip)')
        ->execute(['perfil' => $perfil, 'ip' => $ip]);

    // Limpeza oportunista: sem isto a tabela cresce para sempre num painel que
    // fica anos no ar.
    $pdo->prepare("DELETE FROM login_tentativas WHERE criado_em <= datetime('now', :janela)")
        ->execute(['janela' => '-' . (LOGIN_JANELA_SEGUNDOS * 4) . ' seconds']);
}

/** Está trancado agora? Devolve os segundos que faltam, ou 0. */
function loginBloqueadoPor(PDO $pdo, string $perfil): int
{
    $ip = enderecoDeOrigem();
    if (tentativasRecentes($pdo, $perfil, $ip) < LOGIN_MAX_TENTATIVAS) {
        return 0;
    }
    $consulta = $pdo->prepare(
        'SELECT criado_em FROM login_tentativas
          WHERE perfil = :perfil AND ip = :ip ORDER BY id DESC LIMIT 1'
    );
    $consulta->execute(['perfil' => $perfil, 'ip' => $ip]);
    $linha = $consulta->fetch();
    if (!$linha) {
        return 0;
    }
    return max(0, LOGIN_JANELA_SEGUNDOS - (time() - strtotime((string) $linha['criado_em'] . ' UTC')));
}
```

Ao bloquear, responda **429 com o tempo que falta**, não "usuário ou senha
inválidos" para sempre — sem isso o cliente legítimo fica tentando sem entender.
Dizer que está bloqueado não vaza nada: a resposta é a mesma para perfil que
existe e para perfil que não existe.

**Testes que provam a trava:** trava depois de N falhas · a trava vale para a
senha certa · não contamina o outro perfil · login certo zera · a tabela não tem
coluna de senha.

## 3. Sessão que expira

Sem prazo, a sessão vale enquanto o cookie existir. O cliente abre o editor no
computador da recepção, esquece aberto, e quem sentar depois publica no site
como se fosse ele.

```php
const SESSAO_INATIVIDADE_SEGUNDOS = 7200;   // 2 horas: cobre um dia de trabalho

function sessaoExpirouPorInatividade(): bool
{
    $ultima = $_SESSION['cms_ultima_atividade'] ?? null;
    return $ultima !== null && (time() - (int) $ultima) > SESSAO_INATIVIDADE_SEGUNDOS;
}
```

**Cada requisição válida renova o prazo** (grave `time()` em
`cms_ultima_atividade` dentro da checagem de sessão), senão quem está editando é
derrubado no meio do trabalho.

## 4. `.htaccess` completo

```apache
DirectoryIndex index.php index.html
ErrorDocument 404 /404.php

<IfModule mod_rewrite.c>
  RewriteEngine On
  # Pastas internas nunca servidas por URL. api/ fica de fora de propósito —
  # é o endpoint que o editor chama de verdade.
  RewriteRule ^(tests|docs|lib|includes|db|scripts|originais)(/|$) - [F,L]

  # 404 do próprio site. Relativo à pasta, então funciona em localhost/pasta/
  # e também na raiz do domínio.
  RewriteCond %{REQUEST_FILENAME} !-f
  RewriteCond %{REQUEST_FILENAME} !-d
  RewriteRule ^ 404.php [L]
</IfModule>

Options -Indexes

# Arquivo de configuração (.env, .git) nunca acessível por URL.
<FilesMatch "^\.">
  Require all denied
</FilesMatch>

<IfModule mod_headers.c>
  Header always set X-Content-Type-Options "nosniff"
  # Clickjacking importa mais aqui: o painel roda no próprio site e é
  # autenticado — dentro de um iframe alheio o cliente clica em "Salvar" sem
  # saber.
  Header always set X-Frame-Options "DENY"
  Header always set Referrer-Policy "strict-origin-when-cross-origin"
  Header always set Permissions-Policy "camera=(), microphone=(), geolocation=(), payment=()"
  Header always set Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-src https://www.google.com; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
  Header always unset X-Powered-By
  <If "%{HTTPS} == 'on'">
    Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains"
  </If>
</IfModule>
```

O `ErrorDocument` é só rede de segurança para o caso de o `mod_rewrite` estar
desligado — caminho absoluto resolve a partir da **raiz do domínio**, então em
instalação de subpasta ele entrega a tela crua do Apache. Quem serve o 404 no
dia a dia é a reescrita, que é relativa.

A CSP acima é **ponto de partida**. As origens saem do site rodando, não de
palpite: acrescente só o que o navegador realmente pedir, e confira até zerar as
violações no console. `'unsafe-inline'` em `script-src` costuma ser dívida
conhecida em site clonado (dezenas de scripts embutidos; tirar exige nonce em
cada um) — declare a dívida no relatório. **`'unsafe-eval'` não entra nunca.**

## 5. `X-Powered-By`

O `Header unset` do `.htaccess` roda antes de o PHP acrescentar o dele. Remova
no PHP, no include que toda página carrega:

```php
if (!headers_sent()) {
    header_remove('X-Powered-By');
}
```

## 6. Página 404 própria

`404.php` usando o mesmo cabeçalho e rodapé do site — menu, contatos e redes
vêm do banco e nunca ficam velhos. Um `.html` congelado apontaria para
endereços que já mudaram.

```php
http_response_code(404);
```

E `<meta name="robots" content="noindex, follow">`: sem isso o Google trata a
página de erro como página comum e pode mostrá-la no resultado de busca.

## Conexão PDO

`PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION` e
`PDO::ATTR_EMULATE_PREPARES => false`. Mensagem de erro do banco fica no log do
servidor; o navegador recebe uma mensagem genérica.

