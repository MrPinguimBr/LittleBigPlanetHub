<div align="center">

<img src="hub/icon.png" width="128" alt="LittleBigPlanet Collection">

# LittleBigPlanet Collection

**As recompilações de LittleBigPlanet no Linux e no Windows, sem o emulador RPCS3.**

Um app para instalar, compilar, jogar e fazer backup dos ports nativos para PC de LittleBigPlanet 1, 2 e 3,
LittleBigPlanet Karting e LittleBigPlanet Hub, tudo a partir da sua própria cópia dos jogos.

<a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

[![Release](https://img.shields.io/github/v/release/MrPinguimBr/LittleBigPlanetHub?label=vers%C3%A3o)](https://github.com/MrPinguimBr/LittleBigPlanetHub/releases/latest)
![Linux](https://img.shields.io/badge/Linux-testado-success)
![Windows](https://img.shields.io/badge/Windows-experimental-orange)
[![windows-check](https://github.com/MrPinguimBr/LittleBigPlanetHub/actions/workflows/windows-check.yml/badge.svg)](https://github.com/MrPinguimBr/LittleBigPlanetHub/actions/workflows/windows-check.yml)

[English](README.md)

</div>

> [!IMPORTANT]
> **Nenhum arquivo do jogo vem junto, e nenhum é baixado.** Você precisa do seu próprio disco de
> LittleBigPlanet (uma pasta JB), do `EBOOT.BIN` descriptografado pelo RPCS3 e do firmware do PS3
> instalado no RPCS3. A coleção nunca descriptografa nada por conta própria.

## Os jogos

| | Jogo | Situação |
| :---: | --- | --- |
| <img src="hub/logos/lbp1.png" height="56" alt=""> | **LittleBigPlanet** | ✅ Jogável — EUA (BCUS98148) e Europa (BCES00141) |
| <img src="hub/logos/lbp2.png" height="56" alt=""> | **LittleBigPlanet 2** | 🚧 Em andamento — abre, menus, Cápsula e a primeira fase |
| <img src="hub/logos/lbp3.png" height="56" alt=""> | **LittleBigPlanet 3** | ⏳ Em breve |
| <img src="hub/logos/lbpkarting.png" height="56" alt=""> | **LittleBigPlanet Karting** | 🚧 Trabalho em progresso |
| <img src="hub/logos/lbphub.png" height="56" alt=""> | **LittleBigPlanet Hub** | 🚧 Trabalho em progresso |

## Recursos

- 🪟 **Um app próprio.** Uma janela que guia cada passo (sem navegador, sem terminal): instalar,
  ligar o disco, achar o EBOOT e o firmware, compilar, jogar. Todo caminho tem o botão **Procurar…**.
- 🐧 **Linux nativo.** Compilado com clang e Vulkan numa janela SDL, com cache de shaders em disco:
  o pior quadro cai de ~85 ms para ~23 ms da segunda vez em diante.
- 🎛️ **Menu F1 no jogo.** Configurações, controles, backups de save, troféus e pausa, desenhados por cima do jogo.
- 🌍 **Níveis da comunidade.** A aba *Levels* baixa, um por um, os níveis que os jogadores publicaram até o
  começo de 2009, da cópia de preservação dos servidores do jogo no archive.org.
- 💾 **Backup de saves.** Fazer e restaurar backup com um clique; nada é apagado (o save atual vira
  um backup antes).
- 🇧🇷 **Discos americano e europeu**, com o jogo no seu idioma (português do Brasil incluído).
- 🚀 **Pronto para o RecompLauncher.** Instale, configure, jogue e mude resolução, VSync, volume e mais
  pelo [RecompLauncher](https://recomplauncher.com).
- 🔒 **Só no seu PC.** O motor do app escuta em `127.0.0.1` com um token aleatório e só conhece ações
  fixas: nada consegue fazê-lo rodar um comando qualquer.

## Como conseguir

### Pelo RecompLauncher (mais fácil)

Instale o **LittleBigPlanet Collection** pelo [RecompLauncher](https://recomplauncher.com) e escolha:

1. **A pasta do jogo**, a que contém `PS3_GAME` (uma `.iso` precisa ser extraída antes).
2. **O `EBOOT.elf` descriptografado** (opcional): o RPCS3 deixa ele ao lado do `EBOOT.BIN`, e a coleção
   acha sozinha.
3. **O firmware do PS3** (opcional): a pasta `dev_flash` do RPCS3, só se ele não estiver no lugar de sempre.

O passo de preparação compila o jogo a partir da sua cópia (alguns minutos na primeira vez) e depois o Jogar abre o jogo.

### Pelo app

1. Baixe a versão do seu sistema em
   [Releases](https://github.com/MrPinguimBr/LittleBigPlanetHub/releases/latest):
   - Windows: `LittleBigPlanetHub-vX.Y.Z-Windows-x64.zip`
   - Linux: `LittleBigPlanetHub-vX.Y.Z-Linux-x64.tar.gz`
2. Extraia e abra o app:
   - Windows: **`LittleBigPlanetCollection.exe`** (usa o Microsoft Edge WebView2, que o Windows 10 e 11 já têm).
   - Linux: **`./lbpcollection.sh`** — e `./lbpcollection.sh --atalho` coloca o app no menu de aplicativos.
3. Siga os passos na janela: **Instalar → Ligar o disco → EBOOT → Firmware → Compilar → Jogar**.
   Dentro do jogo, **F1** abre o menu de configurações.

Para descriptografar o EBOOT: abra o RPCS3, *File > Install Firmware* na primeira vez (com o
`PS3UPDAT.PUP` do site da PlayStation) e depois *Utilities > Decrypt PS3 Binaries* no `PS3_GAME/USRDIR/EBOOT.BIN`.

## Requisitos

| | Linux | Windows |
| --- | --- | --- |
| Sistema | Qualquer distribuição recente de 64 bits (glibc 2.35+) | Windows 10 ou 11 |
| Para compilar o jogo | git, python, clang, cmake, ninja, pkgconf, headers do Vulkan, SDL2, glslang, FreeType, Fontconfig, curl | Git, Python 3.10+, Visual Studio 2022 Build Tools (C++), LLVM (64 bits), CMake, Ninja |
| Para a janela do app | WebKitGTK para Python | Edge WebView2 (já vem no Windows) |
| Placa de vídeo | Vulkan 1.2 | Vulkan 1.2 |

CachyOS / Arch:

```sh
sudo pacman -S --needed git python clang cmake ninja pkgconf vulkan-headers vulkan-icd-loader sdl2-compat glslang freetype2 fontconfig webkit2gtk-4.1 python-gobject
```

Ubuntu / Debian, para a janela do app: `sudo apt install gir1.2-webkit2-4.1 python3-gi`.

> [!NOTE]
> **O suporte ao Windows é experimental.** Cada mudança é conferida num Windows de verdade pelo GitHub
> Actions (a instalação, o runtime e o código do port compilam com clang-cl, e o app abre), mas o jogo
> inteiro ainda não foi compilado e jogado num PC com Windows. Relatos são bem-vindos nas
> [Issues](https://github.com/MrPinguimBr/LittleBigPlanetHub/issues).

## O que a preparação faz

É com isso que você concorda ao marcar **Build the game on this PC** no RecompLauncher (ou ao apertar
Instalar / Compilar no app da coleção). Nada além disso roda.

1. **Confere a sua cópia.** A pasta do jogo precisa ser do seu próprio disco de LittleBigPlanet (BCUS98148
   ou BCES00141) e o EBOOT precisa ser um descriptografado pelo RPCS3. Nada é enviado para lugar nenhum.
2. **Baixa o código-fonte** do [LittleBigRecomp](https://github.com/meandmydawgcoco-collab/LittleBigRecomp)
   e do runtime [ps3recomp](https://github.com/sp00nznet/ps3recomp) com o Git, numa versão fixa, e aplica as
   mudanças desta coleção (os arquivos em `games/lbp1/patches`).
3. **Cria um ambiente Python só para este jogo** (`.venv` dentro da pasta do jogo) e instala nele, com o pip,
   as bibliotecas que o tradutor do EBOOT usa. O seu Python não é mexido.
4. **Traduz o seu EBOOT para C++ e compila** com as ferramentas que já estão no seu PC. Não instala
   compiladores nem nada no sistema: se faltar alguma ferramenta, ele para e diz qual.
5. **Só se você marcar "Community levels":** lê a cópia do servidor de níveis do jogo no archive.org
   (2,65 GB, de 15 a 30 minutos) para montar a lista da página Levels.

Tudo o que ele grava fica na pasta do próprio jogo: o código e a compilação, o ambiente Python, os seus
saves, as configurações e o cache de shaders. Remover o jogo no RecompLauncher remove tudo isso.
Nada fica rodando em segundo plano e nenhuma configuração do sistema é alterada.

## Sem o app

Tudo também funciona no terminal: `./lbp1.sh setup <pasta>`, `./lbp1.sh build <pasta>` e
`./lbp1.sh play <pasta>` (`lbp1.cmd` no Windows).

## O que tem aqui

```
LittleBigPlanetCollection.exe   o app no Windows (vem no zip da release)
lbpcollection.sh / .cmd         abre o app (Linux / Windows)
lbp1.sh / .cmd                  o programa do LittleBigPlanet: o mesmo que o app e o RecompLauncher usam
recomplauncher.json             como o RecompLauncher instala, configura e abre o jogo
hub/app.py                      o app: a central numa janela própria
hub/collection.py               o motor da central (Python, sem dependências)
games/lbp1/
  lbp1.py                       instalar, compilar, jogar e o passo de preparação do RecompLauncher
  game.json                     commits fixados, regiões suportadas
  patches/lbr/                  mudanças no jogo (LittleBigRecomp)
  patches/ps3recomp/            mudanças no runtime (ps3recomp)
games/lbp2, lbp3, lbpkarting, lbphub/   em breve
```

### Mudanças da coleção no LittleBigPlanet 1

- **Versão americana (BCUS98148)** além da europeia (BCES00141): mesmo EBOOT v02.00, e as pastas do
  save seguem o título do disco.
- **Linux nativo**: build com clang e Vulkan numa janela SDL, AVX2, `tools/build-linux.sh` que confere as
  dependências e só re-traduz o EBOOT quando ele muda.
- **Menu F1 no Linux**: configurações, controles, backups de save, troféus e pausa, desenhados por cima do
  jogo (texto com FreeType).
- **Idioma**: o jogo fecha sozinho em português do Brasil; o port escolhe um idioma que o jogo tem (pt-BR vira pt).
- **Sem crash ao sair** (o driver de vídeo não é mais derrubado com a renderização ainda rodando).
- **Cache de shaders em disco** (`~/.cache/littlebigrecomp/spirv`).
- **Níveis da comunidade no Linux**, pela aba *Levels* do menu F1.
- **Caçador de clarões**: `PS3RECOMP_VK_DUMP=pasta/f%05u.ppm PS3RECOMP_VK_DUMP_EVERY=1` mede cada quadro e
  grava só os que clareiam de repente (e o anterior).

## Créditos

- [LittleBigRecomp](https://github.com/meandmydawgcoco-collab/LittleBigRecomp), a recompilação estática do
  LittleBigPlanet. A coleção não copia o projeto: baixa do repositório original e aplica os patches daqui.
- [ps3recomp](https://github.com/sp00nznet/ps3recomp) (MIT), o runtime, no
  [fork que o LittleBigRecomp usa](https://github.com/meandmydawgcoco-collab/ps3recomp).
- [RPCS3](https://rpcs3.net), que descriptografa o EBOOT e fornece o firmware.
- Coleção por **Mr. Pinguim**.

LittleBigPlanet é marca da Sony Interactive Entertainment. Este projeto não tem ligação com a Sony nem
com a Media Molecule.
