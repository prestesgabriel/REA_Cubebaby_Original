# REA_Cubebaby_Original

Engenharia reversa do firmware de fábrica do pedal **Cuvave / M-VAVE Cube Baby**, a versão normal com micro-USB e placa "Cube Baby MB V12". O objetivo é **entender o firmware original e reescrever em C a cadeia de áudio**, bloco por bloco, para depois melhorar os timbres no estilo do UltraRig.

> *English summary:* reverse engineering of the stock Cuvave/M-VAVE Cube Baby guitar pedal firmware (`cubebaby_A_20220706.up`). Ghidra decompilation (2,819 functions), memory map, boot chain, USB/SysEx protocol, preset layout and the audio chain (amp → IR → modulation → delay → reverb) are documented in Portuguese under `docs/`. Goal: rewrite the audio chain in C, block by block, proven sample-accurate against the original on a PC. Contributions welcome.

## O que já existe

| Parte | Estado |
|---|---|
| Decompilação | **v6 completa**: 2.819 funções, 0 falhas, 34 nomes validados (`decompilacao/decompilado-v6-nomeado-20261128.c`) |
| Mapa de memória | flash, 3 blocos de RAM, seção cifrada e ROM; cadeia de boot e CRCs entendidos |
| Protocolo | USB e SysEx do modo normal, layout dos presets e estado LIVE/PRESET na RAM |
| Cadeia de áudio | provada: nó `0x17` = passa-alta → amp → tone; nó `0x13` = modulação → delay → reverb → cab/IR → volume → limite |
| Amps e IR | os 9 amps e o IR de 512 pontos reproduzidos em Java (`dsp/amp/AmpRender.java`), iguais ao original amostra por amostra |
| Bluetooth | análise estática dos modos e perfis (`docs/bluetooth.md`) |

## Próximos passos

Reescrever em C, cada bloco numa pasta `dsp/<bloco>/`, com teste de equivalência contra o original:

1. **Delay** (`delay_mod_processar`): linha de até 16.383 amostras (341 ms), feedback e modulação embutida.
2. **Reverb** (`FUN_00833938`): 6 filtros comb e 2 all-pass em int16.
3. **Modulação** (`FUN_00833754`): chorus e phaser com tabela de LFO.

Boot, USB, SysEx e Bluetooth ficam como o original, só estudados.

## Organização

```
dsp/amp/              amps: AmpChk, AmpRun, AmpSim, AmpRender (referência Java, igual ao original amostra por amostra)
  relatorios/         amps-cube-baby.html e amps-dados.json (dados dos 9 amps)
sistema/base/         mapa de memória e boot: BuildMap3, AddRom, AddRomFuncs, ApplyNames, BootChk, Crc, Crc2, Cifra, MkRam1;
                      RAM e CPU: RamCmp, CycleCount, ram-sobras.js, pilha-estatica.js + pilha/, perifericos.py
sistema/presets/      Dec.java (banco de presets), Log.java (log do setor 0x72000)
sistema/comunicacao/  UpTool.java (setores de amp/IR no .up), usb-descritores.js
decompilacao/         decompilado-v6-nomeado-20261128.c (único válido; ~3 MB, buscar com grep), scripts gerais do Ghidra
                      (DecompAll, DspReport2, ListIns2, FuncSig, SigCmp), saidas-texto/, uso-unico/, rascunhos/, obsoletos/
fabrica/              firmwares A, B e C da fabricante (.up), manual em PDF e comparacao-abc/
backup/               dumps do pedal real: flash 512 KB, ROM, RAM, leituras SysEx (só leitura)
docs/                 estado atual por assunto; docs/descobertas/ = registro datado de cada descoberta
gravacao-teste/       roteiro e arquivos do primeiro ciclo de gravação (28/11/2026)
ferramentas/          checar-docs.js (limites de tamanho dos .md)
```

- **O que cada script faz:** [`decompilacao/LEIA-ME.md`](decompilacao/LEIA-ME.md).
- **Blocos novos** ganham pasta própria quando o primeiro arquivo chegar: `dsp/delay/`, `dsp/reverb/`, `dsp/modulacao/`, `dsp/ir/` e `sistema/controles/`.
- **Ghidra:** os scripts ficam em várias pastas; passe todas no `-scriptPath`, separadas por `;` (exemplo: `-scriptPath "sistema\base;decompilacao"`). Os caminhos de Ghidra, JDK e `.up` dentro dos scripts são os do PC do autor: ajuste para o seu.

## Por onde começar

1. [`docs/dsp-amps-ir-efeitos.md`](docs/dsp-amps-ir-efeitos.md): a cadeia de áudio e os parâmetros de cada efeito.
2. [`docs/memoria-up-boot-e-variantes.md`](docs/memoria-up-boot-e-variantes.md): formato do `.up`, mapa de memória e boot.
3. [`docs/decompilacao-e-funcoes.md`](docs/decompilacao-e-funcoes.md): como usar o decompilado e as funções já nomeadas.
4. Outros assuntos em `docs/`: [`pedal-usb-sysex-presets.md`](docs/pedal-usb-sysex-presets.md), [`cpu-e-ram.md`](docs/cpu-e-ram.md), [`bluetooth.md`](docs/bluetooth.md), [`software-da-fabricante.md`](docs/software-da-fabricante.md) e [`precedentes-e-fatos-menores.md`](docs/precedentes-e-fatos-menores.md).
5. [`docs/FINDINGS.md`](docs/FINDINGS.md): índice de todas as descobertas, com data, fonte e grau de certeza.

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
