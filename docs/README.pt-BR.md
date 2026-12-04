# PSPRecomp

[English](../README.md) | **Português (Brasil)**

**Download:** [Windows](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-windows.zip) (código-fonte + `Launcher.exe`: descompacte e abra `Launcher.exe`) · [Linux](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-linux.zip) · [macOS](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-macos.zip) (só código-fonte; compile como diz [LINUX_MACOS.md](LINUX_MACOS.md)).

Este fork adiciona um launcher e um caminho genérico de compilação PSP ao
[projeto upstream](https://github.com/jessicanataliagta/PSPRecomp). Ele usa arquivos extraídos do seu próprio disco;
nenhuma imagem de disco, executável, dado de jogo ou código gerado está incluído.

## Compilar a partir do seu disco

Windows 10/11 x64. Reserve cerca de 15 GB e 30 a 90 minutos para a primeira compilação.

1. Clone o repositório com os submódulos ou baixe e descompacte o ZIP.
2. Execute `Launcher.cmd`; na primeira vez, ele baixa `Launcher.exe`.
3. Escolha a imagem do disco PSP e confirme **Install**. O launcher confere e copia os arquivos, descriptografa e traduz
   o executável no seu PC, baixa FFmpeg e compila o host genérico.
4. Selecione **PLAY** quando a compilação terminar.

O caminho genérico não garante compatibilidade: alguns títulos podem não funcionar, e overlays de código armazenados em
arquivos separados do disco não são traduzidos por esse caminho.

## Diferenças em relação ao upstream

- Compilação genérica pelo launcher usando o host PSP reutilizável em `host/` e `profiles/generic/`
- Etapas genéricas de tradução, compilação e execução em `tools/pspport/`
- Seeds de análise para executáveis sem símbolos e correções no gerador de código
- Diagnósticos do runtime, suporte a controles, integração de renderização/áudio e ferramentas do host nativo
- Perfis especializados opcionais ficam separados da compilação genérica

## Compilação

Requisitos: Visual Studio 2022 (ou Build Tools) com a carga de trabalho C++, CMake 3.20+, Ninja e Python 3.11+.

Compile o framework, o gerador e os testes:

```bat
cmake -S . -B out\framework -G Ninja -DCMAKE_BUILD_TYPE=Release -DPSPRECOMP_PROFILE=""
cmake --build out\framework
ctest --test-dir out\framework --output-on-failure
```

Para preparar e compilar o host genérico, coloque os arquivos extraídos do disco em `game_files/` dentro de uma pasta
de port e execute:

```bat
python tools\pspport\pspport.py prepare --port .local\ports\<id>
python tools\pspport\pspport.py compile --port .local\ports\<id>
python tools\pspport\settings_check.py --port .local\ports\<id>   # as configurações do PC chegam ao jogo?
```

Veja [`profiles/generic/README.md`](../profiles/generic/README.md) e
[`LINUX_MACOS.md`](LINUX_MACOS.md) para detalhes da compilação genérica e notas sobre plataformas nativas.

## Upstream

Este repositório é um fork do [PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp); a licença e os créditos
originais continuam valendo sem alteração.
