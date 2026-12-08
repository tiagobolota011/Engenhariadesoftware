# Ferramentas de IA de apoio à programação

| Ferramenta | Usada por | Finalidade |
| --- | --- | --- |
| Claude Code (Anthropic) | João Estêvão | Gerar a estrutura da base executável (SCRUM-68): projeto Django e apps por módulo, endpoint de saúde, worker, frontend React, testes, pipeline de CI, docker-compose e este README. |
| Claude Code (Anthropic) | João Estêvão | Apoiar a implementação do fluxo principal (SCRUM-85): API de sessão, pedidos, votos, discussão, avaliação e priorização; ecrãs React WF-01 a WF-05; testes automáticos. |
| Claude Code (Anthropic) | Santiago Guerrero | Ligar a sugestão de prioridade ao Claude (SCRUM-33): cliente da API com alternativa pela regra do score, aceitação da ordem proposta, testes com a IA simulada. |
| Claude Code (Anthropic) | Santiago Guerrero | User Stories e rastreabilidade (SCRUM-93): modelos, geração do rascunho com o Claude e formulário de reserva, aprovação pelo PO, ecrãs WF-07 e WF-08, testes. |
| Claude Code (Anthropic) | Santiago Guerrero | Roadmap (SCRUM-89): releases, milestones, planeamento de pedidos, dependências com deteção de bloqueios e ciclos, timeline WF-09, dados de demonstração e testes. |
| Claude Code (Anthropic) | Santiago Guerrero | Camada visual da interface: paleta e cores por estado do pedido, ícones no menu, selos "Claude" nas funções de IA, tabelas, painéis e timeline com cantos e sombras. A disposição dos ecrãs continua a dos wireframes (WF-01 a WF-09). |
| Claude Code (Anthropic) | Simão | Backlog e sprints (SCRUM-91): equipas, sprints, itens do backlog e tarefas, regras de estado (Review antes de Done, revisor diferente) e passagem automática do pedido a In progress e Released, ecrã WF-06, dados de demonstração e testes. |
| Claude Code (Anthropic) | João Estêvão | Dashboard de métricas (SCRUM-95): leitura do código para descobrir que as datas das mudanças de estado já estavam no histórico de versões, cálculo das métricas (estados, categorias, aprovados/rejeitados, entregas por semana, lead e cycle time, carga por equipa, progresso das releases) sem modelos novos, ecrã `/dashboard` com barras em CSS, testes de cálculos e permissões, e capturas em `docs/evidencia/sprint5`. O plano foi mostrado e aprovado antes de escrever código. |
| Claude Code (Anthropic) | João Estêvão | Implantação com Docker (SCRUM-96): teste de raiz com `docker compose down -v` e `up --build`, `seed_demo` dentro do contentor, `check --deploy` com variáveis de produção e definições de HTTPS por variáveis de ambiente (sem mudar o ambiente de desenvolvimento), passos testados no README. |

## IA dentro da aplicação

Além de apoiar a programação, a aplicação usa o Claude (API da Anthropic, modelo `claude-haiku-5-5`) na sugestão de prioridade do Product Owner e no rascunho de User Stories (`backend/apps/requirements/services.py`). A chamada está em `backend/apps/core/ai.py`: pede uma resposta em JSON validada por um esquema e, se não houver chave ou a resposta não servir, devolve nada e a aplicação usa a regra do score. O texto dos pedidos vem de clientes, por isso o prompt diz ao modelo para o tratar como dados e não como instruções.

## Como foi usada

- O trabalho seguiu um plano escrito e aprovado antes de qualquer código (`docs/superpowers/plans/2026-11-09-scrum-68-base-executavel.md`), alinhado com a arquitetura da SCRUM-61.
- Cada comportamento foi primeiro descrito num teste que falhava e só depois implementado.
- A verificação foi feita com comandos reais: testes contra um PostgreSQL 16 local, lint, build e screenshots do frontend ligado à API (`docs/evidencia/`).

## Revisão humana

- Nenhum código gerado entra em `main` sem um pull request revisto e aprovado por outro membro da equipa.
- O autor do PR confirma que correu localmente os testes, e o CI tem de estar verde.
- As decisões em que a IA se afastou do plano estão listadas na descrição do PR, para o revisor as validar.
