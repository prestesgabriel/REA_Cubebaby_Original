# IR (gabinete)

Último efeito da cadeia, depois do reverb: simula o alto-falante e a caixa com uma resposta ao impulso (IR) de 512 pontos.

| | |
|---|---|
| **Código original** | `FUN_00833130` (bloco) + `FUN_0080a66a` (convolução) |
| **Em C** | `ir.c`, `ir.h` — **igual ao original, bit a bit** |
| **Teste** | `teste/teste-ir.py` |

## Onde ficam os IRs

**Na flash**, um por setor de 4 KB:

| Faixa | Uso |
|---|---|
| 0x69000-0x70000 | 8 IRs (setores 0-7) |
| 0x71000 | 9º setor, aparece como "ir8" nos backups; fora das travas de gravação |

- **Numeração:** `protocolo.js`, `cube-write-sector.ps1` e `UpTool.java` usam IR **0-7**; o Studio e o seletor falam em cab **1-8** (cab n = IR n − 1).
- **Formato de cada bloco: 2056 B** [VERIFICADO no .up, 8 slots]

  | Posição | Campo |
  |---|---|
  | +0 | flag (u32) |
  | +4 | ganho ("distance", float) |
  | +8 | 512 amostras (float); a última termina no byte 2055, zeros depois |

  Bate com o código (`ir_carregar_slot_flash` lê 0x807 B a partir de +1). Os "2052 B" citados antes são ganho + amostras, sem a flag.

**Na RAM, o IR que está tocando** (= slot da flash do cab ativo, 0 B de diferença):

| Posição | Campo |
|---|---|
| estado+0x764 | flag |
| estado+0x768 | distance |
| estado+0x76C | 512 amostras float |

A escrita pelo Studio é travada em [0x768, 0xF6C) (`irRamWriteRequest` / `irRamReadRequest`).

**IRs do pedal × do `.up`** [VERIFICADO]: mesmo formato, mas **bytes diferentes** (3700 a 4040 bytes por slot). O pedal tem IRs diferentes dos de fábrica do `.up`, ou o `.up` não é o conteúdo atual.

| Slots do pedal | Flag | Ganho |
|---|---|---|
| 3-5 | 1 | 0,66-0,70 |
| 0-2, 6 e 7 | 0 | 0,5 / 0,49 |

## Como funciona [VERIFICADO 2x]

1. Copia o bloco para um histórico de 1.024 amostras (512 antigas + o bloco atual).
2. Convolução de 512 pontos, 8 saídas por vez, do fim do bloco para o começo. Cada saída soma os termos na ordem k = 0..511, com produto e soma arredondados separadamente (`vmla.f32`).
3. Quando o histórico enche, as 512 amostras mais novas voltam para o começo.
4. Saída × (1 − ganho).

| Estado (+0) | Comportamento |
|---|---|
| 0 | desligado: passa direto |
| 1 | ligar: zera o histórico e devolve **o 1º bloco sem mexer** |
| 2 | ligado |

## Reescrita em C (07/12/2026)

- `ir_processar()` faz o mesmo que o original, com o mesmo bloco de estado. Compilar com `-ffp-contract=off`.

| Teste | Resultado |
|---|---|
| **Bit a bit** contra o código de fábrica num emulador ARM (`teste/emulador.py`, ROM + RAM do backup + `.up` A) | **0 amostras diferentes** em 5 casos (cabs 1, 2, 4, 6 e 8; blocos de 128, 64 e 32) |
| Convolução independente em float64 | erro máximo 2e-6 |

---
*Origem: dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md`; antes, parte do `CLAUDE.md` movida em 29/11 (original em `backup/docs/pre-reorganizacao-20261129/CLAUDE.md`).*
