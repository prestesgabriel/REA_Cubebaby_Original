# Saída: o nó de efeitos inteiro (volume e limite)

O nó 0x13 junta tudo o que vem depois do amp: modulação, delay, reverb e IR, e no fim aplica o volume e um limitador. Em C, ele chama os 4 blocos já reescritos.

| | |
|---|---|
| **Código original** | `FUN_00832d24` (nó 0x13) + `FUN_0083563c` (limite) |
| **Em C** | `saida.c`, `saida.h` (+ os blocos de `modulacao/`, `delay/`, `reverb/`, `ir/`) — **igual ao original, bit a bit** |
| **Teste** | `teste/teste-saida.py` |

## Variáveis

| Endereço | Campo |
|---|---|
| 0x834660 (estado + 0) | modo: **2 = normal**, **4 = afinador**, outros = nada |
| 0x8174B8 | volume atual |
| 0x8355CC | volume alvo (vem do knob) |
| estado + 0x63C / 0x694 / 0x6E0 / 0x764 | parâmetros da modulação, delay, reverb e IR |

## Como funciona [VERIFICADO 2x]

1. **Volume suave:** o volume anda no máximo **0,025 por bloco** (de 128 amostras) em direção ao alvo. Do 0 ao máximo leva 40 blocos (~107 ms).
2. **Modo normal (2):**
   1. converte a entrada de Q31 para float (× 2⁻³¹), no mesmo buffer;
   2. **modulação → delay → reverb → IR**, nessa ordem;
   3. multiplica pelo volume;
   4. **limita em ±0,9999** (`FUN_0083563c`);
   5. converte de volta para Q31.
3. **Modo afinador (4):** converte, passa pelo passa-alta do amp (`FUN_00832b80`), faz a captura do afinador (`0x833dc4`, com estado + 4) e **zera a saída** (ver `../afinador/afinador.md`).
4. Outros modos: não mexe no buffer.

## Limites da reescrita

- O modo afinador usa o C de `../afinador/` (desde 07/12); o teste dele está em `../afinador/teste/`.
- Os blocos em C usam cada um a sua cópia do buffer decimado; no original, delay e reverb usam o mesmo (0x819388). Como cada um escreve antes de ler, o resultado é igual.

## Reescrita em C (07/12/2026)

- `no13_processar()` recebe ponteiros para os blocos de parâmetros e os estados de cada efeito. Compilar com `-ffp-contract=off`.

| Teste | Resultado |
|---|---|
| **Bit a bit** contra o código de fábrica no emulador ARM, com a **cadeia inteira** | **0 amostras diferentes** e o volume igual em todos os blocos, em 4 casos: chorus + delay + reverb + IR ligados com o volume subindo; phaser + delay + reverb + IR com o volume descendo; sinal forte batendo no limite; tudo desligado |
| **Conta feita à parte** (numpy, float32), efeitos desligados | saída = entrada × volume, igual; volume 0,25 no 10º bloco e 1,0 no 40º; nenhum valor passa de 0,9999 |
