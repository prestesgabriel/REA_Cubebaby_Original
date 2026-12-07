/* Bloco de delay do Cube Baby em C, equivalente bit a bit ao original (ver delay.h). */
#include <math.h>
#include "delay.h"
#include "seno_tab.h"

static int cvt_s32(float x)                  /* vcvt.s32.f32: trunca para zero e satura */
{
    if (x != x) return 0;
    if (x >= 2147483648.0f) return 2147483647;
    if (x <= -2147483648.0f) return (-2147483647 - 1);
    return (int)x;
}
static unsigned cvt_u32(float x)             /* vcvt.u32.f32: trunca e satura em 0 */
{
    if (x != x || x <= 0.0f) return 0;
    if (x >= 4294967296.0f) return 4294967295u;
    return (unsigned)x;
}

/* 0x5FC50: seno por tabela com interpolação linear (512 pontos por volta). */
static float seno_rom(float x)
{
    float in = x * 0.15915493667125702f;     /* 0x3E22F983 */
    int n = cvt_s32(in);
    if (x < 0.0f) n -= 1;
    in = in - (float)n;
    float fi = in * 512.0f;
    unsigned idx = cvt_u32(fi) & 0x1FFu;
    float fr = fi - (float)idx;
    float r = fr * SENO_TAB[idx + 1];
    return fmaf(1.0f - fr, SENO_TAB[idx], r);
}

/* 0x8331F6: LFO entre 0 e 1. */
static float lfo(float fase)
{
    float s = seno_rom(fmaf(fase, 6.2831855f, 4.712389f));
    return (s + 1.0f) * 0.5f;
}

/* 0x8355D0: decimador por 2 (dois passa-tudo de 1ª ordem, meia-banda). */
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

/* 0x80A59C: biquads em cascata (coeficientes de 7 em 7 floats; produto e soma arredondados separadamente). */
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

/* Lê a linha com interpolação linear, "atraso" amostras atrás da posição de escrita. */
static float ler_linha(const delay_est_t *e, float atraso)
{
    float d = (float)e->pos - atraso;
    if (d < 0.0f) d = d + 16384.0f;
    int i = cvt_s32(d);
    int j = i + 1;
    if (j >= DELAY_LINHA) j = i - 0x3FFF;
    float fr = d - (float)i;
    float a = (float)e->linha[j] * 3.0517578e-05f;
    float b = (float)e->linha[i] * 3.0517578e-05f;
    float r = a * fr;
    return fmaf(1.0f - fr, b, r);
}

void delay_processar(delay_param_t *p, delay_est_t *e, float *buf, int n)
{
    if (p->estado == 0) return;
    if (p->estado == 1) {                       /* 0xC13BA0 */
        p->estado = 2;
        e->anterior = 0; e->pos = 0; e->fase = 0.0f;
        e->tam_atual = (unsigned short)p->tamanho;
        for (int i = 0; i < 8; i++) e->filtro_est[i] = 0.0f;
        for (int i = 0; i < DELAY_LINHA; i++) e->linha[i] = 0;
        for (int i = 0; i < 5; i++) e->dec_est[i] = 0.0f;
        return;
    }
    decimar(buf, e->dec, n, e->dec_est);
    float passo = p->vel / (float)e->tam_atual;
    float molhado = p->mix, seco;
    if (molhado >= 0.5f) { seco = fmaf(-molhado, 2.0f, 2.0f); molhado = 1.0f; }
    else { molhado = molhado + molhado; seco = 1.0f; }

    for (int k = 0; k < (n >> 1); k++) {
        if ((int)e->tam_atual > (int)p->tamanho) e->tam_atual--;
        else if ((int)e->tam_atual < (int)p->tamanho) e->tam_atual++;
        float d1 = p->prof;
        float f = e->fase + passo;
        if (f > 1.0f) f = f - 1.0f;
        e->fase = f;
        float L = (float)e->tam_atual;

        /* o original calcula a mesma leitura duas vezes e soma 0,45 de cada (= 0,9 do eco) */
        float m = lfo(e->fase);
        float d2 = p->prof;
        float atraso = fmaf(L, 1.0f - d1, (L * m) * d2);
        float eco = ler_linha(e, atraso) * 0.45f;
        m = lfo(e->fase);
        float d3 = p->prof;
        atraso = fmaf(L, 1.0f - d2, (L * m) * d3);
        eco = fmaf(ler_linha(e, atraso), 0.45f, eco);

        float y = biquads(eco, p->filtro, e->filtro_est, 2);

        int q = cvt_s32(fmaf(p->feedback, y, e->dec[k]) * 32768.0f);
        if (q >= 0x8000) q = 0x7FFF;
        else if (q < -32768) q = -32768;
        e->linha[e->pos] = (short)q;
        short np = (short)(e->pos + 1);
        e->pos = (np >= DELAY_LINHA) ? 0 : np;

        /* saída em 48 kHz: amostra par = seco + (anterior + eco)/2; ímpar = seco + eco. "anterior" é o eco anterior
         * convertido para inteiro (quase sempre 0, porque o eco fica entre −1 e 1): assim está no original. */
        buf[2 * k] = fmaf(((float)e->anterior + y) * molhado, 0.5f, seco * buf[2 * k]);
        buf[2 * k + 1] = fmaf(molhado, y, seco * buf[2 * k + 1]);
        e->anterior = (short)cvt_s32(y);
    }
}
