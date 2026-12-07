# Modulação (chorus e phaser)

> Dividido em 07/12/2026 a partir de `docs/dsp-amps-ir-efeitos.md` (cada bloco ao lado do seu código). Antes: parte do `CLAUDE.md` movida em 29/11 (original em `backup\docs\pre-reorganizacao-20261129\CLAUDE.md`).

## Parâmetros (RAM; temporários)
- **Modulação** (estado+0x63C): +1 tipo (5 = chorus, 2 = phaser); +8 = 0x834CA4. Chorus: tabela 0xC4878C, 7 × (0,4; 8e-6..45e-6) → o knob de intensidade **só muda a velocidade do LFO** (incremento por amostra: ~0,4..2,2 Hz a 48 kHz; a unidade do incremento é SUPOSIÇÃO); 0,4 fixo (provável profundidade); +0x4C = 0,85 fixo (provável mistura/realimentação). Phaser: tabela 0xC48CC4, 7 × 1e-5..5e-5 (velocidade); fixos +0xC = 5000, +0x10 = 300, +0x14 = 3000 (provável faixa de frequência em Hz), +0x18 = 0,64 (provável realimentação).
- [VERIFICADO no código, tabela de saltos lida nas 2 leituras de RAM (0x80C39C)] processadores de modulação: tipo 5 = chorus `FUN_00833754` (+4 forma do LFO, +8 profundidade, +0xC velocidade, +0x10 realimentação, +0x4C mistura); tipo 2 = phaser `FUN_0083343c` (+5 nº de etapas−1, +8 velocidade, +0xC 5000 = largura, +0x10/+0x14 = frequência mín./máx. do sweep, +0x18 = nível de saída).
