# Delay

Repetição do som, com uma leve modulação no tempo ("wobble") e um filtro que escurece os ecos.

| | |
|---|---|
| **Código original** | `delay_mod_processar` (0x832484) |
| **Em C** | `delay.c`, `delay.h`, `seno_tab.h` — **igual ao original, bit a bit** |
| **Teste** | `teste/teste-delay.py` |

## Parâmetros (estado + 0x694; na RAM, temporários)

| Posição | Campo | Valor / observação |
|---|---|---|
| +0 | estado | 0 = desligado, 1 = ligar (zera tudo), 2 = ligado |
| +2 | tempo (u16, amostras a **24 kHz**) | máx. 16.383 ≈ 0,68 s; o preset só dá 32 passos (2400 + 450 × byte 6) |
| +4 | feedback (float) | byte do preset / 128 |
| +8 | profundidade da modulação | **0,1 fixo** (sem knob) [VERIFICADO no processador] |
| +0xC | velocidade da modulação | **0,01 fixo** (sem knob) [VERIFICADO no processador] |
| +0x10..+0x47 | 2 biquads de 7 floats | tom do eco, iniciados de 0xC48888 |
| +0x48 | mix | abaixo de 0,5: seco 1 e molhado 2 × mix; a partir de 0,5: molhado 1 e seco 2 − 2 × mix |

> Correção: antes se escrevia "16383 = 341 ms", supondo 48 kHz. O delay roda a 24 kHz, então o máximo é ~0,68 s.

## Como funciona [VERIFICADO 2x]

1. **Decima para 24 kHz:** o bloco de 128 amostras vira 64 (`0x8355D0`, dois passa-tudo de 1ª ordem, coeficientes 0,26628807 e 0,74536455).
2. **Tempo suave:** o tempo atual (`0x80F288`) anda 1 amostra por amostra até o alvo (+2). Por isso não estala ao girar o knob.
3. **Modulação:** LFO = `(sen(2π·fase + 3π/2) + 1) / 2`, com o seno por tabela da ROM (`0x5FC50`, 512 pontos, interpolado); a fase anda vel / tempo por amostra.
4. **Lê o eco** com interpolação linear, a um atraso de `tempo × (1 − prof) + tempo × LFO × prof`.
5. **Filtra o eco** com os 2 biquads (+0x10).
6. **Escreve na linha** de 16.384 amostras int16 (`0x80F28A`): entrada + feedback × eco, saturando em ±32.767.
7. **Volta a 48 kHz** e mistura com o seco (ver mix acima).

## Esquisitices do original

A reescrita repete todas, para ficar idêntica.

| O que acontece | Efeito |
|---|---|
| Lê a **mesma posição duas vezes** e soma 0,45 de cada | eco × 0,9 |
| Na volta a 48 kHz: amostra ímpar = seco + eco; par = seco + (anterior + eco) / 2, onde "anterior" é o eco anterior **convertido para inteiro** (quase sempre 0) | a amostra par leva só **metade do eco**; parece um defeito |

## Reescrita em C (07/12/2026)

- `delay_processar()` usa os mesmos campos do bloco do DSP.
- `seno_tab.h`: tabela de 513 pontos lida da ROM em 0x66148.
- As fusões do original (`vfma` / `vfms`) estão escritas com `fmaf`; compilar com `-ffp-contract=off`.

| Teste | Resultado |
|---|---|
| **Bit a bit** contra o código de fábrica no emulador ARM | **0 amostras diferentes** e a linha de 16.384 igual em 4 casos (tempo mudando no meio, feedback até 0,95, modulação, os dois lados do mix, blocos de 128 e 64) |
| Comportamento esperado, sem usar o código | o impulso volta em 2 × tempo (+3 amostras do decimador), com a energia esperada (1,00×) |

---
*Origem: dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md`; antes, parte do `CLAUDE.md` movida em 29/11 (original em `backup/docs/pre-reorganizacao-20261129/CLAUDE.md`).*
