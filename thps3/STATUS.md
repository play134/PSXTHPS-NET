# THPS3-NET: link pelo serial para o Tony Hawk's Pro Skater 3 (SLUS-01419)

Análise estática e dinâmica (PCSX-Redux) feitas em 20/12/2026, tomando o THPS2-NET como referência (o driver dele já roda entre emuladores e contra o PS1 real). Os resultados do emulador estão em "Análise dinâmica". O driver ainda não foi portado.

## Disco
- Origem: `Z:\Arcade\PS1 Roms\Tony Hawk's Pro Skater 3.7z` (só leitura). Extraído para `disc/` (1 track MODE2/2352, 706 MB).
- `SYSTEM.CNF`: `BOOT = cdrom:\SLUS_014.19;1`, `TCB=4`, `EVENT=10`, `STACK=801FFF00` (igual ao THPS 1 e 2).
- Executável único `SLUS_014.19`: 866304 bytes, sha1 `7df12afe64cb0cca0b9696914ad1a5571e03aa27`.
  - Carrega em `80010000`, tamanho 0xD3000 (até `800e3000`), entrada `800a480c`, **gp = `800d2cd0`**.
  - Psy-Q 4.x, as mesmas bibliotecas dos outros dois.
- Dados: `CD.HED`/`CD.WAD` (40 MB), `COMPILED.XA`, `THPS.WAV`, vídeos `.STR` (`X/` = vídeos dos skaters).
- Extração: `python -I tools/extract_disc.py "disc/Tony Hawk's Pro Skater 3.bin" analysis/extracted`.
- Módulos do front end: `python -I tools/wad.py multisel.bin mainmenu.bin ... --out analysis/wad`. O hash do `CD.HED` é o CRC próprio de `80054b44` (nome em minúsculas, rotação + `edb88320`), reimplementado no `wad.py`.

## Conclusão
**O THPS 3 de PS1 é o motor do THPS 2 com pouca mudança, e o driver do THPS2-NET porta quase direto.** Das 47 funções do THPS 2 procuradas, 38 batem 32/32 instruções no `sigmatch`. As que ficaram abaixo (PlayLevel, LoadLevel, Match, FrameLogic, DrawViewport, FrontEnd e as da competição) foram conferidas lendo o código e os chamadores. O `InGamePanels` (13/32) ainda não foi localizado com certeza, mas o driver não o chama. Os endereços de dados do driver foram traduzidos pelo `datamap.py` com votos unânimes, menos quatro que o THPS 2 acessa por base + índice (ver "Dados"). Todos os locais de gancho existem, com o `jal` original esperado.

Igual ao THPS 2:
- RNG (mesmo algoritmo e seeds `0x12a6cc58` / `0x9f6ad`), callback de VSync (`vbA`/`vbB`), passo da física por `vbB`, ritmo de 2 vblanks;
- libpad, `ReadPads` (os 9 chamadores batem um a um), tabela de controles, armadilha do tipo no PadCopy;
- laço da partida (`Match` → FrameInput/Logic/Render/Pacing), RETRY pelo código de saída 7, QUIT/LEVEL SELECT = 8;
- `ScreenDispatch` (split com modo 0..4, exceção dos modos 7 e 10);
- front end por módulos do `CD.WAD` (mesma lista de telas). O `multisel` é o mesmo, com os mesmos valores de modo 5/8/7/9/4 (Trick Attack, Graffiti, Horse, Tag, Free Skate);
- **pool da fonte de debug livre:** `800dd398..800e1798`, 17 408 bytes, zero no EXE, usado só pela libgpu, atrás do `debugFlag` (`800d6368`), em que nenhum código grava.

O que muda e exige trabalho novo:
1. **O objeto skater cresceu 0x348 bytes: 0x2128** (era 0x1de0; medido no cabeçalho do heap). Campos locais do checksum: `+0x0`, `+0xe8..0xf0` (iguais), vozes `+0x1c78..0x1c84` (eram `+0x1930..0x193c`) e o lixo de SVECTOR em `+0x1d1a` (era `+0x19d2`; cópia em `80019104`). Índice do jogador em `+0x1894` (era `+0x1568`).
2. **Desbloqueáveis do THPS 3** (skaters secretos e pistas próprios): os endereços do `unlock()` do THPS 2 (`CHEATS`, `SECRETS`, `ALLLEVELS`) não servem como estão. O `ALLLEVELS` (`800d6434`) e o `SECRETS` (`800bcca8`) foram achados pelo código, mas o significado dos bits precisa ser conferido.
3. **Memória dos menus e opção de vibração:** achadas pelo código dos módulos (`tools/modmap.py`) e da vibração: `MM_SK` `800bcdf0`, `MM_HC` `800bc98c`, `VIBOPT` `800bca84`. O `MM_SK2` deve ser `800c2e48` (base `800c2958` → `800c2e44`, +4), ainda não conferido com skaters diferentes.
4. Tag de presença nova: **12 = `thps3`** no `NETBRIDGE/netbridge.py` (`GAME_TAGS`, `PACE_GAMES`, `ARQ_GAMES`), para nunca parear com o THPS 1 ou 2.

As limitações da 1ª versão são as mesmas do THPS 2: input digital (o jogo vê tipo 0x41 durante o link); Create-a-Skater e parque customizado fora do handshake.

## Mapa THPS 2 → THPS 3 (funções)
`tools/sigmatch.py` (forma das instruções, 32 palavras):

| Função | THPS 2 | THPS 3 | Nota |
|---|---|---|---|
| SeedRandom / Rnd | 8004e828 / 8004e84c | **8004f46c / 8004f490** | 32/32 |
| SeedRandom2 / Rnd2 | 80074cf0 / 80074d14 | **80076244 / 80076268** | 32/32 |
| VSyncCB do jogo | 8004e770 | **8004f3b4** | 32/32 |
| FrameTimeStep | 8003ad58 | **8003b824** | 32/32 |
| FramePacing | 8003cb64 | **8003d724** | 32/32 |
| ReadPads / PadToTable / PadCopy | 8006b978 / 8006b6d8 / 8006b824 | **8006d344 / 8006d0a4 / 8006d1f0** | 32/32 |
| libpad / instalação | 800a2b70 / 800a2d64 | **800a4a6c / 800a4c60** | 32/32 |
| StartGame | 80083780 | **8008477c** | 32/32 |
| PlayLevel | 8003d418 | **8003e010** | 28/32 |
| LoadLevel | 8003420c | **80034f38** | 25/32 |
| LevelReinit | 8003b390 | **8003be5c** | 32/32 |
| Match | 8003cd84 | **8003d944** | 31/32 |
| MatchInit / MatchReset | 8003bafc / 8003afe4 | **8003c5c8 / 8003bab0** | 32/32 |
| FrameInput | 8003bc3c | **8003c708** | 32/32 |
| FrameLogic | 8003c414 | **8003cf80** | 16/32; é o chamado pelo laço da `Match` (`8003d9f4`) |
| FrameRender | 8003ca28 | **8003d5e8** | 32/32 |
| ScreenDispatch / DrawViewport | 8003a700 / 80039f68 | **8003b1c4 / 8003aa2c** | 32/32 / 31/32 |
| FrontEnd | 80082848 | **80083840** | 21/32 + leitura |
| ScreenLoad / ScreenRun / ScreenFree | 800231a4 / 80023418 / 80023320 | **800238cc / 80023b40 / 80023a48** | 32/32 |
| MenuItemNew / MenuTitleNew | 80083f2c / 80084d18 | **80084f2c / 80085d38** | 32/32 |
| Alloc (itens de menu) | 800392b0 | **80039e88** | 32/32 |
| VSync / VSyncCallback / IntrCallback | 800a38c4 / 800a18c8 / 800a1868 | **800a57c0 / 800a37c4 / 800a3764** | 32/32 |
| CdStreamStep | 8005430c | **80054f50** | 32/32 |
| Rumble / vibração do skater | 8006b43c / 80011460 | **8006ce08 / 80011558** | 32/32 |
| FntOpen / DebugLoadScreen | 800a1f50 / 80039090 | **800a3e4c / 80039c68** | 32/32 |
| Competição: Init / Judge | 8007cad4 / 8007effc | **8007e524 / 800808ec** | 22/32 / 32/32 |
| sorteio Rnd2 no carregamento | 80022200 | **80022854** | 32/32 |
| tocar / parar som | 800526b4 / 8005311c | **800532f8 / 80053d60** | 32/32 |

Todos os nomes estão em `analysis/names.txt` (o `adis.py` usa).

## Dados (THPS 2 → THPS 3)
`tools/datamap.py`: cada acesso do THPS 2 é procurado no THPS 3 por uma janela de 13 instruções. A tabela dá o endereço que o THPS 3 usa ali e quantos sites concordam.

| Nome no driver | THPS 2 | THPS 3 | Votos |
|---|---|---|---|
| VCOUNT (libetc) | 800d1c60 | **800d2144** | 8/8 |
| VBA / VBB | 800d70c8 / 800d70cc | **800d730c / 800d7310** | 27 / 31 |
| PAUSE1 / PAUSE2 | 800d5620 / 800d633c | **800d56a8 / 800d642c** | 13 / 18 |
| PLAYERS | 800d6274 | **800d6364** | 61 |
| MATCHEXIT | 800d6320 | **800d6410** | 18 |
| RNG / RNG2 | 800d8734 / 800d88d0 | **800d88e0 / 800d8a7c** | código lido |
| SKOBJ1 / SKOBJ2 | 800d64ec / 800d64f0 | **800d65d0 / 800d65d4** | 72 / 2 |
| PAD1 / PAD2 (tabela) | 800c0c18 / 800c0c38 | **800c1194 / 800c11b4** | 3 (+0x20) |
| RAWPAD1 / RAWPAD2 | 800c0bd4 / 800c0bf6 | **800c1150 / 800c1172** | 2 (+0x22) |
| padStruct P1 / P2 | 800c08fc / 800c0a68 | **800c0e78 / 800c0fe4** | 57 / 3 |
| CDSTATE | 800d71dc | **800d7420** | 17 |
| FESTATE / FEMODE / FELEVEL / FECUR | 800d8394 / 839c / 83a0 / 83c0 | **800d8560 / 8568 / 856c / 858c** | 18 / 10 / 6 / 2 |
| fe2P | 800d83a4 | **800d8570** | 7 |
| MODLIST | 800d2ad4 | **800d2fec** | 7 |
| STRTAB | 800c0184 (478) | **800c067c** (511 entradas) | lido |
| GAMEMODE / levelIndex | 800d626c / 800d6270 | **800d635c / 800d6360** | 90 / 55 |
| HORSETURN | 800d648c | **800d6570** | 16 |
| screenMode | 800d638c | **800d647c** | 21 |
| debugFlag | 800d6278 | **800d6368** | 6 |
| PADMENU | 800bef74 | **800bf454** | 21 |
| MM_SK | 800bc1e8 | **800bcdf0** | 2 |
| SECRETS / ALLLEVELS | 800bc048 / 800d6344 | **800bcca8 / 800d6434** | 2 / 2 (bits a conferir) |
| MM_HC | 800bbcac | **800bc98c** | módulo `handicap` |
| VIBOPT | 800bbd9c | **800bca84** | `SkRumble` (bloco `800bb70c` + 0x1378) |
| MM_SK2 | 800c295c | **800c2e48** (provável) | base `800c2e44`, 15 votos |
| CHEATS | 800bbd30 | **a achar** (v2) | tabela de cheats em `8008223c` |
| skater: vozes | +0x1930..0x193c | **+0x1c78..0x1c84** | gravação do `SndPlay` |
| skater: tamanho | 0x1de0 | **0x2128** | cabeçalho do heap `0x21281` |
| skater: índice do jogador | +0x1568 | **+0x1894** | `SkRumble` |
| skater: SVECTOR da pilha | +0x19cc..0x19d3 | **+0x1d14..0x1d1b** | `80019104` |

## Ganchos e patches do driver no THPS 3
Todos conferidos: o word no site é o `jal` para o alvo original esperado.

| Site THPS 2 | Site THPS 3 | Original (THPS 3) | Gancho |
|---|---|---|---|
| 8006ba1c | **8006d3e8** | PadToTable 8006d0a4 | `th_padcopy` |
| 8003bd60 | **8003c82c** | ReadPads 8006d344 | `th_gate` |
| 800543dc | **80055020** | ReadPads | `th_cdpads` |
| 8006caa0 | **8006e3e4** | VSyncCallback 800a37c4 | `th_vsynccallback` |
| 800831ac | **800841a4** | StartGame 8008477c (a0 = gp+0x589c fase, a1 = gp+0x5898 modo) | `th_startgame` |
| 8003d71c | **8003e314** | Match 8003d944 | `th_match` |
| 800832a8 | **800842a0** | ScreenRun 80023b40 (estado 9, multisel) | `th_multirun` |
| 9 sites | **8001109c 80015ac8 80017178 8001c280 80022184 80044f30 80044fec 8006358c 8006394c** | SkRumble 80011558 | `th_rumble` |

Patches de palavra:
- crt0: `800a4818` `0x24632824` → **`0x2463D398`** (o zero do `.bss` para no começo do pool; o driver limpa o resto).
- Tempo virtual: `8004f40c` `sw v0,0x4640(gp)` (**`0xAF824640`**) → nop.
- Viewport única: `8003b3c8` `lw v1,0x37ac(gp)` (**`0x8F8337AC`**) → `addu v1,zero,zero`.
- Câmera do guest: `8003b458` `addu a1,zero,zero` (**`0x00002821`**) → `li a1,1` (`a0` = `800bb5d0`, a descrição do modo 0).

**Módulo `multisel`** (`CD.WAD` entrada 32, 0x2b7c bytes): a mesma sequência do THPS 2, deslocada **+0x7c**:
- título: `MenuTitleNew` em +0x3e4, texto 302 ("two player games");
- itens: alocação/`MenuItemNew` em +0x3f0/+0x40c (Trick attack, 5), +0x418/+0x434 (Graffiti, 8), +0x440 (Horse, 7), +0x468 (Tag, 9), +0x490 (Free Skate, 4);
- os textos são as entradas 303..307 da `STRTAB`;
- `JAL_ALLOC` = `0x0C00E7A2`, `JAL_ITEM` = `0x0C0213CB`.

**Memória:** o driver do THPS 2 ocupa `800dd1e8..800e1258` (16 496 bytes) de um pool igual. Então cabe aqui, com os mesmos ~900 bytes de folga. Reserva: `DebugLoadScreen 80039c68..80039e80` (536 bytes, código morto se os dois `jal` em `80034fb4`/`800644d8` forem desviados).

## Análise dinâmica (20/12/2026)
**Montagem** (cópia da do THPS2-NET, com os endereços novos):
- Perfis `emulator/A` e `emulator/B` (`tools/prepare_emulator.py`, modelo = perfil A do THPS2-NET: Debug ligado, os dois controles conectados). WebServer, GdbServer e SIO1 desligados.
- `tools/start_emulator.ps1 [-Inst A|B]`, `tools/stop_emulator.ps1`, `tools/emu.py`, `tools/nav.py`, `emulator/probe.lua` (GATE `8003c82c`, HOOK `8006d3f0` depois do `PadToTable`).
- `tools/dtlib.py`/`det2.py [-i A|B]`/`viewport_test.py [-i A|B]` com os campos locais traduzidos; `tools/det_par.py` divide a execução base e a atrasada entre os dois emuladores; `tools/det_check.py` confere que um teste não está vazio.
- Estados em `emulator/states/`: `mainmenu`, `multisel`, `levelsel`, `match2p` (Trick Attack, Foundry, Hawk × Hawk, 2 min, 1:54), `graffiti2p` (Los Angeles, 1 min), `horse2p` (Foundry, depois de PLAYER 1 SET SCORE), `tag2p` (Foundry, 1 min), `free2p` (Foundry).
- **Armadilhas:**
  - o primeiro toque depois de carregar um estado pode contar em dobro, então confira o cursor antes do CROSS;
  - os patches do `probe` (`patch ...`) continuam valendo e são reaplicados a cada carga de estado, até um `patch` vazio, e o código não volta sozinho: depois do `viewport_test`, restaure `8004f40c`/`8003b3c8`/`8003b458`;
  - nunca mande comandos a uma instância que está rodando um teste: um `emu.py raw patch` sem `-i B` caiu no A no meio de um teste e o derrubou.

**Front end (visto no emulador):**
- O menu principal agora é uma **lista vertical**: CAREER MODE, SINGLE SESSION, FREE SKATE, TWO PLAYER, CREATE SKATER, PARK EDITOR, OPTIONS. No THPS 2 era uma roda; isso muda o `keep_link.py` e o teste "2 PLAYER apagado sem controle 2", que é do módulo `mainmenu`.
- TWO PLAYER → estado 9 (`multisel`, "TWO PLAYER GAMES": Trick Attack, Graffiti, Horse, Tag, Free Skate) → estado 2 (skater do P1 e depois do P2, controle 2) → estado 0x13 (HANDICAP, um por controle) → LEVEL SELECT (Foundry, Los Angeles, Rio, Suburbia, Airport, Skater Island, Canada, Tokyo, Custom Park) → regras → "PRESS X TO PLAY".
- `feMode` (`800d8568`) = 5/8/7/9/4, como no THPS 2. CREATE SKATER = estado 0x0b.
- **SELECT TIME** aparece também no Trick Attack e no Tag, dentro do laço da partida (pausa = 1), então entra sincronizado pelo portão.
- HORSE: ENTER HORSE WORD → PLAYER 1 SET SCORE, um skater só (`sk1` = 0), em tela cheia.
- Pausa: CONTINUE / RETRY / SOUND LEVELS / END RUN. END RUN → GAME OVER → RETRY / LEVEL SELECT / WATCH REPLAY / QUIT → ARE YOU SURE. QUIT → saída 8 e menu principal. Igual ao THPS 2.
- No WATCH REPLAY os ponteiros dos skaters mudam (`sk0` = `801ed420`): o replay cria objetos novos.

**Skater:** os dois objetos ficam a 0x2130 um do outro, e o cabeçalho do bloco do heap é `0x21281` = `0x2128 << 4 | 1`: **SKSIZE = 0x2128**.

**Determinismo** (tempo virtual: `8004f40c` = nop e `vbB += 2` por frame; atrasos de 1..6 vblanks em ~1/3 dos frames; filtro `dtlib.IGNORE`):

| Estado | Frames | Diferenças (RNG / skaters) |
|---|---|---|
| `match2p` (Trick Attack) | 600 | 0 / 0 |
| `match2p`, partida inteira + GAME OVER + menus pós-partida (`det_par.py`, base no A e atrasado no B) | 3700 | 0 / 0 |
| `horse2p` | 1900 | 0 / 0 |
| `graffiti2p` (passa pelo GAME OVER e, pelo script, por um RETRY) | 1900 | 0 / 0 |
| `tag2p` | 1900 | 0 / 0 |
| `free2p` | 1900 | 0 / 0 |

Na partida inteira, os dois emuladores saíram da partida pelo mesmo caminho e terminaram no mesmo estado. Só diferiram `800d57b4`/`800d57b8` no frame 3619: são cópias dos contadores do callback de VSync gravadas no fim do `LoadLevel` (`800354b8`), locais, e agora estão no `dtlib.IGNORE`.

Conferido que o teste não está vazio (`det_check.py`, 300 frames): o RNG passa por 43 valores, 320 palavras do skater 0 mudam, e sem filtro só diferem relógios, som e CD (`800d57b0`, `800d730c`, `800d6284`, `800d6564`, `800d73f8`, `800d6280`, `800d7404`, `800d73fc`), todos já na lista de locais.

**Viewport única** (`viewport_test.py -i B 900 6 2`; patches `8003b3c8=00001821` e, no "guest", `8003b458=24050001`):
- **P1-só × P2-só (o caso real), com e sem atrasos: RNG idêntico.** Nos skaters só diferem `+0x0` (bit 15 = desenhado) e `+0xf0`, como no THPS 2. O resto é render: `800d645c`, `800d7378`, `800d7ec8`, `800d87e4..8804`, `800d8818..882c`.
- Tela cheia × split diverge (no frame 676), como no THPS 2 (câmera por modo de tela). Os dois consoles usam o modo 0, então não importa.
- Os campos `+0xe8`/`+0xec` e o SVECTOR `+0x1d1a` não apareceram aqui, mas no THPS 2 só apareceram em link. Entram no `state_sum` desde o início.

**Pool do driver** (`800dd398..800e1798`, canário cheio no menu principal): **intacto (bad=0)** em todo o caminho menu principal → CREATE SKATER → TWO PLAYER → skaters → handicap → seleção de fase → carregamento do Rio → partida → pausa → END RUN → GAME OVER → WATCH REPLAY (reprodução) → QUIT → menu principal. Não cobertos: boot e vídeos, salvar replay no cartão, Create-a-Skater por dentro, Park Editor.

## Driver portado (20/12/2026)
`patch/thps3_link.c` é o `thps2_link.c` com os endereços do THPS 3. Para montar:
`python -I patch/build_patch.py analysis/extracted/SLUS_014.19 build/thps3_net.exe`.
O build confere o sha1 do original e o `jal` de cada site, e checa que o pool está zerado.

- **Tamanho:** o código vai de `800dd398` a `800e0b7c`, o bss de `800e0b80` a `800e1670`. Sobram 296 bytes no pool. Se faltar espaço, a reserva é o `DebugLoadScreen` morto (`80039c68..80039e80`).
- **Ganchos:** 16 sites mais 1 palavra (o fim do clear de `.bss` do crt0 passa a ser `800dd398`).
- **`unlock()` (novo no THPS 3).** Enquanto o link está ligado:
  - `ALLLEVELS` (`800d6434`) fica em 1;
  - os 18 skaters da tabela `800b7bd8` (passo `0x154`; `+0` = disponível, `+4` = flags) ficam disponíveis;
  - no fim, os valores do jogador voltam (ex.: Officer Dick e Wolverine, `+0`=0, flags `0x60` / `0x120`).

  O jogo só desbloqueia: `80027788` chama `800276a4` pelo cheat 0 e pelo bit 2 de `SECRETS`.
- **`MM_SK2`** (`800c2e48`) confirmado: o skater do P1 fica em `+0`, o do P2 em `+12`. São gravados na hora da escolha.
- **netbridge:** a tag 12 `thps3` está em `GAME_TAGS`, `PACE_GAMES` e `ARQ_GAMES` (`Z:\Claude\NETBRIDGE\netbridge.py`, sem commit).
- **Ferramentas de link** copiadas do THPS2-NET: `cable.py`, `sio1pb.py`, `flow.py`, `drv.py`, `linkstat.py`, `relaunch.sh`. Novas:
  - `to_main.py` lê pela tela a linha do menu principal (o cursor fica no heap);
  - `lt.py INST BTN` dá um toque nos menus em lockstep e tira print dos dois.

### Teste emu × emu (cabo emulado, tudo em 127.0.0.1)
- **Pareamento:** A ficou guest e B host. O submenu TWO PLAYER → LINK 2 PLAYERS / LOCAL aparece.
- **Menus em lockstep:** as telas ficaram idênticas em TWO PLAYER GAMES → skaters → handicap → LEVEL SELECT. Nos dois consoles apareceram SECRET SKATERS e todas as fases (efeito do `unlock`).
- **Partida:** Trick Attack, Foundry, P1 Hawk × P2 Wolverine, 1 minuto.
  - Cada console mostra o próprio skater em tela cheia.
  - 2001 frames, 125 checksums, **0 desync**, 0 erros de CRC, 0 retransmissões. A partida terminou nos dois (end=1).
  - Os dois voltaram juntos ao menu principal (lm=0), com os desbloqueios restaurados.
- **LOCAL:** abre o menu original, sem link.
### Outros modos, RETRY e imagem (20/12/2026)
Todos os testes foram emu × emu pelo cabo emulado.

| Teste | Resultado |
|---|---|
| Graffiti (modo 8), 1 min | 1949 frames, 124 checagens, 0 desync, partida até o fim |
| RETRY (sessão 2 do Graffiti) | 287 → 336 checagens, 0 desync. GAME OVER igual nos dois (TIE, 1 tag cada) |
| END RUN → LEVEL SELECT | os dois voltam juntos aos menus em link (lm=1). TRIANGLE até o menu principal: saem juntos do link (lm=0) |
| Free Skate (modo 4), 90 s | 176 checagens, 0 desync |
| Tag (modo 9), 1 min | 1960 frames, 0 desync, partida até o fim |
| HORSE (modo 7) | cada turno é uma sessão. Palavra, SET SCORE e troca de turno iguais nos dois (`800d6570` 0 → 1 → 0). P2 marcou 200 e os dois mostram "PLAYER 1 MATCH 200". 5 sessões, 653 checagens, 0 desync |
| Imagem `cd_patched` | boot pelos dois, pareamento, menus e Trick Attack de 1 min até o fim: 1808 frames, 113 checagens, 0 desync |

- **Correção no HORSE:** o modo tem um skater só (índice 0), e o patch de câmera do guest (`CAM_SITE`, índice 1) deixava a tela dele sem skater. Agora `virtual_time()` só põe `CAM_ON` fora do modo 7. O mesmo código está em `THPS2-NET/patch/thps2_link.c` (linha 783), então o THPS 2 deve ter o mesmo problema; não foi testado lá.
- **Imagem:** `cd_patched/Tony Hawk's Pro Skater 3.bin/.cue`. Gerada com `python -I ../DUKE-NET/tools/inject_exe.py "disc/Tony Hawk's Pro Skater 3.cue" cd_patched SLUS_014.19 build/thps3_net.exe`: 23 setores reescritos, EDC/ECC conferidos.
- **Ferramentas:**
  - `flow.py --mode N` escolhe o modo (0 Trick Attack .. 4 Free Skate).
  - No menu de modos, um toque às vezes anda duas linhas (nos dois consoles igual). Por isso é melhor conferir pela tela com `lt.py`.
  - O `to_main.py` sai do demo de atração com START. Um X no menu recém-recarregado entra em CAREER.
  - Não fazer duas IPCs ao mesmo tempo na mesma instância: o `flow.py` caiu assim.
  - O `relaunch.sh` com `| tail` fica preso até os emuladores fecharem: chamar os `start_emulator.ps1` direto.
- **Falta:** PS1 real pelo master server (ver a próxima seção).

### PS1 real × emulador pelo master server (preparado em 20/12/2026)
Lado do emulador: `powershell -ExecutionPolicy Bypass -File tools\live.ps1 [-Server HOST:PORT] [-Com COM3]`. Para desligar: `tools\live.ps1 -Stop`.

- **O que o script sobe:**
  - o emulador A pelo `cd_patched`;
  - o `cable.py --server ... --only A`, cuja ponte entra na fila `thps3.r/hdlc/1` assim que o console manda a tag 12;
  - o `tools/keep_link.py`, que deixa o A esperando em LINK 2 PLAYERS (lê a linha do menu pela tela e sai do demo com START);
  - se a porta existir, a ponte do PS1: `netbridge --serial COM3 --hdlc --server ...` com `python -E`.
- **Desligar:** o `-Stop` derruba só os processos listados em `emulator\live.pids`, os filhos deles e as instâncias A/B.
- **Logs:** `emulator\live_keep.log`, `cable_nbA.log`, `live_ps1.log/.err`.
- **Lado do PS1:**
  - a imagem `cd_patched` gravada ou no ODE;
  - o cabo serial;
  - o `netbridge.py` com a tag 12 (no PC onde o PS1 estiver);
  - no jogo: TWO PLAYER → LINK 2 PLAYERS.
- **Controles:** nos menus em link o P1 usa o controle do host e o P2 o do guest. Então o lado do emulador precisa de alguém no teclado ou controle do PCSX-Redux. O `keep_link` não mexe em nada enquanto o link estiver ligado.

### Resultado PS1 real × emulador (20/12/2026, 17:47–18:01)
- **Setup:** o PS1 na COM3 (`cd_patched`) contra o emulador A, pelo master server.
- **Pareamento:** em poucos segundos, com o PS1 como host e o emulador como guest.
- **Sessão 1:** foi até o fim da partida (`last_end=1`) com 0 desync.
- **Depois:** os dois voltaram ao menu, parearam de novo, e a sessão 2 rodava com 0 desync quando o teste foi encerrado.
- **Ponte do PS1:**
  - 29851 quadros seriais, 0 erros de CRC e 0 de linha;
  - LocalArq repetiu 0,6% dos quadros localmente, e as respostas ao console saíram em 17 ms;
  - na redundância x3 do UDP, 4 quadros recuperados e 60 perdidos (o go-back-N cobre os perdidos).

## Riscos que sobram
- `FeResumeCheck 80082e40` (`*(s16*)800b72ac > 0` e `800d5814 == 0`) faz o `StartGame` trocar fase e modo por `800b7280+0x32/0x34`. Já existia no THPS 2 (o StartGame bate 32/32), mas falta saber quando liga. O handshake tem que mandar a fase e o modo **depois** dessa troca, ou garantir que ela não liga em 2P.
- Competição: o ressemeio pelo relógio (`vbA`) continua em `8007e570` / `80080924`. O `CompetitionJudge` agora é chamado de `800343f8`, dentro do `LoadLevel`. Nos testes os resultados bateram, mas as chamadas não foram contadas. Contar com `counts` num carregamento 2P; se rodarem, trocar o argumento por um valor determinístico.

## Plano
1. ~~Montagem do emulador~~ e ~~análise dinâmica~~: feitas (ver acima).
2. ~~**Driver**~~ (feito, ver "Driver portado"): `patch/thps3_link.c` = `thps2_link.c` com as tabelas acima (endereços, `SKSIZE` 0x2128, exclusões do `state_sum` `+0x0`, `+0xe8..0xf0`, `+0x1c78..0x1c84`, `+0x1d18` metade alta, offsets `MS_*` +0x7c, `JAL_*`, `GAME_TAG 12`, `th_rumble` com `+0x1894`). `build_patch.py` com os sites novos e `REGION = (0x800DD398, 0x800E1798)`. Copiar `cable.py`/`sio1pb.py`/`flow.py` para os testes em link.
3. ~~**netbridge**~~ (feito): tag 12 `thps3` em `GAME_TAGS`, `PACE_GAMES` e `ARQ_GAMES`.
4. ~~**Desbloqueáveis**~~: skaters secretos e fases feitos no `unlock()`. Os cheats de jogo (tabela `8008223c`) ficam como estão.
5. ~~**Outros modos em link**~~ e RETRY: feitos.
6. ~~**Imagem**~~ (feita e testada emu × emu); falta o PS1 real: `inject_exe.py` do DUKE-NET → `cd_patched`; teste emu × emu e depois o PS1 real pelo master server.

## Ferramentas
- `tools/extract_disc.py`, `tools/adis.py`, `tools/xref.py` (gp do THPS 3), `tools/sigmatch.py`: cópias do THPS2-NET.
- `tools/datamap.py THPS2_EXE THPS3_EXE ADDR[:nome]...`: traduz endereços de dados e sites de chamada pelo código que os usa.
- `tools/jalsites.py EXE ADDR...`: lista os `jal` para cada alvo.
- `tools/wad.py [--root PROJETO] NOME... [--out DIR]`: acha e extrai arquivos do `CD.WAD` pelo hash do `CD.HED` (com `--root ../THPS2-NET`, os do THPS 2, em `analysis/wad2`).
- `tools/modmap.py MOD2.bin MOD3.bin ADDR...`: o `datamap` para módulos do front end.
- Emulador e testes: ver "Análise dinâmica".
