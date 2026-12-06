# Pool de conexões com Postgres

Objetivo: o app nunca abre conexões sem controle e nunca derruba o `max_connections` do banco.

## 1. Descobrir o tipo de ambiente (decide tudo)

| Ambiente | Regra |
|---|---|
| **Servidor de longa vida** (container, VPS, Coolify, Docker, `next start`) | Um pool por processo, direto no Postgres. Não precisa de PgBouncer. |
| **Serverless / edge** (Vercel, Lambda, Netlify, Workers) | Cada instância abre o próprio pool. Usar pooler externo (PgBouncer, Supavisor, Neon pooler, RDS Proxy, Prisma Accelerate) e pool pequeno por instância (`max` 1 a 3). |
| **Várias réplicas** | Total = réplicas × `max`. Tem de caber em `max_connections` com folga. |

## 2. Checklist de auditoria (rodar nesta ordem)

1. **Onde nasce o cliente.** Buscar `new PrismaClient`, `new Pool`, `new Client`, `drizzle(`, `new DataSource`, `knex(`, `create_engine`. Deve haver UM ponto central. Qualquer outro, em rota ou serviço, é bug.
2. **Singleton real.** Instância guardada em `globalThis` (ou módulo único) **sempre**, inclusive em produção. Guardar só fora de produção deixa duas cópias possíveis se o framework empacotar o arquivo em mais de um bundle. Em dev, sem isso, o hot reload abre um pool novo a cada salvamento.
3. **Teto explícito (`max`).** Nunca confiar no padrão. Padrão do `pg` é 10; Prisma sem adapter usa `num_cpus*2+1`; outros variam. Definir por variável de ambiente, com faixa segura (ex.: 1 a 50).
4. **Idle timeout.** Conexão ociosa deve fechar (`idleTimeoutMillis` 10 a 30 s no `pg`; `idle_timeout` no postgres.js).
5. **Timeout de espera por conexão livre.** `connectionTimeoutMillis` do `pg` vale **0 = espera infinita**: num pico a requisição pendura em silêncio. Definir 5 a 15 s para falhar com erro claro.
6. **Transação esquecida.** `idle_in_transaction_session_timeout` (ex.: 60 s) para transação aberta não segurar conexão e lock para sempre. Manter transações curtas e sem chamada externa dentro.
7. **Erro em conexão ociosa.** O pool precisa ter listener de `error` (o `pg` derruba o processo se emitir sem listener). Adaptadores modernos já ligam um; conferir.
8. **Scripts avulsos.** `pg.Client` solto em script de migração é aceitável se fechar com `end()`; nunca em código de request.
9. **Conta do orçamento.** `réplicas × max + scripts + ferramentas (migrate, studio, BI) < max_connections − folga de superusuário (3 a 10)`.

## 3. Configuração de referência

**Prisma 7 + adapter-pg (servidor de longa vida):**

```ts
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "@/lib/generated/prisma/client";

const g = globalThis as unknown as { prisma?: PrismaClient };

function inteiroEnv(nome: string, padrao: number, min: number, max: number) {
  const n = Number(process.env[nome]);
  return Number.isInteger(n) && n > 0 ? Math.min(max, Math.max(min, n)) : padrao;
}

function criar() {
  const adapter = new PrismaPg({
    connectionString: process.env.DATABASE_URL!,
    max: inteiroEnv("DB_POOL_MAX", 10, 1, 50),
    idleTimeoutMillis: inteiroEnv("DB_POOL_IDLE_MS", 20_000, 1_000, 300_000),
    connectionTimeoutMillis: inteiroEnv("DB_POOL_CONNECT_MS", 10_000, 1_000, 60_000),
    idle_in_transaction_session_timeout: 60_000,
  });
  return new PrismaClient({ adapter });
}

export const prisma = g.prisma ?? criar();
g.prisma = prisma; // sempre, inclusive em produção
```

**Prisma clássico (sem adapter):** `?connection_limit=N&pool_timeout=10` na URL. Em serverless com pooler: `?pgbouncer=true&connection_limit=1`.

**pg puro:** `new Pool({ max, idleTimeoutMillis, connectionTimeoutMillis })` único em módulo, com `pool.on("error", ...)`.

**Drizzle / postgres.js:** `postgres(url, { max, idle_timeout, connect_timeout })`, singleton em `globalThis`.

## 4. Serverless: o que muda

- Migrations e `prisma studio` vão pela URL direta; o app pela URL do pooler. Duas variáveis (`DATABASE_URL` pooler, `DIRECT_URL` direta).
- Pooler em modo transação não aceita `SET` de sessão nem prepared statements longos; isso afeta RLS com `SET LOCAL` fora de transação. Usar `set_config(..., true)` **dentro** da transação.
- `max` por instância 1 a 3; o pooler multiplexa.

## 5. Sintomas e causa provável

| Sintoma | Causa provável |
|---|---|
| `too many connections` / `remaining connection slots are reserved` | Sem teto, pool duplicado (singleton quebrado), réplicas demais, hot reload sem `globalThis`. |
| Requisição pendura sem erro | `connectionTimeoutMillis` 0 com pool cheio. |
| `Timed out fetching a new connection` | Pool pequeno demais para a carga, ou transações longas segurando conexão, ou chamada externa dentro de transação. |
| Conexões crescem e não caem | Sem idle timeout, ou `max` de várias cópias do cliente. |
| Locks eternos | Transação aberta sem timeout (`idle_in_transaction_session_timeout`). |

## 6. Como medir (só leitura)

```sql
SHOW max_connections;
SELECT count(*), state FROM pg_stat_activity WHERE datname = current_database() GROUP BY state;
SELECT usename, application_name, count(*) FROM pg_stat_activity GROUP BY 1,2 ORDER BY 3 DESC;
```

Muitas em `idle in transaction` = transação esquecida. Muitas em `idle` acima de `max × réplicas` = pool duplicado.

## 7. Entrega

Ao terminar, apresentar: (a) o que estava errado, ponto por ponto; (b) exatamente o que mudou; (c) a conta `réplicas × max` contra `max_connections`; (d) variáveis novas no `.env.example`. Não alterar o comportamento padrão sem avisar, e não aplicar nada em produção sem autorização.
