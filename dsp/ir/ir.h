/* Bloco de IR (gabinete) do Cube Baby, reescrito em C a partir de FUN_00833130 e FUN_0080a66a do firmware original
 * (decompilacao/saidas-texto/ins-cab-ir-20261128.txt). Mesmo resultado bit a bit que o código de fábrica
 * (dsp/ir/teste/teste-ir.py: emulador ARM rodando o código original). Compilar com -ffp-contract=off. */
#ifndef CUBE_IR_H
#define CUBE_IR_H

#define IR_TAPS     512     /* pontos do IR (setor 0x69000 + (cab-1)*0x1000 do .up: +4 ganho, +8 os 512 floats) */
#define IR_HIST     1024    /* histórico circular: 512 amostras antigas + o bloco atual (0x8174C4, 0x1000 bytes) */

typedef struct {
    unsigned char estado;   /* +0 do bloco no DSP: 0 = desligado, 1 = ligar (zera o histórico), 2 = ligado */
    float ganho;            /* +4: saída × (1 − ganho) ("distance") */
    float ir[IR_TAPS];      /* +8: coeficientes */
    float hist[IR_HIST];    /* 0x8174C4 */
    unsigned pos;           /* 0x8174C0 (em amostras a partir de hist) */
} ir_t;

/* Processa n amostras no lugar (n múltiplo de 8 e divisor de 512; o pedal usa n = 128). */
void ir_processar(ir_t *s, float *buf, unsigned n);

#endif
