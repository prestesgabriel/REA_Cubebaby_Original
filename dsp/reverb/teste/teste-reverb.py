"""Teste do reverb em C (dsp/reverb/reverb.c) contra o firmware original, por 2 métodos:
 (1) bit a bit contra o código de fábrica (FUN_00833938) no emulador ARM (dsp/ir/teste/emulador.py): parâmetros lidos
     da RAM do pedal, decaimento curto e longo, abafamento máximo e negativo, sem pré-atraso, sinal forte (saturação),
     blocos de 128 e 64;
 (2) modelo independente em float64 (numpy), escrito a partir da descrição em reverb.md (sem usar o C), com tolerância.
Uso: python3 teste-reverb.py   (precisa de gcc, unicorn e numpy)"""
import os, sys, struct, ctypes, subprocess, tempfile
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(DIR, '..', 'ir', 'teste'))
from emulador import Pedal, LIVRE

lib = os.path.join(tempfile.mkdtemp(), 'librev.so')
subprocess.run(['gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(DIR, 'reverb.c'), '-o', lib, '-lm'], check=True)
C = ctypes.CDLL(lib)
class Param(ctypes.Structure):
    _fields_ = [('estado', ctypes.c_ubyte), ('molhado_comb', ctypes.c_byte), ('b2', ctypes.c_ubyte), ('abafa', ctypes.c_byte * 6),
                ('_r', ctypes.c_ubyte), ('ganho', ctypes.c_short * 6), ('tam', ctypes.c_short * 6), ('ap_tam', ctypes.c_short * 2),
                ('pre', ctypes.c_short), ('seco', ctypes.c_float), ('molhado', ctypes.c_float), ('filtro', ctypes.c_float * 21)]
assert ctypes.sizeof(Param) == 0x84
class Est(ctypes.Structure):
    _fields_ = [('pool', ctypes.c_ubyte * 0x5800), ('comb_ini', ctypes.c_uint * 6), ('comb_pos', ctypes.c_short * 6),
                ('abafa_est', ctypes.c_int * 6), ('ap_ini', ctypes.c_uint * 2), ('ap_pos', ctypes.c_short * 2), ('pre_ini', ctypes.c_uint),
                ('pre_pos', ctypes.c_short), ('anterior', ctypes.c_float), ('filtro_est', ctypes.c_float * 12),
                ('dec_est', ctypes.c_float * 5), ('dec', ctypes.c_float * 1024)]
C.reverb_processar.argtypes = [ctypes.POINTER(Param), ctypes.POINTER(Est), ctypes.POINTER(ctypes.c_float), ctypes.c_int]

FUN, PAR, BUF = 0x833938, LIVRE + 0x1000, LIVRE + 0x4000
RAM_PAR = Pedal().ler(0x834660 + 0x6E0, 0x84)                      # bloco do reverb na RAM do pedal (backup)
falhas = 0
def ok(c, m):
    global falhas
    print(('OK     ' if c else 'FALHOU ') + m); falhas += 0 if c else 1

def rodar(mudar, entrada, n):
    pd = Pedal(); p = Param.from_buffer_copy(RAM_PAR); e = Est()
    p.estado = 1; mudar(p)
    for end, tam in ((0x819370, 2), (0x819368, 4), (0x819374, 20)):  # a iniciação do original não zera estes
        pd.escrever(end, bytes(tam))
    pd.escrever(PAR, bytes(p))
    so, sc = np.empty_like(entrada), np.empty_like(entrada)
    for b in range(len(entrada) // n):
        x = entrada[b * n:(b + 1) * n]
        pd.escrever(BUF, x.tobytes()); pd.chamar(FUN, BUF, n, PAR)
        so[b * n:(b + 1) * n] = np.frombuffer(pd.ler(BUF, 4 * n), '<f4')
        bc = (ctypes.c_float * n)(*x.tolist()); C.reverb_processar(ctypes.byref(p), ctypes.byref(e), bc, n)
        sc[b * n:(b + 1) * n] = np.frombuffer(bc, '<f4')
    pool_igual = pd.ler(0x8194A0, 0x5800) == bytes(e.pool)
    return so, sc, pool_igual

rng = np.random.default_rng(11)
sinal = (rng.standard_normal(128 * 150) * 0.3).astype('<f4'); sinal[128 * 60:128 * 110] = 0     # ruído e depois silêncio (cauda)
forte = (rng.standard_normal(128 * 80) * 3.0).astype('<f4')                                    # muito acima de 1: satura os combs
def m_pedal(p): pass
def m_longo(p):
    for k in range(6): p.ganho[k] = 14612 - 120 * k
    p.molhado = 0.9
def m_abafa(p):
    for k in range(6): p.abafa[k] = 127 if k % 2 else -100
def m_sem_pre(p): p.pre = 0
def m_forte(p):
    p.molhado_comb = 127
    for k in range(6): p.ganho[k] = 16000
casos = [('parâmetros do pedal (backup da RAM)', m_pedal, sinal, 128), ('decaimento longo (0,89) e molhado 0,9', m_longo, sinal, 128),
         ('abafamento 127 e -100 (negativo)', m_abafa, sinal, 128), ('sem pré-atraso (lê buf[i])', m_sem_pre, sinal, 128),
         ('sinal forte, combs saturando', m_forte, forte, 128), ('blocos de 64', m_longo, sinal, 64)]
for nome, mud, x, n in casos:
    so, sc, pool = rodar(mud, x, n)
    dif = int(np.count_nonzero(so.view('<u4') != sc.view('<u4')))
    ok(dif == 0 and pool, f'{nome}: C = código original, bit a bit ({dif} de {len(x)} amostras diferentes; memória dos combs igual: {pool})')
    ok(float(np.max(np.abs(sc - x))) > 1e-3, f'{nome}: o reverb mexe no som')

# método 2: modelo independente em float64 (numpy), escrito a partir da descrição em reverb.md, sem quantização
# nem saturação; abafamento 0 (o filtro vira identidade) e tom neutro; tolerância pela quantização de 16 bits do original
def modelo(x48, p, pular):
    a1, a2 = 0.26628807, 0.74536455; s0 = s1 = s2 = 0.0; x24 = []
    for i, v in enumerate(x48.astype(np.float64)):
        if i % 2 == 0:
            a = v - s1 * a1; b = s0 - s2 * a2; n1 = s1 + a * a1; n2 = s2 + b * a2; s1, s2 = a, b; x24.append((n1 + n2) / 2)
        s0 = v
    x24 = x24[pular:]                                                # o original decima também o bloco que só liga o reverb
    pre = [0.0] * p.pre; combs = [[0.0] * p.tam[k] for k in range(6) if p.tam[k]]; gs = [p.ganho[k] / 16384 for k in range(6) if p.tam[k]]
    pos = [0] * len(combs); pp = 0; A1 = [0.0] * p.ap_tam[0]; A2 = [0.0] * p.ap_tam[1]; q1 = q2 = 0; ant = 0.0; out = []
    for v in x24:
        xin = pre[pp]; pre[pp] = v * 0.25; pp = (pp + 1) % p.pre
        acc = xin
        for k, c in enumerate(combs):
            y = c[pos[k]]; acc += p.molhado_comb / 128 * y; c[pos[k]] = xin + gs[k] * y; pos[k] = (pos[k] + 1) % len(c)
        vv = A2[q2] - 0.7 * acc; w = acc + 0.7 * vv; u = A1[q1] - 0.7 * w; A1[q1] = w + 0.7 * u; A2[q2] = u
        q1 = (q1 + 1) % len(A1); q2 = (q2 + 1) % len(A2)
        out += [(vv + ant) * 0.5 * p.molhado, vv * p.molhado]; ant = vv
    return np.array(out)
def m_modelo(p):
    p.abafa[:] = [0] * 6; p.seco = 0.0; p.molhado = 1.0; p.filtro[:] = [1, 0, 0, 0, 0, 0, 0] * 3
x = (rng.standard_normal(128 * 120) * 0.3).astype('<f4'); x[128 * 50:] = 0
so, sc, _ = rodar(m_modelo, x, 128)
p = Param.from_buffer_copy(RAM_PAR); m_modelo(p)
ref = modelo(x, p, 64)                                               # o 1º bloco só liga o reverb (sai sem mexer)
erro = float(np.max(np.abs(ref - sc[128:].astype(np.float64)))); pico = float(np.max(np.abs(ref)))
ok(erro < 2e-3 and np.array_equal(so.view('<u4'), sc.view('<u4')),
   f'modelo independente em float64 (combs, pré-atraso, all-pass, volta a 48 kHz): erro máx {erro:.1e} com pico {pico:.2f} (cauda inteira, 6 combs do pedal)')
print('TODOS OS TESTES OK' if not falhas else f'{falhas} FALHA(S)'); sys.exit(1 if falhas else 0)
