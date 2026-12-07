/* Nó de efeitos do Cube Baby em C, equivalente bit a bit a FUN_00832d24 nos modos normal (2) e afinador (4) (ver saida.h). */
#include <math.h>
#include <string.h>
#include "saida.h"

static float limite(float x)                 /* FUN_0083563c */
{
    if (x > 0.99989998f) return 0.99989998f;
    if (x < -0.99989998f) return -0.99989998f;
    return x;
}
static float passa_alta(float *st, float x)  /* 0x832B80 (o mesmo de dsp/amp/amp.c) */
{
    float x1 = st[0], x2 = st[1], y1 = st[2], y2 = st[3];
    float s = x2 * 0x1.ff017ap-1f;
    st[0] = x; st[1] = x1;
    s = fmaf(x1, -0x1.ff017ap+0f, s);
    s = fmaf(x, 0x1.ff017ap-1f, s);
    float d = y2 * 0x1.fe0376p-1f;
    st[3] = y1;
    d = fmaf(y1, -0x1.ff013ap+0f, d);
    float y = s - d;
    st[2] = y;
    return y;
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

    if (*s->modo == 4) {         /* afinador: passa-alta do nó 0x17, captura para a análise e cala a saída */
        for (int i = 0; i < n; i++) { float x = (float)buf[i] * 4.6566129e-10f; memcpy(&buf[i], &x, 4); }
        float *f = (float *)(void *)buf;
        for (int i = 0; i < n; i++) f[i] = passa_alta(s->hpf, f[i]);
        afinador_capturar(s->af, f, n);
        for (int i = 0; i < n; i++) buf[i] = 0;
        return;
    }
    if (*s->modo != 2) return;

    /* o original converte no mesmo buffer (int32 -> float no lugar); memcpy evita problema de "aliasing" no C */
    for (int i = 0; i < n; i++) { float x = (float)buf[i] * 4.6566129e-10f; memcpy(&buf[i], &x, 4); }
    float *f = (float *)(void *)buf;
    mod_processar(s->mod, s->mod_est, f, n);
    delay_processar(s->delay, s->delay_est, f, n);
    reverb_processar(s->rev, s->rev_est, f, n);
    ir_processar(s->ir, f, (unsigned)n);
    for (int i = 0; i < n; i++) { float x; memcpy(&x, &buf[i], 4); buf[i] = cvt_s32(limite(x * v) * 2147483648.0f); }
}
