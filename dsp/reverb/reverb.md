# Reverb

Reverb de **Schroeder** clássico: 6 filtros comb em paralelo, 2 all-pass e um filtro de tom, em ponto fixo de 16 bits.

| | |
|---|---|
| **Código original** | `FUN_00833938` |
| **Em C** | `reverb.c`, `reverb.h` — **igual ao original, bit a bit** |
| **Teste** | `teste/teste-reverb.py` |

## Parâmetros (estado + 0x6E0; na RAM, temporários)

| Posição | Campo | Valor de fábrica / observação |
|---|---|---|
| +0 | estado | 0 = desligado, 1 = ligar (monta os buffers), 2 = ligado |
| +1 | ganho da soma dos combs (/128, com sinal) | 0x50 = 80 |
| +2 | ? | byte 8..120 da tabela 0xC48878 (uso não identificado; o reverb não lê) |
| +3..+8 | abafamento de cada comb (/512, com sinal) | ex.: 40..50 |
| +0xA..+0x15 | **ganho de cada comb (Q14) = tempo de decaimento** | o knob (1-15) escolhe uma linha de 0xC487C4: 2943..14612 (~0,18..0,89) |
| +0x16..+0x21 | tamanho de cada comb (amostras a 24 kHz) | 1193..1511 |
| +0x22 / +0x24 | tamanho dos 2 all-pass | 449, 653 |
| +0x26 | pré-atraso | 238 (~10 ms) |
| +0x28 | seco | 1,0 |
| +0x2C | molhado | 0,2..0,9 (tabela 0xC48CE0) |
| +0x30 | 3 biquads de 7 floats | tom do reverb |

Mudar tamanhos ou pré-atraso exige reiniciar os buffers: não mexer.

## Ajustes já testados no pedal real

| Data | O que foi feito | Resultado |
|---|---|---|
| 28/11/2026 (com OK de Gabriel) | 1º envio. Valores lidos = análise (reverb 5: Decay 75%, Damping 40, Mix 0,4). Escritos Decay 95% e Mix 80%, relidos 2x iguais | **Gabriel ouviu o reverb mais longo e mais alto.** Ele acha a cauda "digitalizada" (causa provável, lida no código: ponto fixo de 16 bits e Schroeder simples; correção real só no firmware novo) |
| — | **Abafamento lido com sinal** [VERIFICADO na desmontagem: `ldrsb` em 0x8339EC / 0x833A10 / 0x833A34; o ganho +1 também, em 0x8339D6] | O limite antigo (200) deixou o pedal com 150-160 = −106..−96 (filtro clareando; Gabriel "não sentiu diferença"). Corrigido no pedal para 40-50 (relido 2x); o limite passou a 127. Damping máx. = 127/512: efeito leve |
| — | **Tone do reverb** (novo): troca a 3ª etapa do filtro de saída (estado+0x748, 5 coef.; fábrica = [0,8417 −0,2217 0,1548 −0,4296 0,2044], igual na RAM do pedal) por um passa-baixa RBJ de 1-16 kHz (calculado para 48 kHz, taxa verificada em 01/12; knob em %), com trava de estabilidade no protocolo | [VERIFICADO, pedal real] Tone 30% e Damping 100% (117-127) escritos e relidos 2x. Esse filtro só é reiniciado ao ligar o reverb: **não volta** ao girar o knob de reverb |

## Como funciona [VERIFICADO 2x]

1. **Decima para 24 kHz** (mesmo decimador do delay, com estado próprio em 0x819374), **mesmo com o reverb desligado**.
2. **Pré-atraso** (+0x26) em int16; entrada = decimado × 0,25 em Q15.
3. **6 combs em paralelo**, int16, numa memória única de 0x5800 bytes (0x8194A0). Cada um guarda entrada + ganho (+0xA, Q14) × abafado(saída), saturando em ±32.767.
4. **Abafamento** (`0x8338A0`): passa-baixa de 1ª ordem em ponto fixo, `f = (1 − d/512)·y + (d/512)·f_anterior`.
5. **Soma:** a soma dos 6 combs × ganho +1 (/128), **mais a própria entrada**.
6. **2 all-pass em float** (`0x8338C4`, coeficiente 0,7, tamanhos +0x22 / +0x24).
7. **Tom:** 3 biquads (+0x30).
8. **Volta a 48 kHz:** amostra ímpar = valor; par = média com o anterior (em float, sem o defeito do delay).
9. **Saída** = seco (+0x28) × entrada + molhado (+0x2C) × reverb.

## Esquisitices do original

A reescrita repete todas, para ficar idêntica.

| O que acontece | Efeito |
|---|---|
| A função de abafamento é chamada **até 3 vezes por amostra** (uma para testar o teto, outra o piso e a última para o valor), e cada chamada atualiza o estado | com abafamento ≠ 0, o filtro anda 3 passos por amostra |
| Os 2 all-pass estão encadeados de um jeito incomum | a saída devolvida é o **valor intermediário** do 2º all-pass |
| **Sem pré-atraso (+0x26 = 0)** o original lê a entrada de `buf[i]` no lugar do decimado | a partir de i = 1 essa posição já foi sobrescrita pela saída; com 238 de fábrica não acontece |

## Reescrita em C (07/12/2026)

- `reverb_processar()` usa o mesmo bloco de parâmetros do DSP e a mesma memória (os buffers ficam nas mesmas posições do pool). Compilar com `-ffp-contract=off`.

| Teste | Resultado |
|---|---|
| **Bit a bit** contra o código de fábrica no emulador ARM | **0 amostras diferentes** e a memória dos combs igual em 6 casos: parâmetros do pedal (lidos do backup da RAM), decaimento longo, abafamento 127 e −100, sem pré-atraso, sinal forte saturando os combs, blocos de 64 |
| **Modelo independente em float64** (numpy, escrito a partir desta descrição) | erro máximo 2,2e-4 para pico 0,35 ao longo da cauda (diferença da quantização de 16 bits) |

---
*Origem: dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md`; antes, parte do `CLAUDE.md` movida em 29/11 (original em `backup/docs/pre-reorganizacao-20261129/CLAUDE.md`).*
