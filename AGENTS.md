# Orientações para agentes

## Contexto

Whisper Transcriber é um aplicativo Linux/Wayland de ditado local, com foco em KDE Plasma e GPUs NVIDIA modernas. A interface e a documentação para o usuário devem permanecer em português. Leia `README.md` e `docs/arquitetura.md` antes de modificar o comportamento.

## Estrutura

- `src/whisper_transcriber/`: aplicação Python, interface Qt, áudio, inferência e portal.
- `tests/`: testes unittest para lógica, áudio e integração simulada com o portal.
- `scripts/install.sh`: ambiente Python, dependências CUDA e integração desktop.
- `scripts/smoke_gpu.py`: teste integrado com voz sintética e GPU real.
- `docs/`: documentação de instalação, uso, arquitetura, desenvolvimento e validação.
- `artifacts/`: prévias visuais compartilháveis; não armazenar gravações pessoais.

## Princípios de implementação

- Preserve processamento local. Não envie áudio ou transcrições para serviços externos.
- Mantenha callbacks de áudio curtos e inferência fora da thread da interface.
- Use GlobalShortcuts e a identidade registrada no portal; não capture todas as teclas nem adicione exigência de root para o funcionamento cotidiano.
- Não prometa suporte a Super isolada, posicionamento exato, sobreposição ou blur sem validação no compositor.
- Preserve pressão mínima, ignorar autorepeat, cancelamento por soltura antecipada e limite de gravação.
- Não troque CUDA por CPU silenciosamente. Exponha erros úteis ao usuário.
- Não grave áudio, transcrições ou contexto pessoal em arquivos de teste ou logs.
- Atualize documentação e testes pertinentes quando mudar comportamento ou configuração.
- Evite mudanças de dependências sem necessidade; o instalador de referência usa Python 3.12 e PyTorch CUDA 12.8.

## Verificação

Use o ambiente do projeto quando disponível:

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src
bash -n scripts/install.sh
```

O teste GPU é `.venv/bin/python scripts/smoke_gpu.py`; pode baixar pesos grandes e precisa de espeak-ng/ffmpeg. Execute quando houver mudança relevante na inferência ou necessidade de validar hardware. Não use o microfone real como teste automático; prefira a frase sintética.

Para interface, use `--preview` e inspecione a renderização. A prévia enumera fontes de áudio, mas não grava. Distinga a inspeção visual da validação manual no compositor. Restrições do ambiente podem ocultar GPU ou bloquear áudio; investigue antes de concluir que o hardware falhou.

## Git e entrega

Não versione ambientes virtuais, interpretadores baixados, caches, pesos, credenciais, logs locais ou dados pessoais. Mantenha arquivos de código, testes, documentação e prévias relevantes. Antes de commitar, revise os arquivos preparados e `git diff --check`. Não altere arquivos externos ao projeto ou preferências do usuário sem relação com a tarefa solicitada.

Registre o que foi alterado, os testes realizados e as limitações restantes. `docs/validacao.md` é um registro de evidências, não uma lista de capacidades presumidas.
