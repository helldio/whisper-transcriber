# Arquitetura

## Componentes

| Arquivo em `src/whisper_transcriber/` | Responsabilidade |
| --- | --- |
| `app.py` | Ciclo de vida, bandeja, estado da gravação, clipboard e coordenação |
| `core.py` | Preferências, validação, persistência e semântica do gatilho |
| `portal.py` | Identificação do aplicativo e sessão GlobalShortcuts por D-Bus |
| `audio.py` | Captura com sounddevice/PortAudio e histórico de níveis |
| `engine.py` | Carregamento do Whisper, reamostragem e inferência serializada |
| `ui.py` | Cápsula translúcida, preferências e última transcrição |
| `desktop.py` | Entradas de menu e inicialização automática |

## Fluxo

1. O aplicativo verifica instância única com `QLockFile`, lê as preferências e cria a bandeja.
2. O portal registra sua conexão D-Bus com `org.freedesktop.host.portal.Registry` antes de criar a sessão e vincular o atalho. Versões sem essa interface são toleradas.
3. O modelo carrega fora da thread gráfica. CUDA é verificada com um cálculo antes da alocação do modelo; erros não causam troca silenciosa para CPU.
4. Um evento Activated inicia o temporizador de pressão mínima. Repetições da mesma tecla são ignoradas. Uma soltura antecipada cancela a intenção de gravar.
5. A captura usa a frequência nativa do dispositivo, mono e float32. O callback acumula áudio em memória até o limite e atualiza 36 níveis RMS para a interface.
6. Ao soltar no modo hold, pressionar novamente no modo toggle ou atingir o limite, o aplicativo fecha o fluxo de áudio e envia os dados ao executor.
7. Se necessário, ffmpeg reamostra em memória para 16 kHz. O Whisper usa transcrição, temperatura zero, beam size 5, FP16 em CUDA e contexto entre trechos desabilitado.
8. O texto volta à thread gráfica por sinal Qt. No Wayland, `wl-copy` atualiza a área de transferência sem depender do foco da janela. A última transcrição fica disponível no aplicativo.

## Concorrência e estado

A interface e seus temporizadores ficam na thread principal Qt. O portal tem uma thread dedicada com loop asyncio e encaminha eventos por sinais. O carregamento e as transcrições compartilham um `ThreadPoolExecutor` de um único worker. O callback de áudio protege os buffers com um lock.

`Trigger` controla pressão, espera e gravação; o controlador impede início enquanto o modelo não está pronto ou uma transcrição está em andamento. O temporizador da interface também verifica duração por relógio monotônico e inatividade do fluxo de áudio. Há apenas uma gravação e uma inferência por vez.

As respostas do portal são associadas ao caminho previsto antes da chamada para evitar perder uma resposta que chegue antes do retorno do método. A sessão só aceita os eventos do seu próprio atalho. Encerramento da sessão exige reiniciar o aplicativo; não há reconexão automática.

## Persistência e limites

Preferências são persistidas por substituição de arquivo temporário. Pesos usam o cache do Whisper. Áudio e transcrição não são salvos pelo aplicativo, mas o clipboard do sistema pode ter histórico próprio. O modelo permanece residente até o encerramento do processo; uma inferência em andamento não é interrompida à força ao sair.

A interface usa janelas Qt translúcidas. Não há layer-shell, desfoque garantido, detector neural de atividade de voz, histórico persistente ou transcrição incremental. Acesso a microfone, GPU, portal e compositor precisa ser validado em uma sessão gráfica real.
