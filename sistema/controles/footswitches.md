# Footswitches

O que cada footswitch (A, B, C) faz em cada modo, com toque curto, segurando ou em combinação, e como o firmware lê os pinos e acende os LEDs.

[VERIFICADO no código + 2 leituras de RAM, 30/11; confirmado no pedal por Gabriel em 30/11: B liga/desliga o delay no LIVE, segurar B+C abre o afinador, segurar B+A desliga o Bluetooth; no PRESET os 3 presets são fixos e os knobs não mudam nada; no "modo de edição" (que ele usa = modo 0 do firmware, o LIVE) A = IR + reverb, B = modulação + delay, C = amp, e segurar um footswitch salva o som naquele preset]

## O que cada um faz

| Ação | Modo LIVE (0x80CB13 = 0) | Modo PRESET (1) |
|---|---|---|
| toque **A** | liga/desliga a seção reverb+cab (byte 10) | escolhe o preset A |
| toque **B** | liga/desliga a seção delay+mod (byte 11) | escolhe o preset B |
| toque **C** | liga/desliga a seção amp (byte 12) | escolhe o preset C |
| segurar **A / B / C** | **salva o som atual no preset A, B ou C** (copia 0x80CB14 para 0x80CBB8/C8/D8, grava o banco na flash por `FUN_0083180c` e pisca o LED daquele preset) | nada |
| toque **B+A** | LIVE → PRESET | PRESET → LIVE levando o som do preset atual (**modo EDIT**) |
| toque **B+C** | LIVE → PRESET | PRESET → LIVE com o som dos knobs (volume master 1,0) |
| segurar **B+A** | **liga/desliga o Bluetooth** (flag 0x80C04A; ver [`bluetooth.md`](../comunicacao/bluetooth.md)) | idem |
| segurar **B+C** | **afinador** (bit 7 do modo: volume do DSP a 0 e nó do amp no modo 3) | idem |

- **PRESET:** tocar no preset que já está ativo vai para "nenhum" (0xFF → preset fixo 0xC48D58, todo zerado: tudo desligado).
- **Modo EDIT** do manual [**confirmado no pedal por Gabriel em 30/11**: A+B no PRESET abre o EDIT do preset; RELATO, guia: "A+B alterna PRESET e EDIT"]: no firmware é o mesmo modo 0 do LIVE, partindo do preset, e `leds_atualizar` pisca o LED do knob que está diferente do valor salvo.
- **No afinador**, qualquer toque (A, B, C ou combinação) sai dele.

## Tempos
- Pisar exige 2 leituras seguidas (~100 ms).
- O **toque curto age ao soltar**.
- **Segurar** age com o pé ainda no pedal, depois de 25 leituras (~1,3 s), e o soltar é ignorado.
- **Não existe toque duplo.**
- Combinações só **B+A** e **B+C** (agem quando o primeiro dos dois é solto, ou ao segurar); **A+C não é combinação**: cada um faz a sua ação.

## Como o firmware lê
- Leitura: `FUN_00831c9c`, chamada pelo laço de controle a cada ~50 ms (o temporizador de 5,02 ms, medido pelas 2 leituras de RAM, manda a mensagem 0xB0000005 a cada 10 disparos).
- Estado por footswitch em 0x80CBEA (contador + estado). Argumento das ações: 0 = toque curto, 1 = segurar.

| Footswitch | Pino (pressionado = 0) | Ação (tabela em 0x80C04C) |
|---|---|---|
| **A** | 0x22000 | 0xC138D1 |
| **B** | 0x21800 | 0xC13965 |
| **C** | 0x14800 | 0xC139FD |
| **B+A** | — | 0xC13B05 |
| **B+C** | — | 0xC13A95 |

## LEDs
- Palavra de 16 bits em 0x80CB70 (`leds_atualizar`, enviada ao 74HC595 por `FUN_00831868`).
- Bits dos footswitches A, B, C = 3, 0, 10 (tabela 0x80C069).
- No LIVE mostram as seções 10, 11 e 12; no PRESET, o preset ativo.

---
*Origem: dividido em 07/12/2026 a partir de `docs/pedal-usb-sysex-presets.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).*
