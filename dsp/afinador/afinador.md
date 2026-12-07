# Afinador

O afinador escuta a guitarra enquanto a saída fica calada, descobre a frequência da nota e diz qual corda está mais perto e quantos cents falta. Em C, ele inteiro (iniciação, captura e análise) dá o mesmo resultado que o original.

| | |
|---|---|
| **Código original** | `0xC13D7C` (iniciação), `0x833DC4` + `0x833B74` (captura), tarefa `0x83568E` (análise) e as rotinas que ela chama (abaixo) |
| **Em C** | `afinador.c`, `afinador.h`, `afinador_tab.h` (tabelas), `fft16.c` (gerado da ROM), `seno_tab.h` — **igual ao original, bit a bit** |
| **Teste** | `teste/teste-afinador.py`; `teste/gerar-fft16.py` refaz o `fft16.c` |

## Onde ele entra no áudio [VERIFICADO 2x]

| Quem | O que faz |
|---|---|
| nó 0x17, **modo 3** | inicia o afinador (`0xC13D7C`), avisa o sistema (`0x832BE0`, não reescrito), passa ao **modo 4** e cala |
| nó 0x13, **modo 4** | converte de Q31, passa-alta de ~20 Hz (`0x832B80`, o mesmo do amp), **captura** (`0x833DC4`) e **cala a saída** |
| tarefa `0x83568E` | enquanto o modo é 4: **analisa**, grava a nota em estado + 0xC, avisa a tela (`0x831958`) e espera 5 ticks; com o modo 0xFE, sai (marca 0xFF) |

## Variáveis

| Endereço | Campo |
|---|---|
| estado + 4 | nº de cordas + 2 (de fábrica: 8 = 6 cordas) |
| estado + 5 | calibração: Hz em relação a 440, com sinal (−8 = 432 Hz) |
| estado + 8 | ponteiro da tabela de cordas (de fábrica `0xC48D68`: limites 70 e 400 Hz + E2 A2 D3 G3 B3 E4) |
| estado + 0xC | **nota mostrada**: corda × 33 + passo (0 a 32, **16 = afinado**); 0xFFFF = nenhuma |
| 0x8194A0 | memória do afinador, 0x37A0 bytes (**a mesma do reverb**: só um dos dois usa por vez) |

Dentro da memória (deslocamento a partir de 0x8194A0):

| Posição | Conteúdo |
|---|---|
| +0x000 | 16 linhas × 13 amostras do filtro decimador |
| +0x340 | 8 × 13 coeficientes do filtro (de `0xC4935C`, 104 valores, espelhados até 208) |
| +0x4E0 | posição do anel (halfword) |
| +0x4E4 | 512 floats: FFT e depois o espectro de potência |
| +0xCEC | 512 floats: as últimas 512 amostras, em ordem |
| +0x14EC | anel de 2048 amostras a **3 kHz** |
| +0x34EC / +0x34F0 | limiar do 1º pico (0,065536) / fração para os outros (0,01) |
| +0x34F4 | os até 10 picos achados (bin + 1) |
| +0x3500 | escolha da nota: nº de cordas, razões 440/(f × corda), limites, última nota, confiança, 33 passos de cents (`0xC492D8`, ±50 cents), contadores (33 por corda) |

## Como funciona [VERIFICADO 2x]

1. **Captura** (a cada bloco de áudio): um filtro FIR de 208 pontos, em 16 fases, guarda **1 amostra a cada 16** (48 kHz → 3 kHz) num anel de 2048.
2. **Análise** (na tarefa), sobre as **últimas 512** amostras (~170 ms):
   1. **FFT real de 512 pontos** (bibliotecas da ROM: `0x5F7B0`, `0x5F5CC`, `0x5F614`, núcleo de 16 pontos `0x5F000`) e **potência** por bin (`0x80A91C`, 257 bins de 5,86 Hz);
   2. **até 10 picos**, cada um mais de 3 bins abaixo do anterior; o 1º é o mais forte e precisa passar de 0,065536 e os outros de 1% dele (`0x83566C`);
   3. **posição fina** de cada pico por parábola nos 3 bins (`0x80A844`);
   4. **qual harmônico** é o pico mais forte: razão com os outros picos, arredondada, aceita se perto de inteiro (±0,1) (`0x80A886`);
   5. **refino**: 10 passos de bisseção em ±0,4 bin, pelo sinal da derivada da autocorrelação (`0x80A7D0`, com o produto escalar `0x8330A6` e o seno da ROM `0x5FC50`);
   6. frequência = bin × 3000 / 512 ÷ harmônico; sem pico: −1.
3. **Nota** (`0x833BF4`):
   1. fora de 20 a 1200 Hz: nada tocando, contadores e confiança descem;
   2. dobra ou divide por 2 até caber entre os limites (70 e 400 Hz × calibração/440);
   3. corda a ±50 cents: busca binária nos 33 passos + ajuste fino → passo 0 a 32; nenhuma: a corda mais perto, passo 0 (abaixo) ou 32 (acima);
   4. **filtro de estabilidade**: cada nota tem um contador (sobe até 3, todos descem 1 por análise); só mostra se a confiança passa de 1.

## Limites da reescrita

- O **aviso ao sistema** (`0x832BE0`) e a **tela** (`0x831958`) não estão reescritos: são da parte de sistema.
- A tarefa em si (laço, espera de 5 ticks, saída com 0xFE) fica para quem chamar: `afinador_analisar()` é **uma volta** dela.
- `fft16.c` é **gerado** da ROM (334 instruções em linha reta, traduzidas uma a uma); não editar à mão.

## Reescrita em C (07/12/2026)

- API: `afinador_iniciar(t, estado + 4, cordas)`, `afinador_capturar(t, buf, n)`, `afinador_analisar(t)` → nota. Também ligada aos nós: `no17_processar(..., af, cordas)` (modo 3) e `no13_t.af` / `no13_t.hpf` (modo 4). Compilar com `-ffp-contract=off`.

| Teste | Resultado |
|---|---|
| **Bit a bit**, afinador sozinho, 7 sinais (E2, A2 + 25 cents com ruído, E4 − 30 cents, G3 a 432 Hz, silêncio, ruído, 1 kHz), 6 análises cada | nota e os **0x37A0 bytes** da memória iguais em todas |
| **Bit a bit**, cada rotina com entradas aleatórias | FFT real (20), correlação (30), parábola (500), harmônico (200), nota (600 seguidas): **0 diferentes** |
| **Bit a bit**, **nós 0x17 + 0x13 inteiros** em Q31 (modo 3 → 4), 2 sinais, 132 análises cada | notas, memória, passa-alta e modo iguais; saída calada nos dois |
| **Comportamento** (só o C) | as 6 cordas afinadas dão passo 16; com +25 cents, passo 24; silêncio, nenhuma nota |
| **Mutação** (prova de que o teste pega erro) | trocar uma conta fundida por separada na correlação, na FFT ou na parábola, inverter a ordem do produto escalar ou mudar os contadores: o teste falha |
