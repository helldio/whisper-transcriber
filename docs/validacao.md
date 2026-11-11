# Validação — 11/11/2026

- RTX 5090 detectada: 32.607 MiB, driver 620.70.06.
- PyTorch 2.11.0+cu128, CUDA 12.8: kernel executado na GPU com sucesso.
- Whisper large-v3 baixado e carregado na GPU.
- Teste integrado com voz sintética em português (espeak-ng), incluindo reamostragem de 48 kHz para 16 kHz: aprovado.
- Saída: “Este é um teste de transcrição de voz em português.”
- 13 testes automatizados aprovados: configurações, gatilho, captura limitada, falhas de microfone, registro do aplicativo e eventos do portal.
- Interface renderizada e inspecionada: capsule.png e preferences.png.
- Entrada no menu e início automático instalados.
- Aplicativo iniciado; modelo pronto confirmado no log.

A confirmação do atalho pelo diálogo do KDE e o teste físico de pressionar/soltar com o microfone do usuário ainda precisam ser realizados. Super isolada depende da aceitação do compositor. O teste de voz sintética não mede a precisão em fala real.

## Reproduzir

Execute os testes e o teste sintético conforme [Desenvolvimento](desenvolvimento.md). O registro acima descreve a primeira validação neste computador; não é uma garantia de compatibilidade com todos os compositores ou microfones.

## Verificação manual pendente

1. Confirmar o atalho no portal e verificar sua descrição no menu da bandeja.
2. Verificar que uma pressão inferior ao limite não abre o microfone.
3. Segurar o atalho, falar e confirmar que o gráfico acompanha a voz sem roubar foco.
4. Soltar, aguardar o processamento e colar o resultado em outro aplicativo.
5. Testar o modo de alternância e o encerramento automático pelo limite de duração.
6. Testar novo login gráfico e desativação do início automático pelas preferências.
7. Conferir posicionamento e visibilidade da cápsula no compositor usado.
