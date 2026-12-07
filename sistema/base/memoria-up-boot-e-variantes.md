# Mapa de memória, arquivo .up, boot e firmwares A/B/C

Onde cada parte do firmware fica na memória do pedal, como é o arquivo `.up`, o que o boot confere antes de rodar e o que muda entre as três versões da fabricante (A, B e C).

> Regras e estado atual: [`AGENTS.md`](../../AGENTS.md). Registro das provas: `docs/descobertas/02` e `03`.

## Mapa de memória (`cubebaby_A_20220706.up`) [VERIFICADO]

| Origem | Onde roda |
|---|---|
| ROM do chip (lida do pedal) | 0x000000-0x068DC0 |
| arquivo 0x0410-0x2100 | RAM3 0x810000-0x811CF0 (carregador do boot) |
| arquivo 0x2200-0x2230 | cabeçalho "TB20", não carregado |
| arquivo 0x2230-0x5200 | RAM1 0x804030-0x807000 |
| arquivo 0x5200-0x9200 (**cifrado**) | RAM1 0x807000-0x80B000 (decifrado; só legível na RAM do pedal) |
| arquivo 0x9200-0xA200 | RAM1 0x80B000-0x80C000 |
| arquivo 0xA200-0x12100 | RAM2 0x830400-0x838300 (0x830400-0x830C00 vira buffer em funcionamento) |
| resto do arquivo | flash: endereço = deslocamento + 0xBFFF00 |

- **Endereço da flash** para o SysEx mem 0 e o modo C = deslocamento do `.up` − 0x100.
- **Outras áreas:** periféricos em 0x40000000; SCS/NVIC do Cortex-M em 0xE000xxxx. A RAM real termina perto de 0x838000 (ver [`cpu-e-ram.md`](cpu-e-ram.md)).

### Provas de cada região

| Região | Prova |
|---|---|
| RAM3 (arquivo 0x410-0x2100 → 0x810000-0x811CF0, 70 funções) | (1) cabeçalho HLKJ do `.up`: 0x104 = carga 0x810000; 0x108 = entrada 0x810101; 0x10C = origem 0x310 (+0x100 = 0x410); 0x110 = tamanho 0x1CF0. (2) com esse endereço, 74 chamadas caem em funções conhecidas (melhor alternativa: 8). Provavelmente o carregador do boot |
| RAM1 [VERIFICADO 2x] | as 2 leituras do pedal são idênticas (0 B). 0x804030-0x807000 e 0x80B000-0x80C000 = arquivo (0 B dif.). 0x804000-0x80402F = zeros (cabeçalho não carregado). **0x807000-0x80B000 = código decifrado** (129 push, 62 bx lr), diferente do arquivo cifrado |
| RAM2 [VERIFICADO 2x] | 16 chamadas em entradas conhecidas (ruído 2), 7 ponteiros em PUSH e leitura da RAM: 0x830C00-0x834000 = arquivo nas 2 leituras. Mudanças entre leituras só em buffers e variáveis (0x830AB4-0x830BB0; 0x836xxx a cada 0x40 B). O limite superior exato (0x12100) é aproximado |

- **CORREÇÃO:** as 30 "funções" que o Ghidra via em 0xC00000-0xC02100 estavam no endereço errado; as "14 funções da biblioteca 0xB0xxxx" eram falsos positivos (vinham da seção cifrada lida como código). **Não há biblioteca 0xB0xxxx faltando.**
- **Cabeçalho "TB20"** (arquivo 0x2200, 0x30 B, não carregado), duas seções (os mesmos valores aparecem no cabeçalho HLKJ, 0x170-0x17C):

  | Seção | Campos |
  |---|---|
  | RAM 0x806000, 4 KB, arquivo 0x4200 | [0x806000, 0x806001, 0x4100, 0x1000, 0x57D2] |
  | seção cifrada, arquivo 0x5200 | [0x5100, 0x4000, 0x807000, 0x81E6] |

### Rotinas úteis (ROM e RAM) [VERIFICADO]

| Endereço | O que é |
|---|---|
| início da ROM | **tabela de vetores do Cortex-M**: pilha inicial 0x806000, **Reset = 0x41 (início em 0x40 da ROM)**, NMI 0x67639, HardFault 0x6763B... A ROM quase não tem textos (biblioteca sem mensagens) |
| 0x68C24 | ROM: memset (237 chamadas) |
| 0x68CAA | ROM: cópia (tipo memcpy) |
| 0x5D068 / 0x5F9F0 / 0x5FA30 | ROM: usadas pelo EQ de 10 bandas |
| `0x00804030` | primitiva de flash em RAM: ler (dst, endereço, tamanho) |
| `0x00804092` | primitiva de flash em RAM: gravar (origem, endereço, tamanho, 0\|1, 1) |
| `0x008040DA` | primitiva de flash em RAM: apagar setor (endereço, 1) |
| `0x00806138` / `0x008060BC` | registradores de energia (`FUN_00c262da` calcula as tensões dos reguladores) |

## Arquivo `.up` [VERIFICADO]

Arquivo `CubeSuite/bin/up/cubebaby_A_20220706.up`, **504.600 bytes**, SHA256 `d99a9bc4…bd743` (igual nas cópias da Área de Trabalho, Downloads e no zip A/B/C).

| Item | Valor |
|---|---|
| Magic | `CONFIG\0\1` em 0x0; cabeçalho de 0x100 bytes; `55 AA` em 0xFE |
| Palavras do cabeçalho | 0x0C = 9; 0x10 = 0x7B218 (tamanho − 0x100); 0x14 = 0xACDE |
| Campo 0x14 | **CRC-16/CCITT-FALSE** (poly 0x1021, init 0xFFFF, sem reflexão, xorout 0) do corpo, de 0x100 até o fim; confere nos 3 firmwares (A, B, C). Scripts `sistema\base\Crc.java`, `Crc2.java` |
| Tags | `HLKJ` em 0x100, `PMUCF` em 0x300, `VER-20191115` em 0x850 |
| Textos | nomes de tarefas de RTOS, `SL-BLE`, `USB-Audio`, `USB-Midi`, `CardReader`, `SINCO-CubeBaby`, comandos `AT+`; `0:\sl_update_root.bin` e `0:\sl_update.upd2` (região de 0x1FFA). Sem "AC" nem "Bass". Termina com os floats 1.0, 12000.0, 16000.0 |
| Cifra | nenhuma aparente no geral (entropia 3,8), exceto a seção cifrada (arquivo 0x5200-0x9200, entropia ~7,8) |
| Núcleo | Cortex-M, Thumb-2 com FPU de precisão simples |
| Clock provável | constante 0x02DC6C00 = 48 MHz |

- **Base de carga = 0x00BFFF00** (arquivo inteiro): deslocamento 0x100 = endereço 0x00C00000; endereço = deslocamento + 0xBFFF00.
  - Prova: 66 ponteiros ímpares em PUSH (bases vizinhas: 1 a 4), 11 ponteiros exatos em textos (vizinhas: 0 a 1), e o Ghidra com essa base referencia 6 textos ("karaoke", "bt audio server", "task bth"...).
  - A base 0x00800000 da suposição antiga está **errada** para o código.
- **Mapa do chip** (pelos 3570 `ldr` literais do código): flash, código e constantes em 0x00C00000+; **RAM em 0x00800000-0x00840000** (não 0x2000xxxx); periféricos em 0x40000000; SCS/NVIC em 0xE000xxxx.
- **Dados de áudio:** IR de fábrica em 8 blocos de 0x1000 B em 0xC69000...0xC70000 (formato em [`dsp/ir/ir.md`](../../dsp/ir/ir.md)); as tabelas de float em 0xC60004-0xC68600 são os blocos dos 9 amps.
- **Espaço zerado** (zero na imagem não é necessariamente espaço livre):

  | Faixa | Situação |
  |---|---|
  | flash `0x4EEBC-0x5FFFF` (CPU `0xC4EEBC-0xC5FFFF`), 69.956 B | conferido 2x em 01/12; `0x50000-0x5FFFF` confirmado livre em L1 e usado pelo `patch.js` |
  | ~43 KB em `0x70908-0x7B100` | se sobrepõe a setores de sistema: não usar sem mapear |
  | buracos de 2-8 KB entre módulos; 31 KB em 0x32523-0x3A100 | não mapeados |

- `HLKJ` pode ser 慧联科技 (SmartLink): pista; o modo C se identifica como "SMTLINK DEVICE".
- **Outros arquivos em `CubeSuite/bin/`:**

  | Arquivo | O que parece |
  |---|---|
  | BFI, EAE, H8, MICRORIG, BBIF, BCIF, BFIN, MKB | baixa entropia: bancos de presets ou parâmetros |
  | `BOR.bin` | começa com nomes de presets em ASCII |
  | `Synth.bin` | entropia 7,3, floats |
  | `up/PD10.bin` | entropia 7,9: provavelmente cifrado ou comprimido |

## Cadeia de boot e verificações

Fonte: decompilado v6 (ROM lida do pedal + RAM3/RAM1) e `sistema\base\BootChk.java` (conferido nas versões A, B e C).

| Etapa | Rotina | O que confere |
|---|---|---|
| 1. ROM | `FUN_00067b78` | cabeçalho HLKJ e seção de boot (CRC-16) |
| 2. Boot em RAM3 | `FUN_00811064` | seção 0x806000 (CRC-16 com o campo 0x57D2) |
| 3. Seção 0x806000 | `FUN_008064f8` | nada: decifra e copia a seção cifrada, RAM1 0x80B000.. e RAM2 sem CRC |
| 4. Atualizador por arquivo | `FUN_008109d8` | carrega `0:\sl_update_root.bin` se detectar mídia |

1. **ROM (`FUN_00067b78`)**:
   - lê o cabeçalho HLKJ (0x5C B na flash 0; flash = arquivo − 0x100) e confere o CRC-16/CCITT-FALSE guardado em +0x5C (`FUN_000679b4`; tenta 3x na base 0 e 3x numa cópia reserva em 0x1000; no `.up`, 0x1000 é código, logo a reserva não existe);
   - confere a marca `13 14` em +0x7FE (`FUN_00067a84`);
   - copia a seção de boot (origem +0xC = 0x310, tamanho +0x10 = 0x1CF0, destino 0x810000) e confere o CRC-16 com +0x14 (`FUN_00067ab8`);
   - se +0x2C bit 0 (flags 0x101), liga um modo extra antes de pular para +0x8 = 0x810101.
   - [VERIFICADO 3x: A, B e C] CRC do cabeçalho 0x4839 = gravado; CRC da seção de boot 0xCF44 = gravado (era um dos "acertos por acaso" de 27/11: explicado).
2. **Boot em RAM3 (`FUN_00811064`)**: lê em flash 0xA0 o endereço da tabela (= 0x2100 = cabeçalho "TB20"), copia a seção 0x806000 (origem 0x4100, 0x1000 B), confere o CRC-16 com o campo 0x57D2 (VERIFICADO 3x antes) e chama 0x806001.
3. **Seção 0x806000 (`FUN_008064f8`)**:
   - lê a 2ª entrada da tabela (flash 0x2120: origem 0x5100, tamanho 0x4000, destino 0x807000, campo 0x81E6);
   - pede uma chave a `FUN_0080674c`, que monta um valor de 16 bits a partir de palavras lidas por `FUN_00806734`(0) e (1) [SUPOSIÇÃO: registros de OTP/efuse do chip];
   - **chave 0 → copia sem decifrar; chave ≠ 0 → liga a decifração por hardware** (registro +0x70 bit 1, +0x74 = chave) e copia. Explica a versão B em claro (chip com chave 0: SUPOSIÇÃO) e A/C com a mesma sequência (mesma chave nesses chips);
   - **o campo 0x81E6 não é comparado em nenhum lugar deste código** [VERIFICADO no decompilado; em 01/12 também na ROM: `FUN_000089bc` só desliga o motor de CRC e devolve 0, sem comparar; `descobertas/02`];
   - depois copia os blocos seguintes (RAM1 0x80B000.. e RAM2) sem CRC.
4. **Atualizador por arquivo (boot RAM3, 2026-11-28)** [VERIFICADO no decompilado + constantes do `.up`]:
   - `FUN_008109d8` monta o disco "0:" (FatFs da ROM), abre **`0:\sl_update_root.bin`** (`FUN_00810ad2` = abrir arquivo), lê o arquivo inteiro para a RAM a partir de **0x811CF0** (`FUN_00810964`) e chama **0x811DDC** dentro dele;
   - **isso explica as 6 chamadas "sem código" para 0x811DDC-0x814690:** vão para o programa atualizador que vem do arquivo, não do `.up`;
   - `FUN_00810150` é um laço que lê dois pinos (0x10800 e 0x12000) com contagem de 10 leituras e, quando detecta, inicializa a mídia (`FUN_00810640`: modo 0 = `FUN_00811138`, 10 tentativas; modo 1 = outra via, `FUN_00811548`) e chama `FUN_008109d8`;
   - [SUPOSIÇÃO] os pinos detectam cartão SD e/ou pendrive (há "CardReader" no `.up` e o pedal tem 2 micro-USB); o `.up` pode ser aplicado por esse programa a partir de `0:\sl_update.upd2`. Não testado; o caminho do CubeSuite (SysEx em "modo de atualização") continua sem os bytes de entrada.

**Consequência para o firmware novo:**
- o boot só confere (a) o cabeçalho HLKJ, (b) a seção de boot e (c) a seção 0x806000, todos com CRC-16/CCITT-FALSE, que sabemos calcular;
- a parte cifrada pode ser reescrita cifrando com a sequência conhecida (XOR) e não tem verificação encontrada; o código em flash (0xC00000+) e a RAM2 não são conferidos no boot;
- continua valendo o CRC do cabeçalho CONFIG do `.up` (0x14), que o atualizador confere;
- **estado (01/12):** gravação e recuperação de código pelo modo C (ROM) provadas no pedal real (30/11 e 01/12); não usamos o atualizador do CubeSuite (leitura parcial em `descobertas/10`).

## Firmwares A, B e C

Arquivo `Downloads\10. Firmwares 7.6.22 (A, B and C).zip` (SHA256 9B12F474…), extraído em `fabrica\`: `cubebaby_A/B/C_20220706.up` (504.600 B cada) + `CUBE_BABY.pdf` (da fabricante).

| Versão | SHA256 | Diferença para o A | O que muda |
|---|---|---|---|
| **A** | D99A9BC4… | — | = o `.up` do CubeSuite = o firmware do pedal (3 dumps) [VERIFICADO] |
| **B** | 9184852B… | 56.467 B | processamento e controle (ver abaixo); seção cifrada **em claro** |
| **C** | B90E9EAF… | 61.496 B | gerenciamento de energia; também a tabela 0x2100-0x21FF (ponteiros 0xC48585 -> 0xC487CD) |

- [VERIFICADO 3x] B e C têm o mesmo formato (CONFIG, 9 seções, tamanho 0x7B218, mesmo cabeçalho HLKJ e mesmo mapa de RAM) e o CRC-16/CCITT-FALSE confere nos três (0xACDE, 0xC873, 0x97D1): o algoritmo do CRC está confirmado em 3 arquivos.
- [VERIFICADO] As diferenças ficam só no CÓDIGO (RAM1 direto e cifrado, RAM2, código em flash). **Amps, IRs e dados (0x60100 até o fim) são idênticos nos três**; a tabela de tone tem o mesmo conteúdo, só deslocada (A 0x489C0, B 0x48974, C 0x48C08).
- [RELATO, PDF da fabricante] As variantes existem porque o chip saiu de linha e o Cube Baby passou a ter hardwares diferentes; quem gravar a variante errada deve gravar outra das três "até o produto funcionar normalmente". Ou seja, segundo a fabricante, **firmware de variante errada é recuperável regravando pelo CubeSuite** (bom sinal para a recuperação; NÃO testado por nós).
- **CORREÇÃO:** a constante de configuração (`01 00 00 00 3e 4e …`, mem0 @0x2100) e a identidade são iguais em A, B e C, então NÃO distinguem a variante. A prova de que o pedal roda A são os dumps do código (0 B diferentes de A, enquanto B e C diferem em dezenas de milhares de bytes).
- **Consequências:** (1) melhorias de amps/IRs por dados valem para as 3 variantes; (2) um firmware modificado precisa ser feito sobre A (o deste pedal) e, para publicar, repetido sobre B e C; (3) **nunca gravar B ou C neste pedal**.

### Seção cifrada [VERIFICADO 2x]
- É **XOR com uma sequência fixa por posição**. A sequência (A cifrado XOR RAM1 lida do pedal) decifra o C em código válido, com resultado idêntico usando as 2 leituras de RAM1.
- **O B traz a seção em claro** (só 1.391 B diferentes do A decifrado).
- Consequência: **dá para cifrar código modificado para o A** (antes: "não pode ser alterada sem a chave"). Scripts `sistema\base\Cifra.java`, `MkRam1.java`.
- [VERIFICADO 3x] Campo do cabeçalho TB20 em 0x2214 = CRC-16/CCITT-FALSE do arquivo 0x4200-0x5200 (seção RAM 0x806000). O campo da seção cifrada (0x17C/0x222C) ainda não foi decifrado.

### O que muda em B e C
- [VERIFICADO 2x: assinaturas de função (`FuncSig.java`/`SigCmp.java`) + diferença de bytes concentrada em RAM2] **B x A:**
  - muda o processamento e o controle: amp, modulação, delay, reverb, cab, nó 0x17, aplicar preset, LEDs, salvar preset;
  - o algoritmo do amp é o mesmo; o B **acrescenta rampas lineares de entrada/saída (anti-clique) ao ligar/desligar cada efeito** (`FUN_00833874` desce, `FUN_008338aa` sobe, estados 2-5);
  - **muda a lógica dos LEDs** (o B não tem o aviso "knob alcançou o valor salvo"; nova rotina de LED em 0x831698).
- [VERIFICADO, decompilador] **C x A:**
  - efeitos e controle iguais;
  - muda o **gerenciamento de energia** (`FUN_00c262da` e vizinhas, `pmu_isr_bh`, periférico 0x40085000) e um pouco da rotina de flash em RAM (0x8042A0, não lida);
  - tem um modo novo, escolhido por um flag (DAT_00c26330), com outra tabela de tensões dos reguladores (2,7/2,8/2,9/3,0/3,2/3,3 V num registrador; 0,95 V + 50 mV em outro), e continua aceitando o modo antigo.
- [SUPOSIÇÃO] B = chip sem decifrador da seção (a seção vem em claro e o código de boot é idêntico ao do A, então a decifração deve estar na ROM do chip); C = revisão do chip com outro regulador interno. As duas são coerentes com o PDF ("chip fora de produção").
- Ideia para a fase 6/7: portar para o A as rampas anti-clique do B (o código está pronto no B para estudar).

---
*Origem: parte do manual central do Workspace (`CLAUDE.md`), movida em 2026-11-29 e atualizada desde então; original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`.*
