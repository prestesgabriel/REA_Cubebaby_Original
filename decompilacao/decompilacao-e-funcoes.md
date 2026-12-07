# Decompilação (v6), funções e scripts de análise

Como o firmware foi decompilado, quais funções já têm nome confirmado, como refazer a decompilação e o que já se sabe dos módulos do código.

> Regras e estado atual: [`AGENTS.md`](../AGENTS.md). Índice dos scripts: [`LEIA-ME.md`](LEIA-ME.md).

## Decompilação: usar a v6

| Item | Valor |
|---|---|
| Arquivo | `decompilacao\decompilado-v6-nomeado-20261128.c` (~3 MB; **buscar com Grep, nunca ler inteiro**) |
| Resultado | **2819 funções, 0 falhas, 2 erros de p-code** |
| Projeto Ghidra | `tools\proj\cube_v5_completo` (atualizado e salvo) + scripts `sistema\base\ApplyNames.java` e `AddRomFuncs.java` |
| Pendências | 4 pontos na ROM (0x25470; 3 no meio de `FUN_0006307c`, provável tabela de saltos) e o código do boot que só existe ao ligar (abaixo) |
| Versões antigas | v1 `cube_0xbfff00`, v2 `cube_v2_ram`, v3 `cube_v3_decifrado`: têm endereços ou trechos errados (ver [`obsoletos/LEIA-ME.md`](obsoletos/LEIA-ME.md)) |

### As 34 funções nomeadas (só as VALIDADAS)

| Área | Nome (endereço) |
|---|---|
| Boot e ROM | `rom_reset` (0x40), `boot_entrada_HLKJ` (0x810100), `rom_memset` (0x68C24) |
| Flash | `flash_ler/gravar/apagar_setor` (0x804030/0x804092/0x8040DA) |
| SysEx e presets | `sysex_tratador` (0xC49CB8), `preset_salvar_log` (0xC49F1C), `controle_laco_live_preset` (0x8314E0), `preset_aplicar_no_dsp` (0x831E9C), `leds_atualizar` (0x8319CC) |
| Amp e IR | `amp_carregar_bloco_flash` (0x831504), `ir_carregar_slot_flash` (0x831528), `amp_processar` (0x8328F0), `amp_curva_buscar` (0x8327C8), `amp_clipper_suave` (0x832860), `amp_biquad_final` (0x83276C) |
| Filtros | `biquad_cascata_5coef` (0x80A5CE), `biquad_cascata_7floats` (0x80A59C) |
| Efeitos | `delay_mod_processar` (0x832484) |
| Afinador | `tarefa_afinador` (0x83568E), `afinador_achar_nota` (0x833BF4), `criar_tarefa_afinador` (0xC4D748) |
| Módulos | `modulo_dinamica_comando` (0xC47670), `eq10_calcular_biquads` (0xC3C4FC), `modulo_enviar_param_a..i` (0xC4BB30..0xC4C0AC) |

### Como refazer
- Projeto `tools\proj\cube_v5_completo`:
  - preScript `sistema\base\BuildMap3.java` com a variável `RAM1_DUMP` = `backup\flash-dump-20261128-082838\mem04_0xfffcf9a0-0xfffd79a0.bin`;
  - preScript `AddRom.java` com `ROM_DUMP` = `backup\rom\rom_0x00000-0x70000_passada1.bin`;
  - postScript `DecompAll.java`.
- **Instalação** (PC de Gabriel):
  - Ghidra em `C:\Users\prest\tools\ghidra_12.2_PUBLIC`, JDK 21 em `tools\jdk-21.0.13.1+2` (junção `tools\jdk21`);
  - **obrigatório** `JAVA_TOOL_OPTIONS=-Dapplication.settingsdir=C:\ghset`; sem isso o Ghidra aborta com "The data file must be inside the data dir";
  - `gh1.bat` = Ghidra headless (parâmetro = base).

### Código do boot que não aparece
- [VERIFICADO] As 6 chamadas para 0x811DDC-0x814690 vêm só de 3 funções do **bloco de boot RAM3** (0x81022C, 0x8109D8, 0x811C48).
- [SUPOSIÇÃO] Esse código existe só durante a inicialização e a área é reaproveitada depois; não é legível com o pedal ligado.
- **Não afeta o funcionamento normal** (amp, efeitos, presets, USB). Fica como pendência do boot.

### REA (para o CubeSuite, não para o firmware)
- REA (https://github.com/morluto/rea), instalado com OK de Gabriel: **não analisa o firmware** neste PC (recusa binário bruto ARM); serve para o CubeSuite.exe.
- [VERIFICADO] Instalados só em pastas próprias (sem instalador, sem admin, sem mexer no sistema):
  - **Node.js 26.13.1 LTS** portátil em `C:\Users\prest\tools\node` (zip oficial nodejs.org, 41.166.246 B, SHA256 e2edda75…a2474f1f7 conferido);
  - **rea-agents 6.10.1** em `C:\Users\prest\tools\rea` (npm oficial; o npm bloqueou scripts de instalação de pacotes opcionais como `frida`, que não são necessários);
  - ambiente: `decompilacao\uso-unico\rea-env.ps1`. **`rea setup` NÃO foi rodado** (alteraria configurações de Claude Code, VS Code, Codex etc.).
- [VERIFICADO] `rea doctor`: provedor Ghidra **disponível** com JDK 25 (`tools\jdk-25.0.5.1+2`; com JDK 21 o REA recusa) + `JAVA_TOOL_OPTIONS=-Dapplication.settingsdir=C:\ghset`. Outros provedores (IDA, Hopper, JADX, Kuna) ausentes, irrelevante.
- [VERIFICADO] **Funciona com o CubeSuite.exe** (PE x86): `rea analyze` na cópia `tools\csuite\CubeSuite_copy.exe` levou 188 s e devolveu a visão geral (base 0x400000, segmentos .text/.rdata/.data). Saída: `tools\rea_work\analyze_cubesuite.json`. Útil para seguir funções e referências do CubeSuite (`rea function`, `rea xrefs`, `rea decompile` com `--provider ghidra --json`).

## Funções e módulos úteis

- [VERIFICADO] **O firmware é uma cadeia de módulos:** 9 funções "enviar parâmetros alterados ao módulo" numa tabela em 0xC4C430 (c4bb30, c4bcc8, c4bda4, c4be2c, c4bea8, c4bf44, c4bfa6, c4bffc, c4c0ac).
  - Cada uma checa um flag de "sujo", trava um mutex (callback em +0x18, comandos 1=travar, 2=destravar), chama o manipulador do módulo (callback em +0x2c) com o comando 0x1000 (aplicar parâmetros) e destrava.

    | Comando | Significado |
    |---|---|
    | 0x1000 | aplicar parâmetros |
    | 0x1001 | reiniciar |
    | 0xa001/0xa002, 0xa100, 0xa200/0xa201, 0xa500 | vistos, sem significado lido |

  - Outras tabelas de ponteiros: 0xC4C38C (12) e 0xC4C4C4 (10).
- [VERIFICADO] **Equalizador de 10 bandas** (`FUN_00c3c4fc`): ganho em dB por banda (int8, 10 por linha, linha escolhida por param_2), frequência central em int16, Q = f/raiz(2), coeficientes biquad de 5 floats por banda (shelf nas pontas, peaking no meio). Chama funções fora da imagem (0x5F9F0, 0x5FA30, 0x5D068).
- [VERIFICADO] **Tarefas do sistema** (nomes no `.up` 0x49380+): "track task", "karaoke", "bt audio server", "bt_isr_bh", "task bth", "task btc", **"tuner"**. `FUN_00c4d748` zera 0xF70 B (estado do DSP) e cria a tarefa "tuner" (`func_0x00008ed0` = criar tarefa, prioridade 7) com `FUN_0083568e` = **afinador** (autocorrelação + bisseção; nota via `FUN_00833bf4`; ver [`dsp/afinador/afinador.md`](../dsp/afinador/afinador.md)).

### Filtros
- [VERIFICADO 2x] Filtros do amp (agora com o código):

  | Rotina | O que é |
  |---|---|
  | `FUN_0080a5ce` | cascata de biquads com 5 coeficientes por etapa e `y = b0x + b1x1 + b2x2 - a1y1 - a2y2` (confirma a convenção do simulador, antes só por estabilidade) |
  | `FUN_0080a59c` | mesma fórmula com **7 floats por etapa** (confirma o passo de 28 B da decimação, antes só pelos dados) |

### Endereços antigos convertidos
Achados em 2026-11-27 com a base errada, aqui convertidos para o endereço real (RAM2). Conversão por cálculo: arquivo = endereço − 0xBFFF00, depois o mapa de RAM2.

| Endereço antigo | Real | O que é |
|---|---|---|
| `FUN_00c0d8f4` | 0x833BF4 | `afinador_achar_nota` |
| `FUN_00c0cf28` | 0x833228 | linha de atraso de 900 amostras com interpolação linear |
| `FUN_00c0cff4` | 0x8332F4 | processador de modulação: LFO + mistura |
| `FUN_00c0c184` | 0x832484 | `delay_mod_processar`: linha circular de 16384 int16, 2 leituras com LFO, satura em ±32767, estéreo intercalado (relevante para a pergunta das saídas estéreo) |
| `FUN_00c47670` | (flash, endereço correto) | dinâmica, provável gate/compressor (limiares, razões, ataque/release; comandos 0x1000 processar e 0x1001 reiniciar) |

- **Processadores de modulação:** 0x8332F4, 0x8333A0, 0x83343C (tipo 2, phaser), 0x833540, 0x833650, 0x833754 (tipo 5, chorus); formas de onda do LFO em 0x8331D4/0x8331F4/0x8331F6; cada um escolhe o LFO por estado+4. A tabela desses ponteiros no arquivo (0x830790) não existe na RAM em funcionamento.

### Gravação de flash e configuração pelo app
- [VERIFICADO] Os envoltórios de gravação do app (`FUN_00c2023c`, `FUN_00c202c0`, `FUN_00c23818`) só gravam se `endereço >= constante` (piso de endereço): o app normal grava só na parte de dados, não na de código.
- Blocos de configuração:

  | Bloco | Validação |
  |---|---|
  | configuração | **CRC-16 com semente 0x9527** (`FUN_00c20024`) e marca `0x534C` em +0xFE (`FUN_00c23b80`) |
  | config salva | marcas `0xAA55`/`0xBB` e `0xA5` (`FUN_00c202c0`, `FUN_00c2ac50`) |

## Scripts de análise

Por setor desde 04/12 (`dsp\amp\`, `sistema\base\`, `sistema\presets\`, `sistema\comunicacao\` e `decompilacao\`); índice com a pasta e a função de cada um em [`decompilacao/LEIA-ME.md`](LEIA-ME.md).

| Assunto | Scripts |
|---|---|
| presets | `Dec.java` (decodifica o banco de presets), `Log.java` (linha do tempo do log no setor 0x72000) |
| mapas de memória | `BuildMap.java`/`BuildMap2.java`/`BuildMap3.java` |
| amps | `AmpChk.java`/`AmpRun.java`/`AmpSim.java`/`AmpRender.java` |
| boot, CRC e cifra | `Crc.java`/`Crc2.java`, `BootChk.java`, `Cifra.java`/`MkRam1.java` |
| RAM e CPU | `RamCmp.java`, `CycleCount.java` |
| decompilação | `DspReport2.java`, `FuncSig.java`/`SigCmp.java`, `ListIns2.java` |

---
*Origem: parte do manual central do Workspace (`CLAUDE.md`), movida em 2026-11-29 e atualizada desde então; original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`.*
