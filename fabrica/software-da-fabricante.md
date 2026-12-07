# Software da fabricante (CubeSuite, M-UPGRADE) e guias de terceiros

O que os programas oficiais (CubeSuite e M-UPGRADE) fazem, como o CubeSuite grava firmware e o que guias de outras pessoas contam.

> Regras e estado atual: [`AGENTS.md`](../AGENTS.md). Registro: `docs/descobertas/10-cubesuite-e-fontes.md`.

## Resumo

| Programa | O que é | Serve para este pedal? |
|---|---|---|
| **CubeSuite** | editor e atualizador oficial (Qt5, 32 bits, exe de 2026-04-22); suporta Cube Baby, AC e Bass | sim (é o que traz o `.up` A) |
| **M-UPGRADE v3.11.0614** | atualizador Jieli (Flutter + `upgrade_core.exe`) | **não**: não cita o Cube Baby |

## CubeSuite [VERIFICADO]

- Tem "Firmware Update" (arquivo local ou download). Textos: `http://47.107.244.214:7080`, `/resources/Update/Firmware/path.xml`, `/resources/Update/FirmwareList/` (conteúdo ainda não obtido). Mensagem "Use APP ota to upgrade".
- Servidor `47.107.244.214:7080` sem resposta (2026-11-27). A página oficial https://www.m-vave.com/download só oferece o CubeSuite.
- **Cópias analisadas:**

  | Versão | Onde | Uso |
  |---|---|---|
  | V2.8.6 | Área de Trabalho | a analisada no Ghidra: `C:\Users\prest\tools\csuite\CubeSuite_copy.exe`, projeto `cube_cubesuite`, saídas `decompilacao\saidas-texto\cubesuite-decompilado-1..7.txt` |
  | V2.8.10 | `Downloads\CubeSuite.zip` | usada por Gabriel; título com o pedal: `CubeSuite V2.8.10 - (Cube Baby, Ver=V0.0.1)` (esse número não distingue versões, SUPOSIÇÃO) |

  As duas trazem em `bin\up` só o `.up` A e `PD10.bin` (firmware de um Jieli AC791N de outro produto).

- **Pacote `.dat`** (`FUN_004fcd80`):
  - cabeçalho de 0x80 B com `Data Number` em 0x70, nº de entradas em 0x7B, checksum em 0x7C;
  - entradas de 0x80 B com checksum em +0x7C; campos +0x40/+0x44 (parte em claro), +0x70 offset, +0x4c tamanho codificado, +0x74 tamanho decodificado;
  - blocos XOR 0x59 (chave `YYYYYYYYYYYYYYYYUpdateFirmware`) + zlib;
  - a janela de abrir só lista `*.dat`, mas a lista interna usa os `.up` de `bin\up`.
- **Rotina de atualizar** (`FUN_005013d0`):
  - usa um **arquivo ini temporário `~calcTemp.ini`** com seções "FLASH n" (início, fim, tipo, tamanho de setor; mensagens "FLASH start/end address is empty", "All FLASH should be same type", "%s address not follow the last flash");
  - apaga **setor por setor** ("Erase sector failed,address=0x%.8X") e mostra barra de progresso;
  - grava `/Config/UpdateNotFinishedPath` (**retoma atualização interrompida**).
- **Verificação de compatibilidade:** compara o id do arquivo (número decimal em +0x2C do cabeçalho do pacote, `FUN_004fd300`) com o do dispositivo conectado. Se diferem, mostra "File not match the connected device,please confirm" e **cancela, a menos que Ctrl esteja pressionado ou o parâmetro "forçar" seja verdadeiro**. **NÃO usar esse desvio:** gravar firmware de outro modelo pode inutilizar o pedal.
- **Conexão e título:**
  - o checksum do envelope SysEx é a soma de 8 bits invertida (`~soma`), como já usado nos nossos scripts (`FUN_005037c0`);
  - estados do título: "No device connected", "Unknown device connected", "Connected - <nome>, Ver=V<versão>" e "Please enter update mode !" (quando `FUN_00502850` falha, isto é, o dispositivo está presente mas não em modo normal de aplicativo);
  - modelos reconhecidos incluem os ids 0x272B/0x272C;
  - o CubeSuite lê a **versão do pedal** e a mostra no título (confirmado no pedal de Gabriel na linha 8: `Ver=V0.0.1`).
- **Gravação por SysEx** (`FUN_00502560`):
  - blocos 0x22, ACK em até 10 s;
  - no fim, 0x24 como soma de 16 bits (pedido: mem(1) + endereço(4) + tamanho(4), `FUN_00503550`; resposta `FUN_00503810`);
  - os "Mystery1/2" do `cuvave-midi` são 0x24 sobre o IR ao vivo (mem 4, 0x764 tam 1; 0x768 tam 0x804);
  - checksum do envelope = `~soma8` (`FUN_005037c0`); somas esperadas: `decompilacao\saidas-texto\somas16-up-por-bloco.txt`.
- **0x24 no pedal (2026-11-27):** enviado 2x com OK (mem 0, 0x6731C, 20); o pedal respondeu `00 59 00 01 00 00 01 fe` = comando desconhecido (o `sysex_tratador` não trata 0x24); dumps antes/depois com 0 B de diferença em 0x60000-0x80000. **Não enviar de novo.**

### Laço de atualização (ainda não lido)
- **Não resolvido:** quais bytes SysEx exatos o CubeSuite envia para entrar em modo de atualização, apagar, gravar e reiniciar (`FUN_00500b60`, `FUN_00501a00`, `FUN_004fe880` chamam a rotina de atualizar; falta ler o laço de envio). Próximo passo offline.

## M-UPGRADE [VERIFICADO]
- Lê `.fwsc`, protocolo Jieli RCSP / `JieliHidOta` por HID/MIDI com autenticação.
- Sem firmware nem URLs; não cita o Cube Baby. "Force upgrade" pula a checagem de modelo e versão.

## Guias de terceiros [RELATO]
- **Fórum Musiquiatra:** o CubeSuite 2.7.3 lista 3 firmwares `*.up`; um usuário atualizou e o pedal mostrou "version B"; modo de atualização = ligar segurando C; gravar firmware do H8 trava o Cube Baby.
- https://www.scribd.com/document/672472557/Manual-de-atualizacao-Cuvave-Cube-Baby (atualizar ligando com um footswitch pisado).
- Lista oficial de firmwares (servidor fora do ar): `/resources/Update/Firmware/path.xml`.

---
*Origem: parte do manual central do Workspace (`CLAUDE.md`), movida em 2026-11-29 e atualizada desde então; original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`.*
