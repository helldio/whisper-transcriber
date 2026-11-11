# Solução de problemas

## A GPU não aparece

Execute `nvidia-smi` em um terminal normal da sua sessão. Em ambientes restritos de execução, os dispositivos NVIDIA podem não estar expostos mesmo quando a placa funciona no desktop. Isso ocorreu na primeira preparação deste projeto; a consulta fora da restrição identificou a RTX 5090 normalmente.

Para verificar o ambiente do aplicativo:

```sh
.venv/bin/python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

A RTX 5090 requer uma compilação compatível com Blackwell. O instalador usa PyTorch com CUDA 12.8. Se CUDA continuar indisponível no desktop, confira driver e ambiente Python. É possível selecionar CPU nas preferências, com desempenho diferente; não há fallback silencioso.

## Atalho indisponível

Confira se `xdg-desktop-portal` e o backend do seu compositor estão em execução. No KDE, o instalador pressupõe `xdg-desktop-portal-kde`. Aceite a solicitação do sistema e veja o atalho efetivo na bandeja. Se Super sozinha for rejeitada ou reservada, use uma combinação como `CTRL+ALT+space`.

A mensagem “An app id is required” indica falha de identificação no portal. A implementação registra a conexão D-Bus antes das chamadas e depende da entrada `.desktop` instalada. Execute `.venv/bin/whisper-transcriber --install-desktop` se estiver executando um checkout sem integração instalada.

Se a sessão do portal for encerrada ou a configuração expirar, reinicie o aplicativo. A gravação manual pela bandeja continua disponível quando o atalho não é autorizado.

## Microfone sem áudio ou com falhas

Confira o dispositivo padrão e os níveis no painel de áudio do KDE. Selecione outro microfone nas preferências e reinicie. Uma mensagem de perda de áudio indica overflow de captura; a saída pode conter lacunas. Desconectar a fonte durante a captura pode encerrar a gravação.

Um teste travado ao importar sounddevice em ambiente restrito pode estar esperando o backend de áudio. Valide em um terminal da sessão real; os testes de `core.py` podem ser executados isoladamente sem áudio.

## Texto não copiado

Instale `wl-clipboard` e verifique se `wl-copy` está no PATH do aplicativo. Quando a cópia falha, o texto continua disponível em “Última transcrição”. Não há injeção automática de teclas: use o comando de colar do aplicativo de destino.

## Cápsula em posição inesperada

Wayland permite ao compositor decidir posição e empilhamento. As flags Qt não garantem sobreposição ou posição exata. No KDE, uma regra de janela pode ajudar. A transparência implementada não equivale a desfoque do fundo.

## Modelo demora ou dá erro

O primeiro carregamento baixa pesos grandes. Verifique conexão e espaço no cache do usuário. O erro aparece na notificação e na janela de transcrição. Para observar mensagens de inicialização, abra o aplicativo pelo terminal:

```sh
.venv/bin/whisper-transcriber
```

Os logs operacionais registram estado e erros, não o texto de transcrições normais. Antes de compartilhar logs, confira se mensagens de erro contêm caminhos ou outras informações locais.
