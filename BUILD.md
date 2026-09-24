# Como gerar os executaveis

Este projeto usa [PyInstaller](https://pyinstaller.org/) para empacotar a
aplicacao Python/pygame em um executavel nativo. O PyInstaller **nao faz
cross-compile**: ele so gera o binario para o sistema operacional em que
esta rodando. Ou seja, para ter as tres distribuicoes (macOS, Windows,
Linux) e preciso rodar o build em cada um dos tres sistemas (uma maquina
real, uma VM, ou um runner de CI com aquele SO).

Os passos abaixo sao os mesmos em qualquer sistema: criar um venv,
instalar as dependencias, instalar o PyInstaller e rodar o comando de
build. Cada secao so muda no comando final (nome do binario gerado e
algumas flags especificas da plataforma).

## Pre-requisitos (todas as plataformas)

- Python 3.10 ou mais recente instalado
- Este repositorio clonado/baixado

## 1. macOS

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install pyinstaller

pyinstaller --noconfirm --windowed --name "CG_TP1" \
  --distpath dist/macos --workpath build/macos --specpath build/macos \
  main.py
```

Gera `dist/macos/CG_TP1.app` — um app bundle nativo, funciona com duplo
clique no Finder ou arrastando para `/Applications`.

> Como o app nao e assinado com um certificado Apple, na primeira
> execucao o macOS pode bloquear com "desenvolvedor nao identificado".
> Basta clicar com o botao direito no app → "Abrir" → "Abrir" de novo
> na caixa de dialogo (so precisa fazer isso uma vez).

## 2. Windows

No **PowerShell**, rode:

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
pip install pyinstaller

pyinstaller --noconfirm --onefile --windowed --name "CG_TP1" --distpath dist\windows --workpath build\windows --specpath build\windows main.py
```

O mesmo comando funciona no **Prompt de Comando (`cmd.exe`)**:

```bat
pyinstaller --noconfirm --onefile --windowed --name "CG_TP1" --distpath dist\windows --workpath build\windows --specpath build\windows main.py
```

Gera `dist\windows\CG_TP1.exe` — um unico arquivo `.exe` portatil, basta
copiar e dar duplo clique (nao precisa instalar Python na maquina do
usuario final).

> Antivirus/SmartScreen as vezes marcam executaveis gerados pelo
> PyInstaller sem assinatura digital como suspeitos (falso positivo
> comum). Se acontecer, adicione uma excecao ou assine o executavel com
> um certificado, se for distribuir publicamente.

## 3. Linux

Rode isto em uma maquina/distro Linux (testado em distros baseadas em
Debian/Ubuntu; o pacote de dependencias do SDL pode ter nome diferente
em outras distros):

```bash
# dependencias de sistema do SDL2 (necessarias para o pygame rodar)
sudo apt-get install -y libsdl2-2.0-0 libsdl2-image-2.0-0 \
  libsdl2-mixer-2.0-0 libsdl2-ttf-2.0-0

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install pyinstaller

pyinstaller --noconfirm --onefile --name "CG_TP1" \
  --distpath dist/linux --workpath build/linux --specpath build/linux \
  main.py
```

Gera `dist/linux/CG_TP1` — um binario ELF portatil. De permissao de
execucao se necessario:

```bash
chmod +x dist/linux/CG_TP1
./dist/linux/CG_TP1
```

## Resumo dos comandos

| SO      | Flag de empacotamento | Saida                          |
|---------|------------------------|---------------------------------|
| macOS   | `--windowed` (onedir)   | `dist/macos/CG_TP1.app`         |
| Windows | `--onefile --windowed`  | `dist/windows/CG_TP1.exe`       |
| Linux   | `--onefile`             | `dist/linux/CG_TP1`             |

No macOS o `--onefile` nao e usado junto com `--windowed` porque o
proprio PyInstaller recomenda contra isso (um app bundle `.app` nao
pode ser "um arquivo so"); por isso o build de macOS gera uma pasta
`CG_TP1.app` em vez de um binario unico, mas o resultado final ainda e
um app que abre com duplo clique normalmente.

## Gerando os tres de uma vez via CI (opcional)

Se quiser automatizar e nao depender de ter as tres maquinas a mao, da
para configurar um workflow do GitHub Actions com uma matriz
`macos-latest` / `windows-latest` / `ubuntu-latest` rodando os mesmos
comandos acima em paralelo, publicando os artefatos gerados. Isso nao
esta configurado neste repositorio ainda -- e so uma opcao caso o
projeto passe a viver num repositorio Git com CI habilitado.
