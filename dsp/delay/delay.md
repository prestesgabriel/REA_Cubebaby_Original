# Delay

> Dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).

## Parâmetros (RAM; temporários)
- **Delay** (estado+0x694): +2 tamanho (u16, amostras, máx. 16383 = 341 ms; o preset só dá 32 passos); +4 feedback (float, byte/128); **+8 = 0,1 e +0xC = 0,01: modulação embutida da linha (profundidade e velocidade do "wobble")** [VERIFICADO no processador]; +0x10..+0x47 = 2 biquads de 7 floats (filtro do eco: tom) iniciados de 0xC48888; +0x48 mix (<0,5: seco 1 e molhado 2x; ≥0,5: seco cai).

## Como funciona (lido nas instruções de `delay_mod_processar`, 0x832484) [VERIFICADO 2x]
- Roda a **24 kHz**: o bloco de 128 amostras é decimado por 2 (`0x8355D0`, dois passa-tudo de 1ª ordem, coeficientes 0,26628807 e 0,74536455).
- **Linha de 16.384 amostras int16** (`0x80F28A`, ~0,68 s a 24 kHz); escreve entrada + feedback × eco, saturando em ±32.767.
- **Tempo** (`0x80F288`) anda 1 amostra por amostra até o alvo (+2), por isso não estala ao girar o knob.
- **Modulação da linha:** LFO `(sen(2π·fase + 3π/2) + 1)/2` com o seno por tabela da ROM (`0x5FC50`, 512 pontos, interpolado); fase += vel/tempo por amostra. Atraso = tempo × (1 − prof) + tempo × LFO × prof, lido com interpolação linear.
- O original **lê a mesma posição duas vezes** e soma 0,45 de cada (eco × 0,9); depois 2 biquads (tom do eco, +0x10).
- Volta a 48 kHz assim: amostra ímpar = seco + eco; par = seco + (anterior + eco)/2, onde "anterior" é o eco anterior **convertido para inteiro** (quase sempre 0). Na prática a amostra par leva só metade do eco: parece um defeito do original; a reescrita o mantém para ficar igual.
- Mix (+0x48): abaixo de 0,5, seco 1 e molhado 2 × mix; acima, molhado 1 e seco 2 − 2 × mix.

## Reescrita em C (07/12/2026) [VERIFICADO 2x]
- `dsp/delay/delay.c` + `delay.h` (+ `seno_tab.h`, tabela de 513 pontos lida da ROM em 0x66148): `delay_processar()` com os mesmos campos do bloco do DSP. As fusões do original (`vfma`/`vfms`) estão escritas com `fmaf`; compilar com `-ffp-contract=off`.
- Teste `dsp/delay/teste/teste-delay.py`: (1) **bit a bit** contra o código de fábrica no emulador ARM: 0 amostras diferentes e a linha de 16.384 igual em 4 casos (tempo mudando no meio, feedback até 0,95, modulação, os dois lados do mix, blocos de 128 e 64); (2) comportamento esperado sem usar o código: o impulso volta em 2 × tempo (+3 amostras do decimador) com a energia esperada (1,00×).
