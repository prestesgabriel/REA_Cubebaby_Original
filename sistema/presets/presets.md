# Presets e estado do pedal na RAM

Como os 3 presets são guardados (RAM e flash), como cada byte vira um parâmetro de áudio e onde ficam o modo LIVE/PRESET e os knobs.

> Footswitches: [`sistema/controles/footswitches.md`](../controles/footswitches.md). Registro: `docs/descobertas/05-presets.md`.

## Layout do preset (16 B)

Banco A/B/C = 48 B. Do `cubecontrol`, confirmado pelo código e pelo pedal.

| Byte | Campo | Faixa |
|---|---|---|
| 0x00 | amp | 0-8 |
| 0x01 | gain | 0-7 |
| 0x02 | tone | 0-15 |
| 0x03 | reverb | 0-15 |
| 0x04 | feedback do delay | 0-127 |
| 0x05 | volume | 0-127 |
| 0x06 | time do delay | 0-31 |
| 0x07 | mix do delay | 0-118 |
| 0x08 | modulação | 0-15 (0-6 chorus, 7-8 desligada, 9-15 phaser) |
| 0x09 | cabinet | 0-8 |
| 0x0A | seção reverb+cab | 0/1 |
| 0x0B | seção delay+mod | 0/1 |
| 0x0C | seção amp | 0/1 |
| 0x0D-0x0F | zero (não usados pelo firmware) | — |

No `cubecontrol` os nomes das seções são irSection/delaySection/toneSection.

## Banco na RAM e na flash

[VERIFICADO no decompilado: `sysex_tratador` + `FUN_00832458`/`FUN_0083244c`/`FUN_0083180c`; constantes lidas no `.up`]

- O banco de presets fica na **RAM 0x80CBB8** (48 B).
- **Escrita mem 5:** memcpy(0x80CBB8 + (endereço & 0x7FFFFFFF), dados, n), **sem limite**:

  | Bit 31 do endereço | Efeito |
  |---|---|
  | 0 | em seguida grava o banco inteiro como registro novo no setor 0x72000 (contador em 0x80CBB4; apaga o setor ao passar de 63) = **SALVAR** |
  | 1 | só muda a RAM = **AO VIVO** (não salva) |

- **Leitura mem 5:** memcpy(dst, 0x80CBB8 + endereço) sem máscara: por isso ler 0x80000000 dava zeros (lia outro lugar). Ler em 0 devolve o banco da RAM (incluindo ajustes ao vivo).
- [VERIFICADO no pedal] A escrita ao vivo muda o som na hora e a leitura mem 5 @0 passa a mostrar o valor; salvar cria registro novo no setor 0x72000.
- [VERIFICADO] **Salvar preset** (`FUN_00c49f1c` e a cópia `FUN_00c0b50c`):
  1. procura o último registro válido de trás para a frente (índices 0x3F..0; marca de 4 bytes em `0x7203C + idx*0x40`);
  2. grava o banco de 0x30 bytes em `0x72000 + idx*0x40` e a marca `0x12345678` em `0x7203C + idx*0x40`;
  3. quando o setor enche (64 registros), **apaga 0x72000** e recomeça. Isto explica o log de 26 registros.

## Preset → DSP (`FUN_00831e9c`)

| Seção (liga/desliga) | Bytes usados | Vira |
|---|---|---|
| byte 12 = **AMP** | byte 0 amp; byte 1 ganho (estado+0x11); byte 2 tone | o tone copia 56 B da tabela da flash 0xC488C0 + (15-tone)*0x38 (16 conjuntos de coeficientes) |
| byte 11 = **DELAY+MOD** | byte 6 time; byte 4 feedback; byte 7 mix; byte 8 modulação | delay em amostras = 2400 + 450*byte6 (máx 16350, linha de 16384); feedback = byte4/128; mix = byte7/128; byte 8: 0-6 um tipo, >=9 outro, 7-8 desligado |
| byte 10 = **REVERB+CAB** | byte 3 reverb (15 ajustes); byte 9 cab | cab 0 = desligado; 1-8 carrega IR |
| — | byte 5 | volume |

- Os nomes toneSection/delaySection/irSection do `cubecontrol` = seções amp / delay+mod / reverb+cab.
- Só reescreve um parâmetro do DSP quando o campo do preset/LIVE muda (cache em 0x80CB14).
- `FUN_008314e0` = laço de controle (LIVE ou PRESET A/B/C); `FUN_008319cc` = LEDs (74HC595) com indicação de "knob alcançou o valor salvo".

## Estado do pedal na RAM (modo LIVE/PRESET e knobs físicos)

[VERIFICADO no código: `controle_laco_live_preset` 0x8314E0 + constantes do `.up`]

| Endereço | Conteúdo |
|---|---|
| **0x80CB12** | **preset ativo** (0-2; >=3 usa um preset fixo do firmware em 0xC48D58) |
| **0x80CB13** | **modo** (0 = LIVE, 1 = PRESET, outro = afinador etc.) |
| 0x80CB04..0x80CB11 | **posições dos knobs físicos** (0-127); +5 = knob de volume (master) |
| 0x80CB98 | 16 B lidos dos knobs físicos → copiados para 0x80CB88 (anterior) e **0x80CB74 (preset aplicado no LIVE)** quando mudam |
| 0x80CB14 | estrutura aplicada (volume em +5) |
| 0x80CB84 | float que multiplica o volume (no PRESET vem de 0x80CB04+5: se < 5 → 0, senão valor/128 × 1,4) |
| estado+0xF6C | volume do DSP = volume/128 × 1,4 × 0x80CB84 |
| 0x80CBB4 | contador do setor de presets |
| 0x80CBB8 | banco |

- **No modo PRESET, o volume final** = volume do preset/128 × 1,4 × (master/128 × 1,4); master < 5 → mudo. São dois volumes diferentes (Gabriel notou).
- **Leituras no pedal:**

  | Quando | Como | Resultado |
  |---|---|---|
  | 2026-11-28, LIVE [VERIFICADO 2x] | mem 4 só leitura, `cube-read.ps1 -Mem 4 -Ranges "0xFFFD84A0:112,..."` | leituras iguais; modo = 0 com o pedal em LIVE (**Gabriel confirmou: LIVE, reverb zero, delay e mod desligados**); estrutura LIVE = TYPE 4, gain 3, tone 3, reverb 0, fb 103, vol 12, time 31, mix 0, mod 8, cab 1, seções 1/1/1; contador = 26 = último registro gravado; 0x80CB84 = 1,0 |
  | 2026-11-28 ~16:55, PRESET B [VERIFICADO 2x, pedal real] | Gabriel com volume do preset e knob master em 100% | knob master lido 126; **0x80CB84 = 1,378 = 126/128 × 1,4**; **0x80CB13 = 1 e 0x80CB12 = 1** (segunda validação do mapa de estado); 0x80CB14 = preset B aplicado (volume 127) |

- **Edição no LIVE** = escrita mem 4 de 1 byte nos campos 0-12 de 0x80CB74 (`P.liveRamWriteRequest`); o laço aplica essa estrutura e só sobrescreve um campo quando o knob físico muda. **Validado no pedal** (reverb 8 em 0x80CB77 = mem 4 @0xFFFD8517; Gabriel ouviu). [SUPOSIÇÃO] Ruído do ADC pode desfazer uma edição.

---
*Origem: dividido em 07/12/2026 a partir de `docs/pedal-usb-sysex-presets.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).*
