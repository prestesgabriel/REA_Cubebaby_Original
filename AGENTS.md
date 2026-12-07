# Cube Baby Original: decompilação e reescrita do firmware de fábrica

**Manual central deste repositório para qualquer agente de IA** (Claude, Codex etc.); o `CLAUDE.md` só importa este arquivo. Repositório **PÚBLICO** `prestesgabriel/REA_Cubebaby_Original` (decisão de Gabriel, 07/12/2026: público e com tudo, inclusive material da fabricante), criado em 07/12/2026 a partir do `REA_Cubebaby_Workspace` (origem: commit `93d9719`, tag `pre-divisao`, com o histórico das pastas movidas). **Este repositório é independente:** nada aqui lê arquivos do Workspace e o Workspace não lê nada daqui. Quem precisar do outro, consulta como na seção "Consultar o Workspace".

## Objetivo
- Decompilar e entender o firmware original do Cube Baby (`cubebaby_A_20220706.up`) e **reescrever em C** a cadeia de áudio, por blocos, provando cada bloco no PC antes de ele ir a qualquer pedal: amp, modulação, delay, reverb, IR, volume, limite e afinador (todos já reescritos aqui; ver "Estado").
- Boot, USB, SysEx e Bluetooth ficam como o original (só estudados), salvo decisão nova de Gabriel.
- Gabriel se diz leigo em eletrônica e programação, prefere delegar a implementação inteira. Responder em português, de forma concisa e com exemplos; explicar passos manuais um a um.

## Regras de segurança (valem sempre)
1. **Nada daqui escreve no pedal.** Gravar, ler o pedal, enviar SysEx e o modo C ficam nas ferramentas do Workspace, com as travas e o OK de Gabriel na hora. Se uma tarefa precisar tocar o pedal, parar e usar o Workspace.
2. Análise estática, em cópias. Não executar binários da fabricante nem baixar arquivos sem perguntar.
3. Não inventar protocolo, checksum, endereço ou chip. Marcar cada afirmação como **[VERIFICADO]**, **[RELATO]** (fonte lida ou citada, não testada por nós) ou **[SUPOSIÇÃO]**.
4. **Validação dupla (regra de Gabriel):** cada dado ou conclusão usado para avançar precisa de pelo menos duas validações com resultado idêntico (mesmo SHA256, 0 bytes diferentes, mesma conclusão por dois métodos). Se discordarem: parar, achar a causa, revalidar.
5. **Reescrita:** um bloco novo só é aceito quando o resultado bate com o original (amostra por amostra, como o simulador de amp, ou com tolerância medida e registrada) e o resultado é registrado em `docs/descobertas/`.
6. **GitHub (decisão de Gabriel, 07/12/2026):** este repositório é **público** e guarda tudo, inclusive `.up`, dumps e decompilados da Cuvave; a regra antiga de não redistribuir esse material foi removida. Nunca mudar a visibilidade, adicionar colaboradores nem ligar a serviços sem pedido de Gabriel. Commit e envio (push) só quando ele pedir; **como é público, antes de enviar conferir que nada tem senha, chave, token, e-mail ou dado pessoal.** Não criar outros repositórios por conta própria. O UltraRig é PolyForm Noncommercial e sem código-fonte: serve de referência de método.
7. `backup/` = dados brutos do pedal, **só leitura** (nunca alterar, mover nem apagar; MANIFEST/SHA256 nas pastas).

## Registro das descobertas
A cada descoberta (data, afirmação, rótulo, fonte e como validar):
1. achar o arquivo do assunto no índice de `docs/FINDINGS.md` e acrescentar o item no fim dele, em `docs/descobertas/`;
2. se mudar o estado atual, atualizar também o `.md` do setor (tabela "Onde está cada assunto");
3. atualizar este arquivo só quando mudar regra, decisão ou pendência.

- Ler só o arquivo de descobertas do assunto, nunca todos.
- Ao mudar uma decisão, corrigir o texto que ela tornou falso; o item corrigido vai para `docs/descobertas/13-conclusoes-superadas.md`.
- **Formatação dos `.md` de setor:** título, uma frase do que o documento explica, tabelas para dados que se comparam, listas curtas, rótulo em cada afirmação e a origem no rodapé (modelo: `dsp/amp/amps.md`). Ao reformatar, conferir que nenhum dado se perdeu.
- Limites de tamanho de todo .md: só em `ferramentas/checar-docs.js` (depois de editar um .md, rodar `node ferramentas/checar-docs.js`; no Claude Code um hook avisa).

Os registros anteriores a 07/12/2026 vieram do Workspace: neles, `firmware-novo/`, `studio/` e `ferramentas/` são pastas do **Workspace**, e "CLAUDE.md" quer dizer o manual central de lá.

## Estado em 07/12/2026
- Decompilação v6 pronta (2.819 funções, 34 nomes validados): `decompilacao/decompilado-v6-nomeado-20261128.c`, ~3 MB, **buscar com Grep, nunca ler inteiro**. Os de `decompilacao/obsoletos/` têm endereços errados.
- Cadeia de áudio provada: nó `0x17` = passa-alta + amp + tone; nó `0x13` = modulação → delay → reverb → cab/IR → volume → limite (`dsp/dsp.md`).
- Já bate com o original no PC: **amp (nó 0x17 inteiro), modulação (6 tipos), delay, reverb, IR, o nó de efeitos inteiro (volume e limite) e o afinador em C, bit a bit** contra o código de fábrica rodando num emulador ARM (`dsp/amp/`, `dsp/modulacao/`, `dsp/delay/`, `dsp/reverb/`, `dsp/ir/`, `dsp/saida/`, `dsp/afinador/`; testes em `teste/` de cada pasta; emulador em `dsp/ir/teste/emulador.py`).
- **Próximo:** um programa que rode os dois nós sobre um arquivo de áudio, e o plano da reescrita em C dos módulos de `sistema/` (a combinar com Gabriel), pelo mesmo método: instruções → C → teste bit a bit no emulador + teste de comportamento.
- **Documentação ao lado do código (07/12):** cada setor tem o seu `.md`; em `docs/` ficam só o registro de descobertas, o histórico e os precedentes.

## Onde está cada assunto
Ler o arquivo do assunto **antes** de mexer nele.

| Arquivo | Assunto |
|---|---|
| `dsp/dsp.md` | estado do DSP (RAM 0x834660), cadeia de áudio e regras gerais dos parâmetros |
| `dsp/amp/amps.md` | os 9 amps, o nó 0x17 passo a passo, controle de nível escondido e a reescrita em C |
| `dsp/ir/ir.md` | IR (gabinete) e a reescrita em C |
| `dsp/delay/delay.md` | delay: como funciona e a reescrita em C |
| `dsp/reverb/reverb.md` | reverb: como funciona e a reescrita em C |
| `dsp/modulacao/modulacao.md` | modulação: os 6 tipos (4 escondidos), parâmetros e a reescrita em C |
| `dsp/saida/saida.md` | nó de efeitos inteiro: volume, limite e a reescrita em C |
| `dsp/afinador/afinador.md` | afinador: captura, FFT, picos, nota e a reescrita em C |
| `sistema/base/memoria-up-boot-e-variantes.md` | mapa de memória do `.up` A, cadeia de boot, firmwares A/B/C |
| `sistema/base/cpu-e-ram.md` | CPU e RAM |
| `sistema/comunicacao/pedal-usb-sysex.md` | hardware, pedal no PC, SysEx, bytes de referência, conexões USB |
| `sistema/comunicacao/bluetooth.md` | Bluetooth |
| `sistema/presets/presets.md` | presets, preset → DSP, estado LIVE/PRESET |
| `sistema/controles/footswitches.md` | footswitches |
| `decompilacao/decompilacao-e-funcoes.md` | decompilação v6, funções e módulos úteis, scripts de análise |
| `fabrica/software-da-fabricante.md` | CubeSuite e software da fabricante |
| `docs/precedentes-e-fatos-menores.md` | precedentes e pontos descartados |
| `docs/FINDINGS.md` | central do registro: rótulos, formato, índice de `docs/descobertas/` |
| `docs/historico/` | versões antigas (não usar como estado atual) |
| `README.md` | apresentação do projeto e mapa das pastas |

## Consultar o Workspace (firmware novo, Studio, ferramentas de gravação)
Só leitura, sem depender dele: clonar numa pasta temporária fora deste repositório, por exemplo `git clone --depth 1 https://github.com/prestesgabriel/REA_Cubebaby_Workspace "$TMPDIR/ws"`, ler o que precisa e apagar a pasta; ou `gh api repos/prestesgabriel/REA_Cubebaby_Workspace/contents/<caminho>`. Nunca copiar arquivo de lá para cá sem registrar a origem (repositório e commit) no documento que o usa.
