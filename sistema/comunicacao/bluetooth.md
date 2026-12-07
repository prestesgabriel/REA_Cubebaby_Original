# Bluetooth (análise offline)

Como o Bluetooth liga e desliga, o que ele transmite hoje e se dá para usá-lo para o Studio conversar com o pedal sem cabo.

> Regras e estado atual: [`AGENTS.md`](../../AGENTS.md). Registro: `docs/descobertas/15-bluetooth.md`.

## Resumo (análise offline de 2026-11-29) [VERIFICADO]

| Pergunta | Resposta |
|---|---|
| Liga e desliga pelo pedal? | sim: **segurar B+A** (~1,3 s) [VERIFICADO no código e no pedal, 30/11] |
| O que transmite? | só **Bluetooth Clássico** (nome `"CubeBaby"`): áudio A2DP, HFP/AT e um teste |
| Conecta no WebApp por Web Bluetooth? | **não**: o pedal original não tem BLE (Web Bluetooth no Chrome só fala BLE) |
| Dá para usar SPP para o Studio? | **talvez, no firmware novo**: o caminho existe, mas o ponteiro do tratador está vazio |

## Como liga e desliga
- **No modo normal** (modo `3` = `FUN_00c124ac`, tabela `0xC46F20`), `FUN_00c46c08()` sempre inicia `bt audio server` (`FUN_00c20adc`) e as 3 tarefas BT (`bt_isr_bh`, `task bth`, `task btc` em `FUN_00c124d0`).
- **Pelo pedal (segurar B+A, ~1,3 s):** alterna o flag 0x80C04A (começa em 1); o laço de controle derruba as conexões e chama `FUN_00c4d6fc(0,0)` (desligado) ou `(1,2)` → valor 3, que bate com o HCI Write_Scan_Enable (1 = visível, 2 = conectável) [VERIFICADO no código e no pedal, 30/11: Gabriel confirmou].
- **Ao sair do modo `3`:** `FUN_00c12564()` encerra as 3 tarefas e desliga o bloco `0xb` (`FUN_00806294(0xb)`), e `FUN_00c20b7c()` para o `bt audio server`.
- **Controles individuais existem:** `FUN_00c12848(1/0)`, `FUN_00c12720()`, `FUN_00c126a4(3,1)`.

## O que transmite hoje
Apenas **Bluetooth Clássico** (nome `"CubeBaby"` em `0xC486A4`, `FUN_00c120c0`):

| Perfil | Rotinas |
|---|---|
| áudio **A2DP** (`SL_A2DP`) | `FUN_00c20d6e` → decodifica e mistura via `FUN_00c240c2` |
| **HFP/AT** | `FUN_00c1b35c`, incl. `AT+VGS=` → `FUN_00c484fc` |
| teste `'slt'` | `FUN_00c12000` |

## Dados para o WebApp (Studio)
- **BLE (`SL-BLE`):**
  - o texto em `0x487AD` não tem nenhuma referência no `.up` nem na `RAM1`;
  - `FUN_00c12d54` / `FUN_00808fe8` não tratam eventos LE (`0x3E`) nem há GATT/BLE MIDI;
  - como Web Bluetooth no Chrome só fala BLE, o pedal original **não** conecta no WebApp por Web Bluetooth.
- **SPP (`SL_SPP`):**
  - registro SDP em `0x10FA2` e roteamento em `FUN_00c1a010` → `FUN_00c1a1bc`, que chama o ponteiro em `0x0080DD00` (envio via `FUN_008073b8`);
  - porém `0x0080DD00` nunca é preenchido e vale `0x00000000` nas 2 leituras reais de RAM (`backup\ram-medicao-20261128\`); o `sysex_tratador` só tem 1 chamador (`FUN_008316f4`, USB-MIDI);
  - **no firmware novo**, se o `SL_SPP` parear como porta serial COM, registrar um tratador em `0x0080DD00` permite enviar e receber os quadros do Studio sem cabo USB (via Web Serial no desktop ou pela ponte `servidor.js`).

---
*Origem: parte do manual central do Workspace (`CLAUDE.md`), movida em 2026-11-29 e atualizada desde então; original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`.*
