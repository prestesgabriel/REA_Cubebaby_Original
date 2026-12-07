"""Teste do afinador em C (dsp/afinador) contra o firmware original, por 2 métodos:
 (1) bit a bit contra o código de fábrica rodando no emulador ARM (dsp/ir/teste/emulador.py): iniciação 0xC13D7C,
     captura 0x833DC4 bloco a bloco e uma volta da análise 0x83568E (parada na espera 0xF250; a tela 0x831958 vira
     "bx lr" só na cópia do emulador). Compara a nota (estado + 0xC) e os 0x37A0 bytes da memória do afinador;
 (2) comportamento esperado, sem usar o código: cada corda da afinação padrão (som com harmônicos) dá "corda × 33 + 16"
     (afinado) e a mesma corda 25 cents acima dá um passo de cents maior.
Uso: python3 teste-afinador.py   (precisa de gcc, unicorn e numpy)"""
import os, sys, struct, ctypes, subprocess, tempfile
import numpy as np
from unicorn import UC_HOOK_CODE
AQUI = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(DIR, '..', 'ir', 'teste'))
from emulador import Pedal, LIVRE

lib = os.path.join(tempfile.mkdtemp(), 'libafinador.so')
subprocess.run(['gcc', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(DIR, 'afinador.c'), os.path.join(DIR, 'fft16.c'), '-o', lib, '-lm'], check=True)
C = ctypes.CDLL(lib)
TAM, T, ESTADO, TABELA = 0x37A0, 0x8194A0, 0x834660, 0xC48D68
class Afinador(ctypes.Structure):
    _fields_ = [('m', ctypes.c_ubyte * TAM)]
C.afinador_iniciar.argtypes = [ctypes.POINTER(Afinador), ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_float)]
C.afinador_capturar.argtypes = [ctypes.POINTER(Afinador), ctypes.POINTER(ctypes.c_float), ctypes.c_int]
C.afinador_analisar.argtypes = [ctypes.POINTER(Afinador)]; C.afinador_analisar.restype = ctypes.c_ushort

falhas = 0
def ok(c, m):
    global falhas
    print(('OK     ' if c else 'FALHOU ') + m); falhas += 0 if c else 1

def pedal():
    pd = Pedal()
    pd.escrever(0x831958, b'\x70\x47')                       # tela: vira "bx lr" (só na cópia do emulador)
    pd.u.hook_add(UC_HOOK_CODE, lambda uc, *a: uc.emu_stop(), begin=0xF250, end=0xF250)   # espera do sistema: para
    return pd

def rodar(sinal, cordas=8, calib=0, blocos_ini=72, entre=6, analises=6):
    """Mesmo sinal no original e no C; devolve [(nota original, nota C, memória igual)] de cada análise."""
    pd = pedal(); BUF = LIVRE + 0x4000
    pd.escrever(ESTADO, bytes([4]))
    pd.escrever(ESTADO + 4, struct.pack('<BbxxI', cordas, calib, TABELA))
    pd.chamar(0xC13D7C, ESTADO + 4)
    a = Afinador(); cfg = (ctypes.c_ubyte * 12)(cordas, calib & 0xFF)
    tab = (ctypes.c_float * 8)(*struct.unpack_from('<8f', pd.up, TABELA - 0xC00000 + 0x100))
    C.afinador_iniciar(ctypes.byref(a), cfg, tab)
    res, b = [], 0
    ok(pd.ler(T, TAM) == bytes(a.m) and pd.ler(ESTADO + 0xC, 2) == bytes(cfg[8:10]), 'iniciação: memória igual ao original')
    for k in range(analises):
        for _ in range(blocos_ini if k == 0 else entre):
            x = sinal[b * 128:(b + 1) * 128]; b += 1
            pd.escrever(BUF, x.tobytes()); pd.chamar(0x833DC4, BUF, 128, ESTADO + 4)
            C.afinador_capturar(ctypes.byref(a), (ctypes.c_float * 128)(*x.tolist()), 128)
        pd.chamar(0x83568E, ESTADO, limite=200_000_000)
        no = struct.unpack('<H', pd.ler(ESTADO + 0xC, 2))[0]
        nc = C.afinador_analisar(ctypes.byref(a))
        res.append((no, nc, pd.ler(T, TAM) == bytes(a.m)))
    return res

FS = 48000.0
CORDAS = [82.4069, 110.0, 146.8324, 195.9977, 246.9417, 329.6276]
def nota_guitarra(f, seg=2.0, amp=0.3, ruido=0.0, seed=1):
    t = np.arange(int(FS * seg)) / FS
    x = sum(amp / h * np.sin(2 * np.pi * f * h * t + h) for h in range(1, 7)) * np.exp(-t / 3)
    if ruido: x = x + np.random.default_rng(seed).standard_normal(len(t)) * ruido
    return x.astype('<f4')

def texto(c):
    return 'nenhuma' if c == 0xFFFF else f'corda {c // 33}, passo {c % 33}'

# método 1: bit a bit
casos = [('E2 afinado', nota_guitarra(82.4069), {}),
         ('A2 + 25 cents, com ruído', nota_guitarra(110 * 2 ** (25 / 1200), ruido=0.01), {}),
         ('E4 − 30 cents', nota_guitarra(329.6276 * 2 ** (-30 / 1200)), {}),
         ('G3 com calibração 432 Hz', nota_guitarra(195.9977 * 432 / 440), {'calib': -8}),
         ('silêncio (sem nota)', np.zeros(int(FS * 2), '<f4'), {}),
         ('ruído puro', (np.random.default_rng(3).standard_normal(int(FS * 2)) * 0.2).astype('<f4'), {}),
         ('1 kHz (fora das cordas: dobra de oitava)', nota_guitarra(1000.0), {})]
for nome, s, kw in casos:
    r = rodar(s, **kw)
    iguais = sum(1 for no, nc, m in r if no == nc and m)
    ok(iguais == len(r), f'{nome}: C = original em {iguais} de {len(r)} análises (notas e 0x37A0 bytes); '
                         f'última nota: {texto(r[-1][0])}')

# método 1b: cada parte sozinha, com entradas aleatórias (o resultado final esconde diferenças pequenas: a correlação,
# por exemplo, só entra pelo sinal; aqui o valor de cada rotina é comparado direto)
from unicorn.arm_const import UC_ARM_REG_S0
f2b = lambda v: struct.unpack('<I', struct.pack('<f', v))[0]
b2f = lambda v: struct.unpack('<f', struct.pack('<I', v & 0xFFFFFFFF))[0]
C.afinador_teste_fft_real.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.c_int]
C.afinador_teste_correlacao.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.c_float]; C.afinador_teste_correlacao.restype = ctypes.c_float
C.afinador_teste_harmonico.argtypes = [ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_float)]; C.afinador_teste_harmonico.restype = ctypes.c_float
C.afinador_teste_nota.argtypes = [ctypes.POINTER(Afinador), ctypes.c_float]; C.afinador_teste_nota.restype = ctypes.c_ushort
rng = np.random.default_rng(11); pd = pedal(); BUF = LIVRE + 0x4000; P2 = LIVRE + 0x8000; H = LIVRE + 0xC000
dif = 0
for _ in range(20):                                              # FFT real de 512 pontos (0x5F7B0)
    x = (rng.standard_normal(512) * rng.uniform(0.01, 3)).astype('<f4')
    pd.escrever(BUF, x.tobytes() + bytes(8)); pd.chamar(0x5F7B0, BUF, 9)
    bc = (ctypes.c_float * 514)(*x.tolist()); C.afinador_teste_fft_real(bc, 9)
    dif += pd.ler(BUF, 514 * 4) != bytes(bc)
ok(dif == 0, f'FFT real (0x5F7B0): 20 sinais, {dif} diferentes (514 floats cada)')
dif = 0
for _ in range(30):                                              # correlação (0x80A7D0)
    x = (rng.standard_normal(512) * 0.3).astype('<f4'); f = float(np.float32(rng.uniform(5, 250)))
    pd.escrever(BUF, x.tobytes()); pd.u.reg_write(UC_ARM_REG_S0, f2b(f)); pd.chamar(0x80A7D0, BUF, 9)
    vo = b2f(pd.u.reg_read(UC_ARM_REG_S0)); vc = C.afinador_teste_correlacao((ctypes.c_float * 512)(*x.tolist()), f)
    dif += f2b(vo) != f2b(vc)
ok(dif == 0, f'correlação (0x80A7D0): 30 casos, {dif} diferentes')
C.afinador_teste_pico.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.c_int]; C.afinador_teste_pico.restype = ctypes.c_float
dif = 0
for _ in range(500):                                             # pico pela parábola (0x80A844)
    y = (rng.uniform(0, 1, 3) * 10.0 ** rng.uniform(-3, 4)).astype('<f4'); k = int(rng.integers(1, 255))
    for i, r in enumerate(('S0', 'S1', 'S2')):
        pd.u.reg_write(getattr(__import__('unicorn.arm_const', fromlist=['x']), 'UC_ARM_REG_' + r), f2b(float(y[i])))
    pd.chamar(0x80A844, k); vo = b2f(pd.u.reg_read(UC_ARM_REG_S0))
    P = np.zeros(260, '<f4'); P[k - 1:k + 2] = y
    vc = C.afinador_teste_pico((ctypes.c_float * 260)(*P.tolist()), k)
    dif += f2b(vo) != f2b(vc)
ok(dif == 0, f'pico pela parábola (0x80A844): 500 casos, {dif} diferentes')
dif = 0
for _ in range(200):                                             # harmônico (0x80A886)
    P = rng.uniform(0, 100, 260).astype('<f4')
    h = sorted(rng.choice(np.arange(3, 255), rng.integers(1, 11), replace=False), reverse=True)
    h = bytes(h + [0] * (10 - len(h)))
    pd.escrever(P2, P.tobytes()); pd.escrever(H, h); pd.chamar(0x80A886, H, P2)
    vo = b2f(pd.u.reg_read(UC_ARM_REG_S0))
    vc = C.afinador_teste_harmonico((ctypes.c_ubyte * 10)(*h), (ctypes.c_float * 260)(*P.tolist()))
    dif += f2b(vo) != f2b(vc)
ok(dif == 0, f'harmônico (0x80A886): 200 casos, {dif} diferentes')
pd.escrever(ESTADO + 4, struct.pack('<BbxxI', 8, 0, TABELA)); pd.chamar(0xC13D7C, ESTADO + 4)
a = Afinador(); tab = (ctypes.c_float * 8)(*struct.unpack_from('<8f', pd.up, TABELA - 0xC00000 + 0x100))
C.afinador_iniciar(ctypes.byref(a), (ctypes.c_ubyte * 12)(8, 0), tab)
dif = 0
for i in range(600):                                             # nota (0x833BF4), com os contadores andando
    f = float(np.float32(rng.choice([rng.uniform(15, 1300), rng.choice(CORDAS) * 2 ** (rng.uniform(-60, 60) / 1200), -1.0])))
    pd.u.reg_write(UC_ARM_REG_S0, f2b(f)); no = pd.chamar(0x833BF4, T + 0x3500) & 0xFFFF
    nc = C.afinador_teste_nota(ctypes.byref(a), f)
    dif += no != nc or pd.ler(T, TAM) != bytes(a.m)
ok(dif == 0, f'nota (0x833BF4): 600 frequências seguidas, {dif} diferentes (nota ou memória)')

# método 1c: os dois nós inteiros, como no pedal: nó 0x17 no modo 3 (inicia o afinador) e depois, a cada bloco Q31,
# nó 0x17 + nó 0x13 no modo 4 (passa-alta, captura, saída calada), com a análise rodando de tempos em tempos
DSP = os.path.dirname(DIR)
lib2 = os.path.join(tempfile.mkdtemp(), 'libnos.so')
subprocess.run(['gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(DSP, 'amp', 'amp.c'), os.path.join(DSP, 'saida', 'saida.c'),
                *[os.path.join(DSP, d, d + '.c') for d in ('modulacao', 'delay', 'reverb', 'ir', 'afinador')],
                os.path.join(DIR, 'fft16.c'), '-o', lib2, '-lm'], check=True)
N = ctypes.CDLL(lib2)
class No13(ctypes.Structure):
    _fields_ = [('modo', ctypes.c_void_p), ('volume', ctypes.c_float), ('volume_alvo', ctypes.c_float)] + \
               [(k, ctypes.c_void_p) for k in ('mod', 'mod_est', 'delay', 'delay_est', 'rev', 'rev_est', 'ir', 'af', 'hpf')]
N.no13_processar.argtypes = [ctypes.POINTER(No13), ctypes.POINTER(ctypes.c_int32), ctypes.c_int]
N.no17_processar.argtypes = [ctypes.c_void_p] * 5 + [ctypes.POINTER(ctypes.c_int32), ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
N.afinador_analisar.argtypes = [ctypes.POINTER(Afinador)]; N.afinador_analisar.restype = ctypes.c_ushort
HPF, VOL, ALVO = 0x8174A8, 0x8174B8, 0x8355CC

def nos(sinal, nome):
    pd = pedal(); pd.escrever(0x832BE0, b'\x70\x47')         # aviso ao sistema (não reescrito): "bx lr" na cópia
    BUF = LIVRE + 0x4000
    pd.escrever(ESTADO, bytes([3])); pd.escrever(ESTADO + 4, struct.pack('<BbxxI', 8, 0, TABELA))
    est = (ctypes.c_ubyte * 16)(*pd.ler(ESTADO, 16)); est[0] = 3
    a = Afinador(); hpf = (ctypes.c_float * 4)(*struct.unpack('<4f', pd.ler(HPF, 16)))
    tab = (ctypes.c_float * 8)(*struct.unpack_from('<8f', pd.up, TABELA - 0xC00000 + 0x100))
    vol = ctypes.c_float(struct.unpack('<f', pd.ler(VOL, 4))[0])
    s13 = No13(ctypes.addressof(est), vol.value, struct.unpack('<f', pd.ler(ALVO, 4))[0])
    s13.af = ctypes.addressof(a); s13.hpf = ctypes.addressof(hpf)
    q = np.clip(sinal * 2147483648.0, -2147483648, 2147483647).astype('<i4')
    saidas_ok, notas = True, []
    for b in range(len(q) // 128):
        x = q[b * 128:(b + 1) * 128]
        pd.escrever(BUF, x.tobytes()); pd.chamar(0x832C10, BUF, 128); pd.chamar(0x832D24, BUF, 128)
        bc = (ctypes.c_int32 * 128)(*x.tolist())
        N.no17_processar(ctypes.addressof(est), None, None, ctypes.addressof(hpf), ctypes.addressof(vol), bc, 128,
                         ctypes.addressof(a), tab)
        N.no13_processar(ctypes.byref(s13), bc, 128)
        saidas_ok &= pd.ler(BUF, 512) == bytes(bc) == bytes(512)
        if b >= 72 and b % 8 == 0:
            pd.chamar(0x83568E, ESTADO, limite=200_000_000)
            notas.append((struct.unpack('<H', pd.ler(ESTADO + 0xC, 2))[0], N.afinador_analisar(ctypes.byref(a))))
    mem = pd.ler(T, TAM) == bytes(a.m) and pd.ler(HPF, 16) == bytes(hpf) and pd.ler(ESTADO, 1) == bytes(est[:1])
    iguais = sum(1 for o, c in notas if o == c)
    ok(mem and saidas_ok and iguais == len(notas),
       f'nós 0x17 + 0x13 ({nome}): {iguais} de {len(notas)} notas iguais; memória, passa-alta e modo iguais: {mem}; '
       f'saída calada nos dois: {saidas_ok}; última nota: {texto(notas[-1][0])}')
nos(nota_guitarra(146.8324 * 2 ** (10 / 1200), seg=3.0), 'D3 + 10 cents')
nos(nota_guitarra(82.4069 * 2 ** (-40 / 1200), seg=3.0, ruido=0.02), 'E2 − 40 cents, com ruído')

# método 2: comportamento (só o C)
def nota_c(s, calib=0):
    a = Afinador(); cfg = (ctypes.c_ubyte * 12)(8, calib & 0xFF)
    up = open(os.path.join(DIR, '..', '..', 'fabrica', '10. Firmwares 7.6.22 (A, B and C)', 'cubebaby_A_20220706.up'), 'rb').read()
    tab = (ctypes.c_float * 8)(*struct.unpack_from('<8f', up, TABELA - 0xC00000 + 0x100))
    C.afinador_iniciar(ctypes.byref(a), cfg, tab)
    n, c = len(s) // 128, 0xFFFF
    for b in range(n):
        C.afinador_capturar(ctypes.byref(a), (ctypes.c_float * 128)(*s[b * 128:(b + 1) * 128].tolist()), 128)
        if b >= 72 and b % 6 == 0: c = C.afinador_analisar(ctypes.byref(a))
    return c
for i, f in enumerate(CORDAS):
    c0 = nota_c(nota_guitarra(f))
    c1 = nota_c(nota_guitarra(f * 2 ** (25 / 1200)))
    ok(c0 != 0xFFFF and c0 // 33 == i and abs(c0 % 33 - 16) <= 1, f'corda {i} ({f:.1f} Hz) afinada: {texto(c0)}')
    ok(c1 != 0xFFFF and c1 // 33 == i and 22 <= c1 % 33 <= 26, f'corda {i} + 25 cents: {texto(c1)} (esperado passo ~24)')
ok(nota_c(np.zeros(int(FS * 2), '<f4')) == 0xFFFF, 'silêncio: nenhuma nota')

print('\nRESULTADO:', 'TUDO OK' if falhas == 0 else f'{falhas} FALHA(S)')
sys.exit(1 if falhas else 0)
