"""Roda funções do firmware ORIGINAL do Cube Baby num emulador ARM (Unicorn), para comparar com a reescrita em C.
Imagens: ROM (backup/rom), RAM com o código e o estado do DSP (backup/ram-medicao-20261128/ram1) e o .up A (flash 0xC00000).
Só lê arquivos; nada vai ao pedal. Requer: pip install unicorn"""
import os
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UcError
from unicorn.arm_const import *

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
ROM = os.path.join(RAIZ, 'backup', 'rom', 'rom_0x00000-0x70000_passada1.bin')
RAM = os.path.join(RAIZ, 'backup', 'ram-medicao-20261128', 'ram1_0x800000-0x83F000.bin')
UP = os.path.join(RAIZ, 'fabrica', '10. Firmwares 7.6.22 (A, B and C)', 'cubebaby_A_20220706.up')
LIVRE, LIVRE_TAM = 0x20000000, 0x100000      # área de trabalho do teste (estado, buffers, pilha)
PARADA = 0x30000000                           # endereço de retorno: o emulador para aqui

def _al(n): return (n + 0xFFF) & ~0xFFF

class Pedal:
    def __init__(self):
        self.up = open(UP, 'rb').read()
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        for base, dados in ((0x0, open(ROM, 'rb').read()), (0x800000, open(RAM, 'rb').read()), (0xC00000, self.up[0x100:])):
            u.mem_map(base, _al(len(dados))); u.mem_write(base, dados)
        u.mem_map(LIVRE, LIVRE_TAM); u.mem_map(PARADA, 0x1000)
        u.reg_write(UC_ARM_REG_C1_C0_2, u.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))   # CPACR: libera a FPU
        u.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
    def chamar(self, funcao, *args, limite=50_000_000):
        u = self.u
        for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args): u.reg_write(r, v)
        u.reg_write(UC_ARM_REG_SP, LIVRE + LIVRE_TAM - 0x100)
        u.reg_write(UC_ARM_REG_LR, PARADA | 1)
        u.emu_start(funcao | 1, PARADA, count=limite)
        return u.reg_read(UC_ARM_REG_R0)
    def ler(self, end, n): return bytes(self.u.mem_read(end, n))
    def escrever(self, end, dados): self.u.mem_write(end, bytes(dados))
