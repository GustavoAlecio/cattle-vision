# Visão Geral do Projeto — cattle-vision

## O que é

`cattle-vision` é um sistema de **contagem e pesagem de gado por vídeo aéreo de drone**, projetado para o pecuarista brasileiro. O hardware de referência é o **DJI Mini 4 Pro** (4K/60fps, 249g — dispensa cadastro ANAC para uso recreativo).

A entrega final tem três frentes que se complementam:

1. **Contagem automática** de cabeças com rastreamento anti-duplicata.
2. **Estimativa de peso** por animal a partir de dimensões corporais extraídas da vista dorsal.
3. **App mobile integrado ao drone** para operação em campo, sem depender de transferir vídeo para um computador.

## Por que existe

- Contagem manual em fazenda é cara, lenta, sujeita a erro humano e estressa o animal.
- Pesagem em brete reduz ganho de peso (até 1–2 kg por manejo) e exige mão de obra.
- Drones já são adotados no agro (mapeamento, pulverização) — mas **nenhum player brasileiro** entrega contagem/pesagem por visão aérea hoje. Há gap de mercado real.
- Custo marginal por contagem, após o setup, tende a zero: economia de **95–99%** vs contagem manual.

> Detalhamento completo de personas, modelo de negócio, regulatório (ANAC/DECEA) e protocolo de voo: [`PRD.md`](PRD.md).

---

## As três phases

O projeto é organizado em fases incrementais. Cada phase entrega valor isoladamente e depende da anterior estar validada.

### Phase 1 — Detecção e Contagem

**O que é:** pipeline offline que recebe um MP4 do drone e devolve a contagem total de animais, com vídeo anotado e CSV.

**Como funciona:**
- Vídeo é decomposto em frames (sampling configurável).
- **YOLOv8** detecta bovinos frame-a-frame.
- **ByteTrack** atribui ID único a cada animal entre frames, evitando dupla contagem.
- Contagem final = total de IDs únicos rastreados.

**Critério de aceite:**
- Precisão ≥ 90% em dataset de validação (≥ 200 imagens anotadas).
- 1 min de vídeo 1080p processado em < 5 min (batch).
- Exporta CSV (contagem, confiança, timestamp) e vídeo anotado.

**Viabilidade:** Alta (85–90% de confiança). Risco principal é dataset de bovinos brasileiros — Nelore é pouco representado em datasets internacionais.

**Status atual:** em validação via POCs 1, 2 e 3.

---

### Phase 2 — Estimativa de Peso

**O que é:** extensão do pipeline da Phase 1 que estima peso por animal a partir da imagem aérea.

**Como funciona:**
- Segmentação de instância (YOLOv8-seg ou SAM) extrai contorno preciso do animal.
- Mede **comprimento dorsal** e **largura torácica** em pixels.
- Converte pixel → cm via **GSD** (Ground Sampling Distance) calculado a partir de altitude do drone + FOV da câmera (metadados do Mini 4 Pro).
- Modelo de regressão (XGBoost/sklearn) mapeia dimensões → peso, calibrado por raça.

**Critério de aceite:**
- Erro ≤ 12% (MAE) vs balança em dataset de validação.
- Filtro de postura descarta animais deitados/curvados automaticamente.
- Pipeline Phase 1 + Phase 2 roda end-to-end.

**Viabilidade:** Média-alta (65–75% de confiança). Pesquisa acadêmica reporta R² 0.75–0.92, mas precisão de ±12% **não substitui balança comercial** — ferramenta serve gestão interna, não venda por arroba.

**Bloqueador:** requer dataset pareado (drone + balança) com 100–300 animais por raça. Depende de parceria com fazenda.

**Status atual:** bloqueada por POC 4 (campo) e POC 4 ainda não foi implementada.

---

### Phase 3 — App Mobile Integrado ao Drone

**O que é:** app Android/iOS que conecta ao Mini 4 Pro via **DJI MSDK 5**, recebe o stream de vídeo e roda detecção + contagem em tempo real no smartphone.

**Por que mobile e não embarcado no drone:** o Mini 4 Pro **não tem Onboard SDK nem Payload SDK** — não é possível rodar inferência no próprio drone. App padrão (DJI Fly) também não aceita plugins. A única arquitetura viável é app mobile via MSDK 5.

**Como funciona:**
- App conecta ao drone via USB/Wi-Fi e recebe video stream.
- YOLOv8-nano exportado para **CoreML** (iOS) ou **TFLite** (Android) roda em ~25–40fps em chips recentes.
- ByteTrack roda em CPU.
- UI exibe contagem (e peso, se Phase 2 estiver pronta) em overlay no feed.
- 100% offline — fazendas frequentemente não têm 4G.

**Critério de aceite:**
- Detecção em tempo real ≥ 10fps no smartphone.
- Funciona offline.
- Autonomia ≥ 30 min sem throttling térmico crítico.

**Viabilidade:** Alta (80–85% de confiança). Riscos: throttling térmico em sol direto, latência do stream MSDK, divergência de APIs Android vs iOS.

**Bloqueador:** validar acesso ao stream MSDK 5 + performance no device-alvo (POC 5).

**Status atual:** bloqueada por POC 5.

---

## Estratégia de validação — POCs antes de construir

Antes de investir no produto, **5 POCs validam premissas críticas** com custo e tempo mínimos. A decisão de seguir para cada phase depende do GO/NO-GO da POC correspondente.

| POC | Pergunta | Status | Destrava |
|-----|----------|--------|----------|
| **POC 1** — Detecção | YOLOv8 pré-treinado detecta bovinos em vídeo aéreo? | ✅ Implementada | Phase 1 |
| **POC 2** — Tracking | ByteTrack elimina dupla contagem? | ✅ Implementada | Phase 1 |
| **POC 3** — Fine-tuning | Fine-tuning eleva mAP para ≥ 0.85? | ✅ Implementada | Phase 1 (qualidade final) |
| **POC 4** — Peso | Dimensões dorsais 2D correlacionam com peso real? | ⏳ Pendente | Phase 2 |
| **POC 5** — MSDK 5 | App acessa stream do Mini 4 Pro com latência < 300ms? | ⏳ Pendente | Phase 3 |

**Regra de ouro:** POC 1 é a única que pode matar o projeto inteiro. As demais afetam phases específicas. Detalhes de protocolo, métricas e critérios em [`POC_GUIDE.md`](POC_GUIDE.md).

---

## TODOs

### POCs pendentes

- [ ] **POC 1 — rodar e documentar resultados**
  - [ ] Coletar 3–5 vídeos aéreos de gado (YouTube + datasets públicos) e salvar em `data/videos/`.
  - [ ] Anotar manualmente a contagem real de cada vídeo (ground truth).
  - [ ] Rodar `make poc1` em todos os vídeos, salvar CSVs.
  - [ ] Calcular recall vs ground truth e registrar em `docs/POC1_RESULTS.md`.
  - [ ] Decisão GO/NO-GO documentada.

- [ ] **POC 2 — rodar e documentar resultados**
  - [ ] Reaproveitar os vídeos da POC 1.
  - [ ] Rodar `make poc2 VIDEO=... GT=...` em todos.
  - [ ] Medir erro de contagem, ID switches e fragmentação.
  - [ ] Registrar em `docs/POC2_RESULTS.md` + decisão GO/NO-GO.

- [ ] **POC 3 — rodar fine-tuning e comparar com baseline**
  - [ ] Obter API key do Roboflow e baixar dataset `aerial-cows`.
  - [ ] Considerar complementar com 200–500 frames próprios anotados (Roboflow ou CVAT).
  - [ ] Rodar treino em GPU (RTX 3060+ ou cloud).
  - [ ] Comparar mAP, precision, recall vs baseline da POC 1.
  - [ ] Reexecutar POC 2 com modelo fine-tuned para medir ganho na contagem.
  - [ ] Registrar em `docs/POC3_RESULTS.md`.

- [ ] **POC 4 — peso por dimensões aéreas (não implementada)**
  - [ ] Criar `poc/poc4_weight/` com `requirements.txt`, `analyze.py` e `README.md`.
  - [ ] Fechar parceria com fazenda que tenha balança e gado em curral.
  - [ ] Definir protocolo de coleta: 50–100 animais, drone a 50m, câmera 90°, 4K/30fps, placa de referência 1m × 1m no chão.
  - [ ] Implementar extração de dimensões (manual ou via segmentação YOLOv8-seg).
  - [ ] Implementar conversão pixel → cm via GSD.
  - [ ] Treinar regressão (sklearn/XGBoost) e calcular R² + MAE.
  - [ ] Registrar em `docs/POC4_RESULTS.md`.

- [ ] **POC 5 — DJI MSDK 5 stream (não implementada)**
  - [ ] Criar conta no DJI Developer Portal e gerar App Key.
  - [ ] Criar `poc/poc5_msdk/` (projeto Android nativo Kotlin ou Flutter + plugin DJI).
  - [ ] Conectar ao Mini 4 Pro e exibir stream em SurfaceView.
  - [ ] Logar telemetria (altitude, GPS, velocidade) e medir latência.
  - [ ] Capturar 1 frame/segundo como JPEG para validar resolução real.
  - [ ] Registrar em `docs/POC5_RESULTS.md`.

### Phase 1 — Produto

- [ ] Decidir formato de entrega (CLI? API? Web app?) — depende do canal de aquisição.
- [ ] Definir hardware-alvo de produção (GPU local na fazenda vs cloud).
- [ ] Implementar exportação CSV final com contagem, confiança e timestamp.
- [ ] Implementar geração de **heatmap geoespacial** quando o vídeo tem GPS nos metadados.
- [ ] Validação em rebanho real ≥ 200 cabeças com contagem manual pareada.
- [ ] Pipeline de ingest robusto (suporte a H.264 e H.265 do Mini 4 Pro via FFmpeg).

### Phase 2 — Produto

- [ ] Coletar dataset pareado (drone + balança) ≥ 300 animais por raça (Nelore prioritário).
- [ ] Implementar filtro automático de postura (descartar animais deitados/curvados).
- [ ] Treinar modelos de regressão por raça.
- [ ] Validar erro ≤ 12% MAE em dataset de teste hold-out.
- [ ] Integrar saída de peso ao relatório CSV/PDF da Phase 1.

### Phase 3 — Produto

- [ ] Decidir stack: nativo (Kotlin + Swift) ou cross-platform (Flutter + plugin MSDK).
- [ ] Exportar YOLOv8 fine-tuned para CoreML (iOS) e TFLite (Android).
- [ ] Implementar checklist pré-voo com regras ANAC (altitude ≤ 120m, VLOS, SISANT, NOTAM).
- [ ] Modo de voo guiado: configurar altitude, velocidade e padrão serpentina automaticamente.
- [ ] Tela de relatório pós-voo: contagem, peso, exportar CSV/PDF.
- [ ] Testes em campo com bateria + sol direto (avaliar throttling térmico).

### Infra e processo

- [ ] Definir convenção de versionamento dos modelos treinados (DVC? git-lfs? bucket S3?).
- [ ] CI mínima: lint Python (ruff) + smoke test das POCs.
- [ ] Template de `POC<n>_RESULTS.md` em `docs/` para padronizar registro de resultados.
- [ ] Decidir licença do repo (proprietária? MIT? Apache 2.0?).
- [ ] Documentar processo de coleta de vídeo (checklist do operador de drone).

### Regulatório e operação (antes de comercializar)

- [ ] Cadastrar drone no SISANT (uso comercial obrigatório).
- [ ] Contratar seguro RETA (~R$ 300–800/ano).
- [ ] Habilitação mínima do piloto para operação comercial.
- [ ] Validar caso a caso se as fazendas-alvo estão fora de CTR (espaço aéreo controlado).

---

## Onde encontrar mais informação

- [`PRD.md`](PRD.md) — produto completo: viabilidade técnica detalhada por phase, riscos e mitigações, mercado e concorrência, regulatório ANAC/DECEA, protocolo de voo, personas e modelo de negócio.
- [`POC_GUIDE.md`](POC_GUIDE.md) — protocolo de execução das 5 POCs: pergunta, setup, métricas, critérios GO/NO-GO.
- [`../README.md`](../README.md) — quickstart técnico (setup das venvs, comandos de Make, estrutura do repo).
