# cattle-vision

Sistema de **contagem e pesagem de gado por vídeo aéreo de drone** (DJI Mini 4 Pro). Este repositório contém a documentação do produto e as POCs que validam as premissas técnicas antes de partir para o desenvolvimento do produto final.

> Objetivo de negócio: substituir contagem manual e pesagem em brete por um pipeline de visão computacional que processa vídeo aéreo, com precisão ≥ 90% para contagem e ±12% para peso.
>
> 📖 **Comece por [`docs/OVERVIEW.md`](docs/OVERVIEW.md)** para entender objetivo, phases e TODOs em aberto. Spec completa em [`docs/PRD.md`](docs/PRD.md).

---

## Estrutura do repositório

```
cattle-vision/
├── docs/
│   ├── OVERVIEW.md       # Visão geral: objetivo, phases, status e TODOs
│   ├── PRD.md            # Product Requirements (3 phases, viabilidade, mercado, regulatório)
│   └── POC_GUIDE.md      # Guia detalhado das 5 POCs (objetivo, métricas, GO/NO-GO)
├── poc/
│   ├── poc1_detection/   # YOLOv8 pré-treinado em vídeo/imagem aérea
│   ├── poc2_tracking/    # ByteTrack para contagem sem dupla contagem
│   └── poc3_finetuning/  # Fine-tuning do YOLOv8 com dataset Roboflow
├── data/
│   ├── videos/           # Vídeos de entrada (gitignored)
│   ├── images/           # Imagens de entrada (gitignored)
│   └── annotations/      # Anotações ground-truth (gitignored)
├── Makefile              # Atalhos de setup e execução das POCs
└── .gitignore
```

POC 4 (peso) e POC 5 (DJI MSDK 5) ainda **não foram implementadas** — dependem de coleta de campo e hardware mobile, respectivamente. Especificações em `docs/POC_GUIDE.md`.

---

## Roadmap das phases (resumo do PRD)

| Phase | Entrega | Status |
|-------|---------|--------|
| **Phase 1 — Contagem** | Pipeline offline: vídeo MP4 → contagem com tracking, CSV, vídeo anotado | Em validação via POCs 1, 2, 3 |
| **Phase 2 — Pesagem** | Estimativa de peso por dimensões dorsais 2D + GSD do drone | Bloqueada por POC 4 (campo) |
| **Phase 3 — App mobile** | App Android/iOS via DJI MSDK 5, inferência em tempo real | Bloqueada por POC 5 |

Sequência recomendada: **POC 1 → POC 2 → GO/NO-GO Phase 1**, com POC 3 em paralelo. POCs 4 e 5 destravam Phase 2 e 3.

---

## Pré-requisitos

- **Python 3.10+**
- **FFmpeg** instalado no sistema (necessário para decodificar H.265 do Mini 4 Pro)
  - macOS: `brew install ffmpeg`
  - Ubuntu: `sudo apt install ffmpeg`
- **GPU recomendada** para POC 3 (treino). POCs 1 e 2 rodam em CPU/MPS/CUDA — auto-detectado pelo Ultralytics.
- **Conta Roboflow** (gratuita) com API key, apenas para POC 3 — `https://app.roboflow.com/settings/api`

Cada POC tem seu próprio `requirements.txt` e venv isolado para evitar conflitos entre versões.

---

## Quickstart

Cada POC tem comandos de Make. Variáveis (`VIDEO`, `IMAGE`, `GT`) são passadas na linha de comando.

### Setup das venvs (rodar uma vez por POC)

```bash
make setup-poc1
make setup-poc2
make setup-poc3
```

### POC 1 — Detecção (YOLOv8 pré-treinado COCO)

Pergunta: YOLOv8 detecta bovinos em vídeo aéreo **sem** fine-tuning?

```bash
# Vídeo
make poc1 VIDEO=data/videos/sample.mp4

# Imagem ou diretório de imagens (chamada direta)
cd poc/poc1_detection
.venv/bin/python detect.py --input ../../data/images/aerial_01.jpg
.venv/bin/python detect.py --input ../../data/images/ --conf 0.40
```

Saídas em `poc/poc1_detection/output/`:
- CSV com detecções por frame (`<video>_detections.csv`)
- Frames anotados (com `--save-frames`)

**Critério GO:** ≥ 70% recall em 3 dos 5 vídeos. Ver `docs/POC_GUIDE.md`.

### POC 2 — Contagem com ByteTrack

Pergunta: ByteTrack elimina dupla contagem em vídeo contínuo?

```bash
# GT = contagem manual real do vídeo (para comparação)
make poc2 VIDEO=data/videos/sample.mp4 GT=14
```

Saída: vídeo anotado com IDs únicos + erro de contagem vs ground truth.

**Critério GO:** erro de contagem ≤ 20% sem fine-tuning.

### POC 3 — Fine-tuning com dataset Roboflow

Pergunta: Fine-tuning eleva mAP para ≥ 0.85?

```bash
# 1. Configurar API key do Roboflow
export ROBOFLOW_API_KEY=your_key_here

# 2. Baixar dataset "aerial-cows" (Roboflow 100)
make poc3-download

# 3. Treinar (auto-detecta GPU/MPS/CPU)
make poc3-train

# 4. Avaliar em uma imagem com contagem conhecida
make poc3-eval IMAGE=data/images/teste.jpeg GT=7
```

Pesos do modelo treinado: `poc/poc3_finetuning/runs/detect/cattle_aerial/weights/best.pt`.

**Critério GO:** mAP@0.5 ≥ 0.85 e precision ≥ 0.90 no split de teste.

---

## Dados de teste

Vídeos e imagens **não são versionados** (`.gitignore`). Para reproduzir as POCs:

1. Baixar 3–5 vídeos aéreos de gado (YouTube, datasets públicos). Buscas úteis: *"drone cattle counting"*, *"aerial view cattle"*, *"drone gado nelore"*.
2. Salvar em `data/videos/` (vídeos) ou `data/images/` (frames isolados).
3. Anotar manualmente a contagem real (ground truth) — necessário para medir recall e erro.

Protocolo de captura para dados próprios (drone DJI Mini 4 Pro): **40–60m de altitude, câmera a 90° (nadir), 4K/30fps, 3–5 m/s, padrão serpentina**. Detalhes na seção 9 do PRD.

---

## Decisão GO/NO-GO

Ao final das POCs, preencher a tabela de consolidação em `docs/POC_GUIDE.md` (seção final). Regras:

- **POC 1 NO-GO** → projeto inviável (mata o sistema todo).
- **POC 2 NO-GO** → contar sem tracking, com perda de precisão.
- **POC 3 NO-GO** → investigar modelos alternativos (YOLOv9, RT-DETR) ou ampliar dataset.
- **POC 4 NO-GO** → Phase 2 (pesagem) cancelada; Phases 1 e 3 seguem.
- **POC 5 NO-GO** → Phase 3 muda para arquitetura cloud-only (sem app embarcado).

---

## Como contribuir

- Cada POC é **isolada** — venv, requirements e output próprios. Não compartilhar dependências entre elas.
- Não commitar vídeos, imagens, anotações ou pesos (`.pt`, `.onnx`, etc.) — já no `.gitignore`.
- Documentar resultados de cada POC em `docs/` (criar `docs/POC<n>_RESULTS.md` quando rodar). Incluir: dataset usado, métricas obtidas, decisão GO/NO-GO e justificativa.
- PRs pequenos por POC. Não mexer em mais de uma POC por commit.

---

## Referências

- [`docs/OVERVIEW.md`](docs/OVERVIEW.md) — visão geral, explicação das 3 phases e TODOs em aberto.
- [`docs/PRD.md`](docs/PRD.md) — produto, viabilidade, regulatório (ANAC), mercado, modelo de negócio.
- [`docs/POC_GUIDE.md`](docs/POC_GUIDE.md) — protocolo detalhado das 5 POCs com critérios de aceite.
- [Ultralytics YOLOv8](https://docs.ultralytics.com)
- [Supervision (ByteTrack)](https://supervision.roboflow.com/latest/trackers/)
- [DJI MSDK 5](https://developer.dji.com/mobile-sdk/) — para POC 5 / Phase 3.
