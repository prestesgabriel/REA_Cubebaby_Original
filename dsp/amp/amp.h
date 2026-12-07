/* Amp do Cube Baby (nó 0x17), reescrito em C a partir de FUN_00832c10 (nó), FUN_00832b80 (passa-alta ~20 Hz),
 * FUN_008328f0 (amp_processar) e auxiliares (curva 0x8327C8, clipper 0x832860, detector 0x83276C, biquads 0x80A5CE /
 * 0x80A59C, iniciação 0xC13BF8). Mesmo resultado bit a bit que o código de fábrica (dsp/amp/teste/teste-amp.py).
 * Compilar com -ffp-contract=off (as fusões do original estão escritas com fmaf). */
#ifndef CUBE_AMP_H
#define CUBE_AMP_H
#include <stdint.h>
#include "../afinador/afinador.h"

#define AMP_BLOCO 0x62C             /* estado + 0x10 .. + 0x63B: +0 estado, +1 ganho 0-7, +2.. = bytes 2.. do setor do amp */

/* Bloco do amp no estado do DSP (lido pela posição, como no original; ver amps.md). */
typedef struct { unsigned char b[AMP_BLOCO] __attribute__((aligned(4))); } amp_bloco_t;

/* Variáveis globais que o original guarda na RAM. */
typedef struct {
    float anterior;                 /* 0x8174A0: amostra anterior (sobreamostragem 2x) */
    float pre;                      /* 0x81738C: pré-ganho atual (rampa de 0,002 por amostra) */
    float nivel, nivel_alvo;        /* 0x817390 / 0x8173A4: ganho do controle automático de nível */
    unsigned char cont_baixo, cont_alto;   /* 0x8174A4 / 0x817368: contadores de blocos do controle de nível */
    float filtro_ent[40];           /* 0x817400: 10 biquads de entrada */
    float filtro_pos[40];           /* 0x8172C8: 10 biquads depois da curva */
    float filtro_dec[8];            /* 0x81736C: 2 biquads de decimação */
    float tone[14];                 /* 0x8173C8: coeficientes do Tone (2 biquads de 7 floats; ver amp_definir_tone) */
    float tone_est[8];              /* 0x8173A8 */
    float detector[4];              /* 0x817394: filtro do detector de pico (não zerado na iniciação) */
} amp_est_t;

/* Passa-alta fixo do nó (0x8174A8, não zerado na iniciação). */
typedef struct { float st[4]; } amp_hpf_t;

/* Copia o Tone (0-15) da tabela de fábrica: 16 conjuntos de 14 floats (0xC488C0 do .up), linha 15 − tone. */
void amp_definir_tone(amp_est_t *e, const float tabela[16][14], int tone);

/* amp_processar (FUN_008328f0): n amostras float no lugar. */
void amp_processar(amp_bloco_t *a, amp_est_t *e, float *buf, int n);

/* Nó 0x17 inteiro (FUN_00832c10): Q31 no lugar. modo = estado + 0 (0x834660); volume_saida = 0x8174B8 (nó 0x13);
 * flags = ponteiro para estado + 0 (para reiniciar os blocos +0x10, +0x63C, +0x694, +0x6E0, +0x764 no modo 1).
 * af e cordas: memória do afinador e tabela de cordas (o original lê o ponteiro em estado + 8), usados no modo 3. */
void no17_processar(unsigned char *estado, amp_bloco_t *a, amp_est_t *e, amp_hpf_t *h, float *volume_saida, int32_t *buf, int n,
                    afinador_t *af, const float *cordas);

#endif
