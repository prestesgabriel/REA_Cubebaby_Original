/* Bloco de reverb do Cube Baby, reescrito em C a partir de FUN_00833938 e das funções que ele chama no firmware
 * original: decimador por 2 (0x8355D0), abafamento dos combs (0x8338A0), 2 all-pass (0x8338C4), 3 biquads (0x80A59C)
 * e iniciação (0xC13CB8). Mesmo resultado bit a bit que o código de fábrica (dsp/reverb/teste/teste-reverb.py).
 * Compilar com -ffp-contract=off (as fusões do original estão escritas com fmaf). */
#ifndef CUBE_REVERB_H
#define CUBE_REVERB_H

#define REVERB_POOL 0x5800          /* 0x8194A0: memória dos 6 combs (int16), 2 all-pass (float) e do pré-atraso (int16) */

/* Bloco do reverb no estado do DSP (estado + 0x6E0), mesmos campos e posições do original (0x84 bytes). */
typedef struct {
    unsigned char estado;           /* +0: 0 = desligado, 1 = ligar (monta os buffers), 2 = ligado */
    signed char molhado_comb;       /* +1: ganho da soma dos combs (/128) */
    unsigned char b2;               /* +2: uso não identificado (não é lido aqui) */
    signed char abafa[6];           /* +3: abafamento de cada comb (/512) */
    unsigned char _r;
    short ganho[6];                 /* +0xA: ganho de cada comb, Q14 (= tempo de decaimento) */
    short tam[6];                   /* +0x16: tamanho de cada comb (amostras a 24 kHz) */
    short ap_tam[2];                /* +0x22: tamanhos dos 2 all-pass */
    short pre;                      /* +0x26: pré-atraso (amostras a 24 kHz) */
    float seco;                     /* +0x28 */
    float molhado;                  /* +0x2C */
    float filtro[21];               /* +0x30: 3 biquads [b0 b1 b2 a1 a2 x x] (tom do reverb) */
} reverb_param_t;

/* Variáveis globais que o original guarda na RAM. As posições na memória (pool) imitam os ponteiros do original. */
typedef struct {
    unsigned char pool[REVERB_POOL] __attribute__((aligned(4)));   /* 0x8194A0 */
    unsigned comb_ini[6];           /* 0x819344: início de cada comb no pool (bytes) */
    short comb_pos[6];              /* 0x81935C */
    int abafa_est[6];               /* 0x819488 */
    unsigned ap_ini[2];             /* 0x819338 */
    short ap_pos[2];                /* 0x819340 */
    unsigned pre_ini;               /* 0x81936C */
    short pre_pos;                  /* 0x819370 (a iniciação não zera) */
    float anterior;                 /* 0x819368: saída anterior (para a volta a 48 kHz; a iniciação não zera) */
    float filtro_est[12];           /* 0x819308 */
    float dec_est[5];               /* 0x819374 (a iniciação não zera) */
    float dec[1024];                /* 0x819388 (mesmo buffer do delay) */
} reverb_est_t;

/* Processa n amostras (48 kHz) no lugar; n par, n/2 <= 1024 (o pedal usa n = 128). */
void reverb_processar(reverb_param_t *p, reverb_est_t *e, float *buf, int n);

#endif
