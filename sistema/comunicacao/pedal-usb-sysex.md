# Hardware, pedal no PC e SysEx do modo normal

O que tem dentro do pedal, como ele aparece no PC, como ler código, RAM e ROM por SysEx e como são as conexões USB e de áudio.

> Presets e estado LIVE/PRESET: [`sistema/presets/presets.md`](../presets/presets.md). Footswitches: [`sistema/controles/footswitches.md`](../controles/footswitches.md).

## Hardware (fotos do pedal de Gabriel)

| Componente | O que é | Rótulo |
|---|---|---|
| U4, QFN-48 | processador: `WS102 / 00B.CN2 / A.PP2A3100 / A.2010.N48` | [VERIFICADO] |
| — | cristal de 24 MHz, antena Bluetooth impressa, bateria DTP603040 3,7 V 780 mAh, dois micro-USB | [VERIFICADO] |
| HCF4051 | mux analógico de 8 canais | [VERIFICADO] |
| 74HC595D | registrador de deslocamento; aciona os LEDs por GPIO (`FUN_00831868`, `plano-firmware-novo.md` item 9) | [VERIFICADO no código] |
| CI de 8 pinos sem marcação, ao lado do U4 | provavelmente a flash | [VERIFICADO] que existe; [SUPOSIÇÃO] que é a flash |
| serigrafia sob J12 | 普通版本 / AC版本 / BASS版本 | [VERIFICADO] |

- [SUPOSIÇÃO] **WS102 é da SmartLink (慧联)**: o 52audio.com o lista nessa seção, sem especificações. SDK e datasheet são desconhecidos; núcleo (dual Cortex-M4 r0p1, FPv4-SP), RAM (~224 KB até ~0x838000) e mapa de memória já foram verificados no pedal ([`cpu-e-ram.md`](../base/cpu-e-ram.md) e [`memoria-up-boot-e-variantes.md`](../base/memoria-up-boot-e-variantes.md)).
- **Jieli:** o projeto trata o chip como **não Jieli** e por isso não aplica `.fwsc`, `jl-uboot-tool` nem as ferramentas do UltraRig e do FM-1. A base é a marcação WS102 e a pista da SmartLink. Como a marcação de um chip pode não revelar a origem dele, reabrir a questão se surgir evidência (VID:PID, disco "UBOOT"). Até lá, não usar ferramentas Jieli no pedal.
- [RELATO] Numa unidade LEKATO, trocar o resistor de bias da entrada (~20 kΩ por 1 MΩ) abriu o som: https://ameblo.jp/kutakap/entry-12892069515.html . Pode ser particular daquela unidade. Testar antes com um buffer externo. Abrir o pedal envolve bateria de lítio e pode anular a garantia.

## Pedal de Gabriel no PC

| Item | Valor |
|---|---|
| USB [VERIFICADO] | **VID 0x301A, PID 0x5555**, composto: USB-Audio + USB-Midi; sem disco no modo normal. Exige cabo de dados (cabo só de carga não aparece) |
| Identidade [VERIFICADO] | consulta 0x11 respondida: `SINCO-CubeBaby` + `01 13 14 15 16 17 18 19`, idêntica à captura da comunidade. Não revela target nem versão |
| Versão | **normal** com firmware A: provado pelos dumps do código (0 B diferentes de A; B e C diferem em dezenas de milhares de bytes) |

- A identidade e a constante de configuração (mem 0 @0x2100, `01 00 00 00 3e 4e …`, = `.up` desl. 0x48808; identidade = desl. 0x48824) são iguais em A, B e C e **não distinguem a variante**.
- **Backups principais** (só leitura; MANIFEST/SHA256 nas pastas):

  | Pasta | Conteúdo |
  |---|---|
  | `backup\20261127-185728` | inclui os presets personalizados de Gabriel daquela data |
  | `backup\20261128-080134`, `backup\20261129-080816` | backups de dados |
  | `backup\flash-dump-20261128-073728` | código (mem 4) |
  | `backup\flash-dump-20261128-080038` | dados (referência) |
  | `backup\rom\` | ROM |
  | `backup\rom-modo-c-20261129\` | flash inteira |
  | `backup\pre-atualizacao-20261129\` | antes da atualização/recuperação |

- [VERIFICADO + RELATO] **Padrão de fábrica do banco** (reset do CubeSuite; em 2026-11-27 Gabriel usou o reset, o que explicou a mudança do banco naquele dia):
  ```
  07 07 09 05 34 41 14 1e 07 04 01 01 01 00 00 00 | 04 02 05 05 2c 46 17 1e 07 05 01 01 01 00 00 00 | 01 07 07 05 34 6f 14 0c 05 02 01 01 01 00 00 00
  ```
- **Ferramentas de leitura** (do Workspace): `ferramentas\cube-identify.ps1`, `cube-backup.ps1`, `cube-read.ps1 -Ranges "0xEND:TAM,..." [-Mem 4]` (só 0x23), `cube-dump.ps1 [-Mem 4 -Start -End]`, `legado\rom-dump.ps1`.

### Como ler código, RAM e ROM [VERIFICADO]

- **SysEx 0x23 mem 4:** deslocamento = endereço alvo − 0x834660 (mod 2^32).
  - Dump do firmware (0xC00000-0xC7B218, 504.344 B): `cube-dump.ps1 -Mem 4 -Start 0x3cb9a0 -End 0x446bb8` (3 leituras idênticas, SHA256 e2a30308…).
  - Teste de sanidade (16 B em 0xC00700, deslocamento 0x003CC0A0):
    - quadro `f0 00 32 0d 41 00 00 00 02 20 01 73 01 00 02 00 00 4f 00 f7`
    - resposta `70 47 00 bf 78 01 80 00 60 15 80 00 84 01 80 00`
- **Mem 0:** o código (< 0x60000) **não** é legível: o tratador não preenche a resposta (devolve lixo do buffer). A leitura deve começar alinhada em 0x60000 ou acima (um bloco que começa antes devolve lixo).
- [VERIFICADO 2x, 2026-11-28 ~08:45, com OK de Gabriel] **A ROM do chip é legível por mem 4.**
  - 16 B em 0x68C24 (deslocamento 0xFF8345C4), lidos 2 vezes, idênticos: `1f 2a f0 b5 03 46 1b d8 1a 44 93 42 1d d1 f0 bd` = `cmp r2,#31; push {r4-r7,lr}; mov r3,r0; bhi; add r2,r3; cmp r3,r2; bne; pop {r4-r7,pc}` (início típico de memset, como esperado pelo uso). Pedal seguiu normal.
  - [VERIFICADO 2x] `backup\rom\rom_0x00000-0x70000_passada1.bin` e `..._passada2.bin` (458.752 B; SHA256 idênticos 67d2b2d6…). Cada bloco de 64 KB lido 2x com hashes iguais (log em `backup\rom\rom-dump-log.txt`).
  - Conteúdo real até 0x68DC0; 0x70000-0xBFFFF lido = só zeros (área vazia ou não mapeada). O bloco 0xC0000-0xDFFFF não foi lido (desnecessário). Pedal seguiu normal.
  - [VERIFICADO] 940 de 942 chamadas do firmware para a ROM vão para < 0x70000 (cobertas); as 2 restantes (0x89B16, 0xDF732, 1x cada) caem em zeros: falsos positivos ou código morto.

## SysEx do modo normal

Tratador = `FUN_00c49cb8` (`sysex_tratador`). [VERIFICADO no código]

| Tipo | Memória | O que faz |
|---|---|---|
| 0x11 | — | responde constante (identidade) |
| 0x12 | — | responde constante `01 00 00 00 00 00` (só leitura, inofensivo) |
| **0x23 ler** | mem 4 | memcpy de (0x834660 + endereço), **sem limite** |
| | mem 5 | presets |
| | mem 0 | 0x2100 = constante; 0x3000 = loopback; 0x30000 = banco; **>= 0x60000 = flash**; abaixo disso NÃO preenche a resposta (devolve lixo do buffer) |
| **0x22 escrever** | mem 4 | RAM (0x834660 + endereço), **sem limite** |
| | mem 5 | presets |
| | mem 0 | >= 0x60000 grava flash; 0x3000 loopback; 0x30000 banco |
| **0x21 apagar** | só mem 0 | só **endereço >= 0x60000**; apaga 4 KB |
| outros (inclui 0x24) | — | respondem `00 59 00 01 00 00 01 fe` e não fazem nada (idêntico ao que o pedal respondeu) |

- ⇒ **O SysEx normal não consegue apagar nem gravar o código.**
- ACK de sucesso = `... 00 ff`. Uma escrita pode parecer recusada e mesmo assim ser aplicada [RELATO]; o ACK é fixo e não prova a gravação: **sempre reler**.
- [VERIFICADO 2x nas instruções do `sysex_tratador`] **Formato:**
  - apagar 0x21 = mem(1)=0 + endereço(4 LE), só mem 0 e >= 0x60000, apaga 4 KB;
  - gravar 0x22 = mem(1) + endereço(4) + tamanho(3) + dados (dados no byte 14 da mensagem: `r5 = r4+6`, `r5+8`);
  - a resposta é um **ACK fixo** (`00 59 00 01 00 00 00 FF`, constante no `.up` 0x4884C) que **não confirma** a gravação ⇒ o script relê 2x e compara.
- [VERIFICADO na ROM, 30/11] A escrita 0x22 na mem 4 copia com `FUN_00068bc0` (memcpy da ROM): **até 31 B, byte a byte, do byte baixo para o alto**. Trocar um ponteiro de 4 B em uso passa por valores intermediários inválidos; trocar só 1 byte é atômico (`cube-twin-ram.ps1` usa 0x825ED9).
- **Repositórios de referência** (inspecionar antes de usar): https://github.com/pferreir/cuvave-midi , https://github.com/MrGariZack/cubecontrol , https://github.com/walbertfreitas/cubebaby-editor (do modelo **AC**: o mapa dele não vale para este pedal). Fonte [RELATO]: https://www.breezy.com.br/cubebaby/

### Bytes de referência lidos do pedal (mem 4)

| Endereço | Bytes |
|---|---|
| 0x8073B8 (seção decifrada) | `2d e9 f0 41 0c 46 15 46 ff f7 ce ff 07 46 d0 b9` |
| 0x804030 (= arquivo 0x2230) | `03 4b 5b 68 c3 f5 40 03 19 44 64 f4 c1 b5 00 bf` |

### Quadros 0x24 (SÓ REGISTRO: opcode proibido, não enviar)

[PREPARADO, NÃO ENVIADO] `ferramentas\legado\cube-sum.ps1` gera o quadro 0x24 (modo "só mostrar", sem abrir a porta; `-Send` envia SOMENTE 0x24). Tabela das somas esperadas por bloco de 0x1000: `decompilacao\saidas-texto\somas16-up-por-bloco.txt`.

| Teste | Quadro | Soma esperada |
|---|---|---|
| (A) `0x6731C` tam 20 | `f0 00 32 11 49 00 00 00 00 1c 66 19 00 40 02 00 00 00 2c 01 f7` | 0x07FC (igual no dump e no `.up`) |
| (B) código `0x4000` tam 4096 | `f0 00 32 11 49 00 00 00 00 00 00 01 00 00 00 04 00 00 5e 02 f7` | 0x440D (do `.up`) |

## Conexões e interface de áudio

Análise de 30/11; ferramenta `sistema/comunicacao/usb-descritores.js`.

### USB do app: um único dispositivo [VERIFICADO no `.up`; bate com o enumerado no PC]

Configuração em 0xC0A198, 281 B, alimentado pelo barramento (100 mA), 5 interfaces:

| Interface | Detalhe |
|---|---|
| controle de áudio | — |
| **PC → pedal** | **estéreo, 16 bits, 48 kHz** (EP 0x02, isócrono síncrono, 192 B/ms), destino "Speaker" (0x0301) |
| **pedal → PC** | **1 canal, 16 bits, 48 kHz** (EP 0x82, 96 B/ms; origem declarada como "Line connector" 0x0603 de 2 canais) |
| controle de áudio do MIDI | — |
| **USB-MIDI** | EP 0x83/0x03, 64 B |

- Não há segunda configuração USB no app: o firmware só sabe ser um dispositivo. A ROM tem outro conjunto (modo C: armazenamento 0x301A:0x6800; e um modelo armazenamento + áudio + HID que o app não usa).
- Textos: "USB-Audio", "USB-Midi", "UsbSofDetectTimer", "CardReader" (resposta SCSI).
- [RELATO, guia em português cuvave.com.br, 27/05/2026] O painel tem **uma** porta USB (carga, interface de áudio, CubeSuite e IRs) e uma saída **"Phone recording"** para gravar no celular com o cabo que vem junto: no pedal de Gabriel é a 2ª micro-USB "de áudio", ou seja, uma saída analógica e não um 2º dispositivo USB (coerente com o firmware). O guia fala em 48 kHz/24 bits; os descritores dizem 16 bits [VERIFICADO].

### Áudio do PC → saída do pedal [VERIFICADO no código]
- Com o PC tocando, `FUN_00809bfc` mistura o áudio do PC (estéreo) com a guitarra processada (mesmo nível, limite ±1,0) antes da saída; sem áudio do PC, sai só a guitarra.
- Como o L/R do PC passa, a saída de fone é estéreo [SUPOSIÇÃO forte; a guitarra em si é mono duplicada].

### Pedal → PC (gravação) [VERIFICADO no código + 2 leituras de RAM]
- O objeto USB (0x826138; ponteiro em 0x80D730) tem **modo ativo em +0x530** e **pedido em +0x531** (`FUN_0080bb58` aplica o pedido a cada bloco).

  | Modo | O que vai ao PC |
  |---|---|
  | **4** | guitarra processada (**padrão ao ligar**: `FUN_00c46a78` põe 0x404; nas 2 leituras = 4) |
  | **3** | guitarra processada |
  | **5** | mistura guitarra + áudio do PC (enviada depois de `FUN_00809bfc`; SUPOSIÇÃO forte) |
  | 2 | guitarra limpa (antes dos efeitos): o código existe, mas nada pede esse modo neste firmware |
  | 1 | só o áudio do PC: idem |

- **Comando: SysEx de escrita na memória 0, endereço 0x3000, 1 byte** (`sysex_tratador`): 0 → modo 3, outro valor → modo 5; o byte fica em 0x80C049 (1 nas leituras). O Studio ainda não usa este comando (opcode a conferir antes do 1º envio, regra 2).

### Bateria e energia [VERIFICADO no código / SUPOSIÇÃO no significado]
- A gestão de energia (`FUN_00c266fc`) usa limites **3.100, 3.300 e 4.600 mV** (0xC1C, 0xCE4, 0x11F8).
- LEDs na palavra 0x80CB70:

  | Bit | O que é |
  |---|---|
  | **0x80** | **LED azul do Bluetooth** [SUPOSIÇÃO forte: `FUN_008318e4` apaga com 0x80C001 = 0, pisca quando o estado `FUN_00806fa0` é < 5 e fica aceso acima; o guia diz "pisca aguardando conexão, aceso conectado"] |
  | 0x100 | estado em 0x80C8F0+1 (estrutura da gestão de energia), gravado por `FUN_00c266e0` (SUPOSIÇÃO: carregando) |

- Bateria 780 mAh, até ~6 h, carga ~2 h com 5 V/2 A e uso durante a carga [RELATO, guia]. A chave liga/desliga não aparece no código (SUPOSIÇÃO: corta a bateria no hardware).

---
*Origem: dividido em 07/12/2026 a partir de `docs/pedal-usb-sysex-presets.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).*
