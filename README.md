# LittleBigPlanet Collection

[![Recomp Launcher](https://img.shields.io/badge/Recomp%20Launcher-compat%C3%ADvel-2d5b8c)](https://recomplauncher.com)

Uma coleção para jogar as recompilações de LittleBigPlanet 1, 2 e 3 direto no
computador, sem precisar do emulador RPCS3. Por enquanto só o **LittleBigPlanet 1**
está disponível; o 2 e o 3 aparecem na central como "em breve".

A coleção não traz nada do jogo. Você precisa do seu próprio disco (pasta JB), do
`EBOOT.BIN` descriptografado e do firmware do PS3 instalado no RPCS3.

## What the setup does

This is what you agree to when you tick **Build the game on this PC** in RecompLauncher
(or press Install / Build in the collection's own window). Nothing else runs.

1. **Checks your copy.** The game folder must be your own LittleBigPlanet disc (BCUS98148 or
   BCES00141) and the EBOOT must be one RPCS3 decrypted. Nothing is uploaded anywhere.
2. **Downloads the source code** of [LittleBigRecomp](https://github.com/meandmydawgcoco-collab/LittleBigRecomp)
   and its runtime [ps3recomp](https://github.com/sp00nznet/ps3recomp) with Git, at a fixed version,
   and applies this collection's changes (the files in `games/lbp1/patches`).
3. **Makes a Python environment just for this game** (`.venv` inside the game's folder) and installs
   the libraries the EBOOT translator needs into it with pip. Your own Python is not touched.
4. **Translates your EBOOT to C++ and compiles it** with build tools already on your PC. It does not
   install compilers or anything else on your system: if a tool is missing, it stops and says which.
   - Windows: Git, Python 3.10+, Visual Studio 2022 Build Tools (C++), LLVM (64-bit).
   - Linux: git, python, clang, cmake, ninja, pkgconf, Vulkan headers, SDL2, glslang, FreeType, Fontconfig, curl.
5. **Only if you tick "Community levels":** reads archive.org's copy of the game's level server
   (2.65 GB, 15 to 30 minutes) to make the list for the Levels page.

Everything it writes stays in the game's own folder: the source and the build, the Python
environment, your saves, settings and shader caches. Removing the game in RecompLauncher removes all of it.
It runs nothing in the background and changes no system settings.

## O que tem aqui

```
LittleBigPlanetCollection.exe  o app da coleção no Windows (vem no zip da release)
lbpcollection.sh / .cmd  abre o app (Linux / Windows)
lbp1.sh / .cmd       o programa do LittleBigPlanet: o mesmo que o app e o Recomp Launcher usam
recomplauncher.json  como o Recomp Launcher instala, configura e abre o jogo
hub/app.py           o app: a central numa janela própria, sem navegador
hub/collection.py    o motor da central (Python, sem dependências)
games/lbp1/
  lbp1.py            instalar, compilar, jogar e o passo de preparação do Recomp Launcher
  game.json          commits fixados, regiões suportadas
  patches/lbr/       mudanças no jogo (LittleBigRecomp)
  patches/ps3recomp/ mudanças no runtime (ps3recomp)
games/lbp2, lbp3/    em breve
```

### Mudanças da coleção no LittleBigPlanet 1

- **Versão americana (BCUS98148)** além da europeia (BCES00141): mesmo EBOOT
  v02.00, e as pastas do save seguem o título do disco.
- **Linux nativo**: build com clang e Vulkan numa janela SDL, AVX2,
  `tools/build-linux.sh` que confere as dependências e só re-traduz o EBOOT quando ele muda.
- **Menu F1 no Linux**: configurações, controles, backups de save, troféus e pausa,
  desenhados por cima do jogo (texto com FreeType).
- **Idioma**: o jogo fecha sozinho em português do Brasil; o port escolhe um idioma
  que o jogo tem (pt-BR vira pt).
- **Sem crash ao sair** (o driver de vídeo não é mais derrubado com a renderização ainda rodando).
- **Cache de shaders em disco** (`~/.cache/littlebigrecomp/spirv`): o pior quadro caiu
  de ~85 ms para ~23 ms da segunda vez em diante.
- **Níveis da comunidade no Linux**: a aba *Levels* do menu F1 baixa do archive.org (o arquivo
  de preservação dos servidores do jogo) os níveis que os jogadores publicaram até o começo de 2009,
  um por um, e o jogo reabre direto no nível escolhido, no lugar de First Steps, com uma cópia do save.
  A lista é montada uma vez pela central ("Montar a lista de níveis") ou marcando a opção no Recomp
  Launcher (15 a 30 minutos).
- **Caçador de clarões**: `PS3RECOMP_VK_DUMP=pasta/f%05u.ppm PS3RECOMP_VK_DUMP_EVERY=1`
  mede cada quadro e grava só os que clareiam de repente (e o anterior).

## Usando

### Pelo Recomp Launcher

Adicione este repositório no [Recomp Launcher](https://recomplauncher.com) (`MrPinguimBr/LittleBigPlanetHub`).
Na configuração do jogo ele pede três coisas:

1. **A pasta do jogo**, a que contém `PS3_GAME` (BCUS98148 ou BCES00141).
2. **O `EBOOT.elf` descriptografado** (opcional): no RPCS3, *Utilities > Decrypt PS3 Binaries* com o
   `PS3_GAME/USRDIR/EBOOT.BIN` do seu disco. O RPCS3 deixa o `.elf` ao lado do `EBOOT.BIN`; se ele
   estiver lá, a coleção acha sozinha.
3. **O firmware** (opcional): a pasta `dev_flash` do RPCS3, se ele não estiver no lugar de sempre.

O passo de preparação baixa o LittleBigRecomp, aplica as mudanças da coleção, traduz o EBOOT e compila
(alguns minutos na primeira vez; as próximas dizem "Already built"). Tudo fica na pasta de dados do
jogo no launcher: código e compilação, saves, configurações e cache de shaders. Resolução, FPS, VSync,
volume e outras opções aparecem na tela do jogo no launcher.

### Pelo app da coleção

**Windows:** baixe o `LittleBigPlanetHub-…-Windows-x64.zip` da
[última release](https://github.com/MrPinguimBr/LittleBigPlanetHub/releases/latest), extraia numa pasta
e abra o **`LittleBigPlanetCollection.exe`**. Ele usa o Microsoft Edge WebView2, que o Windows 10 e 11 já têm.

**Linux:** baixe o `LittleBigPlanetHub-…-Linux-x64.tar.gz` (ou clone o repositório) e abra:

```sh
./lbpcollection.sh            # abre o app
./lbpcollection.sh --atalho   # põe o app no menu de aplicativos
```

No Linux o app usa o WebKitGTK do sistema (CachyOS/Arch: `sudo pacman -S webkit2gtk-4.1 python-gobject`;
Ubuntu: `sudo apt install gir1.2-webkit2-4.1 python3-gi`).

O app abre numa janela própria e mostra o próximo passo. Os campos de pasta e de arquivo têm o botão
**Procurar…**, que abre a janela de escolha do sistema:

1. **Instalar**: baixa o LittleBigRecomp e o ps3recomp nos commits fixados e aplica os patches
   (padrão: `~/recomps/LittleBigRecomp`). Já tem uma instalação? Só coloque a pasta e clique em "Usar pasta".
2. **Ligar disco**: a pasta do jogo que contém `PS3_GAME`.
3. **EBOOT**: a central instala ou abre o RPCS3 oficial; você faz *Utilities > Decrypt PS3 Binaries*
   nele e a central acha o `.elf` sozinha. A coleção nunca descriptografa nada por conta própria.
4. **Compilar**: na primeira vez leva alguns minutos.
5. **Jogar**. Dentro do jogo, **F1** abre o menu de configurações.

No app também dá para fazer backup e restaurar saves (nada é apagado: o save atual
vira um backup antes) e limpar o cache de shaders.

### O que precisa estar instalado para compilar

**Linux (CachyOS/Arch):**

```sh
sudo pacman -S --needed git python clang cmake ninja pkgconf vulkan-headers vulkan-icd-loader sdl2-compat glslang freetype2 fontconfig
```

**Windows 10/11:** [Git](https://git-scm.com), [Python 3.10+](https://www.python.org/downloads/),
[Visual Studio 2022 Build Tools](https://visualstudio.microsoft.com/downloads/) com o workload de C++,
[LLVM](https://releases.llvm.org) (clang-cl), CMake e Ninja. É o mesmo que o projeto original pede.
A central e o `lbp1.cmd` usam as ferramentas do próprio projeto (`tools\relift.py` e `tools\build.bat`)
e ligam o disco por uma *junction*, que não precisa de administrador.

Sem o app, dá para fazer tudo no terminal: `lbp1.sh setup <pasta>`, `lbp1.sh build <pasta>` e
`lbp1.sh play <pasta>` (no Windows, `lbp1.cmd`).

> O caminho do Windows foi escrito seguindo as ferramentas do projeto original, mas ainda não foi
> testado numa máquina Windows. Se algo falhar, abra uma issue com o registro.

### Segurança

O motor da central só escuta em `127.0.0.1` e cada vez que o app abre gera um token aleatório.
Toda chamada precisa desse token num cabeçalho, então nenhum site nem outro programa consegue mandar
comandos para ele. Ele só conhece ações
fixas (instalar, compilar, jogar, ligar disco, copiar EBOOT, backup/restauração, limpar cache);
não existe jeito de rodar um comando qualquer por ela.

## Créditos

- [LittleBigRecomp](https://github.com/meandmydawgcoco-collab/LittleBigRecomp), a recompilação
  estática do LittleBigPlanet. A coleção não copia o projeto: o `setup.sh` baixa do repositório original
  e aplica os patches daqui.
- [ps3recomp](https://github.com/sp00nznet/ps3recomp) (MIT), o runtime, na versão do
  [fork que o LittleBigRecomp usa](https://github.com/meandmydawgcoco-collab/ps3recomp).
- LittleBigPlanet é marca da Sony Interactive Entertainment. Este projeto não tem ligação com a
  Sony nem com a Media Molecule.
