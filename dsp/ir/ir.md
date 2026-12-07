# IR (gabinete)

> Dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).

## Bloco de IR
- **Numeração:** `protocolo.js`, `cube-write-sector.ps1` e `UpTool.java` usam IR **0-7** (0x69000-0x70000); o Studio e o seletor falam em IR/cab **1-8** (cab n = IR n−1). Há um 9º setor em 0x71000 (aparece como "ir8" nos backups), fora das travas de gravação.
- **CORREÇÃO [VERIFICADO no .up, 8 slots]: o bloco de IR na flash tem 2056 B** (flag u32 + ganho float + 512 amostras float; último valor não zero no byte 2052-2055, zeros depois). Isto bate com o código (`ir_carregar_slot_flash` lê 0x807 B a partir de +1). O "2052" citado antes é ganho + amostras (o trecho 0x768.. do estado do DSP), sem o flag.
- RAM do IR que toca: estado+0x764 flag, +0x768 distance, +0x76C 512 amostras float (= slot da flash do cab ativo, 0 B de diferença). Saída × (1 − distance). Escrita travada em [0x768, 0xF6C) (`irRamWriteRequest`/`irRamReadRequest`).
- [VERIFICADO] Slots de IR do pedal têm o mesmo formato do .up (u32 flag + float ganho + amostras float): slots 3-5 com flag 1 e ganho 0,66-0,70; slots 0-2, 6 e 7 com flag 0 e ganho 0,5 / 0,49. Mas os bytes **não são iguais** aos blocos do .up (3700-4040 bytes diferentes por slot): o pedal tem IR diferentes dos de fábrica do .up, ou o .up não é o conteúdo atual.

## Reescrita em C (07/12/2026) [VERIFICADO 2x]
- `dsp/ir/ir.c` + `ir.h`: `ir_processar()` faz o mesmo que `FUN_00833130` (bloco) e `FUN_0080a66a` (convolução de 8 saídas por vez): histórico de 1.024 amostras (512 antigas + o bloco), 512 pontos somados na ordem k = 0..511 com produto e soma arredondados separadamente (`vmla.f32`), saída × (1 − ganho). Estado 1 = ligar: zera o histórico e devolve **o 1º bloco sem mexer**; estado 0 = passa direto.
- Teste `dsp/ir/teste/teste-ir.py`: (1) **bit a bit** contra o código de fábrica rodando no emulador ARM (`dsp/ir/teste/emulador.py`, ROM + RAM do backup + `.up` A): 0 amostras diferentes em 5 casos (cabs 1, 2, 4, 6 e 8; blocos de 128, 64 e 32); (2) convolução independente em float64: erro máximo 2e-6.
- Compilar com `-ffp-contract=off`.
