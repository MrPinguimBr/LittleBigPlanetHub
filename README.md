# LittleBigPlanet Hub

Uma central para jogar as recompilações de LittleBigPlanet 1, 2 e 3 direto no
computador, sem precisar do emulador RPCS3. Por enquanto só o **LittleBigPlanet 1**
está disponível; o 2 e o 3 aparecem na central como "em breve".

O hub não traz nada do jogo. Você precisa do seu próprio disco (pasta JB), do
`EBOOT.BIN` descriptografado e do firmware do PS3 instalado no RPCS3.

## O que tem aqui

```
hub/                 a central (Python, sem dependências)
games/lbp1/
  setup.sh           instala o LittleBigRecomp com as mudanças deste hub
  game.json          commits fixados, regiões suportadas
  patches/lbr/       mudanças no jogo (LittleBigRecomp)
  patches/ps3recomp/ mudanças no runtime (ps3recomp)
games/lbp2, lbp3/    em breve
```

### Mudanças do hub no LittleBigPlanet 1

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
- **Caçador de clarões**: `PS3RECOMP_VK_DUMP=pasta/f%05u.ppm PS3RECOMP_VK_DUMP_EVERY=1`
  mede cada quadro e grava só os que clareiam de repente (e o anterior).

## Usando

```sh
git clone https://github.com/MrPinguimBr/LittleBigPlanetHub
cd LittleBigPlanetHub
./lbphub.sh
```

A central abre no navegador e mostra o próximo passo:

1. **Instalar**: baixa o LittleBigRecomp e o ps3recomp nos commits fixados e aplica os patches
   (padrão: `~/recomps/LittleBigRecomp`). Já tem uma instalação? Só coloque a pasta e clique em "Usar pasta".
2. **Ligar disco**: a pasta do jogo que contém `PS3_GAME`.
3. **Copiar EBOOT**: o `.elf` gerado pelo RPCS3 em *Utilities > Decrypt PS3 Binaries*.
4. **Compilar**: na primeira vez leva alguns minutos.
5. **Jogar**. Dentro do jogo, **F1** abre o menu de configurações.

Na central também dá para fazer backup e restaurar saves (nada é apagado: o save atual
vira um backup antes) e limpar o cache de shaders.

Dependências para compilar (CachyOS/Arch):

```sh
sudo pacman -S --needed clang cmake ninja python vulkan-headers vulkan-icd-loader sdl2 freetype2 fontconfig glslang
```

Sem a central, dá para fazer tudo no terminal com `games/lbp1/setup.sh`, `tools/build-linux.sh` e `./run.sh`.

### Segurança

A central só escuta em `127.0.0.1` e cada aberta gera um token aleatório que vai
no endereço (depois do `#`). Toda chamada precisa desse token num cabeçalho, então
outro site aberto no navegador não consegue mandar comandos. Ela só conhece ações
fixas (instalar, compilar, jogar, ligar disco, copiar EBOOT, backup/restauração, limpar cache);
não existe jeito de rodar um comando qualquer por ela.

## Créditos

- [LittleBigRecomp](https://github.com/meandmydawgcoco-collab/LittleBigRecomp), a recompilação
  estática do LittleBigPlanet. O hub não copia o projeto: o `setup.sh` baixa do repositório original
  e aplica os patches daqui.
- [ps3recomp](https://github.com/sp00nznet/ps3recomp) (MIT), o runtime, na versão do
  [fork que o LittleBigRecomp usa](https://github.com/meandmydawgcoco-collab/ps3recomp).
- LittleBigPlanet é marca da Sony Interactive Entertainment. Este projeto não tem ligação com a
  Sony nem com a Media Molecule.
