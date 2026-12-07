# REA_Cubebaby_Original

Engenharia reversa do firmware de fábrica do pedal **Cuvave / M-VAVE Cube Baby**, a versão normal com micro-USB e placa "Cube Baby MB V12". O objetivo é **entender o firmware original e reescrever em C a cadeia de áudio**, bloco por bloco, para depois melhorar os timbres no estilo do UltraRig.

> *English summary:* reverse engineering of the stock Cuvave/M-VAVE Cube Baby guitar pedal firmware (`cubebaby_A_20220706.up`). Ghidra decompilation (2,819 functions), memory map, boot chain, USB/SysEx protocol, preset layout and the audio chain (amp → modulation → delay → reverb → IR, plus the tuner) are documented in Portuguese next to the code (`dsp/`, `sistema/`, `decompilacao/`). The whole audio chain and the tuner are already rewritten in C, bit-exact against the original running in an ARM emulator. Contributions welcome.

## O que já existe

| Parte | Estado |
|---|---|
| Decompilação | **v6 completa**: 2.819 funções, 0 falhas, 34 nomes validados (`decompilacao/decompilado-v6-nomeado-20261128.c`) |
| Mapa de memória | flash, 3 blocos de RAM, seção cifrada e ROM; cadeia de boot e CRCs entendidos |
| Protocolo | USB e SysEx do modo normal, layout dos presets e estado LIVE/PRESET na RAM |
| Cadeia de áudio | provada: nó `0x17` = passa-alta → amp → tone; nó `0x13` = modulação → delay → reverb → cab/IR → volume → limite |
| **Amp em C** | `dsp/amp/`: nó 0x17 inteiro (passa-alta, os 9 amps, Tone, clipper e o controle de nível escondido), **bit a bit igual** ao original |
| **IR em C** | `dsp/ir/`: **bit a bit igual** ao código de fábrica rodando num emulador ARM |
| **Modulação em C** | `dsp/modulacao/`: os **6 tipos** (chorus, phaser e 4 escondidos: flanger, tremolo, auto-wah, filtro varrido), **bit a bit iguais** |
| **Nó de efeitos inteiro em C** | `dsp/saida/`: modulação → delay → reverb → IR → volume → limite, **bit a bit igual** ao original |
| **Reverb em C** | `dsp/reverb/`: **bit a bit igual** ao código de fábrica (6 combs, pré-atraso, all-pass, tom) |
| **Delay em C** | `dsp/delay/`: **bit a bit igual** ao código de fábrica, com modulação, feedback, mix e mudança de tempo |
| **Afinador em C** | `dsp/afinador/`: captura a 3 kHz, FFT de 512 pontos, picos e harmônicos, escolha da nota, **bit a bit igual** ao original |
| Bluetooth | análise estática dos modos e perfis (`sistema/comunicacao/bluetooth.md`) |

## Próximos passos

**A cadeia de áudio inteira e o afinador já estão em C**, do passa-alta da entrada ao limitador da saída. Pelo mesmo método, falta:

1. Juntar os dois nós num programa que processe um arquivo de áudio do começo ao fim (para ouvir no PC).
2. Planejar a reescrita dos módulos de `sistema/`.

Boot, USB, SysEx e Bluetooth ficam como o original, só estudados.

## Organização

Cada pasta guarda o código **e** a documentação do seu setor do pedal.

```
REA_Cubebaby_Original/
├── dsp/                 áudio: dsp.md (estado do DSP e cadeia de áudio)
│   ├── amp/             os 9 amps (nó 0x17), em C
│   ├── ir/              gabinete (IR), em C
│   ├── delay/           delay, em C
│   ├── reverb/          reverb, em C
│   ├── modulacao/       6 tipos de modulação, em C
│   ├── saida/           nó de efeitos inteiro (volume e limite), em C
│   └── afinador/        afinador, em C
├── sistema/
│   ├── base/            memória, boot, CPU e RAM
│   ├── comunicacao/     USB, SysEx, Bluetooth
│   ├── presets/         presets e estado LIVE/PRESET
│   └── controles/       footswitches
├── decompilacao/        código decompilado e scripts do Ghidra
├── fabrica/             firmwares e software da fabricante
├── backup/              dumps do pedal real
├── docs/                registro de descobertas e histórico
├── gravacao-teste/      primeiro ciclo de gravação
└── ferramentas/         verificador da documentação
```

| Pasta | Código | Documentação |
|---|---|---|
| `dsp/` | — | `dsp.md`: estado do DSP, cadeia de áudio |
| `dsp/amp/` | `amp.c`, `amp.h` (nó 0x17); teste em `teste/`; `AmpRender.java` (referência em double), `AmpSim`, `AmpRun`, `AmpChk`; `relatorios/amps-dados.json` | `amps.md` |
| `dsp/ir/` | `ir.c`, `ir.h`; em `teste/`, o teste e o **emulador ARM** (`emulador.py`) | `ir.md` |
| `dsp/delay/` | `delay.c`, `delay.h`, `seno_tab.h` (tabela da ROM); teste em `teste/` | `delay.md` |
| `dsp/reverb/` | `reverb.c`, `reverb.h`; teste em `teste/` | `reverb.md` |
| `dsp/modulacao/` | `modulacao.c`, `modulacao.h`, `seno_tab.h`; teste em `teste/` | `modulacao.md` |
| `dsp/saida/` | `saida.c`, `saida.h` (usa os 4 blocos); teste em `teste/` | `saida.md` |
| `dsp/afinador/` | `afinador.c`, `afinador.h`, `afinador_tab.h`, `fft16.c` (gerado da ROM por `teste/gerar-fft16.py`), `seno_tab.h`; teste em `teste/` | `afinador.md` |
| `sistema/base/` | `BuildMap3`, `AddRom`, `AddRomFuncs`, `ApplyNames`, `BootChk`, `Crc`, `Crc2`, `Cifra`, `MkRam1`, `RamCmp`, `CycleCount`, `ram-sobras.js`, `pilha-estatica.js`, `perifericos.py` | `memoria-up-boot-e-variantes.md`, `cpu-e-ram.md` |
| `sistema/comunicacao/` | `UpTool.java`, `usb-descritores.js` | `pedal-usb-sysex.md`, `bluetooth.md` |
| `sistema/presets/` | `Dec.java`, `Log.java` | `presets.md` |
| `sistema/controles/` | — | `footswitches.md` |
| `decompilacao/` | **`decompilado-v6-nomeado-20261128.c`** (único válido, ~3 MB, buscar com grep); scripts `DecompAll`, `DspReport2`, `ListIns2`, `FuncSig`, `SigCmp`; `saidas-texto/`, `uso-unico/`, `rascunhos/`, `obsoletos/` (não usar) | `decompilacao-e-funcoes.md` |
| `fabrica/` | firmwares A, B e C (`.up`), manual em PDF, `comparacao-abc/` | `software-da-fabricante.md` |
| `backup/` | flash de 512 KB, ROM, RAM e leituras SysEx do pedal real (**só leitura**) | — |
| `docs/` | — | `FINDINGS.md` e `descobertas/` (registro datado), `historico/`, `precedentes-e-fatos-menores.md` |

- **O que cada script faz:** [`decompilacao/LEIA-ME.md`](decompilacao/LEIA-ME.md).
- **Ghidra:** os scripts ficam em várias pastas; passe todas no `-scriptPath`, separadas por `;` (exemplo: `-scriptPath "sistema\base;decompilacao"`). Os caminhos de Ghidra, JDK e `.up` dentro dos scripts são os do PC do autor: ajuste para o seu.

## Por onde começar

1. [`dsp/dsp.md`](dsp/dsp.md): a cadeia de áudio; depois o `.md` de cada bloco (`dsp/amp/`, `dsp/modulacao/`, `dsp/delay/`, `dsp/reverb/`, `dsp/ir/`, `dsp/saida/`, `dsp/afinador/`).
2. [`sistema/base/memoria-up-boot-e-variantes.md`](sistema/base/memoria-up-boot-e-variantes.md): formato do `.up`, mapa de memória e boot.
3. [`decompilacao/decompilacao-e-funcoes.md`](decompilacao/decompilacao-e-funcoes.md): como usar o decompilado e as funções já nomeadas.
4. [`docs/FINDINGS.md`](docs/FINDINGS.md): índice de todas as descobertas, com data, fonte e grau de certeza.

**Rodar os testes** (Linux, macOS ou WSL; precisa de `gcc`, Python 3, `numpy` e `unicorn`):

```
pip install numpy unicorn
python3 dsp/amp/teste/teste-amp.py        # precisa também de java
python3 dsp/ir/teste/teste-ir.py
python3 dsp/delay/teste/teste-delay.py
python3 dsp/reverb/teste/teste-reverb.py
python3 dsp/modulacao/teste/teste-modulacao.py
python3 dsp/saida/teste/teste-saida.py
python3 dsp/afinador/teste/teste-afinador.py
```

Cada afirmação nos docs leva um rótulo: **[VERIFICADO]** (visto por nós), **[RELATO]** (fonte lida, não testada) ou **[SUPOSIÇÃO]**.

## Como contribuir

- **Análise estática apenas.** Nada deste repositório escreve no pedal.
- **Validação dupla:** todo dado usado para avançar precisa de duas validações com o mesmo resultado (mesmo SHA256 ou a mesma conclusão por dois métodos).
- **Reescrita:** um bloco novo só é aceito se bater com o original, amostra por amostra ou com tolerância medida e registrada.
- Registre cada descoberta em `docs/descobertas/`, no arquivo do assunto, seguindo o formato de [`docs/FINDINGS.md`](docs/FINDINGS.md).
- Regras completas (também para agentes de IA): [`AGENTS.md`](AGENTS.md).

## Avisos

- **Projeto independente**, sem ligação com a Cuvave, M-VAVE, Sinco ou qualquer fabricante. Os firmwares, dumps e o material da fabricante pertencem aos seus donos e estão aqui só para estudo e interoperabilidade.
- **Gravar firmware modificado pode inutilizar o pedal.** O firmware novo e as ferramentas de gravação, com travas e recuperação pelo modo de gravação da ROM, ficam em outro repositório. Use por sua conta e risco.
- O UltraRig (Tank-G) serve só de referência de método: é PolyForm Noncommercial e sem código-fonte publicado.
