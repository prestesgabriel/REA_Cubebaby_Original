# Modulação

Primeiro efeito do nó 0x13, logo depois do amp. O firmware tem **6 tipos de modulação**, mas os knobs de fábrica só usam 2 (chorus e phaser); os outros 4 estão no código, prontos, sem nenhum knob que os chame.

| | |
|---|---|
| **Código original** | `FUN_00833864` (escolhe o tipo) + 6 processadores (tabela de saltos 0x80C39C) |
| **Em C** | `modulacao.c`, `modulacao.h`, `seno_tab.h` — **igual ao original, bit a bit** |
| **Teste** | `teste/teste-modulacao.py` |

## Os tipos [VERIFICADO no código; tabela lida nas 2 leituras de RAM]

| Tipo (+1) | Efeito | Função | Usado pelos knobs? |
|---|---|---|---|
| 0 | **flanger**: 1 leitura modulada de 0 a ~19 ms, com realimentação | 0x8332F4 | não (escondido) |
| 1 | **tremolo**: volume pulsando | 0x8333A0 | não (escondido) |
| 2 | **phaser**: até 3 all-pass de 2ª ordem varridos | `FUN_0083343c` | **sim** |
| 3 | **auto-wah**: passa-banda varrido pelo LFO | 0x833540 | não (escondido) |
| 4 | **filtro varrido ressonante** (outra conta de passa-banda) | 0x833650 | não (escondido) |
| 5 | **chorus**: 2 leituras moduladas em torno de ~8,3 ms | `FUN_00833754` | **sim** |
| 6, 7 | nada | 0x832E74 / 0x832E76 | — |

**O knob:** no preset, byte 8 (0-15): **0-6 = chorus, 7-8 = desligado, 9-15 = phaser** (`sistema/presets/presets.md`). Nos dois, **o knob só muda a velocidade do LFO**; o resto é fixo.

**Formas do LFO** (+4, tabela 0x80C390):

| Valor | Forma | Função |
|---|---|---|
| 0 | senoide, `(sen(2π·fase + 3π/2) + 1) / 2` | 0x8331F6 |
| 1 | triângulo | 0x8331D4 |
| 2 | dente de serra (a própria fase) | 0x8331F4 |

## Parâmetros (estado + 0x63C; na RAM, temporários)

Comuns: **+0** estado (0 = desligado, 1 = ligar, 2 = ligado); **+1** tipo; **+4** forma do LFO; **+5** nº de etapas − 1 (phaser). Os outros campos mudam de sentido conforme o tipo:

| Posição | 0 flanger | 1 tremolo | 2 phaser | 3 auto-wah | 4 varrido | 5 chorus |
|---|---|---|---|---|---|---|
| +8 | profundidade | profundidade | velocidade | velocidade | velocidade | profundidade |
| +0xC | velocidade | velocidade | largura | freq. mín. | Q | velocidade |
| +0x10 | realimentação | biquad 1 | freq. mín. | freq. máx. | freq. mín. | realimentação |
| +0x14 | biquad 1 | | freq. máx. | biquad 1 | freq. máx. | biquad 1 |
| +0x18 | | | nível | | biquad 1 | |
| +0x1C | | | fase | | | |
| +0x2C | | biquad 2 | | | | |
| +0x30 | biquad 2 | | | biquad 2 | | biquad 2 |
| +0x34 | | | | | biquad 2 | |
| +0x48 | | ganho | | | | |
| +0x4C | mistura | fase | | mistura | | mistura |
| +0x50 | fase | | | fase | mistura | fase 1 |
| +0x54 | | | | | fase | fase 2 |

### Como o preset monta o chorus e o phaser [VERIFICADO no código]

O bloco é zerado e preenchido assim:

| | Chorus (tipo 5) | Phaser (tipo 2) |
|---|---|---|
| Forma do LFO | 0 (senoide) | 1 (triângulo) |
| Velocidade (knob) | tabela 0xC4878C: 7 valores de 8e-6 a 45e-6 (~0,4 a 2,2 Hz) | tabela 0xC48CC4: 7 valores de 1e-5 a 5e-5 |
| Profundidade | **0,4 fixo** (mesma tabela, aos pares) | — |
| Filtros | 2 biquads copiados do modelo em 0xC48754 | — |
| Realimentação | **0** (o modelo não a preenche) | — |
| Mistura / nível | **0,85 fixo** | nível **0,64 fixo** |
| Fixos do phaser | — | largura **5000**, freq. **300 a 3000 Hz**, **3 etapas** |

## Como funciona [VERIFICADO 2x]

**Escolha do tipo** (`FUN_00833864`): desligado → nada. Ao ligar ou trocar de tipo, zera a linha de 900 amostras e os filtros (0xC13C88) e **devolve o bloco sem processar**; depois chama o processador do tipo.

**Chorus (5)**, por amostra:
1. As duas fases andam a mesma velocidade.
2. Lê a linha (900 floats, 0x8184F4) em `400 + LFO × profundidade × 499` amostras, com interpolação linear, uma vez para cada fase.
3. Média das 2 leituras → biquad 1 → média com a entrada → biquad 2 → eco.
4. Escreve entrada + realimentação × eco na linha.
5. Saída = (1 − mistura) × entrada + mistura × eco.

**Phaser (2)**, por amostra:
1. Frequência = mín. + LFO × (máx. − mín.).
2. `a = (tan(π·largura/48000) − 1) / (tan(…) + 1)`; `b1 = −cos(2π·freq/48000) × (1 − a)`.
3. Passa por até 3 all-pass iguais: `(−a + b1·z⁻¹ + z⁻²) / (1 + b1·z⁻¹ − a·z⁻²)`.
4. Saída = (all-pass + entrada) × nível × 1,5.

Seno, cosseno e tangente vêm da ROM: tabela de 512 pontos interpolada (0x5FC50, 0x5FBD4; tangente 0x5FCC8 = seno / cosseno).

**Os escondidos:** flanger e chorus usam a mesma linha; tremolo multiplica a entrada por `1 − LFO × profundidade`; auto-wah e filtro varrido montam um passa-banda a cada amostra, na frequência do LFO, depois de 2 biquads fixos.

## Esquisitices do original

A reescrita repete todas, para ficar idêntica.

| O que acontece | Efeito |
|---|---|
| No chorus as 2 fases começam em 0 (o preset zera o bloco) e andam igual | as **2 vozes são idênticas**: na prática é um chorus de uma voz só |
| Ao ligar ou trocar de tipo, o 1º bloco sai sem modulação | um bloco (2,7 ms) "seco" |
| Tremolo: o 2º biquad é calculado, mas a saída dele é sobrescrita; a saída real é `2 × ganho² × biquad 1` | o biquad 2 não muda o som |
| Filtro varrido (4) usa `2π·f / 32768` em vez de `/ 48000` | o pico fica em f × 1,46 (1 kHz pedido → ~1465 Hz) |

## Reescrita em C (07/12/2026)

- `mod_processar()` usa o mesmo bloco de 0x58 bytes do DSP (lido pela posição, porque os campos mudam com o tipo). Compilar com `-ffp-contract=off`.

| Teste | Resultado |
|---|---|
| **Bit a bit** contra o código de fábrica no emulador ARM | **0 amostras diferentes**, linha e parâmetros iguais em 10 casos: chorus e phaser de fábrica (várias velocidades, as 3 formas de LFO), os 4 tipos escondidos, troca de chorus para phaser no meio, blocos de 64 |
| **Comportamento esperado**, sem usar o código | flanger parado = entrada atrasada 1 amostra; chorus parado = média com a entrada de 401 amostras antes; tremolo 0,6 oscila entre 0,8 e 2,0; phaser parado igual à resposta teórica em 5 frequências (buraco em 1 kHz); auto-wah com pico de 1,00 na frequência; filtro varrido com o pico deslocado como previsto |

---
*Origem: dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md`; antes, parte do `CLAUDE.md` movida em 29/11 (original em `backup/docs/pre-reorganizacao-20261129/CLAUDE.md`).*
