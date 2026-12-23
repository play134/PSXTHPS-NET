# PSXTHPS-NET — Tony Hawk's Pro Skater 1, 2, 3 e 4 online (PS1)

Patches que acrescentam um modo **LINK 2 PLAYERS** aos quatro Tony Hawk's Pro Skater de PlayStation. Dois consoles (ou emuladores) jogam o multiplayer de 2 jogadores **pela internet**, cada um com o próprio skater em **tela cheia**, em vez da tela dividida.

| Jogo | CD (USA) | Etiqueta no netbridge | Testado |
|---|---|---|---|
| Tony Hawk's Pro Skater | SLUS-00860 | `thps` (8) | emu × emu e PS1 real × emu |
| Tony Hawk's Pro Skater 2 | SLUS-01066 | `thps2` (11) | emu × emu e PS1 real × emu |
| Tony Hawk's Pro Skater 3 | SLUS-01419 | `thps3` (12) | emu × emu e PS1 real × emu |
| Tony Hawk's Pro Skater 4 | SLUS-01485 | `thps4` (13) | emu × emu e PS1 real × emu |

Nenhum dos jogos usa o cabo link original: o driver serial é novo, escrito em C (Psy-Q) e injetado no executável original. Nenhum arquivo dos jogos é distribuído aqui.

## Download

Baixe o patcher em **[Releases](https://github.com/play134/PSXTHPS-NET/releases)** e arraste o `.cue` do seu CD para cima do `PSXTHPS-NET-patcher.exe`. Ele descobre qual dos quatro jogos é, confere se o CD é a versão USA original, aplica o patch e grava uma cópia numa pasta nova. O CD original não é alterado. O pacote contém só as diferenças do patch.

## Como jogar

1. Os dois consoles rodam o CD com patch.
2. Cada console fala serial com um PC rodando o **[netbridge](https://github.com/play134/netbridge)**, que junta os dois jogadores pelo servidor de pareamento:
   ```powershell
   python netbridge.py --serial COM3 --server SERVIDOR:51134
   ```
   No emulador ([PCSX-Redux](https://github.com/grumpycoders/pcsx-redux), SIO1 em modo Raw), troque `--serial COM3` por `--tcp-connect 127.0.0.1:PORTA`. O bridge reconhece o jogo sozinho, então um THPS nunca é pareado com outro THPS diferente.
3. No menu principal, escolha **LINK 2 PLAYERS** (no THPS 1, um item novo logo depois de 2 PLAYERS; no 2, 3 e 4, dentro de 2 PLAYER) e espere o outro jogador.
4. O host (P1) escolhe modo e fase; os dois escolhem o próprio skater. Cada um joga com o próprio controle.

**Console real:** adaptador USB-serial de 3,3 V, cabo de 3 fios (TX, RX, GND), 117 647 baud. Detalhes no README do netbridge.

## Como funciona

- **Lockstep de inputs:** cada console manda só os botões de cada frame. Os dois simulam a mesma partida com um atraso fixo de alguns frames, que esconde a latência da internet.
- **Tempo virtual:** a física e o RNG andam pelo número de frames, não pelo relógio, para os dois consoles ficarem idênticos mesmo com um mais lento (leitura de CD, por exemplo).
- **Uma viewport por console:** o jogo continua achando que é a partida de tela dividida, mas cada console desenha só o próprio jogador, em tela cheia.
- **Checagem de consistência:** um checksum do estado dos skaters vai pelo link; se os consoles divergirem, a sessão é encerrada nos dois.
- **Camada de link:** quadros `7E tipo corpo CRC16 7E` com go-back-N (janela de 15 quadros), a mesma do PSXDUKE3D-NET. O netbridge repete localmente quadros perdidos pelo FIFO do PS1 (LocalArq).
- **Menus em link:** seleção de skater, handicap e fase em lockstep; skaters secretos e todas as fases ficam liberados durante o link, e os desbloqueios de cada jogador voltam ao sair.

Modos testados em link: Trick Attack, Graffiti, Tag, HORSE, Free Skate, RETRY e a volta aos menus. A versão atual usa controle digital, e skaters e parques criados no editor não vão no link.

Os detalhes de cada jogo (endereços, ganchos, testes e bugs encontrados) estão no `STATUS.md` de cada pasta.

## Compilar

Requisitos: Psy-Q SDK em `C:\psyq`, Python 3 e o seu CD (bin/cue).

```powershell
cd thps2
python -I tools\extract_disc.py "C:\caminho\Tony Hawk's Pro Skater 2.bin" analysis\extracted
python -I patch\build_patch.py analysis\extracted\SLUS_010.66 build\thps2_net.exe
```

O `build_patch.py` confere o SHA-1 do executável original e cada ponto de gancho antes de gravar. O mesmo vale para `thps1` (`SLUS_008.60`), `thps3` (`SLUS_014.19`) e `thps4` (`SLUS_014.85`).

## Organização

| Pasta | Conteúdo |
|---|---|
| `thps1/` … `thps4/` | `patch/` (driver `*_link.c`, linker e `build_patch.py`), `tools/` (análise, emulador e testes) e `STATUS.md` |
| `release/` | `make_release.py` gera o patcher único (`dist/PSXTHPS-NET-patcher.py`) a partir dos executáveis compilados |
| `sync_from_work.py` | Copia das pastas de trabalho o que é publicado |

## Créditos

- **play134**: engenharia reversa, drivers de link e netbridge. YouTube: [@play134](https://www.youtube.com/@play134).
- **grumpycoders**: [PCSX-Redux](https://github.com/grumpycoders/pcsx-redux), usado em todos os testes.

Tony Hawk's Pro Skater é marca da Activision. Este projeto não contém nem distribui arquivos dos jogos.
