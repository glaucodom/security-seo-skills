# Exposição excessiva de dados (OWASP API3:2023)

O servidor devolve o objeto inteiro do banco e deixa o front escolher o que mostrar. O que não
aparece na tela continua visível para quem abre a resposta no navegador.

**Obrigatória em toda auditoria**, mesmo sem ninguém pedir. Vale para qualquer linguagem.

## 1. Mapear consultas genéricas

Procure o registro completo, sem lista explícita de colunas:

| Stack | O que procurar |
|---|---|
| Prisma | `findMany`, `findFirst`, `findUnique` sem `select`/`omit`; `include` sem `select`; `create`/`update`/`upsert` que devolve a linha |
| SQL | `SELECT *`, `SELECT t.*`, `RETURNING *` |
| Supabase | `.select()` ou `.select('*')` |
| PHP | `fetch`/`fetchAll` de `SELECT *` seguido de `json_encode($row)` |
| Outros ORMs | `findAll()`, `get()`, `.all()`, serializador com `__all__`, `to_json`/`toArray()` do model |

## 2. Conferir o que sai para o cliente

Veja cada saída, não só as rotas de API:

- `return` e `res.json()` de rotas e controllers;
- Server Actions e funções RPC (o navegador chama direto, com qualquer argumento);
- props de componente de servidor para componente de cliente (vão no payload da página);
- HTML com dados embutidos (`<script>` com JSON, atributos `data-*`);
- rotas públicas sem login (links com token, formulários, webhooks, health);
- exportações, e-mails e mensagens de erro.

Alerte quando a entidade do banco sai sem DTO, serializador ou mapeamento campo a campo, e quando
puder vazar: senha, hash, token, segredo, `refresh_token`, chave cifrada, CPF, CNPJ de quem não
precisa, MFA/OTP, marca interna de permissão, contato pessoal ou valor sem permissão, dado de outra
empresa ou de outro usuário.

## 3. Relatório de risco

Para cada achado: arquivo, linha, rota ou ação, grau (use a tabela de graus da skill), **quais
campos** saem sem uso na tela, **quem** consegue ver (anônimo, usuário comum, perfil restrito, outra
empresa) e a evidência do caminho até o cliente. O que não deu para provar vai como "provável".

## 4. Plano de correção, sem alterar nada

Para cada achado, proponha seleção explícita na consulta e, ou, uma saída com lista de campos
permitidos (DTO ou whitelist), para uma coluna nova no banco não vazar sozinha.

**Esta verificação espera a aprovação do dono antes de corrigir**, inclusive crítico e alto: mudar o
que o sistema devolve pode quebrar telas. Apresente o plano e pergunte. É a exceção à regra 2 da skill.

## O que engana

- Consulta ampla que **não sai do servidor** não é vazamento. Registre à parte, sem grau.
- `select` na consulta principal e `include` completo numa relação: o vazamento está na relação.
- Campo escondido por CSS ou condição no cliente: já foi enviado.
- Tipo TypeScript estreito não filtra nada em execução: o objeto vai com todas as colunas.
- RLS impede ver outra empresa, mas não impede ver coluna demais da própria.
