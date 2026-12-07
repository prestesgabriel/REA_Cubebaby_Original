"""Teste da modulação em C (dsp/modulacao/modulacao.c) contra o firmware original, por 2 métodos:
 (1) bit a bit contra o código de fábrica (FUN_00833864 e os 6 processadores) no emulador ARM (dsp/ir/teste/emulador.py):
     chorus e phaser com os valores de fábrica (todas as velocidades e as 3 formas de LFO), os 4 tipos escondidos
     (flanger, tremolo, auto-wah, filtro varrido), troca de tipo no meio e blocos de 128 e 64;
 (2) comportamento esperado, sem usar o código: atrasos do chorus e do flanger, profundidade do tremolo, o "buraco"
     (notch) do phaser e o pico dos dois filtros varridos na frequência certa.
Uso: python3 teste-modulacao.py   (precisa de gcc, unicorn e numpy)"""
import os, sys, struct, ctypes, subprocess, tempfile
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(DIR, '..', 'ir', 'teste'))
from emulador import Pedal, LIVRE

lib = os.path.join(tempfile.mkdtemp(), 'libmod.so')
subprocess.run(['gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(DIR, 'modulacao.c'), '-o', lib, '-lm'], check=True)
C = ctypes.CDLL(lib)
class Param(ctypes.Structure): _fields_ = [('b', ctypes.c_ubyte * 0x58)]
class Est(ctypes.Structure):
    _fields_ = [('linha', ctypes.c_float * 900), ('pos', ctypes.c_short), ('tipo_atual', ctypes.c_ubyte), ('filtro_est', ctypes.c_float * 12)]
C.mod_processar.argtypes = [ctypes.POINTER(Param), ctypes.POINTER(Est), ctypes.POINTER(ctypes.c_float), ctypes.c_int]

FUN, PAR, BUF = 0x833864, LIVRE + 0x1000, LIVRE + 0x4000
UP = Pedal().up
upf = lambda cpu, n: list(struct.unpack_from('<%df' % n, UP, cpu - 0xC00000 + 0x100))
MODELO_CHORUS = upf(0xC48754, 14); VEL_CHORUS = upf(0xC4878C, 14); VEL_PHASER = upf(0xC48CC4, 7)
NEUTRO = [1.0, 0, 0, 0, 0]
falhas = 0
def ok(c, m):
    global falhas
    print(('OK     ' if c else 'FALHOU ') + m); falhas += 0 if c else 1

def bloco(tipo, forma=0, etapas=0, f=None):
    b = bytearray(0x58); b[0] = 1; b[1] = tipo; b[4] = forma; b[5] = etapas
    for off, v in (f or {}).items():
        vals = v if isinstance(v, (list, tuple)) else [v]
        struct.pack_into('<%df' % len(vals), b, off, *vals)
    return bytes(b)
def chorus(vel_idx, forma=0):        # como o preset_aplicar_no_dsp monta o chorus (0x832174, 0xC4878C, 0,85)
    prof, vel = VEL_CHORUS[2 * vel_idx], VEL_CHORUS[2 * vel_idx + 1]
    return bloco(5, forma, 0, {8: prof, 0xC: vel, 0x14: MODELO_CHORUS, 0x4C: 0.85})
def phaser(vel_idx, forma=1):        # 0x832220..0x83222C e tabela 0xC48CC4; forma 1 e 3 etapas (0x201 em +4)
    return bloco(2, forma, 2, {8: VEL_PHASER[vel_idx], 0xC: 5000.0, 0x10: 300.0, 0x14: 3000.0, 0x18: 0.64})

def rodar(blocos, entrada, n, troca=None):
    """troca = (bloco_no_qual_trocar, novos_bytes)"""
    pd = Pedal(); p = Param(); e = Est()
    p.b[:] = list(blocos); pd.escrever(PAR, blocos)
    so, sc = np.empty_like(entrada), np.empty_like(entrada)
    for k in range(len(entrada) // n):
        if troca and k == troca[0]:
            novo = bytearray(troca[1]); novo[0] = p.b[0]                 # mantém o estado, troca o resto (tipo novo)
            p.b[:] = list(novo); pd.escrever(PAR, bytes(novo))
        x = entrada[k * n:(k + 1) * n]
        pd.escrever(BUF, x.tobytes()); pd.chamar(FUN, BUF, n, PAR)
        so[k * n:(k + 1) * n] = np.frombuffer(pd.ler(BUF, 4 * n), '<f4')
        bc = (ctypes.c_float * n)(*x.tolist()); C.mod_processar(ctypes.byref(p), ctypes.byref(e), bc, n)
        sc[k * n:(k + 1) * n] = np.frombuffer(bc, '<f4')
    igual_mem = pd.ler(0x8184F4, 900 * 4) == bytes(e.linha) and pd.ler(PAR, 0x58) == bytes(p.b)
    return so, sc, igual_mem

rng = np.random.default_rng(5)
sinal = (rng.standard_normal(128 * 120) * 0.3).astype('<f4')
casos = [('chorus de fábrica, velocidade 1 (senoide)', chorus(0), 128, None),
         ('chorus de fábrica, velocidade 7, LFO triângulo', chorus(6, 1), 128, None),
         ('chorus de fábrica, velocidade 4, LFO dente de serra', chorus(3, 2), 64, None),
         ('phaser de fábrica, velocidade 1', phaser(0), 128, None),
         ('phaser de fábrica, velocidade 7, LFO senoide', phaser(6, 0), 128, None),
         ('flanger (tipo 0, escondido)', bloco(0, 0, 0, {8: 0.3, 0xC: 3e-5, 0x10: 0.6, 0x14: NEUTRO, 0x30: NEUTRO, 0x4C: 0.5}), 128, None),
         ('tremolo (tipo 1, escondido)', bloco(1, 1, 0, {8: 0.7, 0xC: 6e-5, 0x10: NEUTRO, 0x2C: NEUTRO, 0x48: 0.7}), 128, None),
         ('auto-wah (tipo 3, escondido)', bloco(3, 0, 0, {8: 2e-5, 0xC: 400.0, 0x10: 2500.0, 0x14: NEUTRO, 0x30: NEUTRO, 0x4C: 0.8}), 128, None),
         ('filtro varrido (tipo 4, escondido)', bloco(4, 1, 0, {8: 3e-5, 0xC: 0.4, 0x10: 300.0, 0x14: 2000.0, 0x18: NEUTRO, 0x34: NEUTRO, 0x50: 0.7}), 128, None),
         ('troca de chorus para phaser no meio', chorus(2), 128, (60, phaser(3)))]
for nome, blk, n, troca in casos:
    so, sc, mem = rodar(blk, sinal, n, troca)
    dif = int(np.count_nonzero(so.view('<u4') != sc.view('<u4')))
    ok(dif == 0 and mem, f'{nome}: C = código original, bit a bit ({dif} de {len(sinal)} amostras diferentes; linha e parâmetros iguais: {mem})')
    ok(float(np.max(np.abs(sc[256:] - sinal[256:]))) > 1e-3, f'{nome}: a modulação mexe no som')

# método 2: comportamento esperado, sem usar o código (LFO parado: velocidade 0, fase 0, forma dente de serra => LFO = 0)
x = sinal.astype(np.float64)
so, sc, _ = rodar(bloco(0, 2, 0, {8: 0.0, 0xC: 0.0, 0x10: 0.0, 0x14: NEUTRO, 0x30: NEUTRO, 0x4C: 1.0}), sinal, 128)
ok(np.allclose(sc[129:], x[128:-1], atol=1e-6), 'flanger parado, sem realimentação: saída = entrada atrasada 1 amostra')
so, sc, _ = rodar(bloco(5, 2, 0, {8: 0.0, 0xC: 0.0, 0x14: NEUTRO, 0x30: NEUTRO, 0x4C: 1.0}), sinal, 128)
esp = (x[128 + 401:] + x[128:-401]) / 2
ok(np.allclose(sc[128 + 401:], esp, atol=1e-6), 'chorus parado: saída = média da entrada e dela 401 amostras antes (~8,4 ms)')
t = np.arange(128 * 200) / 48000
um = np.ones_like(t, dtype='<f4')
so, sc, _ = rodar(bloco(1, 0, 0, {8: 0.6, 0xC: 1e-4, 0x10: NEUTRO, 0x2C: NEUTRO, 0x48: 1.0}), um, 128)
v = sc[256:].astype(np.float64)
ok(abs(v.max() - 2.0) < 0.01 and abs(v.min() - 2.0 * 0.4) < 0.01, f'tremolo profundidade 0,6 em sinal constante: oscila entre {v.min():.3f} e {v.max():.3f} (esperado 0,8 e 2,0 = 2 × (1 − 0,6) e 2 × 1)')
def ganho(blk, f):
    s = (0.3 * np.sin(2 * np.pi * f * t)).astype('<f4'); so, sc, _ = rodar(blk, s, 128)
    return float(np.sqrt(np.mean(sc[128 * 100:].astype(np.float64) ** 2)) / np.sqrt(np.mean(s[128 * 100:].astype(np.float64) ** 2)))
ph = bloco(2, 2, 2, {8: 0.0, 0xC: 5000.0, 0x10: 1000.0, 0x14: 3000.0, 0x18: 0.64})
def teorico(fc, larg, f, etapas=3):          # resposta teórica do phaser, com tan/cos do Python (sem a tabela da ROM)
    import math, cmath
    tt = math.tan(math.pi * larg / 48000); a = (tt - 1) / (tt + 1); b1 = -math.cos(2 * math.pi * fc / 48000) * (1 - a)
    z = cmath.exp(-2j * math.pi * f / 48000); h = (-a + b1 * z + z * z) / (1 + b1 * z - a * z * z)
    return abs(1 + h ** etapas) * 0.64 * 1.5
res = [(f, ganho(ph, f), teorico(1000.0, 5000.0, f)) for f in (1000.0, 60.0, 300.0, 3000.0, 8000.0)]
ok(res[0][1] < 0.05 and all(abs(g - e) < 0.03 * max(e, 0.1) + 0.01 for _, g, e in res[1:]),
   'phaser parado em 1 kHz (3 etapas): ' + ', '.join(f'{f:.0f} Hz {g:.3f} (teórico {e:.3f})' for f, g, e in res))
aw = bloco(3, 2, 0, {8: 0.0, 0xC: 1000.0, 0x10: 2000.0, 0x14: NEUTRO, 0x30: NEUTRO, 0x4C: 1.0})
g_pico, g_fora = ganho(aw, 1000.0), ganho(aw, 100.0)
ok(g_pico > 0.9 and g_fora < 0.2, f'auto-wah parado em 1 kHz: ganho {g_pico:.2f} no pico e {g_fora:.2f} em 100 Hz (passa-banda)')
fv = bloco(4, 2, 0, {8: 0.0, 0xC: 0.3, 0x10: 1000.0, 0x14: 2000.0, 0x18: NEUTRO, 0x34: NEUTRO, 0x50: 1.0})
# o tipo 4 usa 2π·f/32768 no lugar de /48000: o pico cai em f × 48000 / 32768 (~1465 Hz para 1 kHz)
g_desl, g_nom, g_fora = ganho(fv, 1464.8), ganho(fv, 1000.0), ganho(fv, 100.0)
ok(g_desl > g_nom and g_desl > 3 * g_fora, f'filtro varrido parado em "1 kHz": ganho {g_desl:.2f} em 1465 Hz, {g_nom:.2f} em 1 kHz e {g_fora:.2f} em 100 Hz (pico deslocado pelo /32768)')
print('TODOS OS TESTES OK' if not falhas else f'{falhas} FALHA(S)'); sys.exit(1 if falhas else 0)
