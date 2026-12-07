# Reverb

> Dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).

## Parâmetros (RAM; temporários)
- **Reverb** (estado+0x6E0, 6 filtros "comb" + 2 all-pass, int16): +1 = 0x50 ganho do molhado; +3..+8 abafamento de cada comb (de 512); **+0xA..+0x15 = ganho de cada comb (Q14) = tempo de decaimento** — o knob (1-15) escolhe uma linha de 0xC487C4 (2943..14612, ~0,18..0,89); +0x16..+0x21 tamanhos dos combs (1193..1511 amostras), +0x22/+0x24 all-pass (449, 653), +0x26 pré-atraso (238); +0x28 = seco (1,0) e +0x2C = molhado (0,2..0,9, tabela 0xC48CE0); +0x30 = 3 biquads de 7 floats (tom do reverb); +2 = byte 8..120 da tabela 0xC48878 (uso não identificado). Mudar tamanhos/pré-atraso exige reiniciar os buffers: não mexer.
- [VERIFICADO, pedal real, 2026-11-28, com OK de Gabriel] 1º envio: valores lidos = análise (reverb 5: Decay 75%, Damping 40, Mix 0,4); Decay 95% e Mix 80% escritos e relidos 2x iguais; **Gabriel ouviu o reverb mais longo e mais alto**. Ele acha a cauda "digitalizada" (causa provável, lida no código: reverb em ponto fixo de 16 bits, Schroeder simples; correção real só no firmware novo).
- **[VERIFICADO na desmontagem] o abafamento é lido com SINAL (`ldrsb` em 0x8339EC/0x833A10/0x833A34); o ganho +1 também (0x8339D6).** O limite antigo (200) deixou o pedal com 150-160 = −106..−96 (filtro clareando; Gabriel "não sentiu diferença"); corrigido no pedal para 40-50 (relido 2x) e o limite passou a 127. Damping máx. = 127/512: efeito leve.
- **Tone do reverb** (novo): troca a 3ª etapa do filtro de saída (estado+0x748, 5 coef.; fábrica = [0,8417 −0,2217 0,1548 −0,4296 0,2044], igual na RAM do pedal) por passa-baixa RBJ 1-16 kHz (calculado para 48 kHz, taxa verificada em 01/12; knob em %); trava de estabilidade no protocolo. Esse filtro só é reiniciado ao ligar o reverb, então NÃO volta ao girar o knob de reverb. [VERIFICADO, pedal real] Tone 30% e Damping 100% (117-127) escritos e relidos 2x.

## Como funciona (lido nas instruções de `FUN_00833938`) [VERIFICADO 2x]
- Roda a **24 kHz**: decima o bloco por 2 (mesmo decimador do delay, com estado próprio em 0x819374), **mesmo com o reverb desligado**.
- **Pré-atraso** (+0x26, 238 amostras ≈ 10 ms) em int16; entrada = decimado × 0,25 em Q15.
- **6 combs em paralelo**, int16, numa memória única de 0x5800 bytes (0x8194A0): cada um guarda entrada + ganho (+0xA, Q14) × abafado(saída), saturando em ±32.767. A soma dos 6 entra na saída com o ganho +1 (/128), **somada à própria entrada** (o seco do reverb).
- **Abafamento** (`0x8338A0`): passa-baixa de 1ª ordem em ponto fixo, `f = (1 − d/512)·y + (d/512)·f_anterior`. **O original chama essa função até 3 vezes por amostra** (uma para testar o teto, outra o piso e a última para o valor), e cada chamada atualiza o estado: com abafamento ≠ 0, o filtro anda 3 passos por amostra.
- **2 all-pass em float** (`0x8338C4`, coeficiente 0,7, tamanhos +0x22/+0x24) encadeados de um jeito incomum: a saída devolvida é o valor intermediário do 2º all-pass.
- **Tom**: 3 biquads (+0x30). Volta a 48 kHz como o delay (ímpar = valor; par = média com o anterior, aqui em float, sem o defeito do delay). Saída = seco (+0x28) × entrada + molhado (+0x2C) × reverb.
- **Sem pré-atraso (+0x26 = 0)** o original lê a entrada de `buf[i]` no lugar do decimado; a partir de i = 1 essa posição já foi sobrescrita pela saída. Parece defeito; com 238 de fábrica não acontece.

## Reescrita em C (07/12/2026) [VERIFICADO 2x]
- `dsp/reverb/reverb.c` + `reverb.h`: `reverb_processar()` com o mesmo bloco de parâmetros do DSP e a mesma memória (os buffers ficam nas mesmas posições do pool). Compilar com `-ffp-contract=off`.
- Teste `dsp/reverb/teste/teste-reverb.py`: (1) **bit a bit** contra o código de fábrica no emulador ARM: 0 amostras diferentes e a memória dos combs igual em 6 casos (parâmetros do pedal lidos do backup da RAM, decaimento longo, abafamento 127 e −100, sem pré-atraso, sinal forte saturando os combs, blocos de 64); (2) **modelo independente em float64** (numpy, escrito a partir desta descrição): erro máximo 2,2e-4 para pico 0,35 ao longo da cauda (diferença da quantização de 16 bits).
