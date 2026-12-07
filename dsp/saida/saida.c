/* Nó de efeitos do Cube Baby em C, equivalente bit a bit a FUN_00832d24 no modo normal (ver saida.h). */
#include <string.h>
#include "saida.h"

static float limite(float x)                 /* FUN_0083563c */
{
    if (x > 0.99989998f) return 0.99989998f;
    if (x < -0.99989998f) return -0.99989998f;
    return x;
}
static int32_t cvt_s32(float x)              /* vcvt.s32.f32 */
{
    if (x != x) return 0;
    if (x >= 2147483648.0f) return INT32_MAX;
    if (x <= -2147483648.0f) return INT32_MIN;
    return (int32_t)x;
}

void no13_processar(no13_t *s, int32_t *buf, int n)
{
    /* volume: anda no máximo 0,025 por bloco em direção ao alvo */
    float alvo = s->volume_alvo, v = s->volume;
    if (alvo > v) { float u = v + 0.025f; v = (alvo >= u) ? u : alvo; }
    else          { float u = v - 0.025f; v = (alvo <= u) ? u : alvo; }
    s->volume = v;

    if (*s->modo != 2) return;   /* modo 4 (afinador) chama uma análise que não está reescrita aqui; ver saida.md */

    /* o original converte no mesmo buffer (int32 -> float no lugar); memcpy evita problema de "aliasing" no C */
    for (int i = 0; i < n; i++) { float x = (float)buf[i] * 4.6566129e-10f; memcpy(&buf[i], &x, 4); }
    float *f = (float *)(void *)buf;
    mod_processar(s->mod, s->mod_est, f, n);
    delay_processar(s->delay, s->delay_est, f, n);
    reverb_processar(s->rev, s->rev_est, f, n);
    ir_processar(s->ir, f, (unsigned)n);
    for (int i = 0; i < n; i++) { float x; memcpy(&x, &buf[i], 4); buf[i] = cvt_s32(limite(x * v) * 2147483648.0f); }
}
