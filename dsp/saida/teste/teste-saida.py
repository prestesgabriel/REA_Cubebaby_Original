"""Teste do nó de efeitos inteiro em C (dsp/saida/saida.c + modulação, delay, reverb e IR em C) contra o firmware original,
por 2 métodos:
 (1) bit a bit contra o código de fábrica (FUN_00832d24, nó 0x13) no emulador ARM: chorus + delay + reverb + IR ligados
     juntos, volume mudando (rampa), sinal forte batendo no limite, phaser no lugar do chorus, efeitos desligados;
 (2) comportamento esperado, sem usar o código: com os efeitos desligados, a saída é a entrada × volume, o volume anda
     0,025 por bloco até o alvo e nada passa de ±0,9999.
Uso: python3 teste-saida.py   (precisa de gcc, unicorn e numpy)"""
import os, sys, struct, ctypes, subprocess, tempfile
import numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.dirname(AQUI); DSP = os.path.dirname(DIR)
sys.path.insert(0, os.path.join(DSP, 'ir', 'teste')); sys.path.insert(0, os.path.join(DSP, 'modulacao', 'teste'))
from emulador import Pedal, LIVRE

lib = os.path.join(tempfile.mkdtemp(), 'libsaida.so')
subprocess.run(['gcc', '-O2', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(DIR, 'saida.c'), *[os.path.join(DSP, d, d.replace('modulacao', 'modulacao') + '.c') for d in ('modulacao', 'delay', 'reverb', 'ir')],
                *[os.path.join(DSP, 'afinador', f) for f in ('afinador.c', 'fft16.c')],
                '-o', lib, '-lm'], check=True)
C = ctypes.CDLL(lib)
EST = 0x834660
OFF = {'mod': (0x63C, 0x58), 'delay': (0x694, 0x4C), 'rev': (0x6E0, 0x84), 'ir': (0x764, 8 + 2048)}
# tamanhos dos estados em C (só para reservar memória; o C os zera ao "ligar")
class No13(ctypes.Structure):
    _fields_ = [('modo', ctypes.c_void_p), ('volume', ctypes.c_float), ('volume_alvo', ctypes.c_float),
                ('mod', ctypes.c_void_p), ('mod_est', ctypes.c_void_p), ('delay', ctypes.c_void_p), ('delay_est', ctypes.c_void_p),
                ('rev', ctypes.c_void_p), ('rev_est', ctypes.c_void_p), ('ir', ctypes.c_void_p),
                ('af', ctypes.c_void_p), ('hpf', ctypes.c_void_p)]
C.no13_processar.argtypes = [ctypes.POINTER(No13), ctypes.POINTER(ctypes.c_int32), ctypes.c_int]
TAM_IR = 1 + 3 + 4 + 2048 + 4096 + 4      # ir_t: estado, ganho, ir[512], hist[1024], pos

pd0 = Pedal(); UP = pd0.up
upf = lambda cpu, n: list(struct.unpack_from('<%df' % n, UP, cpu - 0xC00000 + 0x100))
falhas = 0
def ok(c, m):
    global falhas
    print(('OK     ' if c else 'FALHOU ') + m); falhas += 0 if c else 1

def blk_mod(tipo):
    b = bytearray(0x58)
    if tipo == 'chorus':
        b[0], b[1] = 1, 5; struct.pack_into('<2f', b, 8, *upf(0xC4878C, 14)[4:6]); struct.pack_into('<14f', b, 0x14, *upf(0xC48754, 14)); struct.pack_into('<f', b, 0x4C, 0.85)
    elif tipo == 'phaser':
        b[0], b[1], b[4], b[5] = 1, 2, 1, 2; struct.pack_into('<f', b, 8, upf(0xC48CC4, 7)[3]); struct.pack_into('<4f', b, 0xC, 5000.0, 300.0, 3000.0, 0.64)
    return bytes(b)
def blk_delay(on):
    return struct.pack('<BBhfff14ff', 1 if on else 0, 0, 5000, 0.5, 0.1, 0.01, *upf(0xC48888, 14), 0.35)
def blk_rev(on):
    b = bytearray(pd0.ler(EST + 0x6E0, 0x84)); b[0] = 1 if on else 0; return bytes(b)
def blk_ir(cab):
    if not cab: return bytes(8 + 2048)
    I = 0x100 + 0x69000 + (cab - 1) * 0x1000
    return b'\x01\x00\x00\x00' + UP[I + 4:I + 8 + 2048]

def rodar(mod, dl, rv, ir, entrada, vol0, alvos, n=128):
    pd = Pedal()
    pd.escrever(EST, b'\x02')                                       # modo normal
    for nome, dados in (('mod', mod), ('delay', dl), ('rev', rv), ('ir', ir)): pd.escrever(EST + OFF[nome][0], dados)
    for end, tam in ((0x819370, 2), (0x819368, 4), (0x819374, 20)): pd.escrever(end, bytes(tam))
    pd.escrever(0x8174B8, struct.pack('<f', vol0))
    # lado C: cópias dos mesmos blocos em memória própria
    modo = ctypes.create_string_buffer(b'\x02', 1)
    bufs = {k: ctypes.create_string_buffer(v, len(v)) for k, v in (('mod', mod), ('delay', dl), ('rev', rv), ('ir', ir + bytes(TAM_IR - len(ir))))}
    ests = {k: ctypes.create_string_buffer(t) for k, t in (('mod', 8192), ('delay', 40960), ('rev', 32768))}
    s = No13(ctypes.cast(modo, ctypes.c_void_p), vol0, 0.0, ctypes.cast(bufs['mod'], ctypes.c_void_p), ctypes.cast(ests['mod'], ctypes.c_void_p),
             ctypes.cast(bufs['delay'], ctypes.c_void_p), ctypes.cast(ests['delay'], ctypes.c_void_p),
             ctypes.cast(bufs['rev'], ctypes.c_void_p), ctypes.cast(ests['rev'], ctypes.c_void_p), ctypes.cast(bufs['ir'], ctypes.c_void_p))
    q = np.clip(np.round(entrada.astype(np.float64) * 2 ** 31), -2 ** 31, 2 ** 31 - 1).astype('<i4')
    so, sc, vols = np.empty_like(q), np.empty_like(q), []
    for k in range(len(q) // n):
        alvo = alvos(k); pd.escrever(0x8355CC, struct.pack('<f', alvo)); s.volume_alvo = alvo
        x = q[k * n:(k + 1) * n]
        pd.escrever(LIVRE + 0x4000, x.tobytes()); pd.chamar(0x832D24, LIVRE + 0x4000, n)
        so[k * n:(k + 1) * n] = np.frombuffer(pd.ler(LIVRE + 0x4000, 4 * n), '<i4')
        bc = (ctypes.c_int32 * n)(*x.tolist()); C.no13_processar(ctypes.byref(s), bc, n)
        sc[k * n:(k + 1) * n] = np.frombuffer(bc, '<i4')
        vols.append((struct.unpack('<f', pd.ler(0x8174B8, 4))[0], s.volume))
    return so, sc, vols

rng = np.random.default_rng(3)
sinal = (rng.standard_normal(128 * 140) * 0.25).astype('<f4'); sinal[128 * 70:] *= 0.05     # som e depois quase silêncio (caudas)
forte = (rng.standard_normal(128 * 60) * 2.0).astype('<f4')
casos = [('tudo ligado: chorus + delay + reverb + IR (cab 3), volume subindo de 0,2 a 0,9', blk_mod('chorus'), blk_delay(1), blk_rev(1), blk_ir(3), sinal, 0.2, lambda k: 0.9),
         ('phaser + delay + reverb + IR (cab 7), volume descendo', blk_mod('phaser'), blk_delay(1), blk_rev(1), blk_ir(7), sinal, 1.0, lambda k: 0.3 if k > 30 else 1.0),
         ('sinal forte batendo no limite ±0,9999, tudo ligado', blk_mod('chorus'), blk_delay(1), blk_rev(1), blk_ir(1), forte, 1.0, lambda k: 1.0),
         ('tudo desligado (só volume e limite)', blk_mod('off'), blk_delay(0), blk_rev(0), blk_ir(0), sinal, 0.0, lambda k: 0.7)]
for nome, m, d, r, i, x, v0, alvos in casos:
    so, sc, vols = rodar(m, d, r, i, x, v0, alvos)
    dif = int(np.count_nonzero(so != sc)); vol_ok = all(struct.pack('<f', a) == struct.pack('<f', b) for a, b in vols)
    ok(dif == 0 and vol_ok, f'{nome}: C = código original, bit a bit ({dif} de {len(so)} amostras diferentes; volume igual em todos os blocos: {vol_ok})')

# método 2: efeitos desligados, conta feita à parte em float32 com numpy
so, sc, vols = rodar(blk_mod('off'), blk_delay(0), blk_rev(0), blk_ir(0), forte, 0.0, lambda k: 1.0)
v = np.float32(0.0); esperado = []; vs = []
q = np.clip(np.round(forte.astype(np.float64) * 2 ** 31), -2 ** 31, 2 ** 31 - 1).astype('<i4')
for k in range(len(q) // 128):
    v = np.float32(min(np.float32(v + np.float32(0.025)), np.float32(1.0))); vs.append(float(v))
    f = (q[k * 128:(k + 1) * 128].astype(np.float32) * np.float32(4.6566129e-10)) * v
    f = np.clip(f, np.float32(-0.99989998), np.float32(0.99989998)).astype(np.float32) * np.float32(2147483648.0)
    esperado.append(np.trunc(f).astype(np.int64).clip(-2 ** 31, 2 ** 31 - 1))
esperado = np.concatenate(esperado)
ok(np.array_equal(esperado, sc.astype(np.int64)) and abs(vs[39] - 1.0) < 1e-6 and abs(vs[9] - 0.25) < 1e-6 and np.max(np.abs(sc)) <= int(0.9999 * 2 ** 31) + 1,
   f'efeitos desligados: saída = entrada × volume (conta à parte igual), volume 0,25 no 10º bloco e 1,0 no 40º, pico {np.max(np.abs(sc)) / 2**31:.4f} ≤ 0,9999')
print('TODOS OS TESTES OK' if not falhas else f'{falhas} FALHA(S)'); sys.exit(1 if falhas else 0)
