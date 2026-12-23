# THPS4-NET: link pelo serial para o Tony Hawk's Pro Skater 4 (SLUS-01485)

Feito em 20/12/2026, tomando o THPS3-NET como referência. **O THPS 4 de PS1 é o motor do THPS 3**: quase todas as funções batem 32/32 no `sigmatch` e os dados batem com votos unânimes no `datamap`. O driver do THPS3-NET foi portado só trocando endereços (`tools/port_driver.py`) e passa emu × emu em todos os modos, com 0 desync.

## Disco
- Origem: `Z:\Arcade\PS1 Roms\Tony Hawk's Pro Skater 4.bin` (só leitura; sem `.cue`, então `disc/` tem um `.cue` de 1 track MODE2/2352). Cópia em `disc/`.
- `SYSTEM.CNF`: `BOOT = cdrom:\SLUS_014.85;1`, `TCB=4`, `EVENT=10`, `STACK=801FFF00`.
- `SLUS_014.85`: 872448 bytes, sha1 `0668affb2a8ae6dbfd92d1c91601cb2fe5b7246f`. Carrega em `80010000` (+0xd4800), entrada `800a7030`, **gp = `800d51b4`**. `.bss` `800da278..800e4150`.
- Dados: `CD.HED`/`CD.WAD` (mesmo hash de nome; `analysis/CD.HED` extraído), `THPS4.JSP`, `PAD.DAT`, `COMPILED.XA`, vídeos.
- Módulos do front end em `analysis/wad/` (`python -I tools/wad.py multisel.bin ... --out analysis/wad`).

## Mapa THPS 3 → THPS 4
Funções (`sigmatch`, 32 palavras):

| Função | THPS 3 | THPS 4 |
|---|---|---|
| SeedRandom / Rnd | 8004f46c / 8004f490 | **80052680 / 800526a4** |
| SeedRandom2 / Rnd2 | 80076244 / 80076268 | **80079660 / 80079684** |
| VSyncCB | 8004f3b4 | **800525c8** |
| ReadPads / PadToTable / PadCopy | 8006d344 / 8006d0a4 / 8006d1f0 | **8007087c / 800705dc / 80070728** |
| StartGame / Match / PlayLevel | 8008477c / 8003d944 / 8003e010 | **80086e78 / 800406ac / 80040d78** |
| MatchReset / FrameInput | 8003bab0 / 8003c708 | **8003e5b4 / 8003f278** |
| ScreenDispatch | 8003b1c4 | **8003d978** |
| ScreenLoad / ScreenRun | 800238cc / 80023b40 | **80024d74 / 80024fe8** |
| MenuItemNew / MenuTitleNew / Alloc | 80084f2c / 80085d38 / 80039e88 | **80087608 / 80088408 / 8003c4d0** |
| Rumble / SkRumble | 8006ce08 / 80011558 | **80070340 / 800115d4** |
| VSync / VSyncCallback / IntrCallback | 800a57c0 / 800a37c4 / 800a3764 | **800a7fe4 / 800a5fe8 / 800a5f88** |
| SndPlay / SndStop | 800532f8 / 80053d60 | **80056510 / 80056f78** |
| desbloqueio de skaters / pelo cheat | 800276a4 / 80027788 | **80028648 / 8002872c** (cheat 3, sem o bit de SECRETS) |

Dados (`datamap`, unânimes): GAMEMODE `800d86f0`, LEVEL `800d86f4`, PLAYERS `800d86f8`, debugFlag `800d86fc`, MATCHEXIT `800d87a4`, PAUSE1/2 `800d7a08`/`800d87c0`, ALLLEVELS `800d87c8`, screenMode `800d8814`, HORSETURN `800d88f4`, SKOBJ1/2 `800d8954`/`8958`, VCOUNT `800d4620`, VBA/VBB `800d8d08`/`8d0c`, CDSTATE `800d8e1c`, RNG/RNG2 `800da32c`/`800da4c8`, FESTATE/FEMODE/FELEVEL/FE2P/FECUR `800d9f78`/`9f80`/`9f84`/`9f88`/`9fa4`, MODLIST `800d54bc`, STRTAB `800c2b38`, PAD1/PAD2 `800c3668`/`3688`, RAWPAD1 `800c3624`, PADMENU `800c18fc`, SKTAB `800b9c3c` (18 × 0x154, igual), SECRETS `800bfb68`, vpDesc0 `800be248`.
Pelos módulos (`modmap`, gp corrigido): MM_SK `800bfd04`, MM_HC `800bf84c`, MM_SK2 `800c5344` (P2 em +12 = `800c5350`, conferido no emulador). VIBOPT `800be384+0x15c0` = `800bf944` (lido no `SkRumble`).

**Skater (mudou):** tamanho **0x2160** (`new(0x2164)` em `8003e9f0`; cabeçalho do heap `0x21601` conferido no emulador). Índice do jogador `+0x187c` (era `+0x1894`). Vozes `+0x1ca8..+0x1cb4` (era `+0x1c78..+0x1c84`; `tools/fieldst.py`). SVECTOR da pilha `+0x1d44..+0x1d4b` (cópia em `80019d48`), lixo em `+0x1d4a`. `+0x0`, `+0xe8..+0xf0` iguais.

Seeds iguais (`0x12a6cc58` em `8003e68c`, `0x9f6ad` em `80071850`). RNG com os mesmos números do THPS 3.

## Ganchos e patches
| Gancho | Site | Original |
|---|---|---|
| `th_padcopy` | 80070920 | PadToTable 800705dc |
| `th_gate` | 8003f39c | ReadPads |
| `th_cdpads` | 80058238 | ReadPads |
| `th_vsynccallback` | 80071834 | VSyncCallback 800a5fe8 |
| `th_startgame` | 800868a4 | StartGame 80086e78 |
| `th_match` | 8004102c | Match 800406ac |
| `th_multirun` | 800869a0 | ScreenRun 80024fe8 (estado 9) |
| `th_rumble` | 800110cc 800164b0 80017c48 8001cee8 80023960 80047e70 80047f2c 80066978 80066d38 | SkRumble 800115d4 |

Palavras: crt0 `800a703c` `0x24634150` → `0x2463ECC4` (o clear do `.bss` para no pool); tempo virtual `80052620` `0xAF823B58` → nop; viewport única `8003db7c` `0x8F833660` → `addu v1,zero,zero`; câmera do guest `8003dc0c` `addu a1,zero,zero` → `li a1,1` (fora do HORSE).

**Pool do driver:** a fonte de debug da libgpu, **`800decc4..800e30c4`** (0x4400, o mesmo layout do THPS 3 deslocado 0x192c), zero no EXE. O driver ocupa até `800e2fb0`: **276 bytes livres**.

**`multisel`** (`CD.WAD` entrada 32): mesmos offsets do THPS 3 (título +0x3e4, itens +0x3f0..+0x4ac). Textos: STRTAB entradas **293..298** (eram 302..307). `JAL_ALLOC` `0x0C00F134`, `JAL_ITEM` `0x0C021D82`.

**netbridge:** tag **13 = `thps4`** em `GAME_TAGS`, `PACE_GAMES`, `ARQ_GAMES` (`Z:\Claude\NETBRIDGE\netbridge.py`, sem commit).

## Build
```
python -I tools/port_driver.py          # patch/thps4_link.c a partir do THPS3-NET/patch/thps3_link.c
python -I patch/build_patch.py analysis/extracted/SLUS_014.85 build/thps4_net.exe
python -I ../DUKE-NET/tools/inject_exe.py "disc/Tony Hawk's Pro Skater 4.cue" cd_patched SLUS_014.85 build/thps4_net.exe
```
`port_driver.py` falha se alguma troca não bater o número esperado de vezes; uma mudança no driver do THPS 3 entra aqui rodando de novo. Imagem: `cd_patched/` (22 setores, EDC/ECC conferidos).

## Teste emu × emu (20/12/2026)
Cabo emulado em **127.0.0.1, portas 79xx** (o THPS2/3-NET usa 69xx, e o setup live do THPS 3 estava rodando): `python -I tools/cable.py` e `sh tools/relaunch.sh [disc]`.

| Teste | Resultado |
|---|---|
| Pareamento, submenu TWO PLAYER → LINK 2 PLAYERS / LOCAL, WAITING FOR PLAYER | ok |
| Menus em lockstep (modos, skaters, handicap fe 19, LEVEL SELECT) | telas idênticas; todas as fases e os skaters secretos abertos; desbloqueios restaurados no fim |
| Trick Attack, College, 1 min | 2237 frames, 140 checagens, 0 desync, 0 CRC |
| HORSE (cada turno = sessão) | 16 sessões, 421 checagens, 0 desync; o guest vê o skater; "PLAYER 2 MATCH 75" igual |
| END RUN → LEVEL SELECT | os dois voltam juntos (lm=1); TRIANGLE até o menu principal: saem juntos (lm=0) |
| Graffiti, 1 min | 1959 frames, 0 desync |
| Tag, 1 min | 2108 frames, 0 desync |
| GAME OVER → CONTINUE → END RUN → RETRY | nova sessão, 2043 frames, 0 desync |
| Free Skate | 0 desync; pausa → END GAME → QUIT → ARE YOU SURE → os dois no menu principal |
| LOCAL | menu original sem link; partida local em tela dividida normal |
| Imagem `cd_patched` (boot pelos dois) | Trick Attack 1 min: 2196 frames, 138 checagens, 0 desync |

**Front end do THPS 4:** menu principal em lista (CAREER MODE, SINGLE SESSION, FREE SKATE, TWO PLAYER, CREATE SKATER, PARK EDITOR, OPTIONS), item escolhido em texto amarelo, 512 px de largura (`to_main.py` lê isso). Fim da partida: GAME OVER → CONTINUE → END RUN (RETRY / LEVEL SELECT / QUIT).

**Armadilhas das ferramentas:**
- Nos menus em lockstep, um toque de 150 ms às vezes anda duas linhas; com 40 ms anda uma (`flow.py` usa 40 ms nos modos). Fora do lockstep, 60 ms é curto demais; use 150 ms.
- Segurar UP no END RUN leva o cursor ao QUIT: o `flow.py --until play` termina no menu principal por isso.
- As ferramentas de determinismo do THPS 3 (`dtlib`, `det*`, `viewport_test`) não foram portadas; a checagem em link cobre o determinismo.

## PS1 real × emulador (20/12/2026)
`tools\live.ps1` (emulador A pelo `cd_patched` na fila `thps4`, ponte do PS1 na COM3, master server). Pareou às 18:58 (o emulador ficou host); uma partida de 19:00 a 19:07, terminada normalmente nos dois (end=1), **0 desync, 0 erros de CRC**; os dois voltaram ao menu principal.

## Falta
- Perda do peer no meio da partida não testada (código igual ao do THPS 2/3).
- Riscos herdados do THPS 3: `FeResumeCheck` (`80085504`) e o ressemeio da competição pelo relógio; não apareceram nos testes.
