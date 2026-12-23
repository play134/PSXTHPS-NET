# THPS-NET: link cable para o Tony Hawk's Pro Skater (SLUS-00860)

## Disco
- Origem: `Y:\Arcade\playstation\Tony Hawk's Pro Skater.cue` (1 track MODE2/2352), só leitura.
- `SYSTEM.CNF`: `BOOT = cdrom:\SLUS_008.60;1`, `TCB=4`, `EVENT=10`, `STACK=801fff00`.
- Executável único `SLUS_008.60`: 841728 bytes, sha1 `91f58d6bf98dad0d5dbf04536b687776bfbd743b`.
  - O código fica em `80010000` e ocupa 0xCD000 bytes (até `800dd000`). O ponto de entrada é `80091f9c`.
  - Os outros arquivos são dados, sem executáveis: `CD.HED`/`CD.WAD` (26 MB, assets das fases) e vídeos `.STR`.
- Bibliotecas: Psy-Q, "Library Programs (c) 1993-1997", ou seja, a versão 4.x.
- Extração: `python -I tools/extract_disc.py <bin> analysis/extracted`, que reaproveita o leitor ISO do V8-NET.

## Achados até agora
- **Nenhum uso do SIO1:** não há `libcomb`, nem acesso a `1f80105x`, nem ponteiro para lá. O driver do link vai ter que ser escrito do zero, no modelo do `duke_link.c`.
- **Os registradores de hardware são acessados por tabelas de ponteiros** em `800c95f4..`, `800cd670..`, `800d0178..` e `800d04c0..`.
- **VSync (libetc):** `8008eebc`, com 48 chamadas. O contador de vblank fica em `800d01e4`. O laço de timeout (`8008f034`) chama `ChangeClearPad(0)` e `ChangeClearRCnt(3,0)`.
- **Driver de controle:** é próprio, por interrupção, provavelmente a `libpad` do Psy-Q. Fica em `800921fc..80092e40`.
  - Ponteiros: `800ce51c` aponta para I_STAT (`1f801070`) e `800ce520` para SIO0 (`1f801040`).
  - A instalação fica em `800923f0`: `SysDeqIntRP`/`SysEnqIntRP(2, 800dbcb0)`, depois chama o callback em `*800ce4c0` com `*800ce4f0` e `*800ce4f0+0xF0`. Isso parece o init de dois buffers de pad.
- **Stubs da BIOS:** `ChangeClearPad` em `80097558`, `ChangeClearRCnt` em `80097940`, `SysEnqIntRP` em `800994f8`, `SysDeqIntRP` em `800994e8`, `InitCARD`/`StartCARD` em `80097578`/`800977a8`.
- **Fonte de aleatoriedade não determinística:** em `80050460..800504f0`, `VSync(1)+VSync(-1)` é reduzido módulo 320 e módulo 112 e gravado em `gp+0x11ec`/`gp+0x11f0`.
  - Isso acontece numa rotina de transição, que também escreve 512/608 em `800d1658`/`800d1670`.
  - Precisa ser confirmado se esse valor alimenta alguma coisa do gameplay.
- **RNG:** nenhuma constante de LCG conhecida e nenhum `rand` da BIOS. O RNG é próprio, em `8004794c` (ver a análise dinâmica).
- **Strings 2P:** `2 PLAYERS`, `GRAFFITI`, `TRICK ATTACK`, `PLAYER 2 CONTROLS`, `Writing the 2 player header/data buffer` (save no cartão).

## Análise dinâmica (PCSX-Redux, 02/12/2026)
- Instância isolada em `emulator/A`, com Debug ligado e os dois controles conectados.
  - **Segurança (05/12/2026):** o WebServer do PCSX-Redux escuta em `0.0.0.0` e não tem opção de bind. Qualquer máquina da rede poderia ler e gravar a RAM e injetar input. Por isso ele foi **desligado**, e o `start_emulator.ps1` se recusa a iniciar se o WebServer ou o GdbServer estiverem ligados no perfil.
  - O controle passou a ser por **arquivos** em `emulator/<inst>/ipc/` (`req` → `resp`/`out.bin`), lidos pelo Lua a cada vblank. O emulador não abre nenhuma porta.
  - Iniciar e parar: `tools/start_emulator.ps1 [-Inst A|B]` / `tools/stop_emulator.ps1` (pela ferramenta PowerShell; o `powershell -File` é bloqueado pela política de execução).
  - Cliente: `tools/emu.py` (probe, read, pad/tap, watch, exec, shot, save/load, patch, test…). Para recarregar o Lua: `emu.py reload`.
- **Controles:**
  - Buffers crus da `libpad`, gravados pela interrupção, com 0x22 bytes cada: porta 1 em `800c0d20` e porta 2 em `800c0d42`. O formato é `00 41 <lo> <hi>`, com bits ativos em 0.
  - `80070d10` copia esses buffers para a tabela do jogo, com 0x20 bytes por porta e suporte a multitap: porta 1 em `800c0d64`, porta 2 em `800c0d84`.
  - `ReadPads` fica em `80070ff4` e é chamado por 23 loops, um por tela ou modo.
  - **Hook proposto:** depois de `80070d10`, sobrescrever o bloco da porta remota com o input recebido pelo cabo.
- **Loop do gameplay:**
  - Chama `ReadPads` em `800268a4`, e depois `8007171c`.
  - No demo em split-screen roda a uns 26 fps, com 2 a 3 vblanks por frame (o frame rate varia).
- **Contadores de tempo:**
  - O callback de VSync do jogo fica em `80047870`. Ele soma +1 em `vbA` (gp+0x9a0, `800d1a20`) a cada vblank e +1 em `vbB` (gp+0x9a4, `800d1a24`) quando o jogo não está pausado (flags `800d140c`/`800d16fc`).
  - `800478f4(n)` espera n vblanks lendo `vbA`, e só é usado em transições. Nenhum código lê `vbB`.
  - O contador de frames é gp+0x664 (`800d16e4`), atualizado em `80024894`, que é o update por frame `80024870`.
  - ~~Passo fixo por frame~~: **errado**. Scripts de objetos e outras partes do jogo avançam por `vbB` (tempo real). Ver o teste de determinismo abaixo.
  - gp+0x6b0 = tempo medido do frame, em unidades de timer de hardware (~46000 por frame), calculado em `800253f4` a partir de timestamps nos buffers de frame (gp+0x9c8, campo `+0xa8`). Fixar esse valor não foi necessário.
- **RNG:**
  - `Rnd(n)` em `8004794c`, com 133 chamadas, e `SeedRandom` em `80047928`. O estado tem 3 palavras em gp+0x11b8/0x11bc/0x11c0 (`800d2238..800d2243`). gp = `800d1080`.
  - A seed é **constante** (`0x12a6cc58`) em `800259fc` (início da fase), `8001cd28` e `80071cc8`. Faltam conferir `800740e8`/`800765c0`.
  - Com tempo virtual (abaixo), a sequência do RNG fica idêntica mesmo com frames atrasados. Os consumidores ligados a tempo (interpretador de scripts `80040f50`, tremida da câmera `80029550`, efeitos sonoros `8004b250`→`8004bb74`) foram identificados.
  - Desenhar só a viewport local (sem split) **não** muda o RNG nem a física (ver "Viewport única" abaixo).

## Teste de determinismo (05/12/2026)
**Método** (`tools/determinism.py`, `tools/state_diff.py`, comando `test` do `probe.lua`):
- Ponto de partida: um save state em memória, na partida 2P (Trick Attack, Warehouse).
- O `test` carrega o estado e arma os hooks no evento `SaveStateLoaded`, no mesmo tick. Os patches de RAM são aplicados nesse evento, seguidos de `invalidateCache`.
  - Fazer o load e o arme em comandos separados criava uma corrida de um frame.
  - Patches aplicados antes do load eram sobrescritos pelo load, que é adiado.
- Input: um script determinístico por número de frame, gravado na tabela do jogo (`800c0d64`/`800c0d84`) pelo hook em `8007109c`, logo depois da cópia dos pads. A entrada é gravada inteira: `00 41 lo hi`.
- Perturbação: em frames aleatórios, `VSync(1..n)` (libetc) é injetado antes da chamada de `ReadPads` no loop (`800268a4`).
  - Injetar dentro da `ReadPads` invalidava o teste, porque a interrupção do controle reescrevia o buffer cru.
- Registro por frame: o RNG, a região de objetos `801f0600..801f11ff` e 8 KB de dados no gp.

**Resultados:**
- Mesmo timing → **RAM inteira idêntica byte a byte**. O emulador e o jogo são reproduzíveis.
- Frames atrasados, sem correção → 146 campos de objeto (skaters) divergem a partir do frame 14.
- **Tempo virtual**: o incremento de `vbB` no callback é desligado (`800478c8 = 00000000`) e o hook soma `vbB += 2` a cada frame de jogo.
  - Resultado: **0 campos de objeto divergem e o RNG fica idêntico em 900 frames** (~35 s), com atrasos de até 6 vblanks.
  - As correções testadas antes (RNG separado para o som, delta gp+0x6b0 fixo) **não são necessárias**.
- **Confirmado em 1800 frames (~70 s) com atrasos de até 6 vblanks (05/12/2026):** 0 campos de objeto divergem e o RNG fica idêntico, só com tempo virtual.
- Campos globais que ainda divergem, todos classificados como **sem efeito no gameplay**:
  - `800d1654` (gp+0x5d4): o número do frame do **stream de música**.
    - `800911fc` = `StGetNext`. As faixas são os `.STR` com nomes de bandas, tocadas em tempo real.
    - O fim da faixa (gp+0x5b0) chama `80023f44`, que só para o stream e não usa o RNG.
    - **Não** é o relógio da partida. Esse relógio não divergiu, ou seja, já anda pelo tempo virtual.
  - gp+0xa30..0xa3c (`800d1ab0..abc`) e `800d2b5c..68`: estado do **motor de som** (`8004b9f4..8004c044`, tabela de vozes em `800d2b5c`). Ele roda no callback de VSync (`80047870` → `8004bf30`).
- **Risco residual:** quando um efeito sonoro realmente toca, `8004bb74` chama o RNG do jogo (`jal` em `8004bbdc`). A disponibilidade de vozes depende do tempo real, então isso pode dessincronizar em algum momento, embora não tenha acontecido em 1800 frames.
  - Medida no patch final: apontar essa chamada para um RNG separado, só do som. É barato e não muda o gameplay.
- **Velocidade:** com K=2 o timer do jogo anda um pouco mais devagar que o real (o split roda a ~2,3 vblanks por frame).
  - No netcode, K deve ser decidido por frame e combinado entre os consoles. Por exemplo, o host manda no pacote os vblanks reais que o frame levou, e os dois aplicam o mesmo valor.

### Viewport única por console (05/12/2026)
**Onde o split é montado:**
- `80024868`, chamada 2× por frame em `80026ad4`/`80026aec`, **não** é uma chamada por viewport. Um contador de paridade (gp+0x668) faz a segunda chamada retornar sem fazer nada.
- O despachante de tela fica em `800250dc..80025358`. Ele usa o modo gp+0x6bc (`800d173c`), de 0 a 4, numa tabela de saltos em `8009f5fc`.
  - Modo 0: uma viewport em tela cheia. Modos 1–4: layouts do split. Um botão do jogador (byte +0x25d da estrutura em `800c0a48`) troca de modo.
  - Em 2P (gp+0x700 == 2), o modo 0 é forçado para 1.
  - Cada caso desenha os divisores (`80024f64(x,y,w,h)`) e chama `80024ce4(desc, 0)` e depois `80024ce4(desc, 1)`.
- `80024ce4(desc, idx)` desenha a viewport do jogador `idx`:
  - grava idx em `800d2048`;
  - usa a estrutura de viewport `800c119c + 0xa4*idx`;
  - chama `800831f8`, que grava a câmera atual em gp+0x10f8 (`800d2178`) e chama `SetGeomOffset` (`800972ec`).

**Patch de viewport única:**
- `80025140 = 00001821`: a leitura do modo vira 0, então sempre há uma viewport em tela cheia.
- `800251c8 = 24050001`: essa viewport usa o jogador 1 (índice 1). Sem esse patch, usa o jogador 0.
- As capturas `analysis/shots/viewport_{split,p1,p2}.png` mostram a câmera de cada jogador em tela cheia. O HUD mostra os dois placares e o relógio.

**Teste** (`tools/viewport_test.py 900 6 2`, logs em `analysis/viewport/`), com tempo virtual K=2 em todos os casos:
- O RNG fica **idêntico** ao do split em P1-só, em P2-só e em P2-só com atrasos de até 6 vblanks.
- **P1-só vs P2-só** (o caso real: cada console desenha a sua câmera): só 16 campos diferem.
  - Render: `800d2048` (índice da viewport), `800d217c..2184`, `800d2198..21a0`, `800d1730`, `800d1a54`.
  - Música e som: `800d1654`, `800d1ab0..abc`, `800d2b5c`.
  - Bloco de objetos: só dois campos, ambos da viewport não desenhada. `801f0dc8` ganha o flag 0x8000, e `801f0f08` é um contador que só anda quando a viewport 1 é desenhada.
  - **Nenhum campo dos skaters difere.**
- Split vs viewport única: cerca de 30 campos de câmera (`801f0670..`, `801f0b30..`, `801f0ce4..`) diferem, porque o aspecto da tela muda. Isso não importa, porque os dois consoles usam o mesmo modo.

**Leituras dos dois campos** (watch de leitura, 300 frames):
- Quase todas vêm do motor de render (`80083xxx`–`80086xxx`, `80013f10..80014018` chamado de `800848d0`).
- O laço de objetos (`800444bc` → `800440ec`, leitura em `80044100`) lê a palavra de flags de `801f0dc8`, mas só testa o bit 0x2 (`lhu`/`andi 0x2`). O bit 0x8000 não afeta o gameplay.

### Teste com duas instâncias (05/12/2026)
**Montagem:**
- Perfil B: `tools/prepare_emulator.py B` clona o perfil A, só com outros caminhos. WebServer e GdbServer continuam desligados. Iniciar e parar com `-Inst B`.
- O mesmo save state vai para as duas instâncias: `statesave`/`stateget <nome>` gravam e leem `emulator/states/<nome>.state` com `Support.File` (`readToSlice`).
- Comando `link` no `probe.lua`, rodado pelo `tools/link_test.py FRAMES DELAY PERTURB [K]`:
  - A joga P1 e desenha só a câmera de P1; B joga P2 e desenha só a de P2.
  - Cada instância só conhece o próprio controle. O input do frame g é gerado no frame g−DELAY e anexado a `emulator/link/<INST>.txt`; a outra instância o lê de lá, como chegaria pelo cabo.
  - Em `800268a4` (antes do `ReadPads`), um frame cujo input remoto ainda não chegou espera com `VSync(1)`, como um pacote atrasado.
  - Cada lado também recebe vblanks extras aleatórios, com sementes diferentes, para simular timings diferentes.
  - Os frames abaixo de DELAY usam controle neutro nos dois lados.

**Resultados**, com o mesmo estado inicial e K=2:
- 300 frames, DELAY 3, PERTURB 4: RNG idêntico e **0 campos de jogo diferentes**. Não houve espera.
- 1800 frames (60 s de partida), DELAY 2, PERTURB 10: houve espera nos dois lados e o RNG ficou **idêntico**.
  - Só um campo novo difere: `800d21c0` (gp+0x1140). Ele só é acessado em `80084818..80084f78`, no motor de render, e alterna em B conforme a câmera de P2. É estado local de render.
- As capturas `analysis/shots/link_{A,B}.png` mostram o relógio em 0:36 nas duas instâncias, e a câmera de B mostra P1 ao fundo.
- **Relógio da partida:** caiu de 1:36 para 0:36 em 1800 frames com K=2 (3600 vblanks = 60 s). Ele segue o tempo virtual (`vbB`).
- O contador `stallpolls` conta voltas de espera, não vblanks: `VSync(1)` retorna na hora se o último vblank já passou.

### K combinado por frame e fim da partida (05/12/2026)
**Protocolo testado** (`link ... vt=a`, `tools/link_test.py FRAMES DELAY PERTURB a`):
- Cada pacote leva o input do frame g e o K local: quantos vblanks o último frame real levou (vbA), limitado a 1..4.
- O frame g avança `vbB` em max(K_A, K_B). Os dois lados conhecem os dois valores no frame g, então aplicam o mesmo K.

**Resultados:**
- 900 frames, atraso 2, até 6 vblanks extras: RNG e **sequência de K idênticos**. K variou de 1 a 4 (576 frames com 2, 282 com 3).
  - Tempo de jogo: 2136 vblanks (35,6 s) para 35 s reais. O relógio da partida acompanha o tempo real.
- 4000 frames, até o fim da partida: RNG e sequência de K idênticos.
  - As duas instâncias chegam ao **GAME OVER no mesmo frame, com o mesmo resultado** (`analysis/shots/link_{A,B}.png`).
  - A tela de GAME OVER/CONTINUE ainda roda dentro do loop da partida. O loop não saiu em 4000 frames.
- Campos que divergem perto do fim, todos estado local do console:
  - gp+0xa24/0xa28 (`800d1aa4/aa8`), a ~10 s do fim: motor de som (`8004b9f0..8004c064`), provavelmente o aviso de contagem regressiva.
  - `800d2b8c..2b9c`: atributos de voz lidos de volta da SPU (`80094424`, chamado de `8004b8f8`). Também é som.
  - gp+0x300/0x314/0x33c (`800d1380..13bc`), na tela de GAME OVER: **máquina de estados do memory card** (`80015278`). Ela chama a libcard da BIOS (`8008e914`, B0:0x41 em `8008ea68`, A0:0xAC em `8008f0cc`).
    - O resultado depende do cartão e do timing de cada console.
    - Isso **pode** mudar o fluxo depois da partida (por exemplo, quando o CONTINUE é aceito).

**Decisão de projeto:** o lockstep cobre só a partida, do início da fase até o GAME OVER.
- No GAME OVER a sessão termina. Cada console volta aos menus por conta própria, e a próxima partida começa com um novo handshake: fase, skaters, seed e K inicial.
- Assim, o memory card e os menus nunca entram no lockstep.

### Fim e início da partida, handshake (05/12/2026)
**Fim da partida** (loop `80025e00..80026d3c`):
- Tempo esgotado: `80024434` grava gp+0x704 = 1, gp+0x708 = 80 (frames de tolerância) e gp+0x70c = 0x40.
- Em `80026610`, o loop decrementa gp+0x708. Quando ele zera e nenhum skater está em manobra (skater+0xa64 == 0), entra em `80026668`: para as vozes dos skaters (`8004b9ec`) e abre o painel de GAME OVER (`8001a2bc`; `8001a1c8` no modo 7).
  - O painel liga a pausa gp+0x38c (`800d140c`, em `8001a15c`), que congela `vbB`.
- O GAME OVER e o menu pós-partida (RETRY / LEVEL SELECT / EQUIPMENT SELECT / WATCH REPLAY / QUIT) ainda rodam dentro do loop. A saída do loop é `80026c98` (gp+0x660 ≠ 0).
- **Fim da sessão de lockstep: `80026668`.** É determinístico, porque depende só do estado do jogo, e vem antes da checagem do memory card.
- O jogo tem replay (WATCH REPLAY), o que confirma que a simulação depende só dos inputs.

**Início da partida:**
- `8005c374` → **`StartLevel(level, skaterP1)` = `8006b434`**. Ela grava gp+0xda8 = fase (`800d1e28`) e gp+0x94 = skater P1 (`800d1114`), e chama o runner `80026e98`.
  - O runner carrega a fase (a tela de dicas "PRESS X TO START" vem antes de `80025e00`) e chama `80025e00`, a partida, sem argumentos.
- `80025e00` → `8002566c`: inicializa a fase, com `SeedRandom` constante, e monta os skaters.
- **Configuração da partida:**
  - fase: gp+0xda8 (`800d1e28`), que indexa a tabela de fases em `800a53a4` (0x78 bytes por fase; Warehouse=0, School=1; nomes `SkWare_T`…);
  - skater P1: gp+0x94 (`800d1114`); skater P2: gp+0x658 (`800d16d8`);
  - variante por jogador: `800a706a` / `800a706b`;
  - modo: gp+0x624 (5 na partida de teste); jogadores: gp+0x700 (2);
  - tabela de skaters em `800a44fc`, 0x154 bytes por skater (0 = Tony Hawk, 1 = Bob Burnquist). A entrada da partida é `800a44fc + 0x54 + 340*skater + 32*variante`. A tabela fica em `.data` e pode ter os stats de carreira, então é enviada inteira.

**Handshake** (`netarm host|guest ...` no `probe.lua`, teste `tools/handshake_test.py`):
- Os dois consoles param em `StartLevel` até concordar (os menus agora são espelhados; ver a seção seguinte):
  - o guest (P2) manda `HELLO <skater P2> <variante P2>`;
  - o host (P1) responde `CFG fase skP1 skP2 var1 var2 modo jogadores <entrada skP1> <entrada skP2>`;
  - o guest sobrescreve a0/a1 e a RAM com o CFG.
  - A espera usa o mesmo truque do lockstep: `VSync(1)`, voltando à entrada da função com a0/a1/ra restaurados.
- Em `80025e00` o lockstep é armado e o tempo virtual ligado. Os controles locais ficam neutros até o primeiro frame do loop.
- **O tempo virtual só pode valer durante a sessão.** Com o `vbB` sem incremento e sem o hook somando K, a lógica recebe passo zero e o jogo para, inclusive a pausa. O probe liga o tempo virtual em `80025e00` e o desliga na saída do loop ou no `netoff`.

**Teste pelos menus reais** (900 frames, atraso 2, até 6 vblanks extras, K combinado):
- O host ficou na Warehouse e o guest escolheu outra pista e o skater 5 para P2. Os dois carregaram `level=0 p1=0 p2=5`, com o mesmo relógio e o mesmo P2 nas duas telas (`analysis/shots/hs_{A,B}_3_match.png`).
- RNG idêntico. Nenhum campo de posição ou física dos skaters difere. Os skaters ficam em `801f2218` e `801f0d3c` (gp+0x748/0x74c), agora dentro da região registrada `801f0600..801f2fff`.
- Campos que diferem, todos locais:
  - flag 0x8000 no cabeçalho do skater não desenhado;
  - skater+0x138..0x140: ponteiros de render, só no skater desenhado;
  - skater+0x6c8/0x6cc: handles de voz (som);
  - objeto−8: metadado do alocador de heap, que depende do histórico do console. Um watch de leitura e escrita durante o jogo não teve acessos.
- **Risco residual:** ponteiros e metadados de heap diferem entre consoles com históricos diferentes. Não afetou 900 frames, mas código que ordene objetos por endereço dessincronizaria.
  - Mitigação: checagem de consistência periódica no protocolo (hash de RNG + skaters a cada N frames, como a "consistency failure" do Doom).

**Consequência para o netcode:** lockstep com tempo virtual. O avanço do timer do jogo passa a ser decidido pelo frame, não pelo relógio real. É o mesmo modelo de tics do Doom.

### Sessões pelos menus, espelhamento e checagem de consistência (05/12/2026)
**Sessão** (`netarm host|guest <frames> <atraso> <perturb> <seed> vt=a [live] [chk=N]`; o host é A/P1, o guest é B/P2):
- **Menus espelhados:** cada console usa o próprio controle na porta 1. Fora da partida, o probe põe o controle local na porta do jogador local e o último estado recebido do outro console na outra porta (`link/<INST>_menu.txt`, linhas `seq hex`).
  - Os dois consoles percorrem os mesmos menus, e o P2 escolhe o skater na própria tela de 2 jogadores.
  - É best effort, não lockstep: o handshake é que decide a configuração.
  - As mudanças remotas entram numa fila e cada uma fica no mínimo 3 vblanks (`vbA`), para um toque rápido não se perder quando o aperto e a soltura chegam juntos.
- **Ponto do hook:** `800710a0`, depois de `80070d10` (a cópia bruto → tabela) retornar. O antigo `8007109c` é o delay slot do `jal`, que roda *antes* da cópia, e por isso o controle remoto era sobrescrito.
- **Tempo ocioso do menu principal:** gp+0xc30 (`800d1cb0`) conta 1600 frames (zerado por qualquer input) e depois vai para a tela-título e o DEMO MODE. Cada console faz isso no próprio momento, e os menus se separavam. Com o link armado, o decremento (`8005e284 addiu v0,v0,-1`) vira `+0`.
- **Handshake em `StartLevel`:** `HELLO S skP2 varP2` / `CFG S fase skP1 addr:hex ...`. Os blocos são: skP2, variantes, modo (gp+0x624), jogadores (gp+0x700), a palavra do HORSE (`800a42a4`, 20 bytes) e as duas entradas da tabela de skaters.
  - Só abre sessão com 2 jogadores; o demo e os modos de 1 jogador passam direto.
  - No Windows, o `rename` do arquivo do handshake falha enquanto o outro console o lê; o `hs_write` repete até conseguir.
- **Sessão S** em `80025e00`: arquivos `<INST>_<S>.txt`, tempo virtual e viewport única ligados.
  - O fim é no GAME OVER (`80026668`).
  - O **RETRY reentra em `80025e00` sem passar por `StartLevel`** e abre a sessão S+1 com a mesma configuração.
  - O LEVEL SELECT passa de novo pelo handshake.
- **Patches só durante a sessão:** tempo virtual (`800478c8`) e viewport única (`80025140`; `800251c8` no guest). Fora dela o jogo roda o código original. Com o patch da câmera do P2 numa partida de 1 jogador o emulador parava (exceção do guest).
- **K e pausa:** o hook não soma K enquanto o jogo está pausado (`800d140c`/`800d16fc`), como o callback de vblank original.

**Checagem de consistência** (`chk=N`, como a "consistency failure" do Doom):
- A cada N frames, cada lado manda `C <frame> <soma>`.
  - A soma cobre o estado do RNG e os objetos dos skaters (só os `players` primeiros) nas faixas obj+4..+0x138, +0x144..+0x420 e +0x424..+0x6c8.
- Há dois campos locais a mais: obj+0x41c/+0x420 é um handle `{ponteiro, serial}`. O serial é copiado do cabeçalho do bloco no heap (obj−8) e só é comparado com ele (`8004d83c`). A contagem de alocações varia com os menus de cada console.
- Bug corrigido: `bit.band` devolve int32 com sinal. A soma negativa ia como `ffffffff…` e nunca batia; agora é normalizada para unsigned.
- `chkdump <f>` grava os bytes brutos das primeiras somas (até o frame 64), para achar o campo que diverge.
- **Divergência aborta a partida, como no Doom:**
  - O lado que detecta grava `X <frame>` no arquivo do lockstep, sai do lockstep e encerra a partida pelo próprio caminho de tempo esgotado do jogo: gp+0x704=1, gp+0x708=1, gp+0x70c=0x40 (os valores de `80024434`). Na volta seguinte, o loop abre o GAME OVER em `80026668`.
  - O outro lado lê o `X`, para de esperar input no gate (não trava) e faz o mesmo.
  - O histórico registra `S<n>:desync@<frame>`.
  - Depois disso os menus voltam a ser espelhados. Um RETRY abre uma sessão nova, porque a partida reinicializa do zero (semente constante, skaters da configuração).
  - Teste: poke no B no frame ~430 → o B detectou no 448 e mandou `X 448` → GAME OVER nos dois (frames 449/451), com o mesmo placar. O RETRY seguinte rodou 34 checagens sem divergência.

**Resultados** (`tools/session_test.py 2 4 16 30`, a partir do menu principal nas duas instâncias):
- Menus espelhados: 2 PLAYERS → TRICK ATTACK → skaters (o P2 escolhido no B) → pranchas → pista.
- Handshake: `level=0 p1=1 p2=3 mode=5` nos dois.
- Sessão 1: 2932 frames nos dois, RNG idêntico, GAME OVER no mesmo frame.
- RETRY → sessão 2: 2914 frames nos dois, GAME OVER no mesmo frame.
- Pausa e END RUN espelhados; LEVEL SELECT → nova sessão: 41 checagens sem divergência.
- Um poke de 1 palavra no objeto do P1, só no B (frame ~800), foi detectado nos dois consoles no frame 816.

### Memória para o driver (05/12/2026)
**O heap não tem folga:**
- crt0 Psy-Q padrão: `.bss` em `800d21c8..800dc94c` (`_end`). O `__ramsize` em `800d0548` está em 8 MB (configuração de devkit), então o heap da BIOS (`InitHeap`) fica com um tamanho sem sentido, mas o jogo não usa esse heap.
- O alocador do jogo (`80071e40`, reinicializado a cada troca de modo pelos 8 chamadores de `80071e88`) usa a palavra `*800dc94c` = `800dc950` como base e `801fe000` como fim. São duas arenas: `[base, base+a0)` e `[base+a0, 801fe000)`, ~1,18 MB.
- Cada bloco tem um cabeçalho `{serial, tamanho<<4 | flags}` (bit 0 = em uso). O carregamento de arquivos usa o padrão "aloca, carrega, encolhe" (`8004d6a0`, em `8006f5ac`/`8006f758`).
- Na falha de alocação, `8004ce28` pinta a tela e trava em `8004ce4c`.
- Medido em 2P com `tools/heap_levels.py` (força a fase pelo handshake, `netlevel N`):
  - Warehouse: 104 KB livres;
  - School: 0 livres (algo ocupa o resto: com 32 KB a menos a School funcionou e só ocupou 32 KB a menos);
  - Mall: 12 bytes livres. Com a base do heap 32 KB acima (`reserve 32768`), **o Mall travou por falta de memória**.
- Conclusão: **o driver não pode tirar memória do heap.**

**Região escolhida: o buffer de texto da fonte de debug, `800d78a0..800dbca0` (17 408 bytes):**
- É o buffer de `FntOpen`/`FntPrint` da libgpu (`FntOpen` = `800915dc`). A única chamada fica em `800240d8`, uma linha de debug do carregamento (`L-%d, P1-%d, P2-%d, G-%d`).
  - Ela só roda se gp+0x628 (`800d16a8`) ≠ 0, um flag de debug que fica 0 no jogo normal. O driver vai desviar essa chamada (`80026f7c`) de vez.
- Teste: a região foi preenchida com canário nas duas instâncias e não sofreu nenhuma escrita durante demo, menus, partida 2P completa, RETRY e outra sessão (`canary`/`canarychk`).
- Está dentro do `.bss`, mas **a imagem do EXE contém esses bytes** (zeros no arquivo). O código do driver vai no próprio arquivo, sem crescer o EXE: dá para usar a injeção do mesmo tamanho do DUKE-NET.
  - O crt0 zera o `.bss` em `80091f9c..80091fb8` (`800d21c8..800dc94c`). Esse fim tem que virar `800d78a0`; o resto do `.bss` já é zero no arquivo.
- Alternativa, se faltar espaço: `tools/relocate_exe.py` grava um EXE maior no fim da imagem do disco e aponta o diretório ISO para ele (testado: a releitura bate). Só que o espaço extra teria que vir do heap, que não tem folga.

### Driver nativo (C, Psy-Q) e cabo emulado (05/12/2026)
**Código:** `patch/thps_link.c` (≈12 KB de código + ≈5 KB de bss, em `800d78a0..`, sobram 216 bytes da região).
- Camada de enlace igual à do DUKE-NET (`7E tipo corpo crc16 7E`, go-back-N janela 15, 'A' ack, 'P' presença com tag 8 = thps, 'B' boot id; o menor id é o host = P1).
- Mensagens: 'I' input, 'C' soma de consistência, 'X' aborto, 'H' hello do guest, 'G' config do host (717 bytes, aplicada na hora em que chega), 'L'/'Z'/'Y' pareamento e 'T' controle dos menus em link (ver "LINK 2 PLAYERS").
- Ganchos (`patch/build_patch.py`, EXE do mesmo tamanho): menu principal `8005e024`, cópia dos controles `80071098`, ReadPads do laço da partida `800268a4`, StartLevel `8005c374`, partida `80027038`, painéis de GAME OVER `80026760`/`80026770`, VSyncCallback `80071dfc`. Mais 3 palavras: fim do zero do `.bss` no crt0 e o desvio da linha de debug da fonte.
- O IRQ do SIO1 é registrado de novo quando o jogo chama ResetCallback.
- Cada sessão começa com `SeedRandom(0x12a6cc58)`, o mesmo valor do preparo da fase (`800259fc`). O RETRY não passa por ali, e o painel de GAME OVER e os menus rodam um número diferente de frames em cada console. Sem isso, o RETRY divergia já no frame 0.
- RETRY: toda partida sem StartLevel novo depois do handshake é RETRY da mesma config (`sess >= ready`). Antes só o primeiro RETRY funcionava.
- A soma de consistência ignora o `+0x1d8` dos skaters. É um ponteiro para o pool de objetos pequenos `801f0600..801f11ff`: o objeto apontado é igual nos dois consoles, mas depois de um RETRY fica em outro endereço, porque o painel e os menus alocam o pool em ordem diferente. Achado com retratos da RAM no início do RETRY (`snapat 800d9f0c`): RNG igual, e só esse campo diferia. O StartLevel recria o pool, por isso a sessão 1 nunca acusava nada.

**Cabo emulado (tudo em 127.0.0.1):**
```
PCSX-Redux A (SIO1 client) -> sio1pb.py :6821 -> netbridge --tcp-listen :6801 <-UDP 6811/6812-> netbridge :6802 <- sio1pb.py :6822 <- PCSX-Redux B
```
- O modo servidor do SIO1 do PCSX-Redux escuta em todas as interfaces, por isso não é usado. O modo cliente só fala Protobuf (`SIO1Mode` 0); `tools/sio1pb.py` traduz para bytes crus. `start_emulator.ps1 -Sio1Port N` liga o cliente sempre para `127.0.0.1` e desliga o servidor.
- **Armadilha do emulador:** se o IRQ do SIO1 dispara com mais de 8 bytes na fila, o PCSX-Redux descarta a fila inteira (`SIO1::scheduledCallback`). Uma rajada TCP de um quadro inteiro sumia (os beacons de 6 bytes passavam, os quadros 'D' de 11+ não). O `sio1pb.py` entrega 2 bytes a cada 0,5 ms (thread com `time.sleep`). Ainda sobram CRCs ruins quando o console demora a atender o IRQ (carregamento); a retransmissão cobre. No hardware real os bytes chegam a 115200 baud, um por vez.

**Resultados (`tools/native_test.py`, `tools/to_menu.py`):**
- (Resultados da versão com menus espelhados, já substituída pelo LINK 2 PLAYERS; ver a seção seguinte.)
- Teste final, com boot pela imagem do CD injetada (BIOS → `SYSTEM.CNF` → EXE, sem `-exe`):
  - sessão 1 pelos menus reais: 2692 frames, 169 checagens, 0 divergências, GAME OVER nos dois (fim = 1). Viewport única em cada console, relógio igual;
  - RETRY → sessão 2: 50 checagens (~800 frames) sem divergência;
  - aborto na sessão 2: RNG do guest alterado → divergência no frame 800, os dois consoles saem da sessão (fim = 3) e mostram GAME OVER;
  - RETRY depois do aborto → sessão 3 limpa: 53 checagens sem divergência.
- Lentidão no emulador: 2 minutos de partida levaram ~3,5 min reais. O limite é a vazão do `sio1pb.py` (~4 KB/s) mais as retransmissões, não o protocolo.

### Item LINK 2 PLAYERS no menu principal (05/12/2026)
No hardware real, o espelhamento dos menus falhava: o PS1 virou guest, o controle dele valia só como P2 em todo lugar (não passava vídeos nem o menu principal), e os menus dessincronizavam (skater diferente em cada tela). Substituído por um item novo:
- **Menu principal:** `th_mainmenu` substitui `8005e754` (chamado em `8005e024`). Replica o original (ReadPads, flag `800d1d2c`, menu genérico `8005e0e0`, despacho da tabela `800a1f9c`) com 7 itens: LINK 2 PLAYERS entra depois de 2 PLAYERS. O item 0 continua CAREER MODE, porque o timer de ociosidade do menu genérico só liga com ele.
  - O argumento é um caminho de menus em nibbles (`8005e09c`): depois de uma partida o jogo volta direto a um submenu. Com caminho, o menu não aparece e os códigos originais são despachados sem remapear.
- **Fora do link, cada console usa o próprio controle** (vídeos, título, menus, 2 PLAYERS local). O cabo ligado não muda nada até alguém escolher LINK 2 PLAYERS.
- **Pareamento:** tela "WAITING FOR PLAYER" (menu genérico de 1 item, com callback por frame do driver). Cada lado manda 'L' com o número da sua rodada (0 = saiu). O host manda 'Z' com a rodada do guest; o guest, se ainda espera essa rodada, responde 'Y' e fecha; o host fecha ao receber 'Y'. Triângulo sempre sai: se o guest já tinha respondido 'Y', o 'L' 0 do host o devolve aos controles locais. Para sair do menu, o callback põe `800d1cb8` = 1 (o laço do menu devolve 1638) e o driver zera de novo. Os dois entram no menu de 2 PLAYERS (`8005ea00`).
- **Menus em lockstep:** cada leitura de controle (`th_padcopy`) é um tick. Cada lado manda 'T' (época, tick + 6, pad) e espera o 'T' do outro para o tick atual; porta 1 = pad do host, porta 2 = pad do guest, nos dois consoles. Os 6 primeiros ticks são neutros. Atraso de 6 ticks (não 2, como na partida): com 2, o cabo emulado dava ~13 ticks/s; com 6, ~2x mais.
  - Suspenso do StartLevel até a partida (carregamento e "PRESS X": cada um aperta X no próprio console; o início da sessão é a barreira). Volta no fim da sessão (GAME OVER, menus pós-partida, RETRY), com época nova. Depois de um desync também volta: os dois saem pelo mesmo caminho de time-up, e o RETRY ressemeia tudo.
  - Épocas: pareamento usa `0x80 | rodada` (rodadas 1..127), fim de partida `ep + 1` em 0..127; duas corridas seguidas nunca têm a mesma época. O anel de ticks não é zerado: os primeiros 'T' do outro podem chegar antes de o host sair da tela de espera. Zerar no início travava os dois no menu 2P quando o host entrava primeiro (cada um esperando o tick do outro).
  - O menu principal sem caminho encerra o link (os dois chegam lá no mesmo tick). Peer perdido ou 'L' 0 do outro durante a espera: menus locais.
  - O handshake e a sessão só acontecem dentro do fluxo de link: 2 PLAYERS local com o cabo ligado continua local.
- Espaço: sem o espelhamento, o buffer de envio caiu para 128 bytes (mensagens grandes saem direto da origem), o anel de RX para 1 KB, `RING` para 32 e as somas em voo para 8.
- **Limitações:** só o P1 (host) navega os menus de um jogador só (níveis, modo), como no 2P normal. O host é o console com o menor boot id, não quem escolheu LINK primeiro. Se os dois consoles tiverem desbloqueios diferentes (memory card), os menus podem divergir; a config da partida vem do host de qualquer forma ('G').

**Teste (`tools/native_test.py`, duas instâncias, cabo emulado):**
- Pareamento → TRICK ATTACK → skaters (P2 escolhido no guest) → pranchas → pista: telas idênticas nos dois.
- Sessão 1: 2728 frames, 171 checagens, 0 divergências, GAME OVER nos dois; menu pós-partida igual nos dois.
- RETRY → sessão 2: 36 checagens limpas. RNG do guest alterado → divergência no frame 577 nos dois (fim = 3).
- RETRY depois do aborto → sessão 3: 42 checagens limpas. Nenhum reset do link.
- `tools/unlock_test.py`: desbloqueáveis e vibração em link (depois de `to_menu.py`).
- `tools/pair_test.py`: triângulo na espera, host primeiro, guest primeiro e saída de volta ao menu principal (as duas vezes): tudo certo. Depois da correção das épocas, o fluxo completo de novo: sessão 1 com 2927 frames e 183 checagens limpas, RETRY limpo, divergência forçada no frame 769 nos dois, RETRY depois do aborto limpo.
- Nos testes automáticos, o timer de ociosidade do menu principal (1600 ticks em `800d1cb0`, só zera com o cursor) levava uma instância parada para o título/demo e engolia os toques; os scripts agora escrevem um valor grande nele antes de escolher LINK.
- Repetido com boot pela imagem `cd_patched` nova: sessão 1 com 2795 frames e 175 checagens sem divergência; RETRY com 40 limpas; divergência forçada detectada no frame 657 nos dois; RETRY depois do aborto com 40 limpas.
- Os resets de link no boot do emulador (1 a 5) são o desempate de boot id: as duas instâncias bootam idênticas e sorteiam o mesmo id. Acontecem antes de qualquer menu. Num console real os ids diferem.

### Imagem para hardware real (05/12/2026)
- `cd_patched\Tony Hawk's Pro Skater.cue/.bin`: cópia da imagem original com o `SLUS_008.60` trocado pelo `build/thps_net.exe`, nos mesmos 411 setores (13 mudaram, todos dentro do arquivo, LBA 24..434), EDC/ECC recalculado. O original em `Y:` não é tocado.
  - Gerada com `python -I Z:\Claude\DUKE-NET\tools\inject_exe.py "Y:/Arcade/playstation/Tony Hawk's Pro Skater.cue" cd_patched SLUS_008.60 build/thps_net.exe`. Antes de gravar, o script confere o EDC/ECC recalculado contra os setores originais; depois, relê o arquivo.
  - SHA1 (tipo do controle preservado, 2026-12-06): EXE `fba14b8cbbe503040f713671dcf145fc85f7edee`, `.bin` `e15de492ce52c9a50b137b45226f82b5fde6741a`.
  - Bug corrigido nessa versão: no PS1 real, pareado, o controle do PS1 não respondia (o emulador recebia só 'nenhum botão' mesmo com X seguro). `set_pads` grava o tipo 41 (digital) na tabela de controles do jogo; o PadCopy do jogo (`80070e5c`) reinicia o controle (`80096070`/`80096050`) quando o tipo da tabela difere do tipo do controle. Com um DualShock (tipo 73) isso acontecia a cada leitura. Agora `th_padcopy` devolve o tipo real à tabela antes do PadCopy. O emulador usa controle digital (41), por isso nunca apareceu nele; não consegui reproduzir o tipo 73 no PCSX-Redux (o modo analógico dele só liga por uma tecla). `analysis/pad_test.py` confere o controle de cada console chegando ao outro nos menus ligados.
  - SHA1 (memória de menu igualada, 2026-12-06): EXE `6c4a64d87bec57e52f3ef1c774a6375e89c3d791`, `.bin` `ab6f3cad2ee327ab98002b2f4756ba9a0aebeed7`.
  - Bug corrigido nessa versão: um console vindo de uma partida 2 players local guarda em `800A7068` (12 bytes: skater P1/P2, prancha P1/P2, ..., pista em +8) as escolhas dessa partida, e os menus de seleção começam com o cursor nelas. Em link cada console partia de um cursor diferente: um mostrava skaters/pranchas diferentes do outro e, na seleção de pista, um carregava o mapa e o outro ficava parado (o primeiro então esperava para sempre no aperto de mão do StartLevel; fechando a bridge, ele desistia e jogava sozinho). Agora, ao parear, o host manda a sua memória de menu (mensagem 'M', antes do 'Z') e o guest a copia. Testado com a sobra plantada no guest e no host (native_test): mesmos skaters nos dois. `CFGMAX` baixou para 720 (a maior mensagem, 'G', tem 717) para caber no espaço.
  - SHA1 (menus em link com CD lento + volta ao menu, 2026-12-09): EXE `e2f3f2b9192c6072c6f24fb2cc0b60c2b413dc8b`, `.bin` `78becef053210f58e67d0f6edbc58de64a8686b0`.
  - Bug corrigido nessa versão (PS1 real × emulador): ao entrar na seleção de skaters o PS1 carrega do CD e um botão apertado nesse tempo chegava ao emulador mas não ao PS1; na seleção de pista só dava certo apertando X nos dois ao mesmo tempo. Causa (log das chamadas do ReadPads, `sites` no probe.lua): o passo de streaming do CD (`8004cc18`) lê o controle a cada quadro enquanto uma leitura está em curso (`8004cce8`), e cada leitura era um tick dos menus em link. O número dessas leituras depende do drive (41 × 29 no mesmo teste), então os ticks ficavam desalinhados. Na pista, um console aceitava o X e ia para o StartLevel (parava de mandar ticks), e o outro ficava esperando para sempre.
    - As leituras do passo do CD (gancho `th_cdpads` em `8004cce8`) não são ticks: a tabela de controles fica como o último tick deixou.
    - Cada tick 'T' leva um flag "calmo" (sem trabalho de CD, `800d1afc` = 0, há `CALM` = 20 ticks). Os botões só valem num tick em que os dois consoles estavam calmos; os dois decidem com os mesmos dois flags. Logo depois de um carregamento o controle fica ignorado por ~1/3 s.
    - Link caiu nos menus (peer sumiu, mensagem 'Q' do outro lado, ou 10 s sem tick do outro): manda 'Q', sai do fluxo do link e liga `800d1cb8` (todas as telas de menu saem com 1638); `th_mainmenu` pega a volta e mostra o menu principal. StartLevel esperando o outro também desiste com 'Q' (joga local, como antes com o peer sumido).
    - Para caber, `RXSIZE` baixou para 256 (anel cheio: o quadro não recebe ack e o outro lado reenvia).
    - Testado nos dois emuladores: partida completa (2980 frames, 187 checagens, sem desync) + RETRY; derrubando uma bridge na seleção de skaters, os dois voltam ao menu principal e ele responde. A lentidão do CD do PS1 não dá para reproduzir no emulador: falta o teste no hardware.
  - SHA1 (partida não fica presa esperando, 2026-12-09): EXE `d3cc6a39aa120a99ee9dd52221302b967693c3b9`, `.bin` `9b0df565feb2f0df04707f7b8e0e4a4781f78071`.
  - Bug corrigido nessa versão (PS1 real × emulador via servidor): o emulador congelava no meio da partida e o PS1 mostrava a partida encerrada. RAM do emulador (WebServer local, só leitura): sessão ativa, parado no gate esperando o input do PS1 (frame 1790; numa vez anterior, 1086), link vivo (só presença/ack chegando, nenhum dado), nenhum 'X' recebido. O PS1 tinha desistido sozinho por "peer sumido" (2 s sem ouvir o emulador), e nesse caso o aborto não avisava o outro lado; o emulador, ouvindo a presença do PS1, esperava para sempre. Quando o link enfim caía, o emulador seguia local e pausava por falta do controle 2 (o PAUSED visto antes).
    - `PEER_TIMEOUT` 2 s → 5 s (caminho pela internet e emulador no PC têm soluços).
    - Gate: 10 s (`GATE_STUCK`) sem o input do outro com ele presente = aborto, e o aborto avisa o outro ('X') se o link ainda estiver de pé.
    - Testado: partida em link, aí o byte de sessão do guest é trocado (os dois seguem presentes mas sem casar inputs): os dois desistem em ~10 s e vão para o GAME OVER. Partida completa normal também.
    - Ainda não se sabe por que o PS1 ficou 2 s sem ouvir o emulador (o emulador retransmitia ~5% dos quadros nessa direção).
  - SHA1 (desempate do boot id corrigido, 2026-12-06): EXE `e372dfed389f728b9de4dc9b71dc732c32fb8de1`, `.bin` `08f3d1bba1e18105832cec6e3e77954a73b1c74f` (15 setores mudaram).
  - Bug corrigido nessa versão: quando os dois consoles tinham o mesmo boot id, os dois trocavam para `id*37+11`, o mesmo id novo, e empatavam de novo para sempre (link reiniciando ~13 vezes/s, papel alternando, nunca pareia). Visto no PS1 real <-> emulador do usuário, lendo a RAM do emulador: ids 192 -> 203 -> 98 -> 53. Agora o id novo vem do root counter no momento do empate (diferente em cada console). `analysis/tie_test.py` força o empate simultâneo nas duas instâncias: 5/5 resolvem em 1-2 reinícios.
  - **Emulador ligado a um PS1 real:** o SIO1 do PCSX-Redux descarta a fila de recepção se houver mais de 8 bytes no IRQ (ver "Armadilha do emulador"). Com `netbridge --tcp-connect` direto no servidor SIO1 (Raw), o quadro inteiro chega de uma vez: os beacons de 6 bytes passam (os dois se veem), mas nenhum quadro de dados do PS1 entra no emulador, e o pareamento nunca fecha. Use a cadeia com ritmo: emulador em SIO1 client (Protobuf) para `127.0.0.1` → `sio1pb.py` → `netbridge --tcp-listen 127.0.0.1:PORTA`. Ela também não abre porta para a rede (o modo servidor do SIO1 escuta em todas as interfaces).
- Emulador em SIO1 server/Raw ligado a `netbridge --tcp-connect` (a montagem do usuário, PS1 real <-> emulador): com `--tcp-connect` o netbridge agora entrega os bytes ao emulador 2 por vez, 0,25 ms entre eles (8 KB/s, abaixo dos 11,5 KB/s de um cabo a 115200), sozinho quando os frames do emulador trazem a tag do THPS (`--pace auto`, o padrão; `--pace on`/`off` força). Os outros jogos (Duke etc.) continuam recebendo o frame inteiro, como antes: com o pacing ligado para todos o multiplayer do Duke caía do lado do emulador. A fila tem limite de 1 KB (~0,13 s): se o console manda mais rápido que isso, os frames mais antigos são descartados inteiros (a camada de link reenvia) em vez de o atraso crescer sem fim; a linha de stats do bridge mostra `paced: backlog N, dropped N`. Sem isso o PCSX-Redux descarta todo frame com mais de 8 bytes e o guest fica em WAITING FOR PLAYER. Testado em 2026-12-06 com a instância A em server/Raw (porta 6798) + netbridge com pacing e a B pelo sio1pb: `pair_test.py` 0 falhas; o mesmo teste sem pacing falha nas duas rodadas de pareamento.
- Boot pela imagem no PCSX-Redux (`start_emulator.ps1 -PatchedDisc`): o driver está na RAM e o teste completo passa (ver acima).
- Uso: gravar o mesmo `.cue/.bin` para os dois consoles (CD-R num console que roda cópias, ou um ODE). Ligar os dois pelo cabo link oficial, ou cada console num adaptador serial com `netbridge.py --serial COMx --hdlc --peer ...`. O driver deixa DTR/RTS sempre ligados e roda a 115200 baud.
- Cada console joga normal com o próprio controle. Para jogar pelo cabo: os dois escolhem LINK 2 PLAYERS no menu principal; quando o outro também escolher, os dois entram no menu de 2 PLAYERS juntos. O host (P1) escolhe o modo e a pista; o guest escolhe o skater do P2. No "PRESS X" depois do carregamento, cada um aperta X no próprio console.

### Desbloqueáveis: mapa e espaço (10/12/2026, só mapeado, nada aplicado)
Ideia: liberar tudo só durante o LINK 2 PLAYERS e devolver o estado original ao sair.
- **Carreira:** `800A6844`, 2512 bytes (é o bloco que vai para o memory card; 1ª palavra 0x60299). Em `+8` (`800A684C`): 11 skaters x 14 bytes = fitas, 3 contadores de medalhas, 10 bytes de bits por fase. Total 154 bytes.
- **Officer Dick (índice 10):** aparece se qualquer skater tem 30 fitas ou mais (`8005683c`, flag `800D1C20`). `800D1C24` guarda o valor anterior: quando vai de 0 para 1, o cursor do skater pula para o Dick. Tem que ficar igual nos dois consoles, senão os menus começam diferentes.
- **Pranchas:** fitas do skater >= byte `+92+32*n` da entrada em SKTAB (0/0/3/7/10/15/21).
- **Fases:** fitas/medalhas das palavras 15/16 da tabela `800A5398` (120 bytes por fase). No 2P as 5 primeiras já vêm liberadas; Downhill Jam, Burnside, Streets e Roswell dependem da carreira.
- **`800BF2C8` (10 words) só acumula:** no 2P, devolver só os 154 bytes deixa as fases abertas. Tem que salvar e devolver também (cabe em 10 bits).
- **Private Carrera:** não é mais um skater, é um código (`80035dc8`) que troca a entrada do Officer Dick em SKTAB. Fora do plano.
- `80060854` é um menu oculto do jogo ("GET ALL TAPES" / "UNLOCK OR LOCK LEVELS", flag `800D1708`); o "GET ALL TAPES" grava por skater 50/10/10/10 e dez 0xFF.
- **Gravação no cartão:** `800145cc`. O menu de fim de partida 2P (RETRY, LEVEL SELECT, EQUIPMENT SELECT, WATCH REPLAY, QUIT) não tem opção de salvar.
- **Teste na instância A (1 emulador, 2P local, imagem atual):** valores do "GET ALL TAPES" gravados na RAM: Dick, pranchas e as 9 fases liberados; Roswell, Streets, Burnside e Downhill Jam carregaram em 2P. Devolvendo os 154 bytes e `800BF2C8`, bloqueou de novo. Não testado em link nem em console.
- **Espaço:** a região do driver tem só 40 bytes livres. Código morto do jogo: `8005E754..8005E8DF` (menu principal original, 396 bytes, sem chamador depois do patch) e `80060854..800609C7` (menu oculto, 372 bytes; o `case 7` de th_mainmenu ainda o referencia e precisa sair). Total 768 bytes; o backup precisa de uns 160.

### Desbloqueáveis em link e vibração: aplicados (10/12/2026)
- **Desbloqueáveis (`unlock()`):** ao parear, guarda carreira (154 bytes), `800BF2C8` (40) e `800D1C24`, e grava os valores do "GET ALL TAPES". `lf_end()` devolve tudo (QUIT, queda, partida local).
- **Vibração (`th_rumble`, no lugar de `8002f8f0`, 10 chamadas):** em link, a porta 1 recebe só a vibração do jogador local, e a porta 2 fica parada. A opção de vibração consultada é a do P1 de cada console. Fora do link, igual ao original.
- **Carreira apagada na queda (bug antigo):** sair dos menus por EXITMENUS faz o jogo chamar `80010000` (zera a carreira) e reler o cartão. `th_newcareer` (`8005bc24`) pula isso quando a saída é por queda do link.
- **Código morto usado como RAM** (zerado pelo build_patch.py, lista DEAD): `8005E754` (buffers RX/TX), `80060854` (backup, checagens, ts/tls), `8002F8F0` (tk/tp/tl). Driver: 16 bytes livres.
- **Testes** (2 emuladores em link, `tools/unlock_test.py`, carreiras diferentes de propósito): Dick, 9 fases, partida em Roswell sem divergência, vibração exata por porta, carreiras devolvidas byte a byte depois do QUIT e da queda nos menus; repetido dando boot pela imagem. `native_test.py --poke 1` passou. 2P local: vibração nas duas portas. Não testado em PS1 real.
- EXE `f36c3e81af62df832a9bef58d42c0325ae2d8a16`, bin `09e5bc6a9615257ed078edcdb182a036686e02ab`. EXE anterior: `build/thps_net_prev.exe`.

## Falta descobrir
1. ~~Relógio da partida~~ e ~~campos globais~~: resolvido. São música e som (ver acima).
2. ~~O relógio segue `vbB`~~: confirmado no teste com duas instâncias. Falta achar a variável e a regra de fim de partida.
3. ~~Viewport local~~, ~~onde o split monta as viewports~~ e ~~duas instâncias trocando inputs~~: resolvido.
4. ~~Leituras de `801f0dc8`/`801f0f08`~~: são render, ou o teste ignora o bit.
5. ~~Região livre na RAM~~: `800d78a0..800dbca0` (17 KB, buffer da fonte de debug, já dentro do EXE). O heap não tem folga (ver acima).
6. ~~K combinado~~, ~~fim da partida~~, ~~handshake~~, ~~opções do modo~~, ~~RETRY~~, ~~checagem de consistência~~ e ~~seleção do P2 nos menus~~: resolvido (ver acima).
   - Divergência: aborta a partida nos dois consoles (ver acima).
7. ~~Controle local de verdade pelo SIO1~~: resolvido pelo driver nativo (ver acima).
8. Testar no hardware real com a imagem `cd_patched` (ver "Imagem para hardware real") e medir a vazão real do cabo.
10. Partida remota PS1 (outra casa) x emulador, 09/12/2026, sessão 6: no frame 850 o PS1 ficou ~10 s sem os dados do emulador, abortou e mandou 'X' (o emulador recebeu: desync=abort=851, abort_local=0). O emulador voltou ao menu (lm=0, EXITMENUS=1), com tudo o que enviou confirmado pelo PS1. O PS1 ficou congelado na pista com a música tocando e o controle sem resposta, mandando só presença. Fechar a bridge da COM3 não destravou: não era uma espera do driver (todas saem sem o peer), foi travamento de verdade depois do aborto. Causa desconhecida. Em aberto também: por que os dados emulador -> PS1 atrasam ~10 s (retransmissão ~4% nesse sentido).
9. ~~Vibração cruzada~~: corrigida em 10/12/2026 (ver "Desbloqueáveis em link e vibração"), falta confirmar no PS1. na partida linkada (relatado pelo usuário em 09/12/2026, correção adiada a pedido dele). Causa confirmada pelo usuário: o jogo manda a vibração de cada jogador para a porta do mesmo número. No console que é P2, o controle físico está na porta 1, então ele vibra com os eventos do P1 (o remoto), e os do P2 vão para a porta 2 vazia. Com um controle na porta 2 de cada console, ele vibra (usuário, 09/12/2026): o jogo vibra as duas portas nos dois consoles, como no 2P local. Correção provável: em cada console, a porta 1 recebe só a vibração do jogador local (no guest, a do P2) e a porta 2 fica parada.

## Ferramentas
- `tools/extract_disc.py`: inventário e extração.
- `tools/scan_exe.py`: stubs da BIOS e constantes.
- `tools/callers.py EXE ADDR...`: chamadas `jal`/`j` para um endereço.
- `tools/dataxref.py EXE ADDR...`: acessos `lui`+offset a endereços de dados.
- `tools/viewport_test.py FRAMES PERTURB [K]`: split vs viewport única (P1/P2).
- `tools/handshake_test.py FRAMES DELAY PERTURB [P2_SKATER] [--from-match]`: handshake pelos menus reais + lockstep.
- `tools/session_test.py DELAY PERTURB [CHK] [S2_SECONDS]`: fluxo completo pelos menus (A=P1, B=P2), duas sessões (RETRY).
- `tools/heap_levels.py [--reserve BYTES] [LEVEL ...]`: heap livre por fase em sessões 2P (e teste de reserva com canário).
- `tools/relocate_exe.py ORIG.cue OUT_DIR NEW_EXE`: põe um EXE maior no fim da imagem do disco.
- `tools/link_test.py FRAMES DELAY PERTURB [K|a] [STATE]`: lockstep A+B por arquivos (`a` = K combinado por frame).
- `patch/build_patch.py ORIG_EXE OUT_EXE`: monta `build/thps_net.exe` com o driver.
- `tools/start_emulator.ps1 -PatchedExe thps_net.exe -Sio1Port 6821`: instância com o EXE do driver e o cabo (cliente SIO1 só para 127.0.0.1).
- `tools/sio1pb.py --listen 6821 --bridge 6801`: Protobuf do SIO1 do PCSX-Redux <-> bytes do netbridge, com ritmo.
- `tools/to_menu.py`: leva as duas instâncias ligadas até o menu principal (START nas duas).
- `tools/pair_test.py`: pareamento em todas as ordens, cancelamento e saída.
- `tools/native_test.py [--s2 S] [--poke 1] [--paired]`: driver nativo, LINK 2 PLAYERS nos dois, fluxo completo pelos menus, RETRY, aborto e RETRY.
- Disassembler: `Z:\Claude\DUKE-NET\tools\mipsdis.py`.

## Reenvios locais na bridge (10/12/2026)

Sem CD novo: a mudança é só em `NETBRIDGE/netbridge.py` (commit 705c558; a pasta antiga virou `PSXDOOM-RE/tools/netbridge_antigo`, com o backup `netbridge.py.bak_localarq`), só para os jogos em `ARQ_GAMES` (thps).

- **`LocalArq`:** a bridge guarda os últimos 16 quadros 'D' entregues ao seu console e acompanha os acks dele. Quadro perdido entre a bridge e o console é repetido dali mesmo, sem esperar a volta pela internet; o ack repetido fica retido, para o outro console não reenviar a janela toda. Quadro que nunca chegou à bridge: o ack passa e a recuperação é a dos consoles. Cada bridge ajuda só o seu console e não depende da versão da outra.
- **Porta serial:** o THPS passa a usar 117647 (a taxa real do PS1; volta a 115200 se o adaptador errar mais) e 8 bytes a cada 2 ms (a FIFO do SIO1 tem 8 bytes; uma rajada maior se perde se o jogo fica ~0,7 ms com as interrupções fechadas).
- **Armadilha corrigida durante o teste:** um quadro da numeração anterior guardado na bridge era repetido quando a sequência dava a volta (256) e o console o aceitava como dado novo. `store()` e a limpeza a cada ack impedem isso. Os emuladores não mostraram o erro; `test/test_localarq.py` sim.
- **Testes:** `python -I test/test_localarq.py new 3 60 3 --sim-loss 20 --sim-console-loss 5` (portas COM simuladas, FIFO de 8 bytes, reinício de console; confere os dados em ordem). Nos emuladores, 25 ms por sentido: reenvios dos consoles por partida 836/881 -> 31/31, a mesma partida em ~140 s em vez de ~300 s, desync 0.
- **Confirmado no PS1 real (relato do usuário, 10/12/2026):** duas partidas remotas, a outra casa em rede de celular roteada por wifi, sem travamentos, "parecia uma partida local". Contadores dessas partidas não coletados. A causa exata das perdas lá não foi medida (rajada na FIFO é a hipótese). A linha `--stats` mostra `console: N frames, repeated here X, acks held, not received Y`: X alto = perda entre a bridge e o PS1; Y alto = perda na internet.
- Desligar: `--no-local-arq`.
