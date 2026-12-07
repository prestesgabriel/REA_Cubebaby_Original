/* Bloco de reverb do Cube Baby em C, equivalente bit a bit ao original (ver reverb.h). */
#include <math.h>
#include <string.h>
#include "reverb.h"

static int cvt_q15(float x)                  /* vcvt.s32.f32 #15: x * 32768, trunca para zero e satura */
{
    float v = x * 32768.0f;
    if (v != v) return 0;
    if (v >= 2147483648.0f) return 2147483647;
    if (v <= -2147483648.0f) return (-2147483647 - 1);
    return (int)v;
}
static short rd16(const reverb_est_t *e, unsigned off) { short v; memcpy(&v, e->pool + off, 2); return v; }
static void wr16(reverb_est_t *e, unsigned off, short v) { memcpy(e->pool + off, &v, 2); }
static float rdf(const reverb_est_t *e, unsigned off) { float v; memcpy(&v, e->pool + off, 4); return v; }
static void wrf(reverb_est_t *e, unsigned off, float v) { memcpy(e->pool + off, &v, 4); }

/* 0x8355D0: decimador por 2 (igual ao do delay). */
static void decimar(const float *x, float *y, int n, float *st)
{
    float ant = st[0];
    for (int i = 0; i < n; i++) {
        float v = x[i];
        if ((i & 1) == 0) {
            float a = fmaf(-st[1], 0.26628807f, v);
            float b = fmaf(-st[2], 0.74536455f, ant);
            float s1 = fmaf(a, 0.26628807f, st[1]);
            float s2 = fmaf(b, 0.74536455f, st[2]);
            st[1] = a; st[2] = b;
            y[i >> 1] = (s1 + s2) * 0.5f;
        }
        ant = v;
    }
    st[0] = ant;
}

/* 0x80A59C: biquads em cascata (igual ao do delay). */
static float biquads(float x, const float *c, float *st, int etapas)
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

/* 0x8338A0: passa-baixa de 1ª ordem em ponto fixo (abafamento do comb k). Cada chamada atualiza o estado. */
static int abafar(reverb_est_t *e, int y, int d, int k)
{
    /* contas em 32 bits com estouro circular, como no ARM */
    int r = (int)((unsigned)(512 - d) * (unsigned)(y * 32) + (unsigned)d * (unsigned)e->abafa_est[k]);
    e->abafa_est[k] = r >> 9;
    r >>= 14;
    if (r > 32767) r = 32767; else if (r < -32768) r = -32768;    /* ssat #16 */
    return r;
}

/* 0x8338C4: dois all-pass em float; o original devolve o valor intermediário "v" (assim está no código). */
static float allpass(const reverb_param_t *p, reverb_est_t *e, float x)
{
    unsigned a1 = e->ap_ini[0] + 4u * (unsigned)e->ap_pos[0], a2 = e->ap_ini[1] + 4u * (unsigned)e->ap_pos[1];
    float v = fmaf(-x, 0.7f, rdf(e, a2));
    float w = fmaf(v, 0.7f, x);
    float u = fmaf(-w, 0.7f, rdf(e, a1));
    float z = fmaf(u, 0.7f, w);
    wrf(e, a1, z);
    wrf(e, a2, u);
    short p1 = (short)(e->ap_pos[0] + 1), p2 = (short)(e->ap_pos[1] + 1);
    e->ap_pos[0] = (p->ap_tam[0] <= p1) ? 0 : p1;
    e->ap_pos[1] = (p->ap_tam[1] <= p2) ? 0 : p2;
    return v;
}

/* 0xC13CB8: monta os buffers no pool. Se não couber (mais de 0x2C00 int16), para no meio, como o original. */
static void iniciar(const reverb_param_t *p, reverb_est_t *e)
{
    unsigned short acc = 0;
    for (int k = 0; k < 6; k++) {
        e->comb_ini[k] = 2u * (unsigned)(short)acc;
        acc = (unsigned short)(acc + (unsigned short)p->tam[k]);
        if ((short)acc > 0x2C00) return;
    }
    short r3 = (short)acc;
    if (acc & 1u) r3 = (short)(acc + 1);
    e->ap_ini[0] = 2u * (unsigned)r3;
    unsigned short u = (unsigned short)(r3 + 2 * (unsigned short)p->ap_tam[0]);
    e->ap_ini[1] = 2u * (unsigned)(short)u;
    u = (unsigned short)(u + 2 * (unsigned short)p->ap_tam[1]);
    if ((short)u > 0x2C00) return;
    e->pre_ini = 2u * (unsigned)(short)u;
    if ((short)(u + (unsigned short)p->pre) > 0x2C00) return;
    memset(e->abafa_est, 0, sizeof e->abafa_est);
    memset(e->pool, 0, REVERB_POOL);
    memset(e->comb_pos, 0, sizeof e->comb_pos);
    memset(e->ap_pos, 0, sizeof e->ap_pos);
    memset(e->filtro_est, 0, sizeof e->filtro_est);
}

void reverb_processar(reverb_param_t *p, reverb_est_t *e, float *buf, int n)
{
    decimar(buf, e->dec, n, e->dec_est);         /* o original decima mesmo com o reverb desligado */
    if (p->estado == 0) return;
    if (p->estado == 1) { p->estado = 2; iniciar(p, e); return; }

    for (int i = 0; i < (n >> 1); i++) {
        int x;
        if (p->pre == 0) {
            x = cvt_q15(buf[i] * 0.25f);         /* sem pré-atraso o original lê buf[i] (já sobrescrito para i >= 1) */
        } else {
            unsigned off = e->pre_ini + 2u * (unsigned)e->pre_pos;
            x = rd16(e, off);
            wr16(e, off, (short)cvt_q15(e->dec[i] * 0.25f));
            short np = (short)(e->pre_pos + 1);
            e->pre_pos = (p->pre <= np) ? 0 : np;
        }
        int acc = x;
        for (int k = 0; k < 6; k++) {
            if (p->tam[k] == 0) continue;
            unsigned off = e->comb_ini[k] + 2u * (unsigned)e->comb_pos[k];
            int y = rd16(e, off);
            acc += ((int)p->molhado_comb * (short)y) >> 7;
            int g = p->ganho[k], d = p->abafa[k];
            int v = x + ((g * abafar(e, y, d, k)) >> 14);
            short out;
            if (v >= 0x8000) out = 0x7FFF;
            else {
                v = x + ((g * abafar(e, y, d, k)) >> 14);
                if (v < -0x8000) out = (short)-0x8000;
                else out = (short)(x + ((g * abafar(e, y, d, k)) >> 14));
            }
            wr16(e, off, out);
            short np = (short)(e->comb_pos[k] + 1);
            e->comb_pos[k] = (p->tam[k] <= np) ? 0 : np;
        }
        float s;
        if (acc >= 0x8000) s = 0.99996948f;
        else if (acc < -0x8000) s = -1.0f;
        else s = (float)acc / 32768.0f;
        s = allpass(p, e, s);
        s = biquads(s, p->filtro, e->filtro_est, 3);
        float ant = e->anterior;
        e->anterior = s;
        buf[2 * i] = fmaf(buf[2 * i], p->seco, ((s + ant) * 0.5f) * p->molhado);
        buf[2 * i + 1] = fmaf(buf[2 * i + 1], p->seco, s * p->molhado);
    }
}
