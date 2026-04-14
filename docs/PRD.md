# PRD: Sistema de Contagem e Pesagem de Gado por Vídeo Aéreo de Drone

## Drone de referência
**DJI Mini 4 Pro** — câmera 4K/60fps, sensor 1/1.3" CMOS 48MP, gimbal 3 eixos, autonomia ~34min, peso 249g (dispensa registro ANAC), GPS + GLONASS + Galileo, alcance 20km, preço ~R$ 7.000.

---

## 1. Problema

- Pecuária brasileira gerencia rebanhos de centenas a milhares de cabeças em propriedades extensas
- **Contagem manual** é ineficiente, cara e sujeita a erro humano — exige peões, tempo e gera estresse no animal
- **Pesagem convencional** requer manejo físico (brete + balança), estressando o animal e reduzindo ganho de peso
- Produtores perdem visibilidade sobre o rebanho: não sabem quantas cabeças têm em cada pasto nem a evolução de peso sem manejar
- Drones já são adotados no agro BR para mapeamento, pulverização e inspeção — mas não para contagem/pesagem de gado

---

## 2. Solução proposta

Sistema que recebe vídeo aéreo gravado por DJI Mini 4 Pro e entrega:
1. **Contagem automática** de cabeças de gado com rastreamento anti-duplicata
2. **Estimativa de peso** por animal a partir de dimensões corporais extraídas da vista dorsal
3. **App mobile** integrado ao drone para operação em campo (captura → processamento → resultado)

---

## 3. Phase 1 — Detecção e Contagem de Gado

### Objetivo
Pipeline offline que recebe vídeo MP4 do drone e retorna contagem total de animais com precisão ≥ 90%.

### Como funciona
- Vídeo é decomposto em frames (sampling configurável para performance)
- Modelo de detecção de objetos (YOLOv8) identifica bovinos frame-a-frame
- Rastreador multi-objeto (ByteTrack) atribui ID único a cada animal entre frames, eliminando dupla contagem
- Contagem final = total de IDs únicos rastreados ao longo do vídeo

### Entrada
- Vídeo MP4 (H.264 ou H.265) do DJI Mini 4 Pro, até 4K/60fps
- Altitude de voo: 30–80m (cobertura vs resolução)
- Rebanhos de 10 a 2.000 cabeças por vídeo
- Raças alvo: Nelore, Angus, Girolando (alta variedade morfológica)

### Saída
- Contagem total de animais
- Confiança da contagem (% de frames com detecções estáveis)
- Vídeo anotado com bounding boxes e IDs
- Relatório CSV (contagem, confiança, timestamp, duração)
- Heatmap geoespacial (se vídeo tem metadados GPS)

### Viabilidade técnica — FAVORÁVEL
- Modelos YOLO treinados para contagem aérea de gado existem em pesquisa (OpenCow, AgriCV datasets) — não é território inexplorado
- ByteTrack resolve rastreamento multi-objeto sem reidentificação complexa — leve e eficaz para vista top-down
- Hardware: GPU consumer (RTX 3060+) suficiente para batch offline; cloud (AWS/GCP) para escala
- Precisão reportada em papers: 85–95% mAP para detecção aérea de bovinos em condições controladas

### Riscos e mitigações
| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Falta de dataset de bovinos brasileiros (Nelore pouco representado em datasets internacionais) | Precisão abaixo do alvo | Coleta e anotação própria (500–2.000 frames mín.) + data augmentation + transfer learning de datasets existentes |
| Oclusão severa em rebanhos densos | Subcontagem | ByteTrack com IoU threshold baixo (0.3), aceitar degradação documentada, recomendar voo em horário de dispersão |
| Variação de altitude muda tamanho aparente | Detecções inconsistentes | Resize para resolução fixa no ingest + augmentation de escala no treino |
| H.265 do Mini 4 Pro requer FFmpeg | Falha na decodificação | FFmpeg como dependência obrigatória, instruções claras |

### Critérios de aceite
- [ ] Pipeline recebe MP4 e retorna contagem de animais
- [ ] Precisão ≥ 90% em dataset de validação (≥ 200 imagens anotadas)
- [ ] Rastreamento elimina duplicatas entre frames
- [ ] Exportação CSV com contagem, confiança e timestamp
- [ ] Vídeo anotado com bounding boxes exportável
- [ ] 1min de vídeo 1080p processado em < 5min (batch offline)

### Custo estimado
| Item | Valor |
|------|-------|
| Anotação de 1.000 imagens (terceirizado) | USD 500–1.500 |
| Anotação de 1.000 imagens (interno) | 40–80h de trabalho |
| Infraestrutura cloud por vídeo | USD 0.02–0.10 |
| Modelo base YOLOv8 | Open-source (gratuito) |

---

## 4. Phase 2 — Estimativa de Peso por Visão Aérea

### Objetivo
Adicionar ao pipeline a capacidade de estimar o peso de cada animal detectado a partir de dimensões corporais extraídas da imagem aérea.

### Como funciona
- A partir da detecção (Phase 1), extrair dimensões 2D do animal: comprimento dorsal e largura torácica em pixels
- Converter pixels → centímetros usando altitude do drone (metadados EXIF/GPS) + parâmetros conhecidos da câmera (FOV, resolução) como referência de escala
- Modelo de regressão (ML) mapeia dimensões corporais → peso estimado, calibrado por raça
- Correlação comprimento/largura dorsal → peso é documentada em pesquisa acadêmica com precisão de ±5–12% vs balança

### Entrada (adicional à Phase 1)
- Altitude precisa do drone no momento da captura (metadados do DJI Mini 4 Pro)
- Parâmetros intrínsecos da câmera (FOV 82.1°, sensor 1/1.3", focal length 6.72mm)
- Referência de calibração por raça (tabela peso × dimensão coletada em campo)

### Saída (adicional à Phase 1)
- Peso estimado por animal (kg) com intervalo de confiança
- Peso médio do rebanho e peso total estimado
- Distribuição de peso (histograma) para análise de uniformidade
- Relatório comparativo entre sessões (evolução de peso ao longo do tempo)

### Viabilidade técnica — VIÁVEL COM RESSALVAS

**O que funciona:**
- Pesquisa acadêmica demonstra correlação forte entre dimensões dorsais 2D e peso vivo em bovinos (R² = 0.75–0.92 em condições controladas)
- Segmentação de instância (YOLOv8-seg ou SAM) permite extrair contorno preciso do animal para medir comprimento e largura
- Altitude do drone + FOV da câmera permitem calcular GSD (Ground Sampling Distance) = conversão pixel → cm
- DJI Mini 4 Pro registra altitude, GPS e parâmetros de câmera nos metadados do vídeo — dados necessários estão disponíveis

**O que é difícil:**
- Postura do animal afeta dimensões medidas — animal deitado, curvado ou em movimento gera erro
- Raças diferentes têm proporções corporais distintas — modelo precisa ser calibrado por raça ou ser robusto o suficiente
- Precisão de ±5–12% pode não ser suficiente para transações comerciais (compra/venda por arroba), mas é útil para gestão interna
- Vista aérea pura (90° top-down) perde informação de altura do animal — limita precisão vs métodos laterais

### Riscos e mitigações
| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Postura do animal gera medidas inconsistentes | Erro de ±15–20% em animais deitados | Filtrar detecções por postura (só estimar peso de animais em pé/andando), usar múltiplos frames do mesmo animal |
| Calibração por raça exige dados de campo | Modelo genérico com erro alto | Parceria com fazenda para coleta pareada (drone + balança) de 100–300 animais por raça |
| Altitude imprecisa do barômetro do drone (±1–3m) | Erro no GSD e na conversão pixel→cm | Usar GPS RTK se disponível, ou calibrar com objeto de tamanho conhecido no chão |
| Precisão insuficiente para transação comercial | Produto limitado a gestão interna | Posicionar como ferramenta de monitoramento, não de certificação de peso |

### Dados necessários para treinamento
- **Dataset pareado:** imagens aéreas de bovinos + peso real medido em balança no mesmo dia
- **Volume mínimo:** 100–300 animais por raça para regressão confiável
- **Coleta:** requer parceria com fazenda — filmar rebanho com drone e pesar na sequência
- **Estimativa de custo:** 2–5 dias de campo + logística

### Critérios de aceite
- [ ] Segmentação de instância extrai contorno do animal com IoU ≥ 0.8
- [ ] Conversão pixel → cm com erro < 5% (validado com objeto de referência)
- [ ] Estimativa de peso com erro ≤ 12% (MAE) vs balança em dataset de validação
- [ ] Relatório inclui peso por animal, peso médio, total e distribuição
- [ ] Filtro de postura descarta animais deitados/curvados automaticamente
- [ ] Pipeline Phase 1 + Phase 2 roda end-to-end sem intervenção manual

### Custo estimado (adicional)
| Item | Valor |
|------|-------|
| Coleta de dados pareados (drone + balança) | 2–5 dias de campo |
| Treinamento modelo de regressão | Baixo (sklearn/XGBoost, sem GPU pesada) |
| Segmentação de instância (YOLOv8-seg) | Mesmo custo de treinamento da Phase 1 |

---

## 5. Phase 3 — Integração com DJI Mini 4 Pro

### Objetivo
Levar o pipeline para uso direto em campo, integrado ao drone, sem necessidade de transferir vídeo para computador.

### Opções de arquitetura

#### Opção A — App Mobile via DJI MSDK 5 (RECOMENDADA)
- App Android/iOS que conecta ao drone via DJI Mobile SDK 5
- Recebe stream de vídeo em tempo real do drone
- Processa localmente no smartphone/tablet OU envia para cloud
- Exibe contagem e estimativas de peso em tempo real ou quase-real

**Viabilidade: ALTA**
- DJI Mini 4 Pro é compatível com MSDK 5 (confirmado na documentação DJI)
- MSDK 5 permite acesso ao stream de vídeo, metadados de voo, controle de câmera
- Smartphones modernos (Snapdragon 8 Gen 2+, Apple A16+) rodam YOLOv8-nano em tempo real (~30fps)
- Alternativa: relay para cloud via 4G/5G se smartphone não tem GPU suficiente

#### Opção B — Cloud Relay via Wi-Fi/4G
- Drone grava normalmente, app no celular faz upload para cloud ao final do voo
- Processamento em cloud (GPU), resultado retorna ao app
- Mais simples de implementar, mas requer conectividade no campo

**Viabilidade: MÉDIA**
- Fazendas rurais frequentemente têm conectividade limitada (sem 4G)
- Upload de vídeo 4K de 10min = ~3–5GB, inviável em conexão lenta
- Solução: processar em resolução reduzida ou processar offline e sincronizar depois

#### Opção C — Plugin para DJI Fly / DJI Pilot 2
- DJI Fly (app padrão do Mini 4 Pro) **não suporta plugins de terceiros**
- DJI Pilot 2 é restrito à linha Enterprise
- **Inviável para Mini 4 Pro**

#### Opção D — Processamento Embarcado no Drone
- DJI Mini 4 Pro **não tem Onboard SDK nem Payload SDK**
- Não é possível acoplar hardware externo (Jetson, etc.) — drone consumer, 249g
- **Inviável para Mini 4 Pro**

### Arquitetura recomendada: App Mobile (Opção A)

```
DJI Mini 4 Pro
    │ (MSDK 5 - video stream)
    ▼
┌──────────────────────────┐
│  App Mobile (Android/iOS) │
│  ┌────────┐ ┌──────────┐ │
│  │ MSDK 5 │→│ YOLOv8   │ │
│  │ stream │ │ nano/s   │ │
│  └────────┘ └────┬─────┘ │
│              ┌───▼─────┐  │
│              │ByteTrack│  │
│              └───┬─────┘  │
│              ┌───▼─────┐  │
│              │ UI/UX   │  │
│              │contagem │  │
│              │  peso   │  │
│              └─────────┘  │
└──────────────────────────┘
```

### Viabilidade técnica da Opção A

**O que funciona:**
- MSDK 5 para Mini 4 Pro: acesso a video feed, telemetria (altitude, GPS, velocidade), controle de câmera
- YOLOv8-nano exportado para CoreML (iOS) ou TFLite (Android): ~25–40fps em chips recentes
- ByteTrack é CPU-only e leve — roda em qualquer smartphone moderno
- Frameworks: Flutter + DJI MSDK plugin (Android/iOS), ou nativo Kotlin/Swift

**O que é difícil:**
- Latência do stream MSDK: ~100–200ms de delay, aceitável para contagem mas afeta UX
- Bateria do smartphone: inferência contínua consome ~30–40% de bateria/hora
- Desenvolvimento cross-platform: DJI MSDK 5 tem APIs diferentes entre Android e iOS
- Calor: smartphone em sol direto + inferência contínua pode causar throttling térmico

### Riscos e mitigações
| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Conectividade no campo (se cloud relay) | App inoperante | Processar 100% local no smartphone, cloud apenas para sync posterior |
| Throttling térmico do smartphone | Queda de FPS, crash | Modelo YOLOv8-nano (mais leve), processar 1 a cada 3 frames, shade para dispositivo |
| DJI MSDK 5 limitações de acesso ao stream | Resolução ou FPS reduzidos | Validar early — prototipar acesso ao stream antes de investir em UI |
| Curva de aprendizado DJI MSDK | Atraso no desenvolvimento | Começar com POC mínima (stream + detecção) antes de app completo |

### Critérios de aceite
- [ ] App conecta ao DJI Mini 4 Pro via MSDK 5 e recebe video stream
- [ ] Detecção e contagem rodam em tempo real no smartphone (≥ 10fps)
- [ ] Contagem exibida em overlay no video feed
- [ ] Estimativa de peso por animal visível na UI
- [ ] Relatório exportável (CSV/PDF) gerado ao final do voo
- [ ] App funciona 100% offline (sem dependência de internet)
- [ ] Autonomia de uso ≥ 30min sem superaquecimento crítico

### Custo estimado (adicional)
| Item | Valor |
|------|-------|
| Licença DJI MSDK 5 | Gratuita (registro developer) |
| Desenvolvimento app mobile | 2–4 meses (1 dev mobile sênior) |
| Conversão modelo YOLOv8 → CoreML/TFLite | 1–2 semanas |
| Dispositivo de teste (tablet Android) | R$ 1.500–3.000 |

---

## 6. Resumo de viabilidade

| Phase | Viabilidade | Confiança | Gargalo principal |
|-------|------------|-----------|-------------------|
| **Phase 1: Contagem** | ✅ Alta | 85–90% | Dataset de bovinos brasileiros (coleta + anotação) |
| **Phase 2: Pesagem** | ⚠️ Média-Alta | 65–75% | Coleta de dados pareados (drone + balança) e precisão ±12% pode não servir para venda |
| **Phase 3: App no drone** | ✅ Alta | 80–85% | Validação do MSDK 5 stream + performance no smartphone |

### Conclusão geral
O sistema é **tecnicamente viável** nas 3 phases. A contagem (Phase 1) é a mais madura e pode ser entregue com esforço moderado. A pesagem (Phase 2) funciona como ferramenta de gestão interna mas não substitui balança para transação comercial. A integração com o Mini 4 Pro (Phase 3) é viável via app mobile — o caminho embarcado no drone está descartado para esta categoria de hardware.

### Recomendação de sequência
1. **Phase 1 primeiro** — valida a base (detecção + contagem), menor risco, resultado útil isoladamente
2. **Phase 2 em paralelo com coleta de dados** — iniciar parceria com fazenda para dados pareados enquanto Phase 1 amadurece
3. **Phase 3 após validação de Phase 1** — só investir em app mobile depois de confirmar precisão aceitável

---

## 7. Concorrência e mercado

| Player | O que faz | Diferença |
|--------|-----------|-----------|
| Ceres Imaging, Agremo (EUA) | Contagem de plantas | Não faz gado |
| Moocall, Connecterra (EU) | Sensores de animal (collar/ear tag) | Não usa visão aérea |
| CattleEye (UK) | CV para gado — câmeras fixas em corredores | Não usa drone, requer infraestrutura física |
| OneCup AI (EUA) | CV para gado — câmeras fixas | Mesmo — câmera fixa, não drone |
| **Nenhum player BR** | — | **Gap de mercado real no Brasil** |

### Diferencial competitivo
- Sem infraestrutura física — funciona em qualquer pasto com um drone de R$ 7.000
- Não estressa o animal — sem manejo, sem brete, sem balança
- Escalável — um drone cobre centenas de hectares por voo
- Custo marginal baixo — após setup inicial, custo por contagem/pesagem tende a zero

---

## 8. Regulatório e conformidade (ANAC / DECEA)

### Classificação do DJI Mini 4 Pro
- Peso 249g → **Classe 1** pela regulamentação ANAC (ICA 100-40)
- **Dispensa cadastro na ANAC** e habilitação do piloto para operação recreativa
- Para operação **comercial/profissional** (caso deste sistema): exige cadastro no SISANT e piloto com habilitação mínima

### Regras de operação aplicáveis
| Regra | Detalhe | Impacto no sistema |
|-------|---------|-------------------|
| VLOS obrigatório (Visual Line of Sight) | Piloto deve manter contato visual com o drone | Limita raio efetivo a ~500m do operador — pastos muito grandes exigem múltiplos voos |
| Altitude máxima 120m (400ft) AGL | Teto legal para drones classe 1 | Compatível com a spec (30–80m recomendado) |
| Proibido sobre aglomerações | Não se aplica — área rural | Sem impacto |
| Registro no SISANT | Obrigatório para uso comercial | Processo simples e gratuito via sisant.decea.mil.br |
| NOTAM / SARPAS | Operações em espaço aéreo controlado exigem autorização | Maioria das fazendas está fora de CTR — verificar caso a caso |
| Seguro RETA | Obrigatório para operação comercial | Custo ~R$ 300–800/ano |

### Operação BVLOS (Beyond Visual Line of Sight)
- BVLOS **não é permitido** para classe 1 no Brasil sem autorização especial
- Voos autônomos com waypoints pré-programados se enquadram como BVLOS se o drone sair do campo visual
- **Impacto:** pastos > 50ha podem exigir múltiplos voos com reposicionamento do operador
- **Mitigação:** planejar rotas de varredura dentro do raio VLOS (~500m) e combinar segmentos no pipeline

### Recomendação
Incluir no app (Phase 3) um checklist pré-voo com validação de regras ANAC/DECEA e verificação de espaço aéreo via API SARPAS.

---

## 9. Protocolo de voo para captura de dados

O sistema depende da qualidade do vídeo capturado. Sem protocolo padronizado, a precisão cai drasticamente.

### Parâmetros recomendados
| Parâmetro | Valor | Justificativa |
|-----------|-------|---------------|
| Altitude | 40–60m AGL | Equilíbrio entre cobertura (FOV) e resolução do animal (~30–50px de largura dorsal em 4K a 50m) |
| Ângulo da câmera | 90° (nadir / apontando direto para baixo) | Vista dorsal pura — melhor para detecção e estimativa de dimensões |
| Velocidade de voo | 3–5 m/s (10–18 km/h) | Rápido demais gera motion blur; lento demais desperdiça bateria |
| Resolução de gravação | 4K/30fps | 4K garante resolução; 30fps suficiente para tracking (60fps desnecessário) |
| Padrão de varredura | Serpentina (lawnmower pattern) com 20–30% de overlap lateral | Garante cobertura completa e permite fusão de contagens entre faixas |
| Horário do dia | Manhã (6h–9h) ou fim de tarde (15h–17h) | Sombras curtas, animais mais dispersos (pastando), temperatura amena |
| Condição climática | Céu claro ou nublado uniforme | Evitar: chuva (gotas na lente), sol forte (sombras duras), vento > 30km/h (instabilidade) |

### Impacto de variações
| Condição | Efeito na detecção | Severidade |
|----------|-------------------|------------|
| Altitude > 80m | Animal ocupa < 20px → detecção falha | CRÍTICO |
| Altitude < 30m | FOV pequeno, muitos voos necessários | MODERADO (custo) |
| Câmera inclinada (não nadir) | Perspectiva deforma dimensões → peso errado (Phase 2) | CRÍTICO para Phase 2 |
| Velocidade > 8 m/s | Motion blur em 1/60s exposure | ALTO |
| Meio-dia (sol a pino) | Sombras sob o animal confundem detector | MODERADO |
| Pasto com árvores densas | Oclusão por copa → animais invisíveis | ALTO |

### Recomendação
Incluir no app (Phase 3) um modo de voo guiado que configura automaticamente altitude, velocidade e padrão de varredura, e avisa se condições não são ideais (vento, horário, bateria).

---

## 10. Personas, casos de uso e modelo de negócio

### Personas

**Persona 1 — Pecuarista de corte (médio/grande porte)**
- 500–5.000 cabeças, múltiplos pastos, propriedade > 500ha
- Dor: não sabe quantas cabeças tem em cada pasto sem manejo; perde gado por furto ou morte sem perceber
- Valor: contagem rápida semanal sem estressar o rebanho, detecção precoce de perdas
- Perfil técnico: baixo — precisa de app simples, "aperta o botão e sai o número"

**Persona 2 — Confinamento**
- 1.000–30.000 cabeças em área confinada
- Dor: pesagem frequente exige manejo no brete, estresse reduz ganho de peso (até 1–2kg/animal/manejo)
- Valor: estimativa de peso semanal sem manejo = economia direta em ganho de peso + redução de mão de obra
- Perfil técnico: médio — já usa software de gestão, aceita integração

**Persona 3 — Agrônomo / consultor pecuário**
- Atende múltiplas fazendas, precisa de dados para relatórios e decisões
- Dor: coleta de dados manual é lenta e inconsistente entre fazendas
- Valor: padronização da coleta, histórico comparativo, relatórios automáticos
- Perfil técnico: alto — quer exportar dados, comparar entre períodos

### Casos de uso prioritários
1. **Contagem de inventário** — "quantas cabeças tenho neste pasto?" (Phase 1)
2. **Monitoramento de ganho de peso** — "como está a evolução de peso semanal do lote?" (Phase 2)
3. **Contagem em campo pelo operador** — "contar enquanto voo, resultado na hora" (Phase 3)
4. **Detecção de anomalias** — "alerta se contagem cai vs última sessão" (Phase 1+)

### Modelos de negócio possíveis

| Modelo | Como funciona | Prós | Contras |
|--------|---------------|------|---------|
| **SaaS mensal** (R$ 200–800/mês por fazenda) | Acesso ao app + processamento cloud | Receita recorrente, escala | Requer cloud, conectividade |
| **Pay-per-use** (R$ 5–20/contagem) | Cobra por vídeo processado | Baixa barreira de entrada | Receita imprevisível |
| **Licença + hardware** (R$ 5.000–15.000 one-time) | Vende app + modelo otimizado + suporte | Margem alta, offline-first | Escala limitada, suporte caro |
| **Freemium** | Contagem gratuita (limit 3/mês), pesagem e relatórios pagos | Aquisição orgânica | Monetização lenta |

### Recomendação
Começar com **pay-per-use** na Phase 1 (validar demanda) e migrar para **SaaS mensal** quando Phase 2 e 3 estiverem prontas. Confinamentos são o segmento com maior willingness-to-pay (economia direta em arroba).

### Unit economics vs contagem manual
| Método | Custo por contagem (1.000 cabeças) | Tempo | Estresse no animal |
|--------|-------------------------------------|-------|---------------------|
| Manual (peões + curral) | R$ 500–2.000 (mão de obra + manejo) | 4–8h | Alto |
| Drone + sistema | R$ 5–20 (processamento) + R$ 0 (drone já comprado) | 30min voo + 5min processamento | Zero |
| **Economia** | **95–99% de redução de custo** | **90% mais rápido** | **Eliminado** |

---

## 11. Fatores ambientais e sazonais

### Impacto por estação
| Estação | Efeito | Severidade | Mitigação |
|---------|--------|------------|-----------|
| **Seca (mai–set)** | Pasto baixo/seco, animais mais visíveis, contraste alto | ✅ FAVORÁVEL | Melhor época para operar |
| **Chuvas (out–abr)** | Pasto alto (>1m) pode ocultar bezerros, dias nublados frequentes | ⚠️ MODERADO | Voar em janelas de tempo bom, aumentar altitude |
| **Inverno (jun–ago)** | Geada em regiões sul — neblina matinal | ⚠️ MODERADO | Evitar voos antes das 9h em dias de geada |

### Impacto por tipo de terreno
| Terreno | Efeito | Severidade |
|---------|--------|------------|
| **Pasto aberto limpo** | Ideal — sem oclusão, contraste animal/fundo | ✅ Melhor caso |
| **Pasto com árvores esparsas** | Oclusão parcial por copa — 5–15% de perda | ⚠️ Aceitável |
| **Cerrado / pasto sujo** | Árvores densas, sombras — até 30% de perda | 🔴 Degradado |
| **Confinamento (curral)** | Animais muito próximos — oclusão por aglomeração | ⚠️ ByteTrack compensa parcialmente |
| **Relevo acidentado** | Altitude relativa muda — GSD inconsistente | ⚠️ Impacta Phase 2 (peso) |

### Impacto por horário do dia
| Horário | Iluminação | Comportamento do gado | Recomendação |
|---------|------------|----------------------|--------------|
| 5h–7h | Luz dourada suave, sombras longas | Animais levantando, dispersos | ⚠️ Sombras atrapalham |
| 7h–9h | Luz uniforme, sombras curtas | Pastando, dispersos | ✅ **IDEAL** |
| 10h–14h | Sol forte, sombras duras sob o animal | Ruminando agrupados na sombra | 🔴 Pior caso |
| 15h–17h | Luz suave, sombras médias | Pastando novamente, dispersos | ✅ **BOM** |
| 17h–18h | Luz dourada, contraste reduzido | Indo para aguada | ⚠️ Aglomeração |

### Recomendação
O sistema deve incluir um **índice de confiança por sessão** que considere horário, condições de luz e tipo de terreno. Se as condições forem desfavoráveis, avisar o operador antes de processar (ou no app, antes de voar).

---

## 12. Plano de validação (POC) — antes de construir

### Objetivo
Validar premissas críticas com custo e tempo mínimos antes de investir no desenvolvimento completo.

### POC 1 — Detecção funciona? (1–2 semanas)
| Item | Detalhe |
|------|---------|
| O que testar | YOLOv8 pré-treinado (COCO) detecta bovinos em vídeo aéreo sem fine-tuning? |
| Como | Baixar 3–5 vídeos aéreos de gado do YouTube/pesquisa, rodar YOLOv8m, medir detecções |
| Sucesso se | ≥ 70% dos animais visíveis são detectados (mesmo sem fine-tuning) |
| Custo | Zero (modelo open-source, vídeos públicos) |
| Resultado esperado | YOLO detecta classe "cow" do COCO em vista aérea — provavelmente com recall baixo em Nelore, mas valida o pipeline |

### POC 2 — Contagem com tracking funciona? (1 semana)
| Item | Detalhe |
|------|---------|
| O que testar | ByteTrack elimina duplas corretamente no vídeo contínuo? |
| Como | Usar as detecções da POC 1, adicionar ByteTrack, comparar contagem automática vs contagem manual frame-a-frame |
| Sucesso se | Contagem automática está a ±20% da contagem manual (sem fine-tuning) |
| Custo | Zero |

### POC 3 — Fine-tuning melhora? (2–4 semanas)
| Item | Detalhe |
|------|---------|
| O que testar | Fine-tuning com dataset aéreo de bovinos melhora precision/recall significativamente? |
| Como | Usar dataset OpenCow ou similar + 200–500 frames anotados manualmente. Treinar YOLOv8m. Comparar métricas vs modelo base |
| Sucesso se | mAP@0.5 ≥ 0.85, precision ≥ 0.90 |
| Custo | 20–40h de anotação (ou USD 200–500 terceirizado) |

### POC 4 — Peso por visão é viável? (2–3 semanas, requer campo)
| Item | Detalhe |
|------|---------|
| O que testar | Dimensões dorsais extraídas de imagem aérea correlacionam com peso real? |
| Como | Filmar 50–100 animais com drone a 50m, pesar na sequência. Extrair dimensões manualmente (ou com segmentação). Calcular correlação |
| Sucesso se | R² ≥ 0.70 entre dimensões 2D e peso real |
| Custo | 1–2 dias de campo + parceria com fazenda |

### POC 5 — MSDK 5 stream funciona? (1 semana)
| Item | Detalhe |
|------|---------|
| O que testar | App protótipo consegue acessar video stream do Mini 4 Pro via MSDK 5? |
| Como | App Android mínimo que conecta ao drone e exibe o stream. Sem CV, só stream |
| Sucesso se | Stream estável em ≥ 720p com latência < 300ms |
| Custo | 1 semana de dev + DJI Mini 4 Pro + smartphone Android |

### Sequência recomendada
```
POC 1 → POC 2 → decisão GO/NO-GO Phase 1
    ↓
POC 3 (em paralelo com início do dev Phase 1)
    ↓
POC 4 → decisão GO/NO-GO Phase 2
POC 5 → decisão GO/NO-GO Phase 3
```

### Investimento total das POCs
| Recurso | Estimativa |
|---------|-----------|
| Tempo | 4–8 semanas (sequencial) ou 3–5 semanas (paralelo) |
| Custo financeiro | R$ 0–2.000 (anotação) + tempo de campo para POC 4 |
| Hardware | DJI Mini 4 Pro + smartphone (para POC 5) |

---

## 13. Fora do escopo (todas as phases)

- Identificação individual de animais (RFID, biometria facial, padrão de pelagem)
- Diagnóstico de saúde ou condição corporal automática (BCS)
- Detecção de cio, parto ou comportamento anormal
- Integração com ERP rural ou sistema de gestão de rebanho (pode ser Phase futura)
- Suporte a outros animais (suínos, ovinos, equinos, aves)
- Certificação de peso para fins comerciais/legais
- Operação autônoma do drone (waypoints automáticos) — depende de regulamentação ANAC
