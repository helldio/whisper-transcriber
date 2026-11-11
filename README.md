# Whisper Transcriber

Aplicativo de ditado local para Linux/Wayland, com interface em português e foco em KDE Plasma. Usa Whisper **large-v3** por padrão e aceleração CUDA, com validação inicial na RTX 5090.

- Atalho configurável pelo portal do sistema, com pressão mínima.
- Modos de segurar para falar ou pressionar para iniciar/parar.
- Cápsula translúcida com níveis de áudio em tempo real.
- Texto copiado ao terminar a gravação, sem salvar áudio em disco.
- Inicialização automática no login e preferências pela bandeja.

![Indicador de gravação](artifacts/capsule.png)

## Começar

No CachyOS/Arch:

```sh
sudo pacman -S uv ffmpeg wl-clipboard portaudio xdg-desktop-portal-kde
./scripts/install.sh
.venv/bin/whisper-transcriber
```

O primeiro carregamento baixa os pesos do modelo. Confirme o atalho no diálogo do KDE e aguarde o modelo ficar pronto. Por padrão, segure **Ctrl+Alt+Espaço** por pelo menos **350 ms**, fale e solte para transcrever. Cole o texto no aplicativo desejado.

## Documentação

- [Índice](docs/README.md)
- [Instalação e integração com o desktop](docs/instalacao.md)
- [Uso, configuração e limitações](docs/uso.md)
- [Arquitetura](docs/arquitetura.md)
- [Desenvolvimento e testes](docs/desenvolvimento.md)
- [Solução de problemas](docs/solucao-de-problemas.md)
- [Validação realizada e verificações pendentes](docs/validacao.md)
- [Orientações para agentes](AGENTS.md)

Super isolada depende da aceitação do compositor. A posição da cápsula e sua permanência sobre outras janelas também são controladas pelo Wayland. O texto é produzido após a gravação; não há transcrição incremental nem digitação automática no campo focado.
