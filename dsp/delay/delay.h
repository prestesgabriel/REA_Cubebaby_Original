/* Bloco de delay do Cube Baby, reescrito em C a partir de delay_mod_processar (0x832484) e das funções que ele chama
 * no firmware original: decimador por 2 (0x8355D0), LFO (0x8331F6) com seno da ROM (0x5FC50), 2 biquads (0x80A59C)
 * e iniciação (0xC13BA0). Mesmo resultado bit a bit que o código de fábrica (dsp/delay/teste/teste-delay.py).
 * Compilar com -ffp-contract=off (as fusões do original estão escritas com fmaf). */
#ifndef CUBE_DELAY_H
#define CUBE_DELAY_H

#define DELAY_LINHA 16384           /* 0x80F28A: 16.384 amostras int16 a 24 kHz (até ~0,68 s; o preset limita o tempo) */

/* Bloco do delay no estado do DSP (estado + 0x694), mesmos campos e posições do original. */
typedef struct {
    unsigned char estado;           /* +0: 0 = desligado, 1 = ligar (zera tudo), 2 = ligado */
    unsigned char _r;
    short tamanho;                  /* +2: tempo alvo, em amostras a 24 kHz */
    float feedback;                 /* +4 */
    float prof;                     /* +8: profundidade da modulação da linha ("wobble") */
    float vel;                      /* +0xC: velocidade do LFO (incremento de fase por bloco) */
    float filtro[14];               /* +0x10: 2 biquads [b0 b1 b2 a1 a2 x x] (tom do eco) */
    float mix;                      /* +0x48: < 0,5: seco 1 e molhado 2×mix; >= 0,5: molhado 1 e seco 2 − 2×mix */
} delay_param_t;

/* Variáveis globais que o original guarda na RAM. */
typedef struct {
    unsigned short tam_atual;       /* 0x80F288: tempo atual, anda 1 amostra por vez até o alvo */
    short linha[DELAY_LINHA];       /* 0x80F28A */
    short pos;                      /* 0x81728A: posição de escrita */
    float filtro_est[8];            /* 0x81728C: estado dos 2 biquads */
    short anterior;                 /* 0x8172AC: eco anterior convertido para inteiro (ver delay.c) */
    float fase;                     /* 0x8172B0: fase do LFO, 0..1 */
    float dec_est[5];               /* 0x8172B4: estado do decimador */
    float dec[1024];                /* 0x819388: entrada decimada (n/2 amostras) */
} delay_est_t;

/* Processa n amostras (48 kHz) no lugar; n par, n/2 <= 1024 (o pedal usa n = 128). */
void delay_processar(delay_param_t *p, delay_est_t *e, float *buf, int n);

#endif
