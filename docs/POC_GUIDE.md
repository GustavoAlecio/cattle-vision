# Guia de Execução das POCs

## Visão geral

5 POCs para validar premissas antes de investir em desenvolvimento.
Custo total: R$ 0–2.000 + tempo de campo para POC 4.

```
POC 1 (detecção) → POC 2 (tracking) → GO/NO-GO Phase 1
                                          ↓
                        POC 3 (fine-tuning, paralelo ao dev)
                                          ↓
                        POC 4 (peso) → GO/NO-GO Phase 2
                        POC 5 (MSDK)  → GO/NO-GO Phase 3
```

---

## POC 1 — Detecção de bovinos com YOLO pré-treinado

**Pergunta:** YOLOv8 pré-treinado (COCO) detecta bovinos em vídeo aéreo sem fine-tuning?

**Duração:** 1–2 semanas
**Custo:** Zero

### Setup
```bash
cd poc/poc1_detection
python -m venv .venv && source .venv/bin/activate
pip install ultralytics opencv-python-headless
```

### Dados de teste
Baixar 3–5 vídeos aéreos de gado (YouTube, pesquisas públicas):
- Buscar: "drone cattle counting", "aerial view cattle", "drone gado nelore"
- Salvar em `data/videos/`
- Anotar manualmente a contagem real de cada vídeo (ground truth)

### O que rodar
Script `poc/poc1_detection/detect.py`:
1. Carregar YOLOv8m pré-treinado (COCO — classe 19 = "cow")
2. Processar cada frame do vídeo (1 a cada 10 frames para velocidade)
3. Filtrar detecções com confidence > 0.25
4. Salvar frames anotados com bounding boxes
5. Calcular métricas: total de detecções por frame, recall estimado

### Métricas a coletar
| Métrica | Como medir |
|---------|-----------|
| Detecções por frame | Contar bboxes com classe "cow" e conf > 0.25 |
| Recall estimado | Comparar frames anotados vs contagem manual |
| Falsos positivos | Detecções que não são gado (arbustos, sombras, etc.) |
| FPS de inferência | Tempo por frame no hardware local |

### Critério de sucesso
- **GO:** ≥ 70% dos animais visíveis detectados em pelo menos 3 dos 5 vídeos
- **NO-GO:** < 50% de recall — classe "cow" do COCO não generaliza para vista aérea
- **PARCIAL:** 50–70% — viável com fine-tuning (prosseguir para POC 3 direto)

### Resultado esperado
YOLO provavelmente detecta bovinos em vista aérea baixa (30–50m) com recall moderado.
Em vista alta (>60m) ou Nelore branco sobre pasto claro, recall cai significativamente.
Isso é esperado — o objetivo é validar que o pipeline funciona, não que a precisão já é suficiente.

---

## POC 2 — Contagem com rastreamento (ByteTrack)

**Pergunta:** ByteTrack elimina dupla contagem corretamente em vídeo contínuo?

**Duração:** 1 semana
**Custo:** Zero
**Depende de:** POC 1

### Setup adicional
```bash
pip install supervision
```

### O que rodar
Script `poc/poc2_tracking/track.py`:
1. Reusar detecções da POC 1
2. Aplicar ByteTrack (via `supervision.ByteTrack`) nos frames sequenciais
3. Atribuir tracker_id único a cada animal
4. Contagem final = max(tracker_id)
5. Gerar vídeo anotado com bboxes + IDs

### Métricas a coletar
| Métrica | Como medir |
|---------|-----------|
| Contagem automática | Total de tracker_ids únicos |
| Contagem real | Contagem manual do vídeo |
| Erro de contagem | abs(automática - real) / real * 100 |
| ID switches | Quantas vezes um animal muda de ID (rastreador perde e recria) |
| Fragmentação | Mesmo animal com múltiplos IDs ao longo do vídeo |

### Critério de sucesso
- **GO:** Erro de contagem ≤ 20% (sem fine-tuning) em pelo menos 3 dos 5 vídeos
- **NO-GO:** Erro > 50% — ByteTrack não consegue rastrear com detecções ruidosas
- **PARCIAL:** 20–50% — aceitável, fine-tuning (POC 3) deve resolver

### Notas
- Se o vídeo tem muita movimentação de câmera (drone instável), ByteTrack vai sofrer
- ID switches são esperados — o importante é que a contagem final esteja próxima

---

## POC 3 — Fine-tuning com dataset aéreo

**Pergunta:** Fine-tuning melhora precision/recall significativamente?

**Duração:** 2–4 semanas
**Custo:** 20–40h de anotação (ou USD 200–500 terceirizado)
**Depende de:** POC 1 (para comparação de baseline)

### Dados
- Dataset primário: buscar datasets aéreos de bovinos (OpenCow, Roboflow Universe "cattle aerial")
- Dataset complementar: frames extraídos dos vídeos da POC 1, anotados manualmente
- Volume alvo: 500–1.000 imagens anotadas (YOLO format: classe x_center y_center width height)
- Split: 70% treino, 20% validação, 10% teste

### Anotação
- Ferramenta: Roboflow (gratuito até 10k imagens) ou CVAT (open-source)
- Classe única: "cattle" (não diferenciar raça na POC)
- Incluir animais parcialmente visíveis (oclusão parcial)
- Excluir animais < 15px (muito pequenos para detecção confiável)

### O que rodar
Script `poc/poc3_finetuning/train.py`:
```python
from ultralytics import YOLO
model = YOLO("yolov8m.pt")
results = model.train(
    data="dataset.yaml",
    epochs=100,
    imgsz=1280,
    batch=8,
    augment=True,
    patience=20,
)
```

### Métricas a coletar
| Métrica | Baseline (POC 1) | Alvo pós fine-tuning |
|---------|-------------------|----------------------|
| mAP@0.5 | ? (coletar na POC 1) | ≥ 0.85 |
| Precision | ? | ≥ 0.90 |
| Recall | ? | ≥ 0.85 |
| Contagem com tracker (POC 2 rerun) | ? | Erro ≤ 10% |

### Critério de sucesso
- **GO:** mAP@0.5 ≥ 0.85 E precision ≥ 0.90 no split de teste
- **NO-GO:** mAP < 0.70 mesmo com fine-tuning — dados insuficientes ou problema fundamental
- **AÇÃO:** se NO-GO, investigar se o problema é dataset (mais dados) ou modelo (tentar YOLOv9/RT-DETR)

---

## POC 4 — Estimativa de peso por dimensões aéreas

**Pergunta:** Dimensões dorsais extraídas de imagem aérea correlacionam com peso real?

**Duração:** 2–3 semanas
**Custo:** 1–2 dias de campo + parceria com fazenda
**Depende de:** acesso a fazenda com balança

### Protocolo de coleta
1. Selecionar 50–100 animais em curral (preferencialmente Nelore, que é dominante)
2. Pesar cada animal na balança — registrar peso, raça, sexo, idade estimada
3. Filmar o curral com drone a 50m de altitude, câmera 90° nadir, 4K/30fps
4. Manter altitude fixa durante toda a filmagem
5. Colocar objeto de referência no chão (placa 1m x 1m) para calibração de escala

### Análise
Script `poc/poc4_weight/analyze.py`:
1. Extrair frames com animais visíveis individualmente
2. Medir comprimento dorsal (pixel) e largura torácica (pixel) de cada animal
3. Converter pixel → cm usando GSD calculado (altitude + FOV do Mini 4 Pro)
4. Plotar: comprimento vs peso, largura vs peso, (comprimento × largura) vs peso
5. Calcular R² e MAE para cada regressão

### Métricas a coletar
| Métrica | Alvo |
|---------|------|
| R² (comprimento × largura → peso) | ≥ 0.70 |
| MAE (erro absoluto médio) | ≤ 12% do peso real |
| Outliers | < 10% dos animais com erro > 20% |

### Critério de sucesso
- **GO:** R² ≥ 0.70 E MAE ≤ 12% — estimativa útil para gestão interna
- **NO-GO:** R² < 0.50 — correlação fraca, vista aérea pura insuficiente
- **PARCIAL:** R² 0.50–0.70 — investigar se filtro de postura ou mais features (área do contorno) melhoram

### Notas
- Esta POC pode rodar em paralelo com o desenvolvimento de Phase 1
- Se R² for bom, iniciar coleta de dataset maior (300+ animais) para modelo robusto

---

## POC 5 — Video stream via DJI MSDK 5

**Pergunta:** App protótipo consegue acessar video stream do Mini 4 Pro via MSDK 5?

**Duração:** 1 semana
**Custo:** DJI Mini 4 Pro + smartphone Android compatível
**Depende de:** hardware disponível

### Setup
1. Registrar conta developer no DJI Developer Portal
2. Criar projeto Android com MSDK 5
3. Obter App Key para o Mini 4 Pro

### O que construir
App Android mínimo (`poc/poc5_msdk/`):
1. Conectar ao drone via USB/Wi-Fi
2. Exibir video stream em SurfaceView
3. Logar metadados de telemetria (altitude, GPS, velocidade)
4. Medir latência e resolução do stream
5. Capturar 1 frame por segundo e salvar como JPEG

### Métricas a coletar
| Métrica | Alvo |
|---------|------|
| Resolução do stream | ≥ 720p |
| Latência (captura → exibição) | < 300ms |
| Estabilidade | Stream sem drops por ≥ 5min |
| Acesso a metadados (altitude, GPS) | Sim/Não |
| FPS do stream | ≥ 15fps |

### Critério de sucesso
- **GO:** Stream ≥ 720p, latência < 300ms, metadados acessíveis
- **NO-GO:** MSDK 5 não suporta Mini 4 Pro ou stream instável/inacessível
- **PARCIAL:** Stream funciona mas sem metadados — viável com workaround (ler metadados do arquivo pós-voo)

---

## Decisão GO/NO-GO consolidada

Após as POCs, preencher esta tabela:

| POC | Resultado | Decisão | Impacto |
|-----|-----------|---------|---------|
| POC 1 — Detecção | _pendente_ | _pendente_ | Se NO-GO → projeto inviável |
| POC 2 — Tracking | _pendente_ | _pendente_ | Se NO-GO → contar sem tracking (menos preciso) |
| POC 3 — Fine-tuning | _pendente_ | _pendente_ | Se NO-GO → investigar modelos alternativos |
| POC 4 — Peso | _pendente_ | _pendente_ | Se NO-GO → Phase 2 cancelada, Phase 1 e 3 continuam |
| POC 5 — MSDK | _pendente_ | _pendente_ | Se NO-GO → Phase 3 muda para cloud-only |

**Regra:** POC 1 é a única que mata o projeto inteiro. As demais afetam phases específicas.
