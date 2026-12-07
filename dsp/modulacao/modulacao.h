/* Bloco de modulação do Cube Baby, reescrito em C a partir de FUN_00833864 (escolhe o tipo) e dos 6 processadores do
 * firmware original (tabela de saltos 0x80C39C): 0 = flanger (0x8332F4), 1 = tremolo (0x8333A0), 2 = phaser (0x83343C),
 * 3 = auto-wah (0x833540), 4 = filtro varrido ressonante (0x833650), 5 = chorus (0x833754); 6 e 7 = nada.
 * Os knobs de fábrica só usam o chorus (5) e o phaser (2). Mesmo resultado bit a bit que o código de fábrica
 * (dsp/modulacao/teste/teste-modulacao.py). Compilar com -ffp-contract=off. */
#ifndef CUBE_MODULACAO_H
#define CUBE_MODULACAO_H

#define MOD_LINHA 900               /* 0x8184F4: linha de 900 floats (18,75 ms a 48 kHz), usada pelo chorus e pelo flanger */
#define MOD_TAM   0x58              /* bloco de parâmetros: estado + 0x63C até + 0x694 */

/* Bloco da modulação no estado do DSP. Os campos mudam de sentido conforme o tipo (ver modulacao.md),
 * por isso ficam como bytes e são lidos pela posição, como no original. */
typedef struct {
    unsigned char b[MOD_TAM] __attribute__((aligned(4)));
} mod_param_t;
/* +0 estado (0 = desligado, 1 = ligar, 2 = ligado); +1 tipo; +4 forma do LFO (0 = senoide, 1 = triângulo, 2 = dente de serra);
 * +5 nº de etapas − 1 (phaser); demais campos: floats, por tipo. */

typedef struct {
    float linha[MOD_LINHA];         /* 0x8184F4 */
    short pos;                      /* 0x819304 */
    unsigned char tipo_atual;       /* 0x819306 */
    float filtro_est[12];           /* 0x8184C4: estados de até 3 biquads */
} mod_est_t;

/* Processa n amostras (48 kHz) no lugar. */
void mod_processar(mod_param_t *p, mod_est_t *e, float *buf, int n);

#endif
