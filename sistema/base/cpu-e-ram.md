# CPU, clock, medidor e RAM livre

Quanto processamento e memória o pedal tem, quanto o áudio usa e onde há espaço livre de verdade para código novo.

> Regras e estado atual: [`AGENTS.md`](../../AGENTS.md). Registro das provas: `descobertas/08-cpu-e-ram.md`.

## Resumo

| Item | Valor |
|---|---|
| Sistema | **FreeRTOS** (nomes "IDLE" e "Tmr Svc" na ROM) |
| Clock do núcleo | **192 MHz** no uso normal [VERIFICADO no código] |
| Áudio | **48 kHz**, blocos de **128 amostras** (375 blocos/s) |
| Uso de CPU com tudo ligado | núcleo do amp **59,3%**; núcleo dos efeitos **~84%** |
| Núcleos | nó do amp (0x17) no **núcleo 0**; nó dos efeitos (0x13) no **núcleo 1** |
| RAM real | 0x800000 até perto de 0x838000 |
| RAM livre comprovada | **0x80BC7C-0x80C000 (900 B)** e **0x8358A4-0x836000 (1.884 B)** |
| **Nunca escrever** | **0x805DA8-0x806000** (reseta o pedal) |

## Clock e tempo

- **Clock do processador (2026-11-28):**
  - variáveis do SDK em 0x800164..: 3, ticks, **64.000.000**, 1.000.000, 1000, 0, 256 (iguais nas 2 leituras, exceto os ticks);
  - tabela de velocidade/tensão em 0x80C078 (= `.up` 0xC0A178):

    | Clock | Tensão |
    |---|---|
    | 32 MHz | 920 mV |
    | 64 MHz | 920 mV |
    | 96 MHz | 980 mV |
    | **192 MHz** | **1120 mV** |

  - [VERIFICADO no código] a inicialização do app `FUN_00c49aac` chama `FUN_00c481b8(192.000.000)` (escolhe a entrada, ajusta tensão e clock) → **o núcleo roda a 192 MHz no uso normal** (configuração de fábrica, maior valor da tabela);
  - o 64 MHz em 0x80016C **não** é o clock do núcleo: é variável da ROM usada só para calibrar uma espera na configuração do SysTick [VERIFICADO 2x em 01/12; `descobertas/08`];
  - **nada de mudar clock** (decisão de Gabriel: sem overclock).
- [VERIFICADO no `.up`] Descritores USB Audio: **48.000 Hz** (saída estéreo 16 bits e entrada mono 16 bits); DSP a 48 kHz [VERIFICADO 2x em 01/12: 375 blocos/s × 128 amostras + fluxo aberto com 48000 no código; `descobertas/08`].
- **DWT sem contador de ciclos:** DEMCR = 0; DWT_CTRL = 0x4F000000 (bit NOCYCCNT = 1).
- **SysTick:** CTRL = 3 (referência externa), LOAD = 999, CALIB = 9999 → contagem de 1 MHz, tick de 1 ms.
- **Contador de ticks (`xTickCount`) em RAM `0x801528`** [VERIFICADO 2x em 01/12 na ROM `0xA3DC`/`0xA068` + pedal]. **CORREÇÃO:** `0x800168` era `xNextTaskUnblockTime`, usado por engano no medidor de 28/11 e no Twin 2x de 30/11.

## Tarefas e núcleos

- **TCBs do FreeRTOS** (achados pelos nomes na RAM): **não têm contador de tempo de execução** (estatística desligada), então a carga não é mensurável por eles.

  | Tarefa | TCB |
  |---|---|
  | IDLE | 0x81F94C |
  | Tmr Svc | 0x82030C |
  | tuner | 0x820A0C |
  | karaoke | 0x821A9C |
  | track task | 0x8221F4 |
  | bt_isr_bh | 0x822D14 |
  | task bth | 0x8231DC |
  | task btc | 0x8237EC |

- **2º núcleo e contexto do áudio** [VERIFICADO 30/11, registro em `descobertas/08-cpu-e-ram.md`]:
  - `main` (`FUN_00c4976c`) dispara o núcleo 1 (`FUN_00c4ad4c` grava a entrada 0xC49975 em 0x30000F00; o reset da ROM pula para lá quando 0x4000000C ≠ 0);
  - o núcleo 1 não usa FreeRTOS: pilha própria de 1 KB (0x833E14-0x834214), FPU ligada, laço `FUN_008045ac` (WFI, mensagem, callback 0x80A389);
  - o nó de áudio roda no núcleo 0 se o bit 19 do campo +8 for 1:

    | Nó | Campo | Onde roda |
    |---|---|---|
    | amp (0x17) | 0x17080000 | **núcleo 0, tarefa FreeRTOS "karaoke"** (`FUN_00809ac8`, prioridade 9, pilha de 1 KB com ~564 B nunca usados, blocos de 128 amostras) |
    | efeitos (0x13) | 0x13000000 | **núcleo 1** |

  - FPU preservada na troca de tarefa (PendSV da ROM salva s16-s31; ASPEN+LSPEN);
  - ganchos do FreeRTOS (0x801560 → 0x804195) só contam a ociosidade em 0x80C9DC;
  - ponteiros das funções de áudio: 0x825ED8 = 0x00809E81 (nó 0x17) e 0x825F18 = 0x00809E71 (nó 0x13); os embrulhos originais só repassam a chamada.
- **Pilha no pior caso** (análise estática, `sistema\base\pilha-estatica.js`):

  | Contexto | Pior caso |
  |---|---|
  | tarefa "karaoke" | 472 B (medido 460) |
  | caminho de áudio até o nó do amp | 192 B (88 B antes do nó) |
  | núcleo 1 | 196 B (medido 188) + 116 B da única interrupção (IRQ 0x24) = 312 B |
  | orçamento do gancho do amp | ≈ 624 B |

## Medidor de CPU e resultados

- **Estimativa estática** (`sistema\base\CycleCount.java`, saída `C:\Users\prest\tools\rea_work\var\ciclos.txt`), em ciclos por amostra, modelo pessimista (vale a medição abaixo): amp ≈ 2.000, IR ≈ 1.800, reverb ≈ 600, delay ≈ 380.
- **Medidor:** `ferramentas\cube-medidor.ps1` (do Workspace):
  - ações sondar/gravar/ligar/desligar/ler/tudo-on/tudo-volta;
  - travas: escreve só em 0x80BD00-0x80BE1F, nos 2 ponteiros com valor original ou do medidor, e nos 13 campos do LIVE dentro do limite; confere o código na RAM antes de trocar ponteiro;
  - código em `C:\Users\prest\tools\rea_work\var\medidor4_0x80BD00.bin`: embrulhos em 0x80BD00/0x80BD40, T() em 0x80BD80 = tick×1000 + 999 − SysTick VAL; dados em 0x80BE00/0x80BE10; desmontagem conferida no Ghidra.
- **Resultados:**

  | Situação | Nó do amp | Nó dos efeitos |
  |---|---|---|
  | (a) tudo desligado | 2,0% (só passa o som) | — |
  | (b) **tudo ligado** (seções 1/1/1, IR 1, reverb 8, mix 40, chorus 3; flags do DSP = 2) | **59,3%**: 2.496 chamadas em 6,655 s = 375/s → **blocos de 128 amostras a 48 kHz**; 1,58 ms por bloco de 2,667 ms; maior 2,64 ms (coerente com a contagem estática: ~50% + interrupções) | com resolução de 1 ms, média ≈ 2,24 ms por bloco ≈ **84% do segundo núcleo** (coerente com IR + reverb + delay ≈ 70% + modulação) |

  - no nó dos efeitos, os tempos saem sempre em múltiplos de 1.000 µs, o maior é 19 ms (impossível num bloco de 2,67 ms) e a soma com o amp dá 143% → **o nó dos efeitos roda no segundo núcleo** [VERIFICADO 30/11 no código e na RAM: ver "Tarefas e núcleos"];
  - depois do teste: ponteiros = originais (conferido 2x) e LIVE de volta exato.
- **Consequência:** núcleo do amp com ~40% livres; núcleo dos efeitos com ~16% livres.

  | Ideia | Cabe? |
  |---|---|
  | EQ de 4 bandas (~3,5% de um núcleo) | sim, em qualquer um (melhor no do amp) |
  | distorção assimétrica | sim |
  | IR de 1024 pontos (+~45% no núcleo dos efeitos) | **não** |

## RAM livre

- **CORREÇÃO da RAM livre:** 0x83A000 **não é RAM** (escrita aceita pelo SysEx mas ignorada; lê zero; nenhum espelho mudou em 0x802000..0x832000) → a RAM real termina perto de 0x838000; os "28 KB livres no fim" eram endereço vazio.
- **Lição:** 0x818500 (zerada com efeitos desligados) **é usada pelos buffers dos efeitos quando ligados** (sobrescreveu o medidor; a ferramenta detectou e não trocou ponteiro). "Zerado e parado" com efeitos desligados não é livre.
- **Mapa:** .bss 0x80C800-0x825EA0 (zerado pela entrada 0x806000); heap do FreeRTOS 0x81ECA8-0x825EA0 (~9 KB livres nas leituras; é do firmware, não reservar). Ferramenta: `sistema\base\ram-sobras.js`.

| Faixa | Situação |
|---|---|
| **0x80BC7C-0x80C000 (900 B)** | **livre**: zerada no próprio `.up` e na RAM, sem nenhuma referência no `.up`/ROM/RAM |
| **0x8358A4-0x836000 (1.884 B)** | **livre** desde 30/11: sem referência no `.up`/RAM/ROM, fora do heap e do .bss; **comprovada em 30/11 no pedal com todos os efeitos ligados** (zerada em 2 leituras; escrita e releitura 2x em 0x8358A4, 0x835C50 e 0x835FFC, zeros devolvidos) |
| **0x805DA8-0x806000** | **NÃO livre** (CORREÇÃO 30/11, VERIFICADO no pedal): escrever ali em funcionamento **reseta o pedal**; fica logo abaixo da pilha inicial 0x806000; lê zero mesmo assim; saiu do `patch.js` |
| 0x833E14-0x834214 | pilha de 1 KB do 2º núcleo (usados 188 B nas leituras) |
| 0x830400-0x830C00 | pilha do início, depois dados |
| 0x837FD8-0x838300 | sem referência, mas encostado no fim da RAM (a ROM tem a constante 0x838000 em 0x7B8C, uso não lido): não usar |
| 0x8262A8 (960 B) e 0x827870 (512 B) | candidatas sem referência achadas em 01/12 na busca em todos os trechos zerados; **não testadas no pedal** (`descobertas/08`) |

- **Uso real total não medido.** Leitura 2x de 0x800000-0x83F000 (`backup\ram-medicao-20261128\`, `sistema\base\RamCmp.java`): pilhas de tarefas em 0x81E000-0x823000 com ~9,6 KB no padrão A5; relógio de 1 MHz em 0x80D978/0x80D990/0x80CFB0; contador de ticks de 1 kHz. Trechos "parados" (ex.: 0x823C2E, 0x8266DF) não são comprovadamente livres.
- **A RAM é o limite mais apertado para efeitos novos.**

---
*Origem: parte do manual central do Workspace (`CLAUDE.md`), movida em 2026-11-29 e atualizada desde então; original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`.*
