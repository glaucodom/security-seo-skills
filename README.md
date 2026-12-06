# security-seo-skills

Security audit and SEO/GEO skills for AI coding agents, written in Brazilian Portuguese.

Skills para agentes de código (Claude Code e compatíveis), escritas em português.

## Skills

| Skill | O que faz |
|---|---|
| [auditoria-seguranca](skills/auditoria-seguranca/SKILL.md) | Revisa o código e o app rodando, gradua os achados, corrige os críticos e altos e fecha com veredito antes de publicar. Cobre Node/Next.js, PHP, HTTP, Docker, CI, dependências e pool do Postgres. |
| [seo-geo-glauco](skills/seo-geo-glauco/SKILL.md) | **SEO e GEO do Glauco**: regras para criar e auditar páginas, visibilidade em respostas de IA, primeira dobra, desempenho, scripts e modelos prontos. |

## O que vem na skill de SEO e GEO

| Parte | Conteúdo |
|---|---|
| [Regras de criação](skills/seo-geo-glauco/references/regras-criacao.md) | A1 a A13: title, description, canonical, cabeçalhos, arquivos de raiz, dados estruturados |
| [Regras de entrega](skills/seo-geo-glauco/references/regras-entrega.md) | B1 a B14: o que reprova uma auditoria, com o comando de conferência |
| [Prioridade e relatório](skills/seo-geo-glauco/references/relatorio.md) | O que corrigir primeiro, falsos achados e modelo de relatório |
| [GEO](skills/seo-geo-glauco/references/geo.md) | Robôs de IA conferidos nas fontes oficiais, conteúdo citável, entidade |
| [Desempenho](skills/seo-geo-glauco/references/desempenho.md) | F1 a F5 |
| [Armadilhas](skills/seo-geo-glauco/references/armadilhas.md) | Defeitos que passam por revisão e por ferramentas |
| [Modelos](skills/seo-geo-glauco/modelos/) | `robots.txt`, `sitemap.xml`, `llms.txt`, `<head>`, JSON-LD e `.htaccess` |
| [Scripts](skills/seo-geo-glauco/scripts/) | `auditar.py` (SEO e GEO) e `desempenho.mjs` |

Requisitos: Python 3 para `auditar.py`; Node, `puppeteer` e Chrome para
`desempenho.mjs`.

## Instalação

No Claude Code:

```text
/plugin marketplace add glaucodom/security-seo-skills
/plugin install auditoria-seguranca@security-seo-skills
/plugin install seo-geo-glauco@security-seo-skills
```

Ou copie a pasta da skill desejada para `~/.claude/skills/`.

## Como usar

Peça em linguagem normal: "faça a auditoria de segurança", "está seguro para
produção?", "revise antes do deploy", "audite o SEO deste site".

## Avisos

- Use somente em sistemas seus ou que você tenha autorização para testar.
- A skill pode alterar código ao corrigir achados. Trabalhe com o projeto
  versionado e revise o diff.
- Um veredito "aprovado" vale para o que foi verificado. Não garante ausência
  de falhas.

## Créditos

Parte da referência `falhas-que-checklist-esquece.md` foi destilada, em leitura
defensiva, das skills do Claude-Red (SnailSploit, licença MIT).

O guia de GEO (`references/geo.md`) foi baseado em
[geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude), de Zubair
Trabzada (licença MIT, aviso em [AVISOS.md](skills/seo-geo-glauco/AVISOS.md)).

## Contribuições

O repositório é mantido por um autor só. Use, copie e adapte à vontade, nos
termos da licença.

## Licença

[MIT](LICENSE)
