# Os 9 amps

> Dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).

## Os 9 amps [VERIFICADO]
Cada amp é um bloco de **dados** na flash (um setor de 4 KB em 0x60000 + n*0x1000), igual ao .up e gravável pelo SysEx normal.
- `FUN_00831504(n)`: lê 0x62B bytes de **flash 0x60001 + n*0x1000** para estado+0x11 (n = 0..8 = byte 0 do preset). Um amp por setor de 4 KB.
- `FUN_00831528(n)`: IR/cab lê 0x807 bytes de flash 0x69001 + n*0x1000 (n = cab-1, 0..7).
- Formato do bloco (offsets relativos ao início do setor; revisado 2x em 2026-11-28 nos 9 amps do .up e da cópia lida do pedal, `AmpChk.java`/`AmpRun.java`):
  - [VERIFICADO 2x] +0x000 = `01 07` nos 9 amps.
  - **Processador do amp = `FUN_008328f0`** (RAM 0x8328F0; recebe o bloco do amp em estado+0x10, onde byte 1 = ganho). Auxiliares: `FUN_008327c8` (busca na curva), `FUN_00832860` (clipper suave), `FUN_0083276c` (biquad final).
  - Campos [VERIFICADO 2x = código de FUN_008328f0 + dados dos 9 amps, idênticos no .up e na cópia do pedal]:
    | Offset | Uso no código | Dados |
    |---|---|---|
    | +0x01 | índice do ganho (0-7) | 07 de fábrica, sobrescrito pelo knob |
    | +0x0C + ganho*4 | pré-ganho por posição do knob (8 floats) | ex.: amp1 0,007..0,06; amp6 30..100 (não precisa ser crescente: amp 3 não é) |
    | +0x2C + ganho*4 | ganho depois da curva, por posição do knob (8 floats) | |
    | +0x4C | limite do controle automático de nível | 0 nos 9 amps (desligado de fábrica) |
    | +0x50..+0x117 | filtro de entrada: 10 biquads x 5 floats | 90/90 etapas estáveis (deslocado 4 B: 25/81) |
    | +0x118 | multiplica o pré-ganho | -0,0145..11,9 |
    | +0x11C..+0x518 | **curva de 256 pontos**, índice = x*256 com interpolação; negativos usam a curva espelhada; acima do índice 255 usa +0x518 | ponto 0 = 0 e ponto 255 ~ 1,0 nos 9 amps |
    | +0x51C..+0x5E3 | filtro depois da curva: 10 biquads x 5 floats | 90/90 estáveis (deslocado: 9/81) |
    | +0x5E4 | nível de saída do estágio | -31,2..17 |
    | +0x5E8..+0x61F | filtro de decimação: 2 etapas de 7 floats (5 coeficientes + 2 extras) | 18/18 estáveis com passo de 28 B (.up e pedal); o "amp 1 fora" era leitura com passo errado de 20 B |
    | +0x620 / +0x624 | mistura: sinal processado / sinal original | ex.: 6,1 / 0,3 |
    | +0x628 | limiar do clipper suave (saída x 0,6, teto 0,9999) | 0,5..12 |
  - Sobreamostragem 2x: o laço processa 2 subamostras por amostra (média da anterior com a atual).
  - Constantes do código: escala da curva 256,0 / -256,0; clipper 0,9999 e 0,6; passos de nível 0,002 e 0,005; 0,2.
- O que NÃO está neste processador: tone (16 conjuntos de 56 B em 0xC488C0, aplicados depois do amp; ver "Cadeia de áudio") e cabinet.
  - A "dobra" de alguns amps (curva atinge 1,0 antes do ponto 255 e cai) é real nos dados; efeito sonoro não verificado.
- [VERIFICADO] Amp tocando na RAM: **byte k do setor = estado + 0x10 + k** (exceto k = 1 = índice do ganho). A 4ª posição do seletor = amp 3; o pedal relê o amp da flash ao trocar de amp.

### Pré-ganho, simulador e valores de fábrica
- Ferramenta: `dsp\amp\AmpSim.java` (reproduz FUN_008328f0: pré-ganho, filtros, curva espelhada com interpolação). Relatório visual: `dsp\amp\relatorios\amps-cube-baby.html` (dados em `dsp\amp\relatorios\amps-dados.json`).
- [VERIFICADO 2x] Resposta dos filtros calculada por dois métodos (fórmula e impulso + DFT): diferença máxima 0,0000 dB nos 9 amps; resultados idênticos com o .up e com o dump do pedal (JSON byte a byte igual). Obs.: os dois métodos testam a minha implementação; a convenção do biquad (y = b0x+b1x1+b2x2 - a1y1 - a2y2) é sustentada pelo teste de estabilidade 90/90 e pela recusa da convenção oposta (polos instáveis).
- [VERIFICADO] Pré-ganho efetivo (+0x0C x +0x118), knob mínimo..máximo: amp0 0,0003..0,0027; amp1 0,008..0,069; amp2 2,5..75; amp3 9..34; amp4 6..179; amp5 0,25..30; amp6 e amp8 -0,44..-1,45 (fase invertida); amp7 10..500.
- [VERIFICADO 2x, 01/12] Taxa interna de 96 kHz: base de 48 kHz (medida + código) e `amp_processar` processa 2 subamostras por amostra (interpolação linear, depois média); ver `descobertas/08`. Limitação estrutural [VERIFICADO no código]: a curva é espelhada (simétrica), então o estágio não gera harmônicos pares por si.
- Valores de fábrica [VERIFICADO no .up]: pré-ganho efetivo (×+0x118) cresce em todas as posições nos 9 amps (amp 3: posições 1 e 2 iguais); nível pós-curva é constante por amp, exceto amps 3 e 4 (cai 4 dB).

### Nomes dos amps
[RELATO] Ordem no seletor (manual Sinco CUBE-BABY em manuals.plus e anúncios LEKATO/Mercado Livre/Reverb): 1 US GOLD 50 B, 2 UK Gold Clean, 3 Cali-MK 3 Clean, 4 Power-Zone Dist, 5 Power-Zone Clean, 6 US Gold 100 Clean, 7 Cali JP A, 8 Cali JP B, 9 Gas Station Clean. O manual agrupa 1-2, 3-5 e 6-9 em três categorias de timbre (tradução ruim: "surd", "overload", "distortion").
[RELATO] Os nomes seguem a convenção da Mooer (mesmo ecossistema chinês). Pela linha Micro Preamp da Mooer: Gas Station = Diezel Hagen; Power-Zone = Koch Powertone; Cali-MK 3 = Mesa/Boogie Mark III; US Gold 100 = Friedman Brown Eye 100 (BE-100); UK Gold 900 = Marshall JCM900.
[SUPOSIÇÃO] US Gold 50 = Friedman de 50 W; UK Gold = alguma Marshall (qual, não dito); Cali JP = Mesa/Boogie JP-2C (John Petrucci). [VERIFICADO 2x, 01/12] Posição 1 do seletor = amp 0 do firmware (código sem tabela de troca + prova da 4ª posição; `descobertas/06`).
[VERIFICADO no firmware, comparação parcial] Pré-ganho efetivo: amp 7 vai até 500x (o mais alto, coerente com "Cali JP B"); amp 8 só -0,44..-1,45x (coerente com "Gas Station Clean"). Os nomes "Clean" não batem todos com os ganhos medidos (ex.: amp 4 "Power-Zone Clean" chega a 179x): falta confirmar a ordem ouvindo.
