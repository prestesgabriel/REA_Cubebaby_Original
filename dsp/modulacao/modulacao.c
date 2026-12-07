/* Bloco de modulação do Cube Baby em C, equivalente bit a bit ao original (ver modulacao.h). */
#include <math.h>
#include <string.h>
#include "modulacao.h"
#include "seno_tab.h"

static float F(const mod_param_t *p, int off) { float v; memcpy(&v, p->b + off, 4); return v; }
static void  W(mod_param_t *p, int off, float v) { memcpy(p->b + off, &v, 4); }

static int cvt_s32(float x)
{
    if (x != x) return 0;
    if (x >= 2147483648.0f) return 2147483647;
    if (x <= -2147483648.0f) return (-2147483647 - 1);
    return (int)x;
}
static unsigned cvt_u32(float x)
{
    if (x != x || x <= 0.0f) return 0;
    if (x >= 4294967296.0f) return 4294967295u;
    return (unsigned)x;
}
static float tabela(float in)                 /* parte comum do seno e do cosseno da ROM (interpolação na tabela) */
{
    float fi = in * 512.0f;
    unsigned idx = cvt_u32(fi) & 0x1FFu;
    float fr = fi - (float)idx;
    float r = fr * SENO_TAB[idx + 1];
    return fmaf(1.0f - fr, SENO_TAB[idx], r);
}
static float seno_rom(float x)                /* 0x5FC50 */
{
    float in = x * 0.15915493667125702f;
    int n = cvt_s32(in);
    if (x < 0.0f) n -= 1;
    return tabela(in - (float)n);
}
static float cosseno_rom(float x)             /* 0x5FBD4 */
{
    float in = fmaf(x, 0.15915493667125702f, 0.25f);
    int n = cvt_s32(in);
    if (in < 0.0f) n -= 1;
    return tabela(in - (float)n);
}
static float tangente_rom(float x)            /* 0x5FCC8 */
{
    float s = seno_rom(x);
    return s / cosseno_rom(x);
}

/* formas do LFO (tabela 0x80C390) */
static float forma(int f, float fase)
{
    if (f == 0) { float s = seno_rom(fmaf(fase, 6.2831855f, 4.712389f)); return (s + 1.0f) * 0.5f; }   /* 0x8331F6 */
    if (f == 1) { float t = fase + fase; if (!(fase < 0.5f)) t = 2.0f - t; return t; }                  /* 0x8331D4 */
    return fase;                                                                                        /* 0x8331F4 */
}
static float girar(float fase, float passo)  /* 0x8332CC: fase entre 0 e 1 */
{
    float f = fase + passo;
    if (f > 1.0f) return f - 1.0f;
    if (f < 0.0f) f = f + 1.0f;
    return f;
}
static float biquad(float x, const float *c, float *st)   /* 0x80A5FE: um biquad (produto e soma separados) */
{
    float x1 = st[0], x2 = st[1], y1 = st[2], y2 = st[3];
    float y = x * c[0];
    y = y + x1 * c[1];
    y = y + x2 * c[2];
    y = y - y1 * c[3];
    y = y - y2 * c[4];
    st[0] = x; st[1] = x1; st[2] = y; st[3] = y1;
    return y;
}
static float bq_p(float x, const mod_param_t *p, int off, float *st)
{
    float c[5]; memcpy(c, p->b + off, sizeof c); return biquad(x, c, st);
}
static float ler_linha(const mod_est_t *e, float atraso)  /* 0x833228 */
{
    float d = (float)e->pos - atraso;
    d = d - 1.0f;
    if (d < 0.0f) d = d + 900.0f;
    int i = cvt_s32(d);
    int j = i + 1;
    if (j >= MOD_LINHA) j = 0;
    float fr = d - (float)i;
    float r = fr * e->linha[j];
    return fmaf(e->linha[i], 1.0f - fr, r);
}
static void escrever_linha(mod_est_t *e, float v)          /* 0x8332A0 */
{
    short p0 = e->pos;
    short np = (short)(p0 + 1);
    e->pos = np;
    e->linha[p0] = v;
    if (np >= MOD_LINHA) e->pos = 0;
}

static void flanger(mod_param_t *p, mod_est_t *e, float *buf, int n)        /* tipo 0 */
{
    float prof = F(p, 8) * 899.0f;
    for (int i = 0; i < n; i++) {
        float ph = girar(F(p, 0x50), F(p, 0xC)); W(p, 0x50, ph);
        float d = forma(p->b[4], ph) * prof;
        float y = bq_p(ler_linha(e, d), p, 0x14, e->filtro_est);
        escrever_linha(e, fmaf(F(p, 0x10), y, buf[i]));
        float z = bq_p(y, p, 0x30, e->filtro_est + 4);
        float mix = F(p, 0x4C);
        buf[i] = fmaf(mix, z, (1.0f - mix) * buf[i]);
    }
}
static void tremolo(mod_param_t *p, mod_est_t *e, float *buf, int n)        /* tipo 1 */
{
    for (int i = 0; i < n; i++) {
        float ph = girar(F(p, 0x4C), F(p, 0xC)); W(p, 0x4C, ph);
        float x = buf[i];
        float l = forma(p->b[4], ph);
        float v = fmaf(-(l * x), F(p, 8), x);
        float a = bq_p(v, p, 0x10, e->filtro_est);
        float s = a * F(p, 0x48);
        (void)bq_p(s, p, 0x2C, e->filtro_est + 4);   /* o original calcula e grava, mas a saída é sobrescrita logo depois */
        s = s * F(p, 0x48);
        buf[i] = s + s;
    }
}
static void phaser(mod_param_t *p, mod_est_t *e, float *buf, int n)         /* tipo 2 */
{
    int etapas = p->b[5] + 1; if (etapas >= 3) etapas = 3;
    for (int i = 0; i < n; i++) {
        float ph = girar(F(p, 0x1C), F(p, 8)); W(p, 0x1C, ph);
        float l = forma(p->b[4], ph);
        float f = fmaf(l, F(p, 0x14) - F(p, 0x10), F(p, 0x10));
        float t = tangente_rom((F(p, 0xC) * 3.1415927f) * 2.0833333e-05f);
        float a = (t - 1.0f) / (t + 1.0f);
        float c = cosseno_rom((f * 6.2831855f) * 2.0833333e-05f);
        float um_a = 1.0f - a;
        float b1 = -(c * um_a);
        float co[5] = { -a, b1, 1.0f, b1, -a };
        float y = buf[i];
        for (int k = 0; k < etapas; k++) y = biquad(y, co, e->filtro_est + 4 * k);
        buf[i] = ((y + buf[i]) * F(p, 0x18)) * 1.5f;
    }
}
static void autowah(mod_param_t *p, mod_est_t *e, float *buf, int n)        /* tipo 3 */
{
    for (int i = 0; i < n; i++) {
        float ph = girar(F(p, 0x50), F(p, 8)); W(p, 0x50, ph);
        float l = forma(p->b[4], ph);
        float f = fmaf(l, F(p, 0x10) - F(p, 0xC), F(p, 0xC));
        float t = tangente_rom(((f * 0.5f) * 3.1415927f) * 2.0833333e-05f);
        float a = (t - 1.0f) / (t + 1.0f);
        float c = cosseno_rom((f * 6.2831855f) * 2.0833333e-05f);
        float b0 = (a + 1.0f) * 0.5f;
        float co[5] = { b0, 0.0f, -b0, -(c * (1.0f - a)), -a };
        float y = bq_p(buf[i], p, 0x14, e->filtro_est);
        y = bq_p(y, p, 0x30, e->filtro_est + 4);
        y = biquad(y, co, e->filtro_est + 8);
        float mix = F(p, 0x4C);
        buf[i] = fmaf(mix, y, (1.0f - mix) * buf[i]);
    }
}
static void varrido(mod_param_t *p, mod_est_t *e, float *buf, int n)        /* tipo 4 */
{
    for (int i = 0; i < n; i++) {
        float ph = girar(F(p, 0x54), F(p, 8)); W(p, 0x54, ph);
        float l = forma(p->b[4], ph);
        float f = fmaf(l, F(p, 0x14) - F(p, 0x10), F(p, 0x10));
        float w = ((f + f) * 3.1415927f) * 3.0517578e-05f;
        float k = w * F(p, 0xC);
        float um_k = 1.0f - k;
        float b0 = k * um_k;
        float c = fmaf(-(w * w), 0.5f, 1.0f);
        float co[5] = { b0, 0.0f, -b0, (c * -2.0f) * um_k, um_k * um_k };
        float y = bq_p(buf[i], p, 0x18, e->filtro_est);
        y = bq_p(y, p, 0x34, e->filtro_est + 4);
        y = biquad(y, co, e->filtro_est + 8);
        float mix = F(p, 0x50);
        buf[i] = fmaf(mix, y, (1.0f - mix) * buf[i]);
    }
}
static void chorus(mod_param_t *p, mod_est_t *e, float *buf, int n)         /* tipo 5 */
{
    float prof = F(p, 8) * 499.0f;
    for (int i = 0; i < n; i++) {
        float vel = F(p, 0xC);
        float ph1 = girar(F(p, 0x50), vel); W(p, 0x50, ph1);
        float ph2 = girar(F(p, 0x54), vel);
        if (ph2 > 1.0f) ph2 = ph2 - 1.0f;
        W(p, 0x54, ph2);
        float r1 = ler_linha(e, fmaf(forma(p->b[4], ph1), prof, 400.0f));
        float r2 = ler_linha(e, fmaf(forma(p->b[4], F(p, 0x54)), prof, 400.0f));
        float m = (r1 + r2) * 0.5f;
        float x = buf[i];
        m = bq_p(m, p, 0x14, e->filtro_est);
        m = (x + m) * 0.5f;
        float y = bq_p(m, p, 0x30, e->filtro_est + 4);
        escrever_linha(e, fmaf(F(p, 0x10), y, buf[i]));
        float mix = F(p, 0x4C);
        buf[i] = fmaf(mix, y, (1.0f - mix) * buf[i]);
    }
}

void mod_processar(mod_param_t *p, mod_est_t *e, float *buf, int n)          /* 0x833864 */
{
    unsigned char est = p->b[0], tipo = p->b[1];
    if (est == 0) return;
    if (est == 1 || e->tipo_atual != tipo) {      /* ligar ou trocar de tipo: zera a linha e os filtros (0xC13C88) */
        p->b[0] = 2;
        e->tipo_atual = tipo;
        e->pos = 0;
        memset(e->linha, 0, sizeof e->linha);
        memset(e->filtro_est, 0, sizeof e->filtro_est);
        return;
    }
    switch (e->tipo_atual) {
    case 0: flanger(p, e, buf, n); break;
    case 1: tremolo(p, e, buf, n); break;
    case 2: phaser(p, e, buf, n); break;
    case 3: autowah(p, e, buf, n); break;
    case 4: varrido(p, e, buf, n); break;
    case 5: chorus(p, e, buf, n); break;
    default: break;                               /* 6 e 7: nada */
    }
}
