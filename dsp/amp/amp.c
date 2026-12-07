/* Amp do Cube Baby em C, equivalente bit a bit ao original (ver amp.h). */
#include <math.h>
#include <string.h>
#include "amp.h"

static float F(const amp_bloco_t *a, int off) { float v; memcpy(&v, a->b + off, 4); return v; }

static int32_t cvt_s32(float x)
{
    if (x != x) return 0;
    if (x >= 2147483648.0f) return INT32_MAX;
    if (x <= -2147483648.0f) return INT32_MIN;
    return (int32_t)x;
}

/* 0x80A5CE: biquads em cascata com coeficientes de 5 em 5 (produto e soma separados) */
static float biquads5(float x, const unsigned char *c8, float *st, int etapas)
{
    for (int k = 0; k < etapas; k++, c8 += 20, st += 4) {
        float c[5]; memcpy(c, c8, sizeof c);
        float x1 = st[0], x2 = st[1], y1 = st[2], y2 = st[3];
        float y = x * c[0];
        y = y + x1 * c[1];
        y = y + x2 * c[2];
        y = y - y1 * c[3];
        y = y - y2 * c[4];
        st[0] = x; st[1] = x1; st[2] = y; st[3] = y1;
        x = y;
    }
    return x;
}
/* 0x80A59C: idem, coeficientes de 7 em 7 */
static float biquads7(float x, const float *c, float *st, int etapas)
{
    for (int k = 0; k < etapas; k++, c += 7, st += 4) {
        float x1 = st[0], x2 = st[1], y1 = st[2], y2 = st[3];
        float y = x * c[0];
        y = y + x1 * c[1];
        y = y + x2 * c[2];
        y = y - y1 * c[3];
        y = y - y2 * c[4];
        st[0] = x; st[1] = x1; st[2] = y; st[3] = y1;
        x = y;
    }
    return x;
}
static float biquads7b(float x, const unsigned char *c8, float *st, int etapas)
{
    float c[14]; memcpy(c, c8, (size_t)etapas * 28); return biquads7(x, c, st, etapas);
}

/* 0x8327C8: curva de saturação de 256 pontos, espelhada para x <= 0 */
static float curva(const amp_bloco_t *a, float x)
{
    const unsigned char *c = a->b + 0x11C;
    float tab_i, tab_j, fim; memcpy(&fim, c + 0x3FC, 4);
    float v = (x > 0.0f) ? x * 256.0f : x * -256.0f;
    int32_t i = cvt_s32(v);
    float r;
    if (i > 0xFE) r = fim;
    else {
        float fr = v - (float)i;
        memcpy(&tab_j, c + 4 * (i + 1), 4); memcpy(&tab_i, c + 4 * i, 4);
        float t = fr * tab_j;
        r = fmaf(tab_i, 1.0f - fr, t);
    }
    return (x > 0.0f) ? r : -r;
}

/* 0x832860: clipper suave (limiar t), saída × 0,6 */
static float clipper(float x, float t)
{
    const float K = 0x1.fff2e4p-1f;          /* 0,9999 */
    float r;
    if (t + 1.0f < x) r = K;
    else if (t < x) r = fmaf(K - t, sqrtf(x - t), t);
    else {
        float m = -(t + 1.0f);
        if (m > x) r = -K;
        else if (-t <= x) r = x;
        else r = fmaf(-(K - t), sqrtf(-x - t), -t);
    }
    return r * 0x1.333334p-1f;               /* 0,6 */
}

/* 0x83276C: filtro fixo do detector de pico (coeficientes em 0x80C378, iguais ao passa-alta ~20 Hz) */
static float detector(float *st, float x)
{
    const float b0 = 0x1.ff017ap-1f, b1 = -0x1.ff017ap+0f, b2 = 0x1.ff017ap-1f, a1 = -0x1.ff013ap+0f, a2 = 0x1.fe0376p-1f;
    float x1 = st[0], x2 = st[1], y1 = st[2], y2 = st[3];
    st[0] = x;
    float s = x2 * b2;
    st[1] = x1;
    s = fmaf(x1, b1, s);
    s = fmaf(b0, x, s);
    float d = y2 * a2;
    st[3] = y1;
    d = fmaf(y1, a1, d);
    float y = s - d;
    st[2] = y;
    return y;
}

/* 0x832B80: passa-alta fixo ~20 Hz do nó */
static float passa_alta(float *st, float x)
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

void amp_definir_tone(amp_est_t *e, const float tabela[16][14], int tone)
{
    memcpy(e->tone, tabela[15 - tone], sizeof e->tone);
}

static void iniciar(amp_est_t *e)            /* 0xC13BF8 */
{
    memset(e->filtro_ent, 0, sizeof e->filtro_ent);
    memset(e->filtro_pos, 0, sizeof e->filtro_pos);
    memset(e->filtro_dec, 0, sizeof e->filtro_dec);
    memset(e->tone_est, 0, sizeof e->tone_est);
    e->pre = 0.0f; e->nivel_alvo = 0.0f; e->nivel = 0.0f;
    e->cont_baixo = 0; e->cont_alto = 0;
}

void amp_processar(amp_bloco_t *a, amp_est_t *e, float *buf, int n)
{
    if (a->b[0] == 0) return;
    if (a->b[0] == 1) { a->b[0] = 2; iniciar(e); return; }

    int g = a->b[1];
    float alvo_pre = F(a, 0x0C + 4 * g) * F(a, 0x118);
    float pos = F(a, 0x2C + 4 * g);
    const float PASSO_NIVEL = 0x1.47ae14p-8f; /* 0,005 */
    if (e->nivel > e->nivel_alvo) e->nivel = e->nivel - PASSO_NIVEL;
    if (e->nivel_alvo > e->nivel) e->nivel = e->nivel_alvo;
    float pico = 0.0f;

    for (int i = 0; i < n; i++) {
        float ant = e->anterior, x = buf[i];
        float sub[2] = { ant, (ant + x) * 0.5f };
        e->anterior = x;
        float p = e->pre;                    /* rampa do pré-ganho: 0,002 por amostra */
        if (p < alvo_pre) { p = p + 0x1.0624dep-9f; if (p > alvo_pre) p = alvo_pre; e->pre = p; }
        else if (p > alvo_pre) { p = p - 0x1.0624dep-9f; if (p < alvo_pre) p = alvo_pre; e->pre = p; }
        for (int k = 0; k < 2; k++) {        /* 2 subamostras (96 kHz por dentro) */
            float v = sub[k] * e->pre;
            v = biquads5(v, a->b + 0x50, e->filtro_ent, 10);
            v = curva(a, v);
            v = v * pos;
            v = biquads5(v, a->b + 0x51C, e->filtro_pos, 10);
            sub[k] = F(a, 0x5E4) * v;
        }
        float y = (sub[0] + sub[1]) * 0.5f;
        y = biquads7b(y, a->b + 0x5E8, e->filtro_dec, 2);
        y = biquads7(y, e->tone, e->tone_est, 2);
        y = y * F(a, 0x620);
        y = fmaf(buf[i], F(a, 0x624), y);
        y = clipper(y, F(a, 0x628));
        buf[i] = y;
        float d = fabsf(detector(e->detector, y));
        if (pico < d) pico = d;
        if (e->nivel < e->nivel_alvo) {      /* controle de nível: sobe 0,005 por amostra até o alvo */
            float u = e->nivel + PASSO_NIVEL;
            e->nivel = (e->nivel_alvo >= u) ? u : e->nivel_alvo;
        }
        buf[i] = buf[i] * e->nivel;
    }

    float lim = F(a, 0x4C);                  /* controle automático de nível (desligado de fábrica: limite 0) */
    if (lim > pico) {
        e->cont_alto = 0;
        if (e->cont_baixo <= 0x13) { e->cont_baixo++; return; }
        e->nivel_alvo = (lim * 0x1.99999ap-3f <= pico) ? (lim - pico) / lim : 0x1.99999ap-3f;
    } else {
        e->cont_baixo = 0;
        if (e->cont_alto <= 4) e->cont_alto++;
        else e->nivel_alvo = 1.0f;
    }
}

void no17_processar(unsigned char *estado, amp_bloco_t *a, amp_est_t *e, amp_hpf_t *h, float *volume_saida, int32_t *buf, int n,
                    afinador_t *af, const float *cordas)
{
    unsigned char modo = estado[0];
    if (modo == 1) {                         /* reinicia: cala, zera o volume da saída e religa os blocos */
        *volume_saida = 0.0f;
        if (estado[0x10] == 2) estado[0x10] = 1;
        static const int OFF[4] = { 0x63C, 0x694, 0x6E0, 0x764 };
        for (int k = 0; k < 4; k++) if (estado[OFF[k]] == 2) estado[OFF[k]] = 1;
        estado[0] = 2;
        for (int i = 0; i < n; i++) buf[i] = 0;
        return;
    }
    if (modo == 3) {                         /* afinador: inicia (0xC13D7C), avisa o sistema (0x832BE0, não reescrito), passa ao modo 4 e cala */
        afinador_iniciar(af, estado + 4, cordas);
        estado[0] = 4;
        for (int i = 0; i < n; i++) buf[i] = 0;
        return;
    }
    if (modo != 2) return;
    for (int i = 0; i < n; i++) { float x = (float)buf[i] * 4.6566129e-10f; memcpy(&buf[i], &x, 4); }
    float *f = (float *)(void *)buf;
    for (int i = 0; i < n; i++) f[i] = passa_alta(h->st, f[i]);
    amp_processar(a, e, f, n);
    for (int i = 0; i < n; i++) { float x; memcpy(&x, &buf[i], 4); buf[i] = cvt_s32(x * 2147483648.0f); }
}
