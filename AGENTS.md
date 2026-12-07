# Cube Baby Original: decompilação e reescrita do firmware de fábrica

**Manual central deste repositório para qualquer agente de IA** (Claude, Codex etc.); o `CLAUDE.md` só importa este arquivo. Repositório **PÚBLICO** `prestesgabriel/REA_Cubebaby_Original` (decisão de Gabriel, 07/12/2026: público e com tudo, inclusive material da fabricante), criado em 07/12/2026 a partir do `REA_Cubebaby_Workspace` (origem: commit `93d9719`, tag `pre-divisao`, com o histórico das pastas movidas). **Este repositório é independente:** nada aqui lê arquivos do Workspace e o Workspace não lê nada daqui. Quem precisar do outro, consulta como na seção "Consultar o Workspace".

## Objetivo
- Decompilar e entender o firmware original do Cube Baby (`cubebaby_A_20220706.up`) e **reescrever em C** a cadeia de áudio, por blocos, provando cada bloco no PC antes de ele ir a qualquer pedal: amp (já reescrito no Workspace), IR, delay, reverb, modulação, volume e limite.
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
A cada descoberta (data, afirmação, rótulo, fonte e como validar): (1) achar o arquivo do assunto no índice de `docs/FINDINGS.md` e acrescentar o item no fim dele, em `docs/descobertas/`; (2) se mudar o estado atual, atualizar também o arquivo do assunto em `docs/`; (3) atualizar este arquivo só quando mudar regra, decisão ou pendência. Ler só o arquivo de descobertas do assunto, nunca todos. Ao mudar uma decisão, corrigir o texto que ela tornou falso; o item corrigido vai para `docs/descobertas/13-conclusoes-superadas.md`. Limites de tamanho de todo .md: só em `ferramentas/checar-docs.js` (depois de editar um .md, rodar `node ferramentas/checar-docs.js`; no Claude Code um hook avisa).
Os registros anteriores a 07/12/2026 vieram do Workspace: neles, `firmware-novo/`, `studio/` e `ferramentas/` são pastas do **Workspace**, e "CLAUDE.md" quer dizer o manual central de lá.

## Estado em 07/12/2026
- Decompilação v6 pronta (2.819 funções, 34 nomes validados): `decompilacao/decompilado-v6-nomeado-20261128.c`, ~3 MB, **buscar com Grep, nunca ler inteiro**. Os de `decompilacao/obsoletos/` têm endereços errados.
- Cadeia de áudio provada: nó `0x17` = passa-alta + amp + tone; nó `0x13` = modulação → delay → reverb → cab/IR → volume → limite (`docs/dsp-amps-ir-efeitos.md`).
- Já bate com o original no PC: amp e IR (referência Java `dsp/amp/AmpRender.java`).
- **Próximo:** reconstruir o delay e depois o reverb e a modulação a partir do decompilado (`delay_mod_processar`, `FUN_00833938`, `FUN_00833754`), cada um em `dsp/<bloco>/`, com teste de equivalência.

## Onde está cada assunto
Ler o arquivo do assunto **antes** de mexer nele.
| Arquivo | Assunto |
|---|---|
| `docs/memoria-up-boot-e-variantes.md` | mapa de memória do `.up` A, cadeia de boot, firmwares A/B/C |
| `docs/decompilacao-e-funcoes.md` | decompilação v6, funções e módulos úteis, scripts de análise |
| `docs/dsp-amps-ir-efeitos.md` | estado do DSP, 9 amps, IR, cadeia de áudio, mod/delay/reverb |
| `docs/cpu-e-ram.md` | CPU e RAM |
| `docs/pedal-usb-sysex-presets.md` | hardware, SysEx, presets, estado LIVE/PRESET, bytes de referência |
| `docs/software-da-fabricante.md` | CubeSuite e software da fabricante |
| `docs/bluetooth.md` | Bluetooth |
| `docs/precedentes-e-fatos-menores.md` | precedentes e pontos descartados |
| `docs/FINDINGS.md` | central do registro: rótulos, formato, índice de `docs/descobertas/` |
| `docs/historico/` | versões antigas (não usar como estado atual) |
| `README.md` | apresentação do projeto e mapa das pastas por setor do pedal (o antigo `LEIA-ME.md` da raiz foi unido a ele em 07/12) |

## Consultar o Workspace (firmware novo, Studio, ferramentas de gravação)
Só leitura, sem depender dele: clonar numa pasta temporária fora deste repositório, por exemplo `git clone --depth 1 https://github.com/prestesgabriel/REA_Cubebaby_Workspace "$TMPDIR/ws"`, ler o que precisa e apagar a pasta; ou `gh api repos/prestesgabriel/REA_Cubebaby_Workspace/contents/<caminho>`. Nunca copiar arquivo de lá para cá sem registrar a origem (repositório e commit) no documento que o usa.
