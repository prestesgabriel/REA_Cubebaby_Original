/* Afinador do Cube Baby, reescrito em C a partir do firmware original:
 *  - iniciação 0xC13D7C; captura no áudio 0x833DC4 + filtro decimador 0x833B74 (chamada pelo nó 0x13 no modo 4);
 *  - análise = uma volta da tarefa 0x83568E: FFT real de 512 pontos (ROM 0x5F7B0, 0x5F5CC, 0x5F614, 0x5F000),
 *    espectro de potência 0x80A91C, busca de harmônicos 0x83566C/0x80A886/0x80A844, refinamento 0x80A7D0/0x8330A6
 *    e nota 0x833BF4.
 * Mesmo resultado bit a bit que o código de fábrica (dsp/afinador/teste/teste-afinador.py). -ffp-contract=off. */
#ifndef CUBE_AFINADOR_H
#define CUBE_AFINADOR_H
#include <stdint.h>

#define AFINADOR_TAM 0x37A0          /* 0x8194A0..0x81CC40 (a mesma memória do reverb: só um dos dois usa por vez) */

/* Memória do afinador, com as mesmas posições do original (ver afinador.md). */
typedef struct { unsigned char m[AFINADOR_TAM] __attribute__((aligned(8))); } afinador_t;

/* 0xC13D7C. cfg = estado + 4: [0] = nº de cordas + 2, [1] = calibração em Hz em relação a 440 (com sinal);
 * tabela = [limite baixo, limite alto, frequência de cada corda...] (de fábrica: CORDAS_PADRAO, 0xC48D68).
 * Escreve 0xFFFF em cfg + 8 (= estado + 0xC, a nota mostrada). */
void afinador_iniciar(afinador_t *t, unsigned char *cfg, const float *tabela);

/* 0x833DC4: guarda 1 amostra filtrada a cada 16 no anel de 2048 (3 kHz). */
void afinador_capturar(afinador_t *t, const float *buf, int n);

/* Uma volta da tarefa 0x83568E (com o pedal no modo afinador): analisa as últimas 512 amostras do anel e devolve a nota
 * (corda × 33 + passo de cents, 16 = afinado; 0xFFFF = nenhuma), que o original grava em estado + 0xC. */
uint16_t afinador_analisar(afinador_t *t);

void fft16(float *b);                /* fft16.c, gerado a partir da ROM */

/* Só para o teste: partes internas, para comparar cada uma com a rotina original (0x5F7B0, 0x80A7D0, 0x80A844,
 * 0x80A886, 0x833BF4). */
void afinador_teste_fft_real(float *b, int n);
float afinador_teste_correlacao(const float *x, float f);
float afinador_teste_pico(const float *P, int k);
float afinador_teste_harmonico(const unsigned char *h, const float *P);
uint16_t afinador_teste_nota(afinador_t *t, float f);

#endif
