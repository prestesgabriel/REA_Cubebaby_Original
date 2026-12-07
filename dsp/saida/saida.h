/* Nó de efeitos do Cube Baby (nó 0x13, FUN_00832d24), reescrito em C: volume com rampa, modulação → delay → reverb → IR,
 * × volume e limite ±0,9999 (FUN_0083563c). Usa os blocos em C de dsp/modulacao, dsp/delay, dsp/reverb e dsp/ir.
 * Mesmo resultado bit a bit que o código de fábrica (dsp/saida/teste/teste-saida.py). Compilar com -ffp-contract=off. */
#ifndef CUBE_SAIDA_H
#define CUBE_SAIDA_H
#include <stdint.h>
#include "../modulacao/modulacao.h"
#include "../delay/delay.h"
#include "../reverb/reverb.h"
#include "../ir/ir.h"
#include "../afinador/afinador.h"

typedef struct {
    unsigned char *modo;            /* 0x834660 (estado + 0): 2 = normal; 4 = afinador (ver saida.md); outros = nada */
    float volume;                   /* 0x8174B8: volume atual */
    float volume_alvo;              /* 0x8355CC */
    mod_param_t *mod;    mod_est_t *mod_est;         /* estado + 0x63C */
    delay_param_t *delay; delay_est_t *delay_est;    /* estado + 0x694 */
    reverb_param_t *rev; reverb_est_t *rev_est;      /* estado + 0x6E0 */
    ir_t *ir;                                        /* estado + 0x764 */
    afinador_t *af;                                  /* 0x8194A0: memória do afinador (modo 4) */
    float *hpf;                                      /* 0x8174A8: estado do passa-alta, o mesmo do nó 0x17 (amp_hpf_t) */
} no13_t;

/* Processa n amostras Q31 no lugar (n = 128 no pedal). */
void no13_processar(no13_t *s, int32_t *buf, int n);

#endif
