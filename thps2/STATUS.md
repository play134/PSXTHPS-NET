# THPS2-NET: link pelo serial para o Tony Hawk's Pro Skater 2 (SLUS-01066)

Análise estática e dinâmica (PCSX-Redux) feitas em 18/12/2026, tomando o THPS-NET (THPS 1) como referência. Os resultados do emulador estão em "Análise dinâmica"; o que ainda for hipótese está marcado assim.

**19/12/2026: driver portado e funcionando entre dois emuladores** (ver "Driver"): submenu LINK 2 PLAYERS / LOCAL, pareamento, menus em lockstep, handshake, partida inteira sem dessincronia, RETRY, volta à seleção de fase e queda do outro console. Imagem de disco `cd_patched/` gerada e testada nos emuladores (19/12). Falta o teste no PS1 real.

## Disco
- Origem: `Z:\Arcade\PS1 Roms\Tony Hawk's Pro Skater 2.7z` (só leitura). Extraído para `disc/` (1 track MODE2/2352, 748 MB).
- `SYSTEM.CNF`: `BOOT = cdrom:\SLUS_010.66;1`, `TCB=4`, `EVENT=10`, `STACK=801FFF00` (igual ao THPS 1).
- Executável único `SLUS_010.66`: 864256 bytes, sha1 `804c901fc9c27e780c6acd0ac797e692b25d8244`.
  - Carrega em `80010000`, tamanho 0xD2800 (até `800e2800`), entrada `800a2910`, **gp = `800d27ec`**.
  - Bibliotecas Psy-Q 4.x ("Library Programs (c) 1993-1997"), as mesmas do THPS 1.
- Dados: `CD.HED`/`CD.WAD` (50 MB), `COMPILED.XA` (música), vídeos `.STR`.
- A pasta `BMX/` é a demo do Mat Hoffman's Pro BMX (`X.EXE`, `FRONT.BIN`, `GAME.BIN`). Não faz parte do THPS 2.
- Extração: `python -I tools/extract_disc.py "disc/Tony Hawk's Pro Skater 2.bin" analysis/extracted`.

## Conclusão
**O THPS 2 usa o mesmo motor do THPS 1, e o modelo do THPS-NET serve.** O modelo é: driver nativo no SIO1, lockstep de inputs com tempo virtual, uma viewport por console e handshake antes da partida. O RNG, o callback de VSync, o driver de controle, a cópia dos controles, o alocador e o buffer da fonte de debug batem 32/32 instruções com o THPS 1. O laço da partida e o despachante do split mudaram de endereço, mas têm a mesma estrutura.

**Confirmado no emulador:** com tempo virtual e frames atrasados, o RNG e os skaters ficam idênticos em Trick Attack (partida inteira + RETRY), Graffiti e HORSE. A viewport única (P1-só × P2-só) também não muda nada do jogo.

Diferenças que exigem trabalho novo:
1. **`Rnd2`** é sorteado no carregamento da fase (`80022200`) e o estado dele depende do histórico de cada console: ressemear no handshake. O ressemeio do RNG principal pelo relógio (competição) não roda em 2P.
2. **Controle analógico** (tipo 0x73): o input precisa levar os eixos.
3. **Menus do jogo** novos (menu principal circular, telas de Handicap). Resolvido: o 2 PLAYER abre um submenu LINK 2 PLAYERS / LOCAL (ver "Driver").
4. **Create-a-Skater e Park Editor:** o skater ou o parque customizado teria que ir no handshake. Na 1ª versão, ficar só com skaters pro e pistas do jogo.

Nenhum uso de SIO1 no EXE (nenhum acesso a `1f80105x`, sem `libcomb`). O driver vai do zero, reaproveitando o `thps_link.c`.

## Mapa THPS 1 → THPS 2
`tools/sigmatch.py` compara o formato das instruções (registradores/opcode, sem alvos de jal nem offsets). A nota é de 32 instruções.

| Função | THPS 1 | THPS 2 | Nota |
|---|---|---|---|
| SeedRandom | 80047928 | **8004e828** | 32/32 |
| Rnd(n) | 8004794c | **8004e84c** (139 chamadas) | 32/32 |
| VSyncCallback do jogo | 80047870 | **8004e770** | 32/32 |
| espera n vblanks | 800478f4 | **8004e7f4** | 32/32 |
| ReadPads | 80070ff4 | **8006b978** (9 chamadas) | 32/32 |
| bruto → tabela | 80070d10 | **8006b6d8** | 32/32 |
| PadCopy | 80070e5c | **8006b824** | 32/32 |
| libpad / instalação | 800921fc / 800923f0 | **800a2b70 / 800a2d64** | 32/32 |
| FntOpen | 800915dc | **800a1f50** | 32/32 |
| VSync (libetc) | 8008eebc | **800a38c4** | 31/32 |
| passo de streaming do CD | 8004cc18 | **8005430c** | 32/32 |
| falha de alocação | 8004ce28 | **80054550** | 30/32 |
| interpretador de scripts | 80040f50 | **800477ec** | 31/32 |
| despachante de tela (split) | 800250dc | **8003a700** (tabela de saltos em `8003a91c`) | 22/32 + leitura |
| divisor do split | 80024f64 | **8003a6c0** | 18/32 |
| partida (laço) | 80025e00 | **8003cd84** | leitura do código |
| StartLevel | 8006b434 | **StartGame `80083780`** (fase, modo) | leitura do código |

Os nomes estão em `analysis/names.txt`. `tools/adis.py` usa esse arquivo para anotar a desmontagem.

## RNG
- `SeedRandom(s)` em `8004e828`. O estado tem 3 palavras em gp+0x5f48 (`800d8734..800d873f`). `Rnd(n)` em `8004e84c` é o mesmo algoritmo do THPS 1.
- A seed é **constante `0x12a6cc58`** em `8003b0bc`, dentro de `MatchReset` `8003afe4`. `MatchReset` roda no início de **toda** partida (`Match` → `MatchInit 8003bafc` → `8003afe4`), inclusive no RETRY.
  - No THPS 1 o RETRY não ressemeava, e o driver tinha que chamar `SeedRandom` sozinho. Aqui o jogo já faz isso. Mesmo assim, vale manter a chamada no driver por segurança.
  - As outras seeds constantes ficam em `800342e4` (carregamento da fase) e `8006c800`.
- **Ressemeio com o relógio real (risco novo):**
  - `8007cb20`: `SeedRandom(vbA)` em `CompetitionInit 8007cad4`.
  - `8007f034`: `SeedRandom(vbA + skater0->+4)` em `CompetitionJudge 8007effc`.
  - Os dois estão no código do modo competição (strings `skmedals`, `%dth`, `%d.%d` das notas dos juízes). `IsCompetition 8007c934` só é verdadeiro com o flag gp+0x59a4, ou com fase de competição e modo 1 (carreira).
  - Em 2 jogadores não deveria rodar. Porém `LevelReinit 8003b390` chama `800795ec` → `8007cad4` em `8003b5e4`, sob condições ainda não entendidas (`800b6044`, `800d75d4` e `800c2374`).
  - **Medida no patch:** durante a sessão, trocar o argumento dessas duas chamadas por um valor determinístico (por exemplo `vbB`, que é virtual) ou por uma constante. São 2 palavras.
- **Segundo RNG** (`SeedRandom2 80074cf0` / `Rnd2 80074d14`, estado gp+0x60e4 = `800d88d0`):
  - É semeado uma vez no boot com `0x9f6ad` (`8006cabc`). Tem 14 chamadas, principalmente na competição (`8007cxxx`) e no gerador de nome de arquivo `800289d4` (letras = Rnd2 ^ vbA).
  - O estado depende do histórico de cada console. Se algum consumidor rodar na partida 2P, ressemear na sessão (é uma chamada).

## Tempo
- O callback de VSync (`8004e770`, registrado em `8006caa4`) faz:
  - `vbA` (gp+0x48dc = `800d70c8`) +1 a cada vblank;
  - `vbB` (gp+0x48e0 = `800d70cc`) +1 quando não está pausado (`800d5620`, `800d633c`). É o mesmo esquema do THPS 1.
- **O passo da física vem de `vbB`:** `FrameTimeStep 8003ad58` calcula delta = vbB − anterior (gp+0x3d84). Ele guarda a média de 3 frames (gp+0x3d78), o passo em ponto fixo (gp+0x3bf0 = delta<<11) e meio-vblanks acumulados (gp+0x3bf4/0x3bf8).
  - Por isso a técnica do tempo virtual se aplica sem mudança: desligar o incremento de `vbB` no callback (**`8004e7c8 sw v0,gp+0x48e0` → nop**), e o driver soma K = max(K_A, K_B) em `vbB` a cada frame.
  - `MatchReset` zera `vbA`/`vbB` (`8003b040`/`8003b048`) no início de cada partida.
- **Ritmo:** `FramePacing 8003cb64` espera pelo menos 2 vblanks (`vbA`) por frame, então o jogo vai a no máximo 30 fps. Isso fica em tempo real, sem mudança.
- **Leituras de `vbA`** (relógio real) por função:
  - render, HUD e painéis (piscar, fade): `800305d8` (17 leituras), `80020dcc`, `80022a08/80022aac` (fade), `8002d030`/`8002e1c0`.
  - Também `8003cd84` (o laço da partida grava `vbA` em gp+0x3c94 e sai com 7 se gp+0x3b5c e `vbA` ≥ 31; gp+0x3b5c vem do `debugFlag` 800d6278 = 0).
  - Só a competição usa `vbA` como semente (ver acima). A confirmar no teste de determinismo.
- Nenhum `VSync(-1)` nem root counter no código do jogo (no THPS 1 havia `80050460`). Todos os `VSync(-1)` estão em bibliotecas (libcd/libgpu/libcard).

## Controles
- Buffers crus da libpad (0x22 bytes cada): porta 1 em `800c0bd4`, porta 2 em `800c0bf6`.
- `PadToTable 8006b6d8` copia para a tabela do jogo `800c0c18`: 0x20 por porta, com multitap. A porta 2 fica em `800c0c38`.
- `ReadPads 8006b978` aceita o tipo **0x41 (digital) e 0x73 (analógico)**. Os eixos vão para as estruturas de jogador `800c08fc` (P1) e `800c0a68` (P2), com 0x16c bytes cada. O tipo vai em +0x14c, e o tipo de P2 em `800c08fc`+0x2b8.
- **Hook de injeção:** depois de `jal PadToTable` em `8006ba1c`, como o `800710a0` do THPS 1. Ele grava o pad remoto na tabela, `00 tipo lo hi ax ay bx by`.
  - O pacote 'I' passa a ter 6 bytes (botões + 4 eixos) em vez de 2, ou então os dois consoles ficam forçados em digital. Decidir depois de ver se o skate usa o analógico.
  - O PadCopy (`8006b824`) reinicia o controle se o tipo da tabela mudar (`800a6390`/`800a6370`). É a mesma armadilha do DualShock do THPS 1: devolver o tipo real antes da cópia.
- **Gate da partida:** `FrameInput 8003bc3c` chama `ReadPads` em `8003bd60`. A espera do lockstep vai ali, como o `800268a4` do THPS 1.
  - No modo 7 (HORSE, hipótese), quando é a vez do P2 (gp+0x3ca0 == 1), `FrameInput` troca os blocos de 0x16c bytes de P1 e P2 antes e depois do ReadPads. Isso é determinístico, desde que os dois consoles tenham a mesma tabela.
- **ReadPads dentro do CD:** `CdStreamStep 8005430c` também chama `ReadPads` (`800543dc`) e roda **dentro do frame** (`FrameLogic` → `8003c938`). Precisa do mesmo tratamento do `th_cdpads` do THPS 1: durante a sessão, essa leitura não pode sobrescrever a tabela com o controle local.

## Fluxo da partida
- `main 8003d2cc` → vídeos (`8003cf4c`) → tela de início (`8003d040`) → **front end `80082848`** (laço único).
- **`StartGame(fase, modo)` = `80083780`**, chamada em `800831ac` com gp+0x5bb4 (fase) e gp+0x5bb0 (modo). Esse é o ponto do handshake, como o StartLevel do THPS 1.
  - Grava o modo em `800d626c` (gp+0x3a80) e o número de jogadores em `800d6274` (gp+0x3a88). Os modos 1..3 e 10 são de 1 jogador; os outros, de 2.
  - Depois chama `PlayLevel 8003d418`.
- `PlayLevel(fase)`:
  - grava a fase em gp+0x3a84 (`800d6270`; a tabela de fases fica em `800b8444`, 0x174 bytes por fase);
  - carrega (`LoadLevel 8003420c`) e roda `Match 8003cd84`;
  - **repete enquanto o código de saída (gp+0x3b34 = `800d6320`) for 7: é o RETRY.** O RETRY passa por `LevelReinit 8003b390` e volta à partida sem novo StartGame, como no THPS 1.
- `Match 8003cd84` faz `MatchInit` (seed constante, zera os relógios) e depois o laço `8003ce2c..8003cea0`:
  `FrameInput 8003bc3c` (ReadPads) → `FrameLogic 8003c414` → `8004feb0` → `FrameRender 8003ca28` (FrameTimeStep + ScreenDispatch) → `FramePacing 8003cb64`. O laço sai quando gp+0x3b34 ≠ 0.
  - Os skaters ficam em `800d64ec[0..1]`.
  - É o mesmo laço do THPS 1, então a sessão começa em `8003cd84` e o tempo virtual liga ali.
- **Saída da partida:** gp+0x3b34 é gravado pelos painéis dentro da partida (`InGamePanels 800305d8`: pausa, fim de partida, Retry / Level Select / End Run) e por `FrameLogic` (`8003ca10`).
  - Falta achar o equivalente do `80026668` do THPS 1 (tempo esgotado → painel de GAME OVER), onde o lockstep termina.
  - Os painéis leem o controle dentro do frame. Os menus pós-partida têm que ficar em lockstep ou espelhados, como no THPS 1.

## Viewport única
`ScreenDispatch 8003a700` é o mesmo esquema do THPS 1:
- O modo gp+0x3ba0 (`800d638c`) vai de 0 a 4, numa tabela de saltos em `800b21a4`.
- O botão no byte +0x25d da estrutura do P1 troca de modo.
- Em 2P (gp+0x3a88 == 2), o modo 0 vira 1, menos nos modos de jogo 7 e 10, que ficam em tela única.
- Cada caso desenha os divisores (`8003a6c0`) e as viewports (`DrawViewport 80039f68(desc, idx)`). O modo 0 é `80039f68(800ba64c, 0)`.

**Patch proposto (hipótese, igual ao do THPS 1):**
- `8003a904` (`lw v1, gp+0x3ba0`) → `addu v1, zero, zero`: sempre tela cheia.
- No guest, `8003a994` (delay slot do caso 0, `addu a1,zero,zero`) → `addiu a1, zero, 1`: câmera do P2.
- Ligar só durante a sessão. No THPS 1, o patch da câmera do P2 numa partida de 1 jogador travava.

## Memória para o driver
- O crt0 zera o `.bss` em `800d8674..800e2674` (`800a2910..800a292c`). Esse trecho fica **dentro da imagem do EXE**, e é todo zero no arquivo, como no THPS 1.
- O heap do jogo (`HeapInit 8006c8d8`) usa `*800e2674` = `800e2678` até `801fe000`. A folga por fase não foi medida, mas no THPS 1 era quase nenhuma: não tirar memória do heap.
- **Região: o buffer da fonte de debug, `800dd1e8..800e15e8` (17 408 bytes, igual ao THPS 1).**
  - É o pool do `FntOpen` (`800a1f50`).
  - A única chamada fica em `DebugLoadScreen 80039090`, chamada só de `8003420c`/`80062e84` quando `debugFlag` `800d6278` ≠ 0. Esse flag é zero no EXE e nenhum código grava nele.
  - Mesmo método do THPS 1: EXE do mesmo tamanho, e o fim do zero do `.bss` no crt0 (`800a291c`) vira `800dd1e8`.
  - O `800a1388` só compara um ponteiro com `800dd1e8` (é o fim do array anterior) e não escreve no pool.
  - Canário: ver "Análise dinâmica" (intacto nos menus, no carregamento e na partida).
- **Código morto a mais:** `DebugLoadScreen 80039090..800392a8` (536 bytes), se os dois `jal` forem desviados.
  - No THPS 1 o driver ocupou o pool inteiro, mais 768 bytes de código morto. O THPS 2 vai precisar de espaço a mais para os eixos e para os menus novos.

## Análise dinâmica (18/12/2026)
**Montagem** (cópia da do THPS-NET, adaptada):
- Perfis `emulator/A` e `emulator/B` (`tools/prepare_emulator.py`). WebServer, GdbServer e servidor SIO1 desligados; o emulador não abre porta. Conferido com `Get-NetTCPConnection`: as portas 8880/8881/8890/8891 abertas na máquina são dos emuladores do DIABLO-NET.
- **Armadilhas do perfil:** o modelo `emu/instA` vem com `Debug.Debug = false` (os breakpoints do Lua não disparam) e com o controle 2 desligado (o menu 2 PLAYER não aceita). Os dois perfis agora estão com Debug ligado e os dois controles conectados.
- `tools/start_emulator.ps1 [-Inst A|B]` / `tools/stop_emulator.ps1`, `tools/emu.py` (IPC por arquivo), `emulator/probe.lua` (novo, enxuto: `g` mostra os globais da partida), `tools/nav.py` (sequência de botões + captura).
- Estados salvos em `emulator/states/`: `match2p_raw` (Trick Attack, Hangar, Hawk × Burnquist, com 1:48 restando), `graffiti2p` (School II, 2 min), `horse2p` (Hangar, início do 1º turno).

**Front end e fluxo (visto nas capturas):**
- Menu principal circular: CAREER MODE, SINGLE SESSION, FREE SKATE, 2 PLAYER, CREATE SKATER, PARK EDITOR, OPTIONS.
- 2 PLAYER GAMES → skater do P1 (controle 1) → CONTINUE → skater do P2 (controle 2) → CONTINUE → **HANDICAP** (um ajuste por jogador; novo no THPS 2) → LEVEL SELECT → carregamento com regras → "PRESS X TO PLAY" (a barreira de cada console, igual ao THPS 1).
- **Valores do modo** (`800d839c` no front end → `StartGame` → `800d626c`): Free Skate **4**, Trick Attack **5**, HORSE **7**, Graffiti **8**, Tag **9**. Os modos 1..3 e 10 são de 1 jogador.
- **Painéis dentro do laço da partida** (pausa gp `800d5620` = 1, `FrameInput` continua rodando): SELECT TIME (Graffiti: 1/2/5/10 minutos), ENTER HORSE WORD e PLAYER n SET SCORE (HORSE). Como o lockstep começa em `8003cd84`, essas escolhas já entram sincronizadas e **não precisam ir no handshake** (no THPS 1, a palavra do HORSE ia no 'G').
- Pausa: CONTINUE / RETRY / SOUND LEVELS / END RUN. END RUN → GAME OVER (placar, DRAW) → RETRY / LEVEL SELECT / WATCH REPLAY / QUIT → ARE YOU SURE.
- Códigos de saída (`800d6320`): 7 = RETRY (`8003161c`, menu pós-partida); 8 = QUIT e LEVEL SELECT (`80033900`). O `PlayLevel` repete a partida enquanto for 7.
- **Memória dos menus:** na segunda passagem, o cursor do P2 já estava em Bob Burnquist (a escolha anterior). É o mesmo caso do `800A7068` do THPS 1: o host precisa mandar essa memória ao parear (mensagem 'M'). O endereço ainda não foi achado.
- HORSE usa **um skater só** (`800d64ec[1]` = 0), que alterna entre os jogadores; o turno fica em `800d648c` (gravado em `80033224`).

**Controles:** buffer cru da porta 1 em `800c0bd4` = `00 41 ff ff` (confirmado). Gancho de teste: `GATE 8003bd60` marca o frame da partida e `HOOK 8006ba24` (depois do `PadToTable`) grava o pad do script na tabela `800c0c18`/`800c0c38`. Funciona: as duas execuções sem atraso dão a RAM idêntica.
- O `ReadPads` do passo do CD (`800543dc`) rodou **17 209 vezes** num carregamento do front end e **124 620** no carregamento de uma fase, e nenhuma vez durante a partida. Os menus em link vão precisar do mesmo `th_cdpads` do THPS 1.

**Determinismo** (`tools/determinism.py`, `tools/det2.py`, `tools/dtlib.py`). O log por frame guarda RNG, RNG2, os dois skaters (0x1de0 bytes cada, pelos ponteiros) e `800d5000..800d8fff`:
- Mesmo timing, duas vezes: RAM inteira idêntica byte a byte.
- Atrasos de até 6 vblanks **sem** tempo virtual: 724 campos dos skaters divergem a partir do frame 21.
- **Com tempo virtual** (`8004e7c8` = nop, `vbB += 2` por frame):
  - Trick Attack, 900 frames: RNG idêntico.
  - **Trick Attack, 3600 frames:** o resto da partida, o GAME OVER, o menu pós-partida (o script escolheu RETRY, código 7) e a partida nova. RNG idêntico; nos skaters só diferem `+0x1938`/`+0x193c`.
  - Graffiti, 1800 frames: 0 campos diferentes fora os locais.
  - **HORSE, 1800 frames**, com várias trocas de turno e de controles: RNG idêntico, 0 campos de skater.
- Campos que diferem, todos **locais** (filtrados em `dtlib.IGNORE`):
  - skater `+0x1938`/`+0x193c`: handles de voz. Quem lê esses campos são só tocar/parar som (`800526b4`, `8005311c`);
  - som: `800d71a4..71c8`;
  - música XA: `800d6198..61a4`, gerenciada em `80038e14` no fim do `FrameRender`. A troca de faixa é sequencial (tabela `800ba4f4`) e não chama o `Rnd`;
  - contadores do callback de VSync: `800d56d8`/`800d56dc`, lidos só no `LoadLevel`;
  - `800d784c`: contador de ociosidade do `ReadPads`. Soma em toda chamada, inclusive as do CD, e só o próprio `ReadPads` lê.

**Viewport única** (`tools/viewport_test.py 900 6 2`; patches `8003a904=00001821` e, no guest, `8003a994=24050001`):
- P1-só × P2-só (o caso real), inclusive com atrasos: RNG idêntico. Nos skaters só diferem `+0x0` (flag 0x8000 do skater não desenhado) e `+0xf0`. Os outros campos são de render (`800d636c`, `800d7134`, `800d7ca0`, `800d8628..8668`; o motor de render fica em `80092c4c`/`80093358`).
- **Tela cheia × split:** a **física do P2 muda** a partir do frame 265, igual nos dois modos de tela cheia. A causa provável é o módulo de câmera (`800782ac`, chamado por ponteiro), que usa parâmetros gravados por modo de tela em `800d7c24..2c` pelo `ScreenDispatch`.
  - Para o netcode basta que os dois consoles usem o mesmo modo (0), e vão usar.
  - Não dá para misturar um console em split com outro em tela cheia.

**RNG2 e competição:**
- `8007cad4`/`8007effc`/`8007caa0`/`800795ec` (o ressemeio pelo relógio): **0 chamadas** nos carregamentos e nas partidas de Trick Attack, Graffiti e HORSE.
- `Rnd2`: 0 chamadas nas partidas, e **4 por carregamento de fase**, todas em `8002236c`. A função é `80022200`, chamada pelo `LoadLevel` em `80034868`; ela sorteia `Rnd2(10)` sobre listas por skater (tabela `800b6834`, 0x154 por skater).
  - Como o estado do `Rnd2` vem do boot e dos menus de cada console, o resultado pode diferir entre eles.
  - **Medida:** o driver chama `SeedRandom2` com um valor do host antes do `LoadLevel` (no gancho do `StartGame`).
  - O que esse sorteio muda (render ou jogo) não foi medido.

**Memória:**
- O pool `800dd1e8..800e15e8` foi preenchido com canário dentro de uma partida e ficou intacto (`bad=0`) por todo este caminho: END RUN → QUIT → front end → menus 2P → carregamento da School II → início da partida de Graffiti. Depois disso o canário não foi mais conferido (os testes seguintes partiram de estados salvos sem ele).
- Não cobertos: o boot e os vídeos (o canário não dá para pôr antes), o WATCH REPLAY, o salvamento de replay no cartão e o Create-a-Skater.

**Desempenho:** em split, ~20 fps (3 vblanks por frame; 62 frames em 3 s).

## Driver (19/12/2026)
`patch/thps2_link.c`, porte do `thps_link.c` do THPS 1. Build: `python -I patch/build_patch.py analysis/extracted/SLUS_010.66 build/thps2_net.exe` (Psy-Q `ccpsx -O2 -G0` + `psylink`, `patch/thps2.lnk`). O EXE sai do mesmo tamanho do original.

**Espaço:** pool de texto do `FntOpen` da libgpu, `800dd1e8..800e15e8` (17408 bytes, zero no EXE; o único usuário é a tela de debug atrás de uma flag que nunca liga). O crt0 zerava o `.bss` até `800e2674`: o patch em `800a291c` (`0x24632674` → `0x2463D1E8`) para a limpeza no início do driver. O build atual usa `800dd1e8..800e1258`, sobram ~900 bytes.

**Ganchos** (`jal` trocado, conferido contra o original pelo `build_patch.py`):

| Site | Original | Gancho | Papel |
|---|---|---|---|
| `8006ba1c` | `PadToTable 8006b6d8` | `th_padcopy` | cada leitura de controle: tick dos menus, frame da partida |
| `8003bd60` | `ReadPads 8006b978` | `th_gate` | portão do lockstep na partida |
| `800543dc` | `ReadPads` | `th_cdpads` | leitura durante o CD (não é tick) |
| `8006caa0` | `VSyncCallback 800a18c8` | `th_vsynccallback` | timer de retransmissão e beacons |
| `800831ac` | `StartGame 80083780` | `th_startgame` | handshake H/G e `SeedRandom2` |
| `8003d71c` | `Match 8003cd84` | `th_match` | sessão (RETRY = sessão nova) |
| `800832a8` | `ScreenRun 80023418` | `th_multirun` | submenu e tela de espera |

Durante a sessão: tempo virtual (`8004e7c8` = 0), uma viewport (`8003a904` = `addu v1,zero,zero`) e, no guest, a câmera no jogador 2 (`8003a994` = `li a1,1`). Tag de jogo **11** na presença (`netbridge.py`: `GAME_TAGS` 11 = `thps2`, também em `PACE_GAMES` e `ARQ_GAMES`).

**Front end, como ficou:**
- No menu principal, sem controle na porta 2, o `th_padcopy` mostra a porta 2 como um controle parado (tipo 0x41): o 2 PLAYER deixa de ficar apagado.
- O 2 PLAYER (estado 9) abre o próprio `multisel` modificado depois do `ScreenLoad` (os itens são criados dentro do `ScreenRun`):
  - título "2 PLAYER", item 0 = "LINK 2 PLAYERS" (valor 5) e item 1 = "LOCAL" (valor 8); as alocações dos itens 2..4 viram `addu v0,zero,zero` (sem item);
  - os textos são as entradas 299..301 da tabela `800c0184`, apontadas para strings do driver só durante o submenu;
  - o `MenuItemNew` do item 1 passa pelo `th_mkitem`, que zera o `+8` do objeto (apagado, o cursor pula) sem controle real na porta 2;
  - as palavras do módulo são conferidas antes; se não baterem, roda a tela original.
- LOCAL: o `multisel` normal, como no jogo. TRIANGLE: volta ao menu principal.
- LINK 2 PLAYERS: o mesmo módulo vira a tela "LINK 2 PLAYERS / WAITING FOR PLAYER" (um item). O pareamento é o do THPS 1 (L, M, Z, Y). Pareado, o driver pulsa X na tabela de controle (segurar não serve: um X já apertado quando a tela abre não conta) e o 2 PLAYER GAMES abre em lockstep nos dois. TRIANGLE volta ao submenu.
- Menus em lockstep: como no THPS 1 (LDELAY 6, época, CALM com o `CDSTATE` `800d71dc`). Porta 1 = controle do host, porta 2 = do guest. Voltar ao menu principal encerra o modo link.
- **Toque curto:** enquanto um console espera o tick do outro, o jogo não lê o controle. O driver guarda os botões apertados no buffer do BIOS (`800c0bd4`, atualizado a cada vblank) e soma no próximo tick ou frame. Sem isso, um toque de 150 ms podia sumir inteiro.

**Handshake e partida:** guest manda H, host responde G com fase, modo e a memória dos menus (skaters `800bc1e8`/`800c295c`, handicaps `800bbcac`, fase `800d83a0`, modo `800d839c`). Os dois ressemeiam o Rnd2 (`SeedRandom2(0x9f6ad)`) antes do `StartGame`. O painel SELECT TIME, o GAME OVER e o RETRY/LEVEL SELECT/WATCH REPLAY/QUIT rodam dentro do laço da partida, então passam pelo portão. Queda do outro console: `matchExit` (`800d6320`) = 8, a partida sai como QUIT e o console segue local.

**Checksum (`state_sum`):** RNG + os dois skaters, sem ponteiros e sem os campos que diferem por console, achados com o build de depuração (`-D DEBUG_DESYNC`: soma a cada frame, 32 somas parciais por frame em `th_dbg`, e os dois consoles param 6 frames depois da primeira diferença):
- `+0x0` (bit 15 = desenhado), `+0xe8`/`+0xec`/`+0xf0` (só preenchidos no skater que o console mostra: ponteiro num console e 0 no outro);
- `+0x1938`/`+0x193c` (vozes);
- **`+0x19d2`**: o `pad` de um SVECTOR copiado da pilha (`80018d58`), lixo que depende do que cada console desenhou. Antes de tirar, dessincronizava por volta do frame 300–500 com os skaters andando.

**Testes (dois PCSX-Redux, cabo emulado `tools/cable.py`, tudo em 127.0.0.1):**
- submenu: LOCAL apagado sem controle 2 e habilitado com ele; LOCAL abre o 2 PLAYER GAMES original com os 5 itens; TRIANGLE e X na tela de espera;
- pareamento com o guest primeiro e com o host primeiro; segundo pareamento depois de voltar ao menu principal;
- menus em lockstep até a fase (skaters, CONTINUE, handicap, seleção de fase), telas iguais nos dois;
- build de depuração: partida de 1 minuto com os dois andando e pulando, 1218 checksums (um por frame), sem diferença, GAME OVER igual nos dois; RETRY (sessão 3); GO BACK do SELECT TIME volta à seleção de fase em lockstep; segunda fase (School II, sessão 4);
- queda: com o emulador A fechado no meio da sessão, o B sai da partida (`end` = 4) e volta ao menu principal local;
- build final: partida de 1602 frames com 100 checksums sem diferença e RETRY.

**Perda no cabo emulado:** o PCSX-Redux apaga a fila de recepção do SIO1 quando há mais de 8 bytes na hora da interrupção agendada (`SIO1::scheduledCallback`), e os bytes chegam do socket em lotes. Hoje isso dá ~30–45% de quadros com CRC ruim no THPS 1 e no THPS 2 igualmente (o THPS 1 tinha ~12% nos logs antigos). A retransmissão cobre, mas os menus ficam mais lentos que num cabo real. Mudança feita por causa disso: as esperas do driver giram com interrupções ligadas (`spin`), em vez de um laço de `tx_kick`.

**Limitações da 1ª versão:**
- controle analógico: o input vai como digital (16 bits); o jogo vê tipo 0x41 durante o link;
- Create-a-Skater e parque customizado não vão no handshake: usar skaters pro e pistas do jogo;
- ~~vibração cruzada~~ e ~~desbloqueáveis~~: feitos na versão 2 (20/12);
- o roteiro de teste (`tools/flow.py`) depende de esperas: a tela do P2 ignora o controle por um tempo ao abrir.

**Imagem de disco (19/12/2026):**
- `cd_patched/Tony Hawk's Pro Skater 2.bin/.cue`, gerada com `python -I ../DUKE-NET/tools/inject_exe.py "disc/Tony Hawk's Pro Skater 2.cue" cd_patched SLUS_010.66 build/thps2_net.exe`.
- `SLUS_010.66` no LBA 24 (422 setores). O autoteste de EDC/ECC reproduziu todos os setores originais. Foram reescritos 14 setores, e a imagem difere da original só neles. O EXE extraído da imagem tem o mesmo SHA1 do build (`63acdc12…`).
- Teste: os dois emuladores bootaram pela imagem (BIOS → `SYSTEM.CNF`, sem `-exe`; `tools/relaunch.sh disc`), no cabo emulado. Pareamento e menus em lockstep funcionaram. Partida de 1552 frames com 98 checagens e nenhuma dessincronia, seguida de RETRY até a sessão 2, com os dois em SELECT TIME.
- Master server (20/12): pareamento testado antes por um matchserver local (`tools/cable.py --server 127.0.0.1:PORTA`). As duas pontes entraram na fila `thps2.r/hdlc/1`, e os dois emuladores chegaram à seleção de fase com telas iguais. O servidor não precisou de mudança.
- `sh tools/live.sh` deixa o emulador A (`cd_patched`) esperando em LINK 2 PLAYERS no `master.wallnet.com.br:51134`. O `tools/keep_link.py` o leva de volta a essa tela se o outro sair; o cursor do menu circular fica em `801c35e8`/`801c35f8`, e 0 é o 2 PLAYER. `sh tools/live.sh stop` desmonta tudo. Logs em `emulator/live_*.log` e `cable_nbA.log`.
- 20/12, 00:03: PS1 real na COM3 (`netbridge --serial COM3 --hdlc --server ...`, a 117647 baud e sem erro de CRC) pareado com o emulador A pelo master server. Os dois entraram nos menus linkados, com o emulador como host.
- No PS1 real: gravar a imagem nos dois consoles (ou usar ODE) e ligar com o cabo + netbridge (`--hdlc`, tag 11 `thps2`), como no THPS 1.

### Versão 2 (20/12/2026): sem travadas contra emulador, vibração e desbloqueáveis
- **Travadas PS1 × emulador:** o lado do emulador perdia 20–30% dos quadros com CRC ruim. A ponte repetia 140–150% deles, e o lockstep esperava (14 ticks/s, ~30 esperas/s). A causa é o PCSX-Redux, que apaga a fila do SIO1 com mais de 8 bytes; isso acontece quando ele recebe um lote de uma vez depois de um soluço. Ritmo por tempo não resolve.
  - **Driver:** depois de esvaziar a fila na interrupção, alterna o DTR (`sio_isr`). O PCSX-Redux manda cada escrita no CTRL para o cliente SIO1. No PS1 real ninguém lê o DTR (a ponte só repassa as linhas no `--raw`).
  - **`tools/sio1pb.py` (cópia do THPS 2, modo crédito):** manda no máximo 8 bytes por vez e só envia o próximo bloco depois de uma mudança do DTR. Sem resposta por 50 ms com o emulador rodando, manda mais um bloco. `--no-credit` volta ao ritmo antigo. O `cable.py` usa essa cópia.
  - Resultado emu × emu: **0% de CRC ruim, 24–25 ticks/s, 3–10 esperas curtas/s**. Sem LocalArq fica pior (4,9 ticks/s): ele continua ligado.
- **Vibração (`th_rumble`, no lugar de `80011460`, 9 chamadas):** igual ao THPS 1. Em link, a porta 1 recebe só a vibração do jogador local. Teste: em cada console, `Rumble` (`8006b43c`) foi chamado só na porta 0 e só com os eventos do próprio jogador (27/27).
- **Desbloqueáveis (`unlock()`):** ao parear (`lm_start`), guarda e liga:
  - `800d6344`: a flag do cheat de pistas, lida em `800258a0`/`8002597c`; libera as 11 pistas;
  - o byte "liberado" dos cheats 0–2 em `800bbd30` (McSqueeb, Spider-Man, Officer Dick; lido em `80026754`);
  - `800bc048 |= 0x1c` (bit 2 = Private Carrera, `80026ed8`; bits 3/4 = pistas 8/9).
  - `lf_end()` devolve os valores originais.
  - A seleção de skater copia o bloco salvo (`800ba788..800bc1e8`) ao entrar e o restaura no TRIANGLE, por isso os valores são gravados antes, ao parear.
  - Teste em link: os dois consoles mostram os skaters 0–12, 17, 18 e 19 e as pistas 0–10; partida na pista 9 sem divergência; depois do QUIT, os valores voltaram a 0 nos dois.
- O menu final (RETRY / LEVEL SELECT / WATCH REPLAY / QUIT) responde ao controle do P2, igual nos dois consoles, como no 2P local.
- EXE `77929410f7231aff167d1160afc2b8a78184f525` (anterior: `build/thps2_net_v1.exe`); `cd_patched` regravada com ele.

### Divergência PS1 × emulador (20/12/2026, causa achada)
- No PS1 real contra o emulador, pelo master server, a ligação ficou limpa: 0 CRC ruim, 21 ticks/s. A configuração foi FREE SKATE (modo 4) na Venice (pista 4), Spider-Man × Private Carrera, sem carregar nada do memory card.
  - A partida 1 terminou bem.
  - Na partida 2 (RETRY), a checagem falhou no frame 2848; no frame 2832 ainda batia. O driver abortou a partida nos dois consoles.
- A mesma configuração entre dois emuladores, com o build de depuração (checagem a cada frame, `-D DEBUG_DESYNC`, `th_dbg[4][33]`; `tools/flow_cfg.py`), passou 6839 frames sem divergência. A causa deve ser algo que difere entre PS1 e emulador: tempo do CD (troca de música?), memória não inicializada ou tempo de hardware.
- **Causa (09:53, capturada no PS1):** o RNG e os skaters estavam iguais, menos `+0x1934` do skater 2 (o jogador do PS1): 0x10 no PS1 e 4 no emulador.
  - `+0x1930`..`+0x193c` são handles de voz do som: `800526b4` (tocar) devolve o handle e `8005311c` (parar) o recebe. O valor depende de qual voz do SPU estava livre, e isso difere entre o hardware real e o emulador. Nenhuma lógica do jogo lê esses campos; os acessos a `800d1934` são de uma global da biblioteca.
  - **Correção:** `state_sum` agora ignora `+0x1930..+0x193c` (antes só `+0x1938`/`+0x193c`). Release sha1 `8fe6dd52…`, debug `18e12683…`; `cd_patched` e `cd_debug` foram refeitos. Testado entre emuladores: partida sem divergência e 0 CRC.
- **Captura para o PS1 (pronta):** `build/thps2_dbg.exe`, imagem `cd_debug/`.
  - Checa a soma a cada frame. Na primeira soma errada, os dois consoles congelam 3 frames depois e mandam o RNG e os dois objetos de skater: o host primeiro, o guest 45 s depois, porque se os dois mandam ao mesmo tempo um trava o outro.
  - As somas parciais (`th_dbg`) agora só entram com `-D DEBUG_SUMS`; sem elas o driver cabe.
  - `DEBUG=1 sh tools/live.sh` sobe o emulador A com `cd_debug` e o sio1pb gravando em `emulator/sbdump_A.txt` (`cable.py --sbdump`). Depois de congelar, espere cerca de 1 minuto e rode `python -I tools/desync_cap.py -i A [--save DIR]`: ele remonta os quadros do outro console e lista as palavras diferentes (as locais `+0`, `+e8..f0`, `+1938/193c` sempre aparecem).
  - Testado entre emuladores com um campo alterado à mão (+0x100 no skater 2): o campo apareceu nos dois lados.

### HORSE no guest (20/12/2026)
- Achado pela sessão do THPS3, que usa o mesmo código: o HORSE tem um skater só (índice 0), em tela cheia. O patch de câmera do guest (`CAM_SITE 8003a994` → `li a1,1`) apontava a viewport para o jogador 1, que não existe. Confirmado no THPS2: a tela do guest ficava preta atrás dos painéis, enquanto a do host mostrava o skater.
- **Correção:** `virtual_time()` só põe `CAM_ON` fora do modo 7 (`GAMEMODE 800d626c`). Testado entre emuladores: as duas telas mostram a mesma cena no turno do P2, sem divergência.
- Release sha1 `bb3081e6…`, debug `87afcff1…`; `cd_patched` e `cd_debug` foram refeitos.

## Plano
1. ~~Análise dinâmica~~: feita (ver acima). Pendências pequenas: achar a memória dos menus (cursor do P2), o efeito do sorteio de `80022200` e um teste do Tag/Free Skate.
2. ~~**Front end**~~ (feito, ver "Driver"; o texto abaixo é o registro da investigação): achar o menu principal e o de 2 jogadores (`80082848`, menus por ID de string; a tabela tem 478 entradas em `800c0184`, dump em `analysis/strings_table.txt`). Depois inserir o LINK 2 PLAYERS e os menus em lockstep.
   - **Desenho pedido pelo usuário (18/12/2026):** no menu principal, o item 2 PLAYER abre um submenu novo com dois itens:
     - **LINK 2 PLAYERS** (em cima): sempre habilitado. Entra no pareamento pelo serial e depois segue para o 2 PLAYER GAMES em lockstep.
     - **LOCAL** (embaixo): o 2P original em tela dividida. Só fica habilitado se houver um controle na porta 2; sem controle, aparece desabilitado (apagado) e não aceita a seleção.
   - **Como o front end funciona** (visto no emulador; estado salvo `emulator/states/mainmenu`):
     - O `FrontEnd` (`80082848`) é uma máquina de estados em `800d8394`, com tabela de saltos em `800b47c0` (20 estados).
     - Cada estado roda uma tela, e cada tela é um **módulo relocável** do `CD.WAD`: `<nome>.bin` + `<nome>.rel`. O ciclo é `ScreenLoad 800231a4`, `ScreenRun 80023418` (devolve um resultado) e `ScreenFree 80023320`.
     - Os nomes das telas ficam em `800d8298..`: mainmenu, carsel, playsel, levelsel, EquipSel, cresel, creedit, cresave, statedit, tricksel, park, **multisel** (o 2 PLAYER GAMES), handicap, options, credits.
     - Os módulos carregam em `801070ac`:
       - `mainmenu` = entrada 25 do HED (0x3850 bytes, offset `0x20b800` no WAD);
       - `multisel` = entrada 35 (0x2b44 bytes).
       - Extraídos em `analysis/wad/`. Dumps de RAM: `analysis/ram_mainmenu.exe` e `analysis/ram_multisel.exe`, desmontáveis com o `adis.py`.
   - **O jogo original já apaga o 2 PLAYER** sem o controle 2. Isso fica no módulo `mainmenu`, e o critério é o tipo do controle (padStruct `800c08fc`: `+0x14c` = tipo do P1 em `800c0a48`, `+0x2b8` = tipo do P2 em `800c0bb4`; o `ReadPads` grava esses campos a partir da tabela, em `8006bae8`):
     - a tabela de itens da roda (`801070ac+0x371c`, 12 bytes por item: ângulo, resultado, resultado) recebe resultado 39 se os dois tipos ≠ 0, e -1 (não aceita) se algum for 0 (`+0x798`);
     - o desenho (`+0xd94`) divide a CLUT 200..207 por 2 (item apagado) quando o cursor está no 2 PLAYER e falta um controle (`+0xf20`).
   - O resultado 39 vai para `80082a34` no EXE, que grava `800d83a4` = 1 (flag 2P) e o estado 9, e o estado 9 (`8008327c`) roda o `multisel`.
     - No `multisel`, os itens são objetos de classes do EXE: `MenuTitleNew 80084d18` com o texto 299, e 5 × `MenuItemNew 80083f2c(obj, valor, texto, lista)` com os textos 300..304 e os valores 5, 8, 7, 9, 4 (os modos).
     - O texto de cada item vem da tabela de strings `800c0184`.
   - **Implementação proposta:**
     1. **2 PLAYER sempre aceito:** no gancho da cópia dos controles, enquanto `800d8394` = 0 (menu principal), gravar o tipo do P2 (`800c0bb4`) como 0x41 se ele for 0, e guardar a presença real numa variável do driver. Assim não precisa mexer no módulo, que é recarregado do CD a cada vez.
     2. **Submenu:** reaproveitar o `multisel` numa primeira passada, depois do carregamento do módulo (gancho em `ScreenLoad`, só para o nome `multisel` com a flag do submenu ligada):
        - trocar o título e os 5 itens por 2: LINK 2 PLAYERS e LOCAL, com valores próprios (ex.: 100 e 101);
        - os textos novos ficam no pool do driver, apontados por duas entradas livres da tabela de strings.
     3. **Na volta do estado 9:**
        - LINK (100): pareamento e depois `multisel` normal, em lockstep;
        - LOCAL (101): `multisel` normal, como no jogo original;
        - LOCAL sem controle real na porta 2: a seleção é ignorada.
     4. **Falta ver:**
        - se a classe de item do EXE tem um estado "desabilitado" (cor apagada); se não tiver, apagar pela cor do texto;
        - o que o `multisel` grava ao escolher (se é o `800d839c` direto);
        - o tamanho do gancho no espaço do driver.
3. ~~**Driver**~~ (feito, ver "Driver") (`patch/thps2_link.c`): portar o `thps_link.c` com os endereços novos. A camada de enlace (HDLC, go-back-N) e as mensagens L/Z/Y/M/T/H/G/I/C/X/Q não mudam.
   - Usar outra tag de jogo na presença (não 8), para nunca parear com o THPS 1. Isso também exige uma entrada nova em `ARQ_GAMES`/`PACE_GAMES` do `NETBRIDGE/netbridge.py`.
4. ~~Imagem `cd_patched`~~: feita e testada nos emuladores. Falta o teste no PS1 real.

## Ferramentas
- `tools/extract_disc.py`: inventário e extração (cópia da do THPS-NET).
- `tools/sigmatch.py THPS1_EXE THPS2_EXE ADDR[:nome]... [--len N]`: transfere funções do THPS 1 para o THPS 2 por assinatura.
- `tools/xref.py EXE ADDR...`: acessos por lui+offset e por gp, mais jal/j, com o início da função.
- `tools/adis.py EXE INÍCIO FIM`: desmontagem anotada com `analysis/names.txt`.
- `tools/prepare_emulator.py`, `tools/start_emulator.ps1`, `tools/stop_emulator.ps1`, `tools/emu.py`, `emulator/probe.lua`: emulador isolado, controlado por arquivos.
- `tools/nav.py [-i A|B] [--shot F] BOTÃO[:porta][*n][@espera]...`: navega pelos menus e captura a tela.
- `tools/determinism.py FRAMES PERTURB [--vt=K] [--nobase2] [--tag T]`: base × base × atrasado a partir do estado em memória.
- `tools/det2.py ESTADO FRAMES PERTURB [K]`: base × atrasado com tempo virtual, filtrando os campos locais conhecidos.
- `tools/viewport_test.py FRAMES PERTURB [K]`: split × P1-só × P2-só.
- `patch/build_patch.py ORIG OUT [-D FREEZE_AT=N | -D DEBUG_DESYNC]`: compila o driver e gera o EXE.
- `tools/cable.py [opções do sio1pb]`: cabo emulado A↔B (sio1pb + 2 netbridge, só 127.0.0.1); emuladores com `-Sio1Port 6921/6922`.
- `tools/relaunch.sh [disc]`: reinicia A e B com `build/thps2_net.exe` (ou, com `disc`, pela imagem `cd_patched`) e leva os dois ao menu principal.
- `tools/flow.py [--from main|level|match] [--until menus|level|match|play]`: pareamento → menus → partida → jogo.
- `tools/linkstat.py`, `tools/drv.py`: contadores `th_stats` e estado do driver (offsets do mapa).
- Também servem, com o EXE do THPS 2: `Z:\Claude\DUKE-NET\tools\mipsdis.py`, `Z:\Claude\THPS-NET\tools\{scan_exe,callers}.py`.
