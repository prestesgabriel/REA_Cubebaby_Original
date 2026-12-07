# Os 9 amps

Cada amp é um **bloco de dados** na flash, não um código separado: os 9 usam o mesmo processador (`FUN_008328f0`) com números diferentes. Mudando os números, muda o timbre.

| | |
|---|---|
| **Código original** | `FUN_008328f0` (`amp_processar`, RAM 0x8328F0; recebe o bloco do amp em estado+0x10, onde o byte 1 = ganho); auxiliares `FUN_008327c8` (busca na curva), `FUN_00832860` (clipper suave), `FUN_0083276c` (biquad final) |
| **Em C** | `amp.c`, `amp.h` (nó 0x17 inteiro: passa-alta + amp + Tone) — **igual ao original, bit a bit** |
| **Teste** | `teste/teste-amp.py` |
| **Referência no PC** | `AmpRender.java` (double, independente) — usada como 2ª conferência |
| **Ferramentas** | `AmpSim.java` (simulador), `AmpChk.java` / `AmpRun.java` (conferência); relatório visual `relatorios/amps-cube-baby.html` (dados em `relatorios/amps-dados.json`) |

## Onde ficam [VERIFICADO]

| | Flash | Quem lê |
|---|---|---|
| **Amp n** (n = 0..8 = byte 0 do preset) | um setor de 4 KB em 0x60000 + n × 0x1000 | `FUN_00831504(n)`: lê 0x62B bytes a partir de 0x60001 + n × 0x1000 para estado+0x11 |
| IR/cab (para comparação) | 0x69000 + n × 0x1000 | `FUN_00831528(n)`: lê 0x807 bytes a partir de 0x69001 + n × 0x1000 (n = cab − 1, 0..7) |

- O bloco é igual ao do `.up` e pode ser gravado pelo SysEx normal.
- **Na RAM**, o amp que está tocando fica em estado+0x10: **byte k do setor = estado + 0x10 + k** (exceto k = 1, que é o índice do ganho).
- A 4ª posição do seletor = amp 3. O pedal relê o amp da flash ao trocar de amp.

## Os campos do bloco

Posições relativas ao início do setor. [VERIFICADO 2x = código de `FUN_008328f0` + dados dos 9 amps, idênticos no `.up` e na cópia lida do pedal; revisado 2x em 28/11 com `AmpChk.java` / `AmpRun.java`]

| Posição | Para que serve | Valores de fábrica |
|---|---|---|
| +0x000 | cabeçalho | `01 07` nos 9 amps [VERIFICADO 2x] |
| +0x01 | índice do ganho (0-7) | 07 de fábrica, sobrescrito pelo knob |
| +0x0C + ganho × 4 | **pré-ganho** por posição do knob (8 floats) | ex.: amp 1 0,007..0,06; amp 6 30..100 (não precisa ser crescente: o amp 3 não é) |
| +0x2C + ganho × 4 | **ganho depois da curva**, por posição do knob (8 floats) | |
| +0x4C | limite do controle automático de nível | 0 nos 9 amps (**desligado** de fábrica) |
| +0x50..+0x117 | **filtro de entrada**: 10 biquads × 5 floats | 90/90 etapas estáveis (deslocado 4 B: 25/81) |
| +0x118 | multiplica o pré-ganho | −0,0145..11,9 |
| +0x11C..+0x518 | **curva de saturação**, 256 pontos | ponto 0 = 0 e ponto 255 ≈ 1,0 nos 9 amps |
| +0x51C..+0x5E3 | **filtro depois da curva**: 10 biquads × 5 floats | 90/90 estáveis (deslocado: 9/81) |
| +0x5E4 | nível de saída do estágio | −31,2..17 |
| +0x5E8..+0x61F | filtro de decimação: 2 etapas de 7 floats (5 coeficientes + 2 extras) | 18/18 estáveis com passo de 28 B (`.up` e pedal); o "amp 1 fora" era leitura com passo errado de 20 B |
| +0x620 / +0x624 | **mistura**: sinal processado / sinal original | ex.: 6,1 / 0,3 |
| +0x628 | **limiar do clipper** suave (saída × 0,6, teto 0,9999) | 0,5..12 |

**Como a curva é usada:** índice = x × 256, com interpolação; valores negativos usam a curva espelhada; acima do índice 255 usa +0x518.

**Constantes do código:** escala da curva 256,0 / −256,0; clipper 0,9999 e 0,6; passos de nível 0,002 e 0,005; 0,2.

**O que não está neste bloco:** o **Tone** (16 conjuntos de 56 B em 0xC488C0, aplicados depois do amp; ver [`../dsp.md`](../dsp.md)) e o gabinete ([`../ir/ir.md`](../ir/ir.md)).

## Como o amp processa

- **Sobreamostragem 2x:** o laço processa 2 subamostras por amostra (média da anterior com a atual).
- **Taxa interna de 96 kHz** [VERIFICADO 2x, 01/12]: base de 48 kHz (medida + código); `amp_processar` processa 2 subamostras por amostra (interpolação linear, depois média); ver `descobertas/08`.
- **Limitação:** a curva é espelhada (simétrica), então o estágio **não gera harmônicos pares** por si [VERIFICADO no código].
- A "dobra" de alguns amps (a curva atinge 1,0 antes do ponto 255 e cai) é real nos dados; o efeito no som não foi verificado.
- Passo a passo completo do processamento: [`../dsp.md`](../dsp.md).

## O nó 0x17 e o amp, passo a passo [VERIFICADO 2x]

**Nó 0x17** (`FUN_00832c10`), pelo modo em estado + 0:

| Modo | O que faz |
|---|---|
| 1 | reinicia: avisa o sistema (`0x832BE0`), zera o volume da saída (0x8174B8), religa os blocos que estavam ligados (2 → 1 em +0x10, +0x63C, +0x694, +0x6E0, +0x764), passa ao modo 2 e cala o bloco |
| **2** | **normal**: Q31 → float, passa-alta ~20 Hz (`0x832B80`), `amp_processar`, float → Q31 |
| 3 | inicia o afinador (`0xC13D7C`), avisa o sistema (`0x832BE0`), passa ao modo 4 e cala (ver [`../afinador/afinador.md`](../afinador/afinador.md)) |
| 4 e outros | não mexe |

**`amp_processar`, por amostra:**
1. **Pré-ganho com rampa:** anda 0,002 por amostra até `+0x0C[ganho] × +0x118` (girar o Gain não estala).
2. **2 subamostras:** {anterior, média(anterior, atual)}. Para cada uma: × pré-ganho → 10 biquads (+0x50) → curva → × `+0x2C[ganho]` → 10 biquads (+0x51C) → × `+0x5E4`.
3. **Curva** (`0x8327C8`): índice = trunc(|x| × 256), interpolação linear; acima de 254 usa o ponto 255; x ≤ 0 usa o espelho.
4. Média das 2 subamostras → 2 biquads de decimação (+0x5E8) → **2 biquads do Tone** (0x8173C8).
5. **Mistura:** saída × +0x620 + entrada × +0x624.
6. **Clipper suave** (`0x832860`, limiar t = +0x628): até t passa reto; entre t e t + 1, `t + (0,9999 − t)·√(x − t)`; acima, 0,9999; espelhado para negativos; tudo × 0,6.
7. **Controle automático de nível:** a saída é multiplicada por um ganho que anda 0,005 por amostra até o alvo.

**Controle automático de nível (escondido; desligado de fábrica)** — depois de cada bloco:
- Um detector (passa-alta ~20 Hz fixo, `0x83276C`) mede o pico do bloco.
- Se o limite (+0x4C) for **maior** que o pico por mais de 20 blocos: alvo = `(limite − pico) / limite`, ou 0,2 se o pico for menor que 20% do limite.
- Senão, depois de 5 blocos: alvo = 1,0.
- Com o limite 0 de fábrica, o alvo vai para 1,0 e fica lá.

## Esquisitices do original

A reescrita repete todas, para ficar idêntica.

| O que acontece | Efeito |
|---|---|
| Ao ligar, a iniciação (`0xC13BF8`) zera o ganho de nível e o alvo; o alvo só vira 1,0 depois de 5 blocos | **entrada suave**: o 1º bloco passa **sem amp** (só o passa-alta), os 6 seguintes saem **mudos** e o som sobe em ~200 amostras |
| O estado do detector, a amostra anterior e o passa-alta do nó **não** são zerados na iniciação | o 1º bloco depois de religar herda restos do anterior |
| O controle de nível aplica o alvo "0,2" quando o pico é **pequeno** e `(limite − pico)/limite` quando é grande | o oposto do que o nome sugere; de fábrica não importa (limite 0) |

## Reescrita em C (07/12/2026)

- `no17_processar()` (nó inteiro) e `amp_processar()` (só o amp, em float) usam o mesmo bloco de 0x62C bytes do DSP (estado + 0x10); `amp_definir_tone()` copia o Tone da tabela de fábrica. Compilar com `-ffp-contract=off`.
- **Não reescrito:** o aviso ao sistema nos modos 1 e 3 (`0x832BE0`). A iniciação do afinador no modo 3 (`0xC13D7C`) usa o C de `../afinador/` (07/12).

| Teste | Resultado |
|---|---|
| **Bit a bit** contra o código de fábrica (nó 0x17) no emulador ARM | **0 amostras diferentes** e estado igual em 14 casos: os 9 amps, ganho 0 a 7, Tones 0/7/15, troca de ganho e de Tone no meio (rampas), controle de nível ligado com limite 0,3 e 2,0; e a entrada suave como descrita acima |
| **Referência independente** `AmpRender.java` (double), amp já estabilizado | correlação 0,999996 a 1,000000; erro RMS de 0,03% a 0,27% do sinal (tolerância do teste: 0,5%). Os picos de erro (até 0,02) são amostras isoladas perto dos limites da curva e do clipper, onde float e double se separam |

## Pré-ganho de cada amp [VERIFICADO]

Pré-ganho efetivo = +0x0C × +0x118, do knob mínimo ao máximo:

| Amp (firmware) | Posição no seletor | Pré-ganho |
|---|---|---|
| 0 | 1 | 0,0003..0,0027 |
| 1 | 2 | 0,008..0,069 |
| 2 | 3 | 2,5..75 |
| 3 | 4 | 9..34 |
| 4 | 5 | 6..179 |
| 5 | 6 | 0,25..30 |
| 6 | 7 | −0,44..−1,45 (fase invertida) |
| 7 | 8 | 10..500 |
| 8 | 9 | −0,44..−1,45 (fase invertida) |

- Valores de fábrica [VERIFICADO no `.up`]: o pré-ganho efetivo cresce em todas as posições do knob nos 9 amps (amp 3: posições 1 e 2 iguais); o nível pós-curva é constante por amp, exceto amps 3 e 4 (cai 4 dB).
- **Filtros** [VERIFICADO 2x]: resposta calculada por dois métodos (fórmula e impulso + DFT), diferença máxima 0,0000 dB nos 9 amps; resultados idênticos com o `.up` e com o dump do pedal (JSON byte a byte igual). Os dois métodos testam a mesma implementação; a convenção do biquad (y = b0·x + b1·x1 + b2·x2 − a1·y1 − a2·y2) é sustentada pelo teste de estabilidade 90/90 e pela recusa da convenção oposta (polos instáveis).

## Nomes dos amps

Posição 1 do seletor = amp 0 do firmware [VERIFICADO 2x, 01/12: código sem tabela de troca + prova da 4ª posição; `descobertas/06`].

| Posição | Nome no manual [RELATO] | Amp real provável |
|---|---|---|
| 1 | US GOLD 50 B | Friedman de 50 W [SUPOSIÇÃO] |
| 2 | UK Gold Clean | alguma Marshall, não dito qual [SUPOSIÇÃO] |
| 3 | Cali-MK 3 Clean | Mesa/Boogie Mark III [RELATO] |
| 4 | Power-Zone Dist | Koch Powertone [RELATO] |
| 5 | Power-Zone Clean | Koch Powertone [RELATO] |
| 6 | US Gold 100 Clean | Friedman Brown Eye 100 (BE-100) [RELATO] |
| 7 | Cali JP A | Mesa/Boogie JP-2C (John Petrucci) [SUPOSIÇÃO] |
| 8 | Cali JP B | Mesa/Boogie JP-2C (John Petrucci) [SUPOSIÇÃO] |
| 9 | Gas Station Clean | Diezel Hagen [RELATO] |

- **Fontes:** manual Sinco CUBE-BABY em manuals.plus e anúncios LEKATO / Mercado Livre / Reverb. O manual agrupa 1-2, 3-5 e 6-9 em três categorias de timbre (tradução ruim: "surd", "overload", "distortion").
- Os nomes seguem a convenção da Mooer (mesmo ecossistema chinês); as equivalências vêm da linha Micro Preamp da Mooer (ali também UK Gold 900 = Marshall JCM900).
- **Comparação com os ganhos** [VERIFICADO no firmware, parcial]: o amp 7 vai até 500x (o mais alto, coerente com "Cali JP B"); o amp 8 só −0,44..−1,45x (coerente com "Gas Station Clean"). Mas nem todos os "Clean" batem: o amp 4 ("Power-Zone Clean") chega a 179x. Falta confirmar a ordem ouvindo.

---
*Origem: dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md`; antes, parte do `CLAUDE.md` movida em 29/11 (original em `backup/docs/pre-reorganizacao-20261129/CLAUDE.md`).*
