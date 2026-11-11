# Instalação


No CachyOS/Arch, instale as dependências de sistema:

```sh
sudo pacman -S uv ffmpeg wl-clipboard portaudio xdg-desktop-portal-kde
./scripts/install.sh
.venv/bin/whisper-transcriber
```

O instalador cria ambiente Python 3.12, instala a versão CUDA do PyTorch, registra o aplicativo no menu e habilita início automático no próximo login. O primeiro carregamento baixa os pesos do Whisper (vários GB); os seguintes usam o cache local. A inicialização automática pode ser desativada nas preferências. Não execute como root.

## Ambiente e dependências

O pacote aceita Python 3.11 a 3.13; o instalador usa Python 3.12. O ambiente local deste projeto foi preparado em `.venv/`, com interpretador em `.python/`; ambos são ignorados pelo Git. Em outra máquina, execute o instalador para recriar o ambiente.

O instalador usa o índice CUDA 12.8 para PyTorch e instala o projeto em modo editável. As dependências têm intervalos de versão em `pyproject.toml`; ainda não há arquivo de versões travadas. As versões efetivamente validadas estão em [Validação](validacao.md).

## Integração com o desktop

A opção `--install-desktop` grava:

- `$XDG_DATA_HOME/applications/io.github.whisper_transcriber.desktop` (padrão: `~/.local/share/applications/`).
- `$XDG_CONFIG_HOME/autostart/io.github.whisper_transcriber.desktop` quando o início automático estiver habilitado (padrão: `~/.config/autostart/`).
- As preferências em `$XDG_CONFIG_HOME/io.github.whisper_transcriber/settings.json`.

A entrada de menu contém o caminho absoluto do executável no ambiente virtual. Se mover o projeto, recrie o ambiente virtual e execute novamente o instalador desktop. O início automático ocorre no login gráfico, não durante o boot sem sessão.

## Remover

Feche o aplicativo pela bandeja. Remova as duas entradas `.desktop` acima e, se desejar, o diretório de preferências. O ambiente virtual e os arquivos do projeto podem então ser removidos. Os pesos do Whisper ficam normalmente em `~/.cache/whisper`; só os remova se não forem usados por outros aplicativos.
