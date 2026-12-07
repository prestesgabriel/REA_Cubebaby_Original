/* Afinador do Cube Baby em C, equivalente bit a bit ao original (ver afinador.h e afinador.md).
 * A memória do afinador (0x8194A0, 0x37A0 bytes) é usada com as mesmas posições do original; os nomes abaixo dão o
 * significado de cada uma. Os comentários "0x..." citam a instrução ou a rotina original de cada trecho. */
#include <math.h>
#include <string.h>
#include "afinador.h"
#include "afinador_tab.h"
#include "seno_tab.h"

/* posições dentro da memória do afinador (deslocamento a partir de 0x8194A0) */
#define LINHAS     0x0000   /* 16 linhas × 13 amostras: linha do tempo do filtro decimador (0x833B74) */
#define COEF       0x0340   /* 8 linhas × 13 coeficientes (cópia arrumada de FIR_COEF) */
#define POS_ANEL   0x04E0   /* halfword: próxima posição do anel */
#define FFT        0x04E4   /* 512 floats: FFT real e depois o espectro de potência (257 posições) */
#define JANELA     0x0CEC   /* 512 floats: as últimas 512 amostras do anel, em ordem */
#define ANEL       0x14EC   /* 2048 floats: amostras a 3 kHz */
#define LIMIAR     0x34EC   /* float 0,065536: potência mínima do primeiro pico */
#define FRACAO     0x34F0   /* float 0,01: depois do 1º pico, o limiar vira 1% dele */
#define HARM       0x34F4   /* 10 bytes: os picos achados (bin + 1) */
#define NOTA       0x3500   /* bloco da escolha da nota (0x833BF4), ver abaixo */
/* dentro de NOTA: +0 nº de cordas; +4 razões 440/(f×corda); +0x3C limite alto; +0x40 limite baixo;
 * +0x44 última nota (halfword); +0x46 confiança; +0x48 33 razões de cents; +0xCC contadores (33 por corda) */

#define F(t, o)  ((float *)(void *)((t)->m + (o)))
#define B(t, o)  ((t)->m + (o))

static int cvt_s32(float x)                  /* vcvt.s32.f32: trunca para zero e satura */
{
    if (x != x) return 0;
    if (x >= 2147483648.0f) return 2147483647;
    if (x <= -2147483648.0f) return (-2147483647 - 1);
    return (int)x;
}
static unsigned cvt_u32(float x)             /* vcvt.u32.f32 */
{
    if (x != x || x <= 0.0f) return 0;
    if (x >= 4294967296.0f) return 4294967295u;
    return (unsigned)x;
}
static float seno_rom(float x)               /* ROM 0x5FC50 (o mesmo de dsp/delay) */
{
    float in = x * 0.15915493667125702f;
    int n = cvt_s32(in);
    if (x < 0.0f) n -= 1;
    in = in - (float)n;
    float fi = in * 512.0f;
    unsigned idx = cvt_u32(fi) & 0x1FFu;
    float fr = fi - (float)idx;
    float r = fr * SENO_TAB[idx + 1];
    return fmaf(1.0f - fr, SENO_TAB[idx], r);
}

/* ---------- iniciação (0xC13D7C) ---------- */
void afinador_iniciar(afinador_t *t, unsigned char *cfg, const float *tabela)
{
    memset(t->m, 0, AFINADOR_TAM);
    *F(t, LIMIAR) = 0.065536f;
    *F(t, FRACAO) = 0.0099999998f;
    for (int k = 0; k < 8; k++)              /* coeficientes por fase: c = k + 16j, espelhado depois de 103 */
        for (int j = 0; j < 13; j++) {
            int i = k + 16 * j;
            if (i > 0x67) i = 0xCF - k - 16 * j;
            F(t, COEF)[13 * k + j] = FIR_COEF[i];
        }
    unsigned char n = (unsigned char)(cfg[0] - 2);
    unsigned char *P = B(t, NOTA);
    P[0] = n;
    float ref = (float)(signed char)cfg[1] + 440.0f;
    *F(t, NOTA + 0x40) = (ref * tabela[0]) / 440.0f;
    *F(t, NOTA + 0x3C) = (ref * tabela[1]) / 440.0f;
    for (int i = 0; i < (int)n; i++) F(t, NOTA + 4)[i] = 440.0f / (ref * tabela[2 + i]);
    memcpy(B(t, NOTA + 0x48), CENTS, 0x84);
    cfg[8] = 0xFF; cfg[9] = 0xFF;
}

/* ---------- captura (0x833DC4 e o filtro 0x833B74) ---------- */
static float filtro(afinador_t *t, const float *in)
{
    for (int k = 0; k < 16; k++) {           /* cada linha anda uma posição e recebe uma amostra nova */
        float *l = F(t, LINHAS + 0x34 * k);
        memmove(l + 1, l, 0x30);
        l[0] = in[15 - k];
    }
    float s = 0.0f;
    for (int k = 0; k < 16; k++) {
        const float *l = F(t, LINHAS + 0x34 * k);
        if (k <= 7) {
            const float *c = F(t, COEF + 0x34 * k);
            for (int j = 0; j < 13; j++) s = fmaf(c[j], l[j], s);
        } else {                             /* metade de cima: coeficientes das linhas 15-k, de trás para a frente */
            const float *c = F(t, COEF + 0x34 * (15 - k));
            for (int j = 0; j < 13; j++) s = fmaf(c[12 - j], l[j], s);
        }
    }
    return s;
}

void afinador_capturar(afinador_t *t, const float *buf, int n)
{
    uint16_t *pos = (uint16_t *)(void *)B(t, POS_ANEL);
    for (int i = 0; i < n; i += 16) {
        uint16_t p = *pos;
        *pos = (uint16_t)(p + 1);
        F(t, ANEL)[p] = filtro(t, buf + i);
        if (*pos >= 0x800) *pos = 0;
    }
}

/* ---------- FFT (ROM 0x5F5CC, 0x5F614, 0x5F7B0) ---------- */
static void inverter_bits(float *b, int n)   /* 0x5F5CC: troca o ponto complexo i com o de índice de bits invertidos */
{
    for (unsigned i = 0; i < (1u << n); i++) {
        unsigned r = 0;
        for (int k = 0; k < 32; k++) if (i & (1u << k)) r |= 1u << (31 - k);
        r >>= 32 - n;
        if ((int)i < (int)r) {
            float a = b[2 * i], c = b[2 * i + 1];
            b[2 * i] = b[2 * r]; b[2 * i + 1] = b[2 * r + 1];
            b[2 * r] = a; b[2 * r + 1] = c;
        }
    }
}

static void fft(float *b, int n)             /* 0x5F614: FFT complexa direta de 2^n pontos, recursiva */
{
    if (n <= 4) { fft16(b); return; }
    fft(b, n - 1);
    float *h = b + (2 << (n - 1));
    fft(h, n - 1);
    float wc = TWID_COS[14 - n], ws = -TWID_SEN[14 - n];
    float c = 1.0f, s = -0.0f;
    for (int i = 0; i < (1 << (n - 1)); i++) {
        float *x = b + 2 * i, *y = h + 2 * i;
        float yi = y[1], yr = y[0], xr = x[0];
        float tr = -(s * yi);
        float ti = c * yi;
        tr = fmaf(yr, c, tr);
        ti = fmaf(yr, s, ti);
        float xi = x[1];
        y[0] = xr - tr;
        y[1] = xi - ti;
        x[1] = ti + xi;
        float c2 = -(s * ws);
        x[0] = tr + xr;
        c2 = fmaf(wc, c, c2);
        s = wc * s;
        s = fmaf(ws, c, s);
        c = c2;
    }
}

static void fft_real(float *b, int n)        /* 0x5F7B0: FFT real de 2^n pontos (n-1 complexa + pós-processo) */
{
    int m = n - 1;
    inverter_bits(b, m);
    fft(b, m);
    float w = TWID_COS[14 - n];
    float r0 = b[0], i0 = b[1];
    float *fim = b + (2 << m);               /* posição N/2 */
    b[1] = 0.0f;
    b[0] = r0 + i0;
    fim[1] = 0.0f;
    int meio = (1 << m) / 2;
    fim[0] = r0 - i0;
    float ws = -TWID_SEN[14 - n];
    b[2 * meio + 1] = -b[2 * meio + 1];
    float s = ws, c = w;
    float *x = b + 2, *y = fim - 2;
    for (int i = 1; i < meio; i++, x += 2, y -= 2) {
        float xr = x[0], yr = y[0], yi = y[1], xi = x[1];
        float sr = xr + yr;
        float dr = yr - xr;
        float di = xi - yi;
        dr = dr * 0.5f;
        float si = xi + yi;
        float a = -(dr * s);
        si = si * 0.5f;
        dr = c * dr;
        a = fmaf(c, si, a);
        dr = fmaf(s, si, dr);
        float u = fmaf(sr, 0.5f, a);
        a = fmaf(sr, 0.5f, -a);
        x[0] = u;
        float v = fmaf(di, 0.5f, dr);
        dr = fmaf(-di, 0.5f, dr);
        x[1] = v;
        y[1] = dr;
        float c2 = -(s * ws);
        s = w * s;
        c2 = fmaf(w, c, c2);
        y[0] = a;
        s = fmaf(ws, c, s);
        c = c2;
    }
}

static void potencia(float *b, int n)        /* 0x80A91C (no lugar): p[k] = re² + im², k = 0..2^(n-1) */
{
    for (int k = 0; k <= (1 << (n - 1)); k++) {
        float re = b[2 * k], im = b[2 * k + 1];
        b[k] = fmaf(re, re, im * im);
    }
}

/* ---------- análise ---------- */
static float produto(const float *a, const float *b, int n)   /* 0x8330A6: soma em ordem, sem fusão (vmla) */
{
    float s = 0.0f;
    for (int i = 0; i < n; i++) s = s + a[i] * b[i];
    return s;
}

static float correlacao(const float *x, float f)              /* 0x80A7D0 */
{
    float inv = 1.0f / 512.0f, w = f * 6.2831855f, s = 0.0f;
    for (int lag = 1; lag < 512; lag++) {
        float p = produto(x + lag, x, 512 - lag);
        float fl = (float)lag;
        float a = ((w * fl) * inv);
        s = fmaf(fl * seno_rom(a), p, s);
    }
    return s;
}

static float pico(const float *P, int k)     /* 0x80A844: posição do pico pela parábola em P[k-1], P[k], P[k+1] */
{
    float y0 = P[k - 1], y1 = P[k], y2 = P[k + 1];
    float a = fmaf(-y1, 4.0f, y2);
    float d = fmaf(-y1, 4.0f, y2 + y2);
    a = fmaf(y0, 3.0f, a);
    d = fmaf(y0, 2.0f, d);
    return (a / d + (float)k) - 1.0f;
}

static float harmonico(const unsigned char *h, const float *P)   /* 0x80A886: qual harmônico é o pico mais forte */
{
    float p0 = pico(P, h[0] - 1), r = 1.0f;
    for (int i = 1; i < 10; i++) {
        if (!h[i]) continue;
        float q = p0 / pico(P, h[i] - 1);
        float k = (float)cvt_s32(q + 0.5f);
        float d = (q > k) ? q - k : k - q;
        if (d < 0.1f) r = k;
    }
    return r;
}

static int perto_de_achado(int b, const unsigned char *h)        /* 0x83566C */
{
    int n = 0;
    for (int i = 0; i < 10; i++) if (h[i] > 3 && h[i] - 3 <= b) n++;
    return n;
}

static uint16_t nota(unsigned char *P, float f)                  /* 0x833BF4 */
{
    unsigned char n = P[0], *cont = P + 0xCC;
    float *razao = (float *)(void *)(P + 4), *cents = (float *)(void *)(P + 0x48);
    float alto = *(float *)(void *)(P + 0x3C), baixo = *(float *)(void *)(P + 0x40);
    if (!(f > 20.0f) || !(f < 1200.0f)) {    /* nada tocando: todos os contadores e a confiança descem */
        for (int i = 0; i < 33 * n; i++) if (cont[i]) cont[i]--;
        if (P[0x46] == 0) return 0xFFFF;
        P[0x46]--;
    } else {
        while (baixo > f) f = f + f;         /* traz para a faixa das cordas, oitava por oitava */
        while (alto < f) f = f * 0.5f;
        unsigned codigo = 0, melhor = 0;
        float dist = 10.0f, rmelhor = 0.0f;
        int achou = 0;
        for (int i = 0; i < (int)n; i++) {
            float r = razao[i] * f;
            if (r < 1.0293022f && r > 0.97153193f) {   /* dentro de ±50 cents da corda i */
                unsigned c = 16, passo = 8;
                for (int k = 0; k < 4; k++) {
                    c = (cents[c] > r) ? c - passo : c + passo;
                    c &= 0xFF; passo >>= 1;
                }
                float q = r / cents[c];
                if (q < 0.99909788f) c = (c - 1) & 0xFF;
                else if (q > 1.0009029f) c = (c + 1) & 0xFF;
                codigo = (unsigned)(i * 33) + c;
                achou = 1;
                break;
            }
            float d = fabsf(1.0f - r);
            if (dist > d) { melhor = (unsigned)i & 0xFF; dist = d; rmelhor = r; }
        }
        if (!achou) {                        /* longe de toda corda: marca a ponta (abaixo ou acima) da mais perto */
            codigo = melhor * 33;
            if (!(rmelhor < 1.0f)) codigo += 0x20;
        }
        codigo &= 0xFFFF;
        for (int i = 0; i < 33 * n; i++) if (cont[i]) cont[i]--;
        unsigned char v = (unsigned char)(cont[codigo] + 3);
        if (v > 3) v = 3;
        cont[codigo] = v;
        if (P[0x46]) P[0x46]--;
        if (P[0x46] < cont[codigo]) { P[0x46] = cont[codigo]; *(uint16_t *)(void *)(P + 0x44) = (uint16_t)codigo; }
    }
    if (P[0x46] <= 1) return 0xFFFF;
    return *(uint16_t *)(void *)(P + 0x44);
}

uint16_t afinador_analisar(afinador_t *t)    /* uma volta da tarefa 0x83568E */
{
    unsigned p = *(uint16_t *)(void *)B(t, POS_ANEL);
    float *anel = F(t, ANEL), *jan = F(t, JANELA), *P = F(t, FFT);
    if (p > 0x200) memcpy(jan, anel + (p - 0x200), 0x800);
    else {                                   /* as 512 últimas dão a volta no fim do anel */
        memcpy(jan, anel + (p + 0x600), (0x200 - p) * 4);
        memcpy(jan + (0x200 - p), anel, p * 4);
    }
    memcpy(P, jan, 0x800);
    fft_real(P, 9);
    potencia(P, 9);

    unsigned char *h = B(t, HARM);
    memset(h, 0, 10);
    float limiar = *F(t, LIMIAR);
    int fim = 0xFF;
    for (int r = 0; r < 10; r++) {           /* até 10 picos, cada um abaixo do anterior */
        float max = 0.0f; int achado = 0;
        for (int b = 1; b <= fim; b++) {
            float v = P[b - 1];
            if (perto_de_achado(b, h)) continue;
            if (!(v > limiar)) continue;
            if (max < v) { max = v; achado = b; }
        }
        if (achado) {
            h[r] = (unsigned char)achado;
            fim = achado - 1;
            if (r == 0) limiar = max * *F(t, FRACAO);
        }
    }
    float f;
    if (h[0] == 0) f = -1.0f;
    else {
        float harm = harmonico(h, P);
        float c = pico(P, h[0] - 1);
        float hi = c + 0.4f, lo = c - 0.4f;
        float meio = (hi + lo) * 0.5f;
        for (int i = 0; i < 10; i++) {       /* bisseção: onde a derivada da autocorrelação troca de sinal */
            float a = correlacao(jan, hi);
            float b = correlacao(jan, meio);
            if (a * b > 0.0f) hi = meio; else lo = meio;
            meio = (hi + lo) * 0.5f;
        }
        f = ((meio * 3000.0f) * 0.001953125f) / harm;
    }
    return nota(B(t, NOTA), f);
}

/* ---------- entradas só para o teste (teste/teste-afinador.py compara cada parte com a rotina original) ---------- */
void afinador_teste_fft_real(float *b, int n) { fft_real(b, n); }
float afinador_teste_correlacao(const float *x, float f) { return correlacao(x, f); }
float afinador_teste_pico(const float *P, int k) { return pico(P, k); }
float afinador_teste_harmonico(const unsigned char *h, const float *P) { return harmonico(h, P); }
uint16_t afinador_teste_nota(afinador_t *t, float f) { return nota(B(t, NOTA), f); }
