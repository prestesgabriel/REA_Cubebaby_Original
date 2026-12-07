/* Bloco de IR do Cube Baby em C (equivalente bit a bit a FUN_00833130 + FUN_0080a66a; ver ir.h). */
#include "ir.h"

/* FUN_0080a66a: 8 saídas por vez; cada saída soma os 512 termos na ordem k = 0..511, com produto e soma
 * arredondados separadamente (vmla.f32), por isso -ffp-contract=off. */
static void conv8(float *saida_fim, const float *c, const float *hist_fim)
{
    float acc[8] = {0};
    for (unsigned k = 0; k < IR_TAPS; k++)
        for (unsigned j = 0; j < 8; j++)            /* acc[7] = amostra mais nova */
            acc[j] = acc[j] + c[k] * hist_fim[(int)j - 8 - (int)k];
    for (unsigned j = 0; j < 8; j++) saida_fim[(int)j - 8] = acc[j];
}

void ir_processar(ir_t *s, float *buf, unsigned n)
{
    if (s->estado == 0) return;                     /* gabinete desligado: passa direto */
    if (s->estado == 1) {                           /* ligar: zera o histórico e devolve o bloco sem mexer */
        s->estado = 2;
        for (unsigned i = 0; i < IR_HIST; i++) s->hist[i] = 0.0f;
        s->pos = IR_HIST / 2;
        return;
    }
    for (unsigned i = 0; i < n; i++) s->hist[s->pos + i] = buf[i];   /* memcpy(P, buf, n*4) */
    s->pos += n;
    for (unsigned i = 0; i < n; i += 8)             /* do fim do bloco para o começo, 8 por vez */
        conv8(buf + (n - i), s->ir, s->hist + (s->pos - i));
    if (s->pos == IR_HIST) {                        /* fim do buffer: as 512 mais novas voltam para o começo */
        for (unsigned i = 0; i < IR_HIST / 2; i++) s->hist[i] = s->hist[IR_HIST / 2 + i];
        s->pos = IR_HIST / 2;
    }
    for (unsigned i = 0; i < n; i++) buf[i] = (1.0f - s->ganho) * buf[i];
}
