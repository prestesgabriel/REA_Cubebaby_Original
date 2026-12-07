# Modulação (chorus e phaser)

Primeiro efeito do nó 0x13, logo depois do amp. O mesmo knob escolhe o tipo e a intensidade.

| | |
|---|---|
| **Código original** | `FUN_00833864` (escolhe o tipo); chorus `FUN_00833754`; phaser `FUN_0083343c` |
| **Em C** | ainda não |

## O knob

No preset, byte 8 (0-15): **0-6 = chorus, 7-8 = desligado, 9-15 = phaser** (`sistema/presets/presets.md`). Nos dois tipos, **o knob só muda a velocidade do LFO**; o resto é fixo.

## Parâmetros (estado + 0x63C; na RAM, temporários)

Processadores confirmados pela tabela de saltos [VERIFICADO no código; tabela lida nas 2 leituras de RAM, 0x80C39C].

| Posição | Campo |
|---|---|
| +1 | tipo: **5 = chorus**, **2 = phaser** |
| +8 | 0x834CA4 |

### Chorus (tipo 5, `FUN_00833754`)

| Posição | Campo | Valor |
|---|---|---|
| +4 | forma do LFO | |
| +8 | profundidade | **0,4 fixo** |
| +0xC | velocidade | tabela 0xC4878C: 7 valores de 8e-6 a 45e-6 (~0,4 a 2,2 Hz a 48 kHz; a unidade do incremento é SUPOSIÇÃO) |
| +0x10 | realimentação | |
| +0x4C | mistura | **0,85 fixo** |

### Phaser (tipo 2, `FUN_0083343c`)

| Posição | Campo | Valor |
|---|---|---|
| +5 | nº de etapas − 1 | |
| +8 | velocidade | tabela 0xC48CC4: 7 valores de 1e-5 a 5e-5 |
| +0xC | largura | **5000 fixo** |
| +0x10 / +0x14 | frequência mínima / máxima do sweep | **300 / 3000 fixo** (provável faixa em Hz) |
| +0x18 | nível de saída | **0,64 fixo** (antes se supunha realimentação) |

## Próximo passo

Reescrever em C pelo mesmo método do delay e do reverb: instruções de máquina → C → teste bit a bit no emulador ARM.

---
*Origem: dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md`; antes, parte do `CLAUDE.md` movida em 29/11 (original em `backup/docs/pre-reorganizacao-20261129/CLAUDE.md`).*
