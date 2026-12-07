"""Teste do delay em C (dsp/delay/delay.c) contra o firmware original, por 2 métodos:
 (1) bit a bit contra o código de fábrica (delay_mod_processar, 0x832484) rodando no emulador ARM (dsp/ir/teste/emulador.py),
     com tempo mudando no meio, feedback, modulação, os dois lados do mix e blocos de 128 e 64 amostras;
 (2) comportamento esperado, sem usar o código: um impulso volta depois de 2×tempo amostras (48 kHz) com 0,9 de ganho.
Uso: python3 teste-delay.py   (precisa de gcc, unicorn e numpy)"""
import os, sys, struct, ctypes, subprocess, tempfile
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(DIR, '..', 'ir', 'teste'))
from emulador import Pedal, LIVRE

lib = os.path.join(tempfile.mkdtemp(), 'libdelay.so')
subprocess.run(['gcc', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(DIR, 'delay.c'), '-o', lib, '-lm'], check=True)
C = ctypes.CDLL(lib)
class Param(ctypes.Structure):
    _fields_ = [('estado', ctypes.c_ubyte), ('_r', ctypes.c_ubyte), ('tamanho', ctypes.c_short), ('feedback', ctypes.c_float),
                ('prof', ctypes.c_float), ('vel', ctypes.c_float), ('filtro', ctypes.c_float * 14), ('mix', ctypes.c_float)]
class Est(ctypes.Structure):
    _fields_ = [('tam_atual', ctypes.c_ushort), ('linha', ctypes.c_short * 16384), ('pos', ctypes.c_short),
                ('filtro_est', ctypes.c_float * 8), ('anterior', ctypes.c_short), ('fase', ctypes.c_float),
                ('dec_est', ctypes.c_float * 5), ('dec', ctypes.c_float * 1024)]
assert ctypes.sizeof(Param) == 0x4C
C.delay_processar.argtypes = [ctypes.POINTER(Param), ctypes.POINTER(Est), ctypes.POINTER(ctypes.c_float), ctypes.c_int]

FUN, PAR, BUF = 0x832484, LIVRE + 0x1000, LIVRE + 0x4000
UP = Pedal().up
FILTRO_FAB = list(struct.unpack_from('<14f', UP, 0x48888 + 0x100))     # tom do eco de fábrica (0xC48888)
falhas = 0
def ok(c, m):
    global falhas
    print(('OK     ' if c else 'FALHOU ') + m); falhas += 0 if c else 1

def bytes_param(p):
    return struct.pack('<BBhfff14ff', p.estado, 0, p.tamanho, p.feedback, p.prof, p.vel, *list(p.filtro), p.mix)

def rodar(cfg, entrada, n, mudancas=()):
    """Roda o original (emulador) e o C com os mesmos parâmetros; mudancas = [(bloco, campo, valor)]."""
    pd = Pedal(); p = Param(); e = Est()
    p.estado = 1; p.tamanho = cfg['tamanho']; p.feedback = cfg['feedback']; p.prof = cfg['prof']; p.vel = cfg['vel']
    p.filtro[:] = cfg.get('filtro', FILTRO_FAB); p.mix = cfg['mix']
    pd.escrever(PAR, bytes_param(p))
    so, sc = np.empty_like(entrada), np.empty_like(entrada)
    for b in range(len(entrada) // n):
        for (bb, campo, valor) in mudancas:
            if bb == b:
                setattr(p, campo, valor)
                pd.escrever(PAR + 2, struct.pack('<h', p.tamanho)); pd.escrever(PAR + 4, struct.pack('<fff', p.feedback, p.prof, p.vel))
                pd.escrever(PAR + 0x48, struct.pack('<f', p.mix))
        x = entrada[b * n:(b + 1) * n]
        pd.escrever(BUF, x.tobytes()); pd.chamar(FUN, BUF, n, PAR)
        so[b * n:(b + 1) * n] = np.frombuffer(pd.ler(BUF, 4 * n), '<f4')
        bc = (ctypes.c_float * n)(*x.tolist()); C.delay_processar(ctypes.byref(p), ctypes.byref(e), bc, n)
        sc[b * n:(b + 1) * n] = np.frombuffer(bc, '<f4')
    estado_igual = pd.ler(0x80F28A, 0x8000) == bytes(e.linha)
    return so, sc, estado_igual

rng = np.random.default_rng(7)
sinal = (rng.standard_normal(128 * 160) * 0.25).astype('<f4'); sinal[128 * 40:128 * 60] = 0   # ruído com um trecho de silêncio
casos = [
    ('tempo 3000, fb 0,5, mod 0,1/0,01, mix 0,3', dict(tamanho=3000, feedback=0.5, prof=0.1, vel=0.01, mix=0.3), 128, []),
    ('tempo 9000, fb 0,8, mix 0,75 (lado seco caindo)', dict(tamanho=9000, feedback=0.8, prof=0.05, vel=0.02, mix=0.75), 128, []),
    ('tempo muda 2000 -> 2600 -> 1500 no meio', dict(tamanho=2000, feedback=0.6, prof=0.1, vel=0.01, mix=0.4), 128,
     [(50, 'tamanho', 2600), (110, 'tamanho', 1500), (120, 'feedback', 0.9)]),
    ('blocos de 64, tempo 8000, fb 0,95, mod 0,2', dict(tamanho=8000, feedback=0.95, prof=0.2, vel=0.03, mix=0.5), 64, []),
]
for nome, cfg, n, mud in casos:
    so, sc, est = rodar(cfg, sinal, n, mud)
    dif = int(np.count_nonzero(so.view('<u4') != sc.view('<u4')))
    ok(dif == 0 and est, f'{nome}: C = código original, bit a bit ({dif} de {len(sinal)} amostras diferentes; linha de 16.384 igual: {est})')
    ok(float(np.max(np.abs(sc - sinal))) > 1e-3, f'{nome}: o delay mexe no som (não é passagem direta)')

# método 2: comportamento esperado, sem usar o código. Filtro do eco neutro, sem modulação, sem feedback, mix 0,5.
neutro = [1, 0, 0, 0, 0, 0, 0] * 2
for L in (1000, 4321):
    x = np.zeros(128 * 120, '<f4'); x[128] = 0.5                # o 1º bloco só liga o delay
    so, sc, _ = rodar(dict(tamanho=L, feedback=0.0, prof=0.0, vel=0.0, mix=0.5, filtro=neutro), x, 128)
    eco = sc.astype(np.float64) - x                             # seco = 1: o que sobra é o eco
    pico = int(np.argmax(np.abs(eco))); esperado = 128 + 2 * L
    # energia esperada: a decimação para 24 kHz guarda ~1/4 da energia do impulso; o eco volta com 0,9 de ganho;
    # na volta a 48 kHz cada amostra sai inteira na posição ímpar e pela metade na par (1 + 0,25)
    energia = float(np.sum(eco ** 2)); ref = 0.9 ** 2 * 1.25 * 0.25 * float(np.sum(x.astype(np.float64) ** 2))
    ok(abs(pico - esperado) <= 4 and 0.5 < energia / ref < 2.0 and np.array_equal(so.view('<u4'), sc.view('<u4')),
       f'impulso com tempo {L}: eco em {pico} (esperado ~{esperado} = 2×tempo a 48 kHz), energia {energia/ref:.2f}× a esperada')
print('TODOS OS TESTES OK' if not falhas else f'{falhas} FALHA(S)'); sys.exit(1 if falhas else 0)
