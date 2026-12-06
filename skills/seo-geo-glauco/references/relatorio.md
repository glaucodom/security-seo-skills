# Prioridade, falsos achados, correção e relatório

## Ordem de prioridade (pelo efeito, nunca pela contagem)

1. **Página se anulando** (B10, B12, B13).
2. **Conteúdo privado indexável ou painel exposto** (B3, B11): é risco.
3. **Conteúdo que não existe sem JavaScript** (B1).
4. **Terceiro herdado** (B2).
5. **Link quebrado e redirect em cadeia** (B5).
6. **Title, description e primeira dobra** (A1, A2, B14): clique e contato.
7. **Cabeçalhos, `alt`, dados estruturados, saltos de layout.**
8. **Desempenho** que não esteja anulando a página.

Pouco texto não é defeito técnico: página comercial que não diz nada se resolve
com conteúdo.

## Achados que não são achados

- `alt=""` em ícone decorativo está certo.
- `FAQPage`: o Google deixou de mostrar o resultado enriquecido em 07/05/2026.
  Não é erro ter; não prometa efeito na busca.
- Não recomende `HowTo` (resultado enriquecido aposentado) nem `meta keywords`.
- Palavra-chave no `alt` de toda imagem é excesso, não otimização.
- Link que responde 403 ou 429 ao script pode ser proteção contra robô:
  abra no navegador antes de chamar de quebrado.
- Problema em página `noindex` (login, checkout) não conta.
- A mesma página contada várias vezes por parâmetro de URL.
- "CSP habilitada" pode ser política vazia: leia o valor do cabeçalho.
- Sugestão de DNS ou e-mail para o provedor errado derruba o e-mail da empresa.
- `<h1>` em forma de chamada, quando o title e o texto de apoio nomeiam o serviço.
- Animação ou vídeo de abertura não é distração só por existir.
- Falta de `llms.txt` não prejudica a busca do Google.
- Bloquear robô de **treinamento** é decisão do negócio, não defeito.

## Como corrigir

1. **Prove antes:** teste ou comando que mostra o defeito.
2. **Não altere o layout.** Se a correção mexer na tela, pergunte.
3. **Conteúdo se corrige na fonte** (CMS ou banco), não no template.
4. **Corrija a origem:** defeito em muitas páginas costuma ter uma causa só.
5. **Repita a medição** e cole a saída.
6. Comente no código **por que** ficou assim.

## Modelo de relatório

```markdown
# SEO e GEO: <site> (<data>)

**Teste do Resumo:** "<uma frase>"
**Medido:** <endereço, quantas páginas, local ou publicado>

## Achados, por prioridade
| # | Regra | Página | Evidência | Efeito | Correção proposta |
|---|---|---|---|---|---|

## Propostas de texto (aguardando aprovação)
title, description, h1, subtítulo e ajustes da primeira dobra

## Já está certo
## Não verificado, e por quê
## Antes e depois (após corrigir)
```
