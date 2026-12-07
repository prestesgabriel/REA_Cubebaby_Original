# DSP: estado e cadeia de áudio

Visão geral de como o som passa pelo pedal. Cada bloco tem o seu documento:

| Bloco | Documento | Em C? |
|---|---|---|
| Amp (nó 0x17) | [`amp/amps.md`](amp/amps.md) | sim, bit a bit |
| Modulação (6 tipos) | [`modulacao/modulacao.md`](modulacao/modulacao.md) | sim, bit a bit |
| Delay | [`delay/delay.md`](delay/delay.md) | sim, bit a bit |
| Reverb | [`reverb/reverb.md`](reverb/reverb.md) | sim, bit a bit |
| IR (gabinete) | [`ir/ir.md`](ir/ir.md) | sim, bit a bit |
| Saída: nó 0x13 inteiro (volume e limite) | [`saida/saida.md`](saida/saida.md) | sim, bit a bit |
| Afinador (modos 3 e 4 dos nós) | [`afinador/afinador.md`](afinador/afinador.md) | sim, bit a bit |

## A cadeia em uma linha

```
guitarra → passa-alta ~20 Hz → AMP → TONE → modulação → delay → reverb → IR → volume → limite ±0,9999 → saída
           └──────────── nó 0x17 (núcleo 0) ───────────┘ └──────────────── nó 0x13 (núcleo 1) ───────────────┘
```

- O **Tone** fica **depois** do amp, e o **IR fica depois do reverb**.
- Tudo roda em blocos de 128 amostras a 48 kHz. O amp trabalha a 96 kHz por dentro; delay e reverb, a 24 kHz.

## Estado do DSP na RAM

Começa em **0x834660** (a base da "memória 4" do SysEx), com 0xF6C bytes:

| Posição | Bloco |
|---|---|
| +0x10..+0x63B | amp (+0x10 liga o amp; +0x11 ganho 0-7) |
| +0x63C | modulação |
| +0x694 | delay (+0x696 tamanho u16; +0x698 feedback; +0x6DC mix) |
| +0x6E0 | reverb |
| +0x764 | cab/IR: flag; +0x768 distance + 512 amostras (2052 B, até +0xF6B) |
| +0xF6C | volume |

## Os dois nós de áudio [VERIFICADO]

`FUN_00c49934` registra uma função de processamento em cada nó (campo +0x28), conforme o tipo do nó (byte alto de +8):

| Nó | Função | Núcleo | O que faz |
|---|---|---|---|
| **0x17** | 0x809E81 → `FUN_00832c10` | 0 | passa-alta + amp + tone |
| **0x13** | 0x809E71 → `FUN_00832d24` | 1 | modulação, delay, reverb, IR, volume e limite |

- Os dois recebem blocos int32 (Q31), convertem ×2^-31 para float e devolvem Q31 saturado.
- O nó 0x17 roda antes do 0x13, no mesmo buffer [VERIFICADO 2x, 01/12; código + lista na RAM; `descobertas/07`].
- Fonte: decompilado v6 + instruções de máquina (`decompilacao/saidas-texto/ins-cadeia-audio-20261128.txt`, `ins-cab-ir-20261128.txt`, script `ListIns2.java`). Os dois métodos concordam.

### Nó 0x17: amp (`FUN_00832c10`, estado 0x834660)

| Modo | Efeito |
|---|---|
| 1 | reinicia as flags dos blocos (0x10, 0x63C, 0x694, 0x6E0, 0x764) e cala |
| **2** | **normal**: passa-alta fixo `FUN_00832b80` → `amp_processar` |
| 3 / 4 | afinador (cala a saída; ver [`afinador/afinador.md`](afinador/afinador.md)) |

Passa-alta fixo: b0 = b2 = 0,9980581; b1 = −1,996116; a1 = −1,996112; a2 = 0,9961202 (~20 Hz a 48 kHz).

**`amp_processar`, por amostra** [VERIFICADO]:
1. Faz 2 subamostras: {anterior, média(anterior, atual)}.
2. Pré-ganho com rampa de 0,002 por amostra até +0x0C[ganho] × +0x118.
3. Para cada subamostra: 10 biquads (+0x50) → curva (+0x11C; x ≤ 0 usa o espelho; índice trunc(|x|·256), acima de 254 = ponto 255) → × +0x2C[ganho] → 10 biquads (+0x51C) → × +0x5E4.
4. Média das 2 subamostras → 2 biquads (+0x5E8, na taxa base, não 2x).
5. **2 biquads do Tone** (RAM 0x8173C8, copiados por `preset_aplicar_no_dsp` da tabela 0xC488C0 + (15 − tone) × 0x38).
6. Mistura: saída × +0x620 + entrada × +0x624.
7. Clipper (limiar +0x628; K = 0,9999; × 0,6) → nível automático (= 1,0 com +0x4C = 0).

### Nó 0x13: efeitos (`FUN_00832d24`) [VERIFICADO]

| Ordem | Função | Bloco |
|---|---|---|
| 1 | `FUN_00833864` | modulação (+0x63C) |
| 2 | `delay_mod_processar` | delay (+0x694) |
| 3 | `FUN_00833938` | reverb (+0x6E0) |
| 4 | `FUN_00833130` | cab/IR (+0x764) |
| 5 | — | × volume (rampa de 0,025 por bloco, 0x8174B8 → alvo 0x8355CC) |
| 6 | `FUN_0083563c` | limite ±0,9999 |

IR: convolução direta de 512 pontos (`FUN_0080a66a`, y[n] = Σ h[k]·x[n−k], 8 saídas por vez) sobre as amostras em estado+0x76C; saída × **(1 − ganho)** (ganho = float +4 do bloco de IR, 0,69-0,78 nos de fábrica; o CubeSuite chama de "Distance"). Flag 0 = desligado (passa direto). Detalhes em [`ir/ir.md`](ir/ir.md).

## Simulador do Studio (aba Ouvir)

- `studio/simulador.js` (no Workspace) faz amp → tone → cab → volume, sem modulação, delay e reverb.
- [VERIFICADO 2x] Igual, amostra por amostra (diferença 0), à referência independente `dsp/amp/AmpRender.java` em 9 casos (todos os amps, vários ganhos, tones, cabs e níveis), em 2 rodadas (`teste-simulador.js`). Nenhuma etapa de filtro zerada nos 9 amps.
- **Limites:** as duas implementações vêm da mesma leitura das instruções; a fidelidade ao som real só se confirma ouvindo o pedal. O nível de entrada do conversor (quanto vale 1,0 em volts) é desconhecido.

## Mexer nos parâmetros dos efeitos [VERIFICADO no código]

- `preset_aplicar_no_dsp` só reescreve um parâmetro do DSP quando o campo do preset/LIVE **muda** (compara com o cache em 0x80CB14).
- Por isso, um valor escrito direto na RAM fica até: mexer no knob daquele efeito, trocar de preset, ligar/desligar a seção ou desligar o pedal.
- **Não há onde salvar esses ajustes no firmware atual**: as tabelas ficam na área de código e o SysEx não grava lá. É só temporário.

---
*Origem: dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md`; antes, parte do `CLAUDE.md` movida em 29/11 (original em `backup/docs/pre-reorganizacao-20261129/CLAUDE.md`).*
