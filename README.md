# AI Aquarium

> Uma sociedade artificial persistente que transforma comportamentos emergentes em histórias observáveis e Shorts verticais.

![AI Aquarium em execução](docs/aquarium.png)

**Em resumo**

- Dez agentes autônomos decidem com Utility AI explicável em um mundo persistente e determinístico por seed.
- Backend server-authoritative em Python/FastAPI com WebSocket; frontend em React, TypeScript e Phaser.
- Eventos relevantes viram Shorts verticais gerados localmente com FFmpeg, sempre com curadoria manual.
- Qualidade: 233 testes de backend, 54 de frontend, Ruff, mypy strict e ESLint aprovados.

AI Aquarium é uma simulação social 2D executada no navegador. Dez moradores autônomos vivem em uma pequena cidade, cuidam de necessidades, trabalham, administram recursos, criam vínculos, desenvolvem objetivos e podem formar interesses e relacionamentos. Esses acontecimentos não são roteirizados: surgem da interação entre regras determinísticas, estado persistente e passagem do tempo simulado.

O projeto também investiga uma segunda pergunta: **como transformar uma simulação autônoma em conteúdo que uma pessoa consiga acompanhar?** Para isso, o mundo produz eventos estruturados, identifica acontecimentos relevantes, dirige a câmera, comunica visualmente o que está acontecendo, captura a cena real e gera vídeos verticais locais prontos para curadoria e publicação manual.

Estado atual: **Milestone 5D — Pilot Hardening**, concluído. O pipeline local agora expõe liveness/readiness real, timeouts de mídia, orçamento de disco e recovery/quarantine de captures incompletos. Publicação continua manual e supervisionada.

## Por que este projeto existe

Simulações de agentes costumam ser tecnicamente interessantes, mas difíceis de assistir. Um agente tomar uma decisão correta não significa que o público consiga perceber a intenção, o conflito ou a consequência dessa decisão.

O AI Aquarium foi criado para explorar três problemas conectados:

1. **Emergência:** produzir trajetórias diferentes sem escrever histórias prontas ou impor resultados populacionais.
2. **Coerência:** manter um mundo persistente, determinístico e explicável, inclusive após reinicializações.
3. **Apresentação:** selecionar e enquadrar acontecimentos relevantes sem permitir que a camada audiovisual altere a simulação.

A hipótese de produto é que sistemas relativamente simples, quando possuem memória, restrições e consequências compartilhadas, podem produzir histórias curtas interessantes. A câmera e a edição não inventam essas histórias: apenas tornam eventos reais do mundo mais legíveis.

## O que o projeto demonstra

- arquitetura server-authoritative para uma simulação em tempo real;
- Utility AI explicável, com candidatos, considerações e scores normalizados;
- geração determinística a partir de seed e identificadores estáveis;
- persistência e idempotência de ações, pagamentos, despesas e transições sociais;
- separação entre afinidade simétrica, atração direcional e relacionamento formal;
- sistemas observadores incapazes de realimentar o comportamento autoritativo;
- sincronização HTTP/WebSocket entre Python e TypeScript;
- apresentação 2D responsiva com React e Phaser;
- captura do canvas real com `MediaRecorder`;
- pipeline offline de mídia com validação, deduplicação e FFmpeg;
- testes contrafactuais e simulações determinísticas de longo prazo.

## Visão geral da arquitetura

O backend é a única fonte de verdade. O frontend recebe snapshots imutáveis e interpola apenas a apresentação. Scoring, Director, captura e edição são observadores: nenhum deles pode mudar necessidades, decisões, dinheiro, relações ou tempo simulado.

```mermaid
flowchart LR
    A[Simulation Engine] --> B[Utility AI]
    B --> C[Personality, Mood e Goals]
    C --> D[Actions e World Events]
    D --> E[(SQLite)]
    D --> F[Event Scoring e Story Threads]
    A --> G[HTTP e WebSocket]
    F --> G
    G --> H[React e Phaser]
    F --> I[Automatic Director]
    I --> H
    H --> J[Visual Communication]
    H --> K[Authoritative Framing]
    I --> L[Rolling Capture]
    J --> L
    K --> L
    L --> M[WebM + JSON]
    M --> N[Short Factory]
    N --> O[MP4 vertical + metadata]
    O --> P[Curadoria e publicação manual]
```

### Simulação e decisões

O relógio converte segundos reais em minutos simulados. A cada tick, o backend avança necessidades e ações já comprometidas, processa efeitos idempotentes, avalia oportunidades e escolhe novas ações quando um agente está livre.

A Utility AI compara sete ações existentes — dormir, comer, comprar comida, descansar, trabalhar, socializar e vagar. Cada candidato informa disponibilidade, motivos de indisponibilidade e considerações ponderadas. A influência de personalidade, humor e objetivo pessoal é aplicada em camadas separadas e perde força diante de necessidades críticas.

O resultado permanece inspecionável no modo Debug: score base, modificadores e escolha final são expostos sem armazenar um histórico ilimitado de decisões.

### Sociedade emergente

Os moradores possuem necessidades, dinheiro em centavos inteiros, emprego, residência, seis traços de personalidade, humor e objetivos pessoais. Interações sociais usam reservas bilaterais: os dois participantes compartilham a mesma interação e não podem ser comprometidos simultaneamente por outra ação.

O modelo social mantém conceitos diferentes:

- **afinidade:** estado simétrico entre um par, limitado a `-100..100`;
- **amizade ou rivalidade:** vínculo formal simétrico com thresholds e histerese;
- **atração:** estado direcional, portanto `A → B` é diferente de `B → A`;
- **namoro:** relacionamento formal simétrico, exclusivo e separado da atração;
- **memórias:** evidências recentes, tipadas, limitadas e persistentes.

Economia, moradia e vida social competem pelas mesmas horas do mundo, mas não existem classes sociais explícitas, dívida, propriedade, casamento ou carreiras dinâmicas. A intenção é obter pressão suficiente para histórias emergentes sem simular toda a sociedade de uma vez.

### Event Scoring e Story Threads

Todo `WorldEvent` é observado depois de criado. Sua relevância é calculada de forma determinística como:

```text
score = clamp(base + rarity + repetition + magnitude + continuity, 0, 100)
```

Eventos rotineiros recebem scores baixos; mudanças de vínculo, crises, objetivos e transições românticas podem gerar momentos mais relevantes. A repetição é semântica, não baseada apenas no ID, e Story Threads preservam continuidade entre eventos relacionados. Históricos de scores e threads são limitados a 128 itens e persistem apenas o necessário para replay e restart determinísticos.

### Director, câmera e comunicação visual

O Automatic Director consome scores prontos e escolhe entre `IGNORE`, `CARD`, `FOCUS` e `HIGHLIGHT`. Ele possui orçamento de atenção, cooldown, fila limitada, diversidade por recência, continuidade de thread e regras conservadoras de preempção.

Somente `FOCUS` e `HIGHLIGHT` controlam a câmera. Qualquer pan, zoom, seleção ou follow manual cancela imediatamente a direção automática e inicia um cooldown local.

A Visual Communication Layer transforma apenas fatos já existentes em objetos Phaser finitos:

- ícones de ações;
- pensamentos sustentados pelo estado atual;
- snippets sociais positivos, neutros ou negativos;
- mensagens distintas para interesse unilateral, interesse mútuo e namoro.

Esses elementos são desenhados dentro do canvas e, por isso, aparecem naturalmente na captura. Não há diálogo livre, intenção inventada ou texto gerado por LLM.

### Capture e Authoritative Character Framing

Com Capture habilitado no modo Debug, o navegador mantém um rolling buffer limitado do canvas real usando `captureStream()` e um único `MediaRecorder`. Momentos `FOCUS` e `HIGHLIGHT` produzem sessões com pre-roll, post-roll e metadata estruturada. `CARD` não inicia gravação.

Após a câmera do Director estabilizar, o Phaser mede os bounds reais dos participantes e das comunicações visíveis. Uma pequena janela de amostras forma a região focal autoritativa do schema `1.1`. Regiões incompletas, excessivamente largas, incompatíveis com a resolução ou produzidas em telas estreitas solicitam o fallback seguro `FULL_SCENE`.

O raw é armazenado como um par imutável:

```text
captures/raw/clip-<timestamp>-<id>.webm
captures/raw/clip-<timestamp>-<id>.json
```

O vídeo contém somente o canvas Phaser — mundo, personagens, comunicação visual e câmera. Painéis React, controles e HUD técnico não fazem parte da gravação.

### Short Factory

O Short Factory é um processo offline. Ele valida sidecar, container, codec, dimensões, duração, trigger e arquivos antes de chamar FFmpeg. O raw nunca é sobrescrito ou removido.

O resultado usa:

- `1080 × 1920`;
- H.264/libx264 e `yuv420p`;
- 30 FPS;
- aspecto preservado, sem esticar personagens;
- templates factuais em português;
- hook, contexto, reforço do evento e encerramento em safe areas;
- `FOCUS_CROP` quando a geometria 1.1 é segura;
- `FULL_SCENE` com fundo desfocado para raws antigos ou geometria insegura;
- nenhuma faixa de áudio adicionada.

Jobs concluídos são deduplicados por uma identidade derivada do capture e da versão do layout. Falhas ficam registradas e podem ser tentadas novamente. O manifest é limitado, mas a execução atual pressupõe um único processo por diretório.

## Tecnologias

| Área | Tecnologias | Responsabilidade |
|---|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn | API, WebSocket e ciclo de vida da simulação |
| Domínio | Pydantic | snapshots imutáveis, schemas e validação de fronteiras |
| Persistência | SQLAlchemy 2, SQLite | estado do mundo, agentes, relações, eventos e observer state |
| Frontend | React 19, TypeScript strict, Vite | interface, transporte e modos Spectator/Debug |
| Mundo 2D | Phaser 3 | mapa, personagens, câmera e comunicação visual |
| Captura | Canvas Capture Stream, MediaRecorder | rolling buffer e raw WebM no navegador |
| Mídia | FFmpeg, ffprobe, libx264, libass | validação, composição vertical e overlays |
| Qualidade | pytest, Ruff, mypy strict, Node Test Runner, ESLint | testes e análise estática |

## Estrutura do repositório

```text
ai-aquarium/
├── backend/
│   ├── src/ai_aquarium/   # domínio, simulação, API, persistência e mídia
│   ├── scripts/           # CLI do Short Factory
│   └── tests/             # testes unitários, integração e contrafactuais
├── frontend/
│   ├── src/aquarium/      # Phaser, Director, Capture e apresentação
│   └── tests/             # políticas visuais, Director, Capture e framing
├── captures/
│   ├── raw/               # WebM + JSON capturados localmente
│   └── shorts/            # MP4 + JSON + manifest gerados localmente
├── docs/
│   ├── ARCHITECTURE.md    # decisões e limites arquiteturais
│   ├── ROADMAP.md         # milestones e resultados históricos
│   └── CHECKPOINT.md      # estado de continuidade mais recente
└── AGENTS.md              # invariantes de implementação do projeto
```

## Executando localmente

### Requisitos

- Python 3.12+
- Node.js 22.13+
- npm 11+
- FFmpeg e ffprobe com H.264/libx264 e libass, somente para o Short Factory

### Backend

No PowerShell, a partir da raiz:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".\backend[dev]"
python -m uvicorn ai_aquarium.api:app --reload --app-dir backend/src
```

A API fica em `http://127.0.0.1:8000`.

| Endpoint | Uso |
|---|---|
| `GET /api/health` | estado básico do processo |
| `GET /api/readiness` | prontidão real da simulação e do armazenamento |
| `GET /api/storage` | orçamento local de raws, Shorts, SQLite e disco |
| `GET /api/world` | snapshot autoritativo atual |
| `GET /api/events` | eventos recentes |
| `WS /ws` | snapshots em tempo real |
| `POST /api/captures/raw` | ingestão local e limitada de WebM + metadata |

O SQLite padrão é criado em `backend/data/ai_aquarium.db`. Configurações usam o prefixo `AQUARIUM_`; exemplos estão em `backend/.env.example`.

### Frontend

Em outro terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abra `http://127.0.0.1:5173`.

O modo Spectator apresenta o mundo de maneira limpa. O modo Debug mostra decisões, personalidade, humor, objetivos, economia, relações, Director, Capture e framing. A gravação permanece desligada por padrão.

## Gerando e publicando Shorts

### Fluxo atual, local e manual

1. Inicie backend e frontend.
2. Abra o modo Debug e habilite Capture.
3. Deixe a simulação produzir momentos elegíveis.
4. Confirme os pares em `captures/raw/`.
5. Execute o Short Factory.
6. Assista ao MP4 completo e confira hook, crop, comunicação e encerramento.
7. Publique manualmente no TikTok, YouTube Shorts ou Bilibili.

Coloque `ffmpeg` e `ffprobe` no `PATH`, configure `AQUARIUM_FFMPEG_PATH` e `AQUARIUM_FFPROBE_PATH`, ou informe os executáveis pela CLI.

```powershell
python backend/scripts/short_factory.py --all
python backend/scripts/short_factory.py --clip captures/raw/clip-example.webm
python backend/scripts/short_factory.py --all --include-manual --force
```

O Short Factory aplica timeout separado ao ffprobe e ao render. Um job travado fica `FAILED`, preserva o raw e não impede que o batch avance. Captures novas só ficam visíveis ao batch após o par WebM/JSON completo sair de `.pending`.

Os outputs são pares `.mp4`/`.json` em `captures/shorts/`, acompanhados de `manifest.json`. O batch automático admite somente captures `FOCUS` e `HIGHLIGHT`; testes manuais exigem seleção explícita.

Não existem integrações com APIs de plataformas, agendamento ou publicação automática. Essa escolha mantém o primeiro piloto reversível: os vídeos podem ser avaliados e publicados manualmente antes que métricas reais justifiquem automação.

## Testes e qualidade

### Backend

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests
.\.venv\Scripts\python.exe -m ruff check backend/src backend/tests
.\.venv\Scripts\python.exe -m mypy backend/src
```

### Frontend

```powershell
cd frontend
npm test
npm run lint
npm run typecheck
npm run build
```

Na validação do Milestone 5D, os gates completos registram:

- 233 testes backend;
- 54 testes frontend;
- Ruff aprovado;
- mypy strict aprovado;
- ESLint aprovado;
- TypeScript strict aprovado;
- build de produção Vite aprovado.

Além da suíte, o projeto usa cenários contrafactuais, replay, restart e simulações determinísticas de 30 e 100 dias para confirmar que novas camadas de apresentação não alteram a sociedade.

## Determinismo, persistência e idempotência

O tempo de negócio sempre usa minutos simulados. Personalidade, destinos e variações próximas derivam da seed, do ID estável do agente e do contexto simulado; hashes randomizados pelo processo e relógio de parede não participam das decisões.

Chaves persistentes impedem efeitos duplicados em salários, despesas, ações, conversas, vínculos, interesses e relacionamentos. O restart recupera ações e interações ativas, normaliza estados parciais conhecidos e mantém o sequence dos eventos. A camada de apresentação pode usar tempo real para animação, mas não consegue mudar o mundo.

## Decisões de escopo

O projeto adota um modular monolith porque dez agentes e uma cidade pequena não justificam infraestrutura distribuída. Limites explícitos evitam sofisticação sem validação:

- sem LLM ou API externa no loop;
- sem diálogo livre ou fatos narrativos inventados;
- sem microserviços ou fila de mídia;
- sem publicação automática;
- sem áudio, TTS ou música gerados;
- sem visão computacional para descobrir o assunto do vídeo;
- sem feedback de audiência alterando a simulação;
- sem dívida, propriedade, casamento, filhos ou empresas próprias.

Esses itens podem ser avaliados depois de um piloto real. Até lá, o objetivo é preservar a coerência do mundo e medir se suas histórias já são interessantes para pessoas.

## Limitações operacionais atuais

Esta versão foi projetada para desenvolvimento e piloto local supervisionado, não para exposição direta da API ou operação autônoma 24/7.

- a retenção é deliberadamente `WARN_ONLY`: o sistema mede budgets e não apaga mídias automaticamente;
- o endpoint de upload não possui autenticação e deve permanecer em loopback;
- o batch pressupõe um único processo por manifest;
- recovery/quarantine é uma operação explícita e deve rodar com backend/factory parados;
- vídeos não recebem áudio;
- templates são factuais e deliberadamente limitados;
- a publicação é manual;
- cada Short deve passar por inspeção humana antes de ser enviado.

Essas limitações mantêm o sistema honesto e pequeno durante a validação de produto. Elas também definem claramente o trabalho de hardening necessário antes de uma operação contínua.

O guia [Pilot Operations](docs/PILOT_OPERATIONS.md) descreve health/readiness, orçamento de disco, recovery/quarantine, batch, retry, SQLite e desligamento seguro.

## Como apresentar este projeto em um portfólio

O AI Aquarium pode ser descrito como um estudo aplicado de **sistemas multiagente determinísticos, arquitetura orientada a eventos e geração automática de conteúdo**. O ponto central não é apenas a quantidade de features, mas a separação de responsabilidades:

- a simulação produz fatos;
- o scorer atribui relevância;
- o Director decide atenção;
- o Phaser comunica e enquadra;
- o Capture preserva evidência;
- o Short Factory edita sem reescrever a história.

Essa cadeia permite discutir engenharia de domínio, consistência transacional, replay, idempotência, UX de sistemas complexos, processamento de mídia e decisões conscientes de produto. Os resultados de longo prazo e as justificativas de cada milestone estão documentados, permitindo que outra pessoa avalie não apenas o resultado visual, mas o raciocínio usado para construí-lo.

## Documentação técnica

- [Arquitetura](docs/ARCHITECTURE.md)
- [Roadmap e resultados dos milestones](docs/ROADMAP.md)
- [Checkpoint atual](docs/CHECKPOINT.md)
- [Invariantes para continuidade](AGENTS.md)

---

**AI Aquarium não escreve uma história e manda os agentes representá-la. Ele observa uma sociedade pequena, identifica quando algo relevante aconteceu e transforma esse acontecimento em uma cena que pode ser assistida.**
