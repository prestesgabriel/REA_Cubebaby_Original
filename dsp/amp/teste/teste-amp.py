"""Teste do amp em C (dsp/amp/amp.c: nó 0x17 = passa-alta + amp_processar) contra o firmware original, por 2 métodos:
 (1) bit a bit contra o código de fábrica (FUN_00832c10, nó 0x17) no emulador ARM (dsp/ir/teste/emulador.py): os 9 amps,
     ganho mínimo e máximo, Tones 0/7/15, entrada suave depois de ligar, troca de ganho e de Tone no meio e o controle
     automático de nível (escondido; desligado de fábrica) ligado;
 (2) contra a referência independente dsp/amp/AmpRender.java (double), com o amp já estabilizado: correlação > 0,9999
     e erro RMS < 0,5% do sinal (diferença de precisão float × double; medida e registrada em amps.md).
Uso: python3 teste-amp.py   (precisa de gcc, java, unicorn e numpy)"""
import os, sys, struct, ctypes, subprocess, tempfile
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(DIR, '..', 'ir', 'teste'))
from emulador import Pedal, LIVRE, UP as UP_ARQ

TMP = tempfile.mkdtemp(); lib = os.path.join(TMP, 'libamp.so')
subprocess.run(['gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(DIR, 'amp.c'), *[os.path.join(DIR, '..', 'afinador', f) for f in ('afinador.c', 'fft16.c')], '-o', lib, '-lm'], check=True)
C = ctypes.CDLL(lib)
class Bloco(ctypes.Structure): _fields_ = [('b', ctypes.c_ubyte * 0x62C)]
class Est(ctypes.Structure):
    _fields_ = [('anterior', ctypes.c_float), ('pre', ctypes.c_float), ('nivel', ctypes.c_float), ('nivel_alvo', ctypes.c_float),
                ('cont_baixo', ctypes.c_ubyte), ('cont_alto', ctypes.c_ubyte), ('filtro_ent', ctypes.c_float * 40),
                ('filtro_pos', ctypes.c_float * 40), ('filtro_dec', ctypes.c_float * 8), ('tone', ctypes.c_float * 14),
                ('tone_est', ctypes.c_float * 8), ('detector', ctypes.c_float * 4)]
class Hpf(ctypes.Structure): _fields_ = [('st', ctypes.c_float * 4)]
C.no17_processar.argtypes = [ctypes.c_void_p, ctypes.POINTER(Bloco), ctypes.POINTER(Est), ctypes.POINTER(Hpf),
                             ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_int32), ctypes.c_int,
                             ctypes.c_void_p, ctypes.c_void_p]
C.amp_processar.argtypes = [ctypes.POINTER(Bloco), ctypes.POINTER(Est), ctypes.POINTER(ctypes.c_float), ctypes.c_int]

EST = 0x834660
UP = Pedal().up
TONES = [list(struct.unpack_from('<14f', UP, 0x489C0 + k * 0x38)) for k in range(16)]   # tabela 0xC488C0 (linha 15 − tone)
falhas = 0
def ok(c, m):
    global falhas
    print(('OK     ' if c else 'FALHOU ') + m); falhas += 0 if c else 1

def bloco_amp(amp, ganho, lim=None):
    setor = UP[0x100 + 0x60000 + amp * 0x1000:][:0x62C]
    b = bytearray(setor); b[0] = 1; b[1] = ganho
    if lim is not None: struct.pack_into('<f', b, 0x4C, lim)
    return bytes(b)

def rodar(amp, ganho, tone, entrada, mudancas=(), lim=None, n=128):
    """mudancas = [(bloco, 'ganho'|'tone', valor)]"""
    pd = Pedal(); blk = bloco_amp(amp, ganho, lim)
    pd.escrever(EST, b'\x02'); pd.escrever(EST + 0x10, blk)
    pd.escrever(0x8173C8, struct.pack('<14f', *TONES[15 - tone]))
    for end, tam in ((0x8174A0, 4), (0x817394, 16), (0x8174A8, 16)): pd.escrever(end, bytes(tam))   # não zerados pela iniciação
    estado = ctypes.create_string_buffer(0xF70); estado[0] = 2
    a = Bloco(); a.b[:] = list(blk); e = Est(); h = Hpf(); vol = ctypes.c_float(0.5)
    e.tone[:] = TONES[15 - tone]
    q = np.clip(np.round(entrada.astype(np.float64) * 2 ** 31), -2 ** 31, 2 ** 31 - 1).astype('<i4')
    so, sc = np.empty_like(q), np.empty_like(q)
    for k in range(len(q) // n):
        for (bb, campo, v) in mudancas:
            if bb == k and campo == 'ganho':
                pd.escrever(EST + 0x11, bytes([v])); a.b[1] = v
            if bb == k and campo == 'tone':
                pd.escrever(0x8173C8, struct.pack('<14f', *TONES[15 - v])); e.tone[:] = TONES[15 - v]
        x = q[k * n:(k + 1) * n]
        pd.escrever(LIVRE + 0x4000, x.tobytes()); pd.chamar(0x832C10, LIVRE + 0x4000, n)
        so[k * n:(k + 1) * n] = np.frombuffer(pd.ler(LIVRE + 0x4000, 4 * n), '<i4')
        bc = (ctypes.c_int32 * n)(*x.tolist())
        C.no17_processar(estado, ctypes.byref(a), ctypes.byref(e), ctypes.byref(h), ctypes.byref(vol), bc, n, None, None)
        sc[k * n:(k + 1) * n] = np.frombuffer(bc, '<i4')
    est_igual = pd.ler(0x81738C, 4) == struct.pack('<f', e.pre) and pd.ler(0x817390, 4) == struct.pack('<f', e.nivel) \
        and pd.ler(0x817400, 160) == bytes(e.filtro_ent)
    return so, sc, est_igual

rng = np.random.default_rng(17)
t = np.arange(128 * 60) / 48000
guitarra = (0.4 * np.sin(2 * np.pi * 196 * t) * np.exp(-t * 3) + 0.05 * rng.standard_normal(len(t))).astype('<f4')
casos = []
for amp in range(9):
    casos.append((f'amp {amp} (posição {amp + 1}), ganho 7, Tone 7', amp, 7, 7, guitarra, [], None))
casos += [('amp 4, ganho 0, Tone 0', 4, 0, 0, guitarra, [], None),
          ('amp 7, ganho 3, Tone 15', 7, 3, 15, guitarra, [], None),
          ('amp 2: ganho 2 -> 7 e Tone 3 -> 12 no meio (rampas)', 2, 2, 3, guitarra, [(25, 'ganho', 7), (40, 'tone', 12)], None),
          ('amp 6 com o controle automático de nível ligado (limite 0,3)', 6, 7, 7, (guitarra * 2).astype('<f4'), [], 0.3),
          ('amp 1 com o controle automático de nível ligado (limite 2,0)', 1, 5, 7, guitarra, [], 2.0)]
for nome, amp, g, tn, x, mud, lim in casos:
    so, sc, est = rodar(amp, g, tn, x, mud, lim)
    dif = int(np.count_nonzero(so != sc))
    ok(dif == 0 and est, f'{nome}: C = código original, bit a bit ({dif} de {len(so)} amostras diferentes; estado igual: {est})')
    if nome.startswith('amp 0 '):
        rms = [float(np.sqrt(np.mean((sc[k * 128:(k + 1) * 128] / 2 ** 31) ** 2))) for k in range(10)]
        ok(rms[0] > 0.01 and all(r == 0 for r in rms[1:7]) and rms[7] > 0.01,
           f'entrada suave: 1º bloco passa sem amp (só o passa-alta), blocos 2-7 mudos, som a partir do 8º (RMS {", ".join(f"{r:.2f}" for r in rms[:9])})')

# método 2: referência independente em Java (double), amp já estabilizado (pré-ganho no alvo, nível 1), sem cab
def java(amp, g, tn, x):
    ent, sai = os.path.join(TMP, 'e.f32'), os.path.join(TMP, 's.f32'); x.astype('<f4').tofile(ent)
    subprocess.run(['java', os.path.join(DIR, 'AmpRender.java'), UP_ARQ, str(amp), str(g), str(tn), '0', ent, sai], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return np.fromfile(sai, '<f4').astype(np.float64)
for amp, g, tn in ((0, 7, 7), (3, 5, 0), (5, 7, 15), (8, 2, 7)):
    x = guitarra[:128 * 40]
    ref = java(amp, g, tn, x)
    # lado C: nó 0x17 sem a entrada suave (bloco já ligado, pré-ganho no alvo, nível 1)
    estado = ctypes.create_string_buffer(0xF70); estado[0] = 2
    a = Bloco(); a.b[:] = list(bloco_amp(amp, g)); a.b[0] = 2; e = Est(); h = Hpf(); vol = ctypes.c_float(0)
    e.tone[:] = TONES[15 - tn]
    e.pre = struct.unpack('<f', bytes(a.b[0xC + 4 * g:0x10 + 4 * g]))[0] * struct.unpack('<f', bytes(a.b[0x118:0x11C]))[0]
    e.nivel = e.nivel_alvo = 1.0; e.cont_alto = 5
    q = np.clip(np.round(x.astype(np.float64) * 2 ** 31), -2 ** 31, 2 ** 31 - 1).astype('<i4'); sc = []
    for k in range(len(q) // 128):
        bc = (ctypes.c_int32 * 128)(*q[k * 128:(k + 1) * 128].tolist())
        C.no17_processar(estado, ctypes.byref(a), ctypes.byref(e), ctypes.byref(h), ctypes.byref(vol), bc, 128, None, None); sc.append(np.frombuffer(bc, '<i4'))
    sc = np.concatenate(sc).astype(np.float64) / 2 ** 31
    d = sc - ref; rms_ref = float(np.sqrt(np.mean(ref ** 2))); rms_err = float(np.sqrt(np.mean(d ** 2)))
    corr = float(np.corrcoef(sc, ref)[0, 1])
    # tolerância medida em 07/12/2026: float (C e pedal) × double (Java) separa em amostras isoladas perto dos limites
    # da curva e do clipper; o erro RMS fica abaixo de 0,3% do sinal e a correlação acima de 0,99999
    ok(corr > 0.9999 and rms_err < 0.005 * rms_ref,
       f'amp {amp}, ganho {g}, Tone {tn}: C × AmpRender.java (double): correlação {corr:.6f}, erro RMS {100 * rms_err / rms_ref:.2f}% do sinal, máx {float(np.max(np.abs(d))):.1e}')
print('TODOS OS TESTES OK' if not falhas else f'{falhas} FALHA(S)'); sys.exit(1 if falhas else 0)
