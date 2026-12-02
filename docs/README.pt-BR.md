# PSPRecomp (fork with game ports)

[English](../README.md) | **Português (Brasil)**

**Download:** [Windows](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-windows.zip) (código-fonte + `Launcher.exe`: descompacte e abra `Launcher.exe`) · [Linux](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-linux.zip) · [macOS](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-macos.zip) (só código-fonte, quebras de linha LF, sem launcher: compile como diz [LINUX_MACOS.md](LINUX_MACOS.md); não testado).

Fork do [jessicanataliagta/PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp) com perfis de jogos em
[`profiles/`](../profiles/) e um launcher que compila e inicia esses jogos a partir do **seu próprio disco**. Nenhum conteúdo de jogo (imagem de disco,
executável, dados ou código gerado) está neste repositório.

## Como jogar

Windows 10/11 x64. Cerca de 15 GB livres e de 30 a 90 minutos para a primeira compilação.

1. Obtenha este repositório, de um destes jeitos:
   - `git clone --recurse-submodules https://github.com/batatinhafcbatatinha-pixel/PSPRecomp.git`, ou
   - **Code > Download ZIP** e descompacte.
2. Execute **`Launcher.cmd`** (na primeira vez ele baixa o `Launcher.exe` das
   [releases do port-installer](https://github.com/batatinhafcbatatinha-pixel/port-installer/releases)).
3. Clique em **CHOOSE ISO...** e escolha a imagem do seu UMD (`.iso`). O jogo é reconhecido pelo disco.
4. Confirme **Install**. O launcher instala o que estiver faltando (Python, llvm-mingw, CMake, Ninja),
   copia e confere os arquivos do jogo, descriptografa o seu `EBOOT.BIN` no seu PC (para isso ele baixa e compila o
   [pspdecrypt](https://github.com/John-K/pspdecrypt); nada dele está neste repositório), traduz o código do jogo
   e seus overlays de código, baixa o FFmpeg 7.1 e compila. Etapas já concluídas são puladas na próxima vez. Log: aba **Install** e
   `profiles/<game>/setup-log.txt`.
5. **PLAY**.

| Jogo | Disco | Estado |
| --- | --- | --- |
| Grand Theft Auto: Chinatown Wars ([`profiles/ctw`](../profiles/ctw/)) | PSP, USA (ULUS-10490) | chega ao gameplay (introdução, primeira missão, direção) na build de desenvolvimento; o launcher agora executa as mesmas etapas, mas uma instalação completa pelo launcher ainda não foi testada |

Este disco exato tem um perfil (conferido por SHA-256, veja `profiles/ctw/installer.json`).

**Qualquer outro disco de PSP** passa pelo caminho genérico ([`profiles/generic`](../profiles/generic/README.md),
[`tools/pspport`](../tools/pspport/pspport.py)): o launcher o mostra como **BUILD (GENERIC)**, descriptografa o seu EBOOT no seu
PC, traduz e compila com o host de PSP que o perfil ctw usa, sem código específico do jogo. Jogos sem perfil
podem não funcionar ou parar em algum ponto; jogos que carregam overlays de código dos próprios arquivos (como Chinatown Wars)
precisam de mais do que o caminho genérico oferece por enquanto. Testado até agora: GTA: Liberty City Stories (ULUS-10041) traduz e compila.

Chinatown Wars mantém a maior parte do código do jogo em overlays (`OVERLAYS.PAK`) que ele carrega sob demanda. O launcher
os traduz com antecedência usando `psp_recomp --overlay` (`profiles/ctw/tools/make_ctw_overlays.py` os grava em
`build/overlays`, `regen_overlays.py` os traduz para `build/ovlgen`, `build-native.cmd` os compila). Limitações
conhecidas: o stencil buffer do PSP não é emulado (as poças de luz dos postes de rua
podem aparecer erradas), o bloom é ignorado no DirectX 12, uma pausa pontual de cerca de dois segundos depois das logos, pequenos engasgos
enquanto uma nova parte da cidade é carregada (o jogo descomprime seções do mapa na thread principal; uma inflate nativa
escrita a partir da RFC 1951 ainda está por fazer, veja `docs/SOURCE_PROVENANCE.md`) e nenhum menu de configurações dentro do jogo.

## Diferenças em relação ao upstream

- `profiles/ctw`: perfil de GTA: Chinatown Wars (host, HLE, renderizador DX12, configuração), etapas de instalação e script de execução
- launcher + instalação/compilação/execução com um clique (`Launcher.cmd`, submódulo [port-installer](https://github.com/batatinhafcbatatinha-pixel/port-installer) em `tools/port-installer`)
- seeds de análise para ELFs sem relocations: ponteiros de código não relocados e jump tables
- correções no codegen: JAL para stubs de import, locais de dispatch esparso
- decodificação de `addi`, timeouts de semáforo e de event flag
- dump da memória do guest em exceções do runtime; auxiliar de ELF de overlay (`profiles/ctw/tools/make_overlay_elf.py`)
- recompilação estática de overlays de código: `psp_recomp <ELF> --overlay <dir> <tag>`, `Runtime::register_overlay` com
  roteamento por fingerprint das janelas de overlay, seeds de análise extras (`PSPRECOMP_EXTRA_SEEDS`)
- CTW no DirectX 12: modos de blend gerais do PSP, back-face culling por hardware, temporização nos 30 fps originais, entrega de
  callbacks do kernel e de interrupções VBLANK, entrada headless e captura de quadros para testes sem supervisão

## Compilação

Windows: Visual Studio 2022 (ou Build Tools) com a carga de trabalho C++, CMake 3.20+, Ninja, Python 3.11+.

Framework e ferramentas:

```bat
git clone --recurse-submodules https://github.com/batatinhafcbatatinha-pixel/PSPRecomp.git
cd PSPRecomp
cmake -S . -B out/framework -G Ninja -DCMAKE_BUILD_TYPE=Release -DPSPRECOMP_PROFILE=""
cmake --build out/framework
```

Um jogo, sem o launcher (`-Source` é a imagem do seu disco):

```bat
powershell -ExecutionPolicy Bypass -File tools\port-installer\setup\setup.ps1 -GameDir profiles\ctw -ToolsDir .local\tools -Source "D:\ISO\your-umd.iso"
```

Ou passo a passo em `profiles/ctw/` (a partir de um prompt "x64 Native Tools", com os arquivos do disco em `game_files/`): `build-tools.cmd`,
`python scripts/decrypt_eboot.py`,
`python tools/make_ctw_overlays.py game_files/PSP_GAME/USRDIR/WAD/OVERLAY/CTW_PSP_UMD_MASTER_SCEA/OVERLAYS.PAK build/EBOOT.dec build/overlays`,
`translate.cmd`, `python tools/regen_overlays.py build/fw/psp_recomp.exe build/overlays build/ovlgen`,
`python scripts/fetch_ffmpeg.py`, `build-native.cmd`, depois `Play-CTW.cmd`.

## Capturas de tela

Uma imagem emoldurada por jogo, no ponto mais avançado capturado até agora.

![Grand Theft Auto: Chinatown Wars](screenshots/gta-chinatown-wars.jpg)

*Grand Theft Auto: Chinatown Wars* (backend DirectX 12, início da primeira missão)

## Upstream

Este repositório é um fork do [jessicanataliagta/PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp); a documentação dele (pipeline, runtime, ferramentas) está
no README desse projeto e em `docs/`. A licença e os créditos originais continuam valendo sem alteração.
