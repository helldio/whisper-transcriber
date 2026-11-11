# Desenvolvimento

## Preparação

Siga [Instalação](instalacao.md). O projeto usa layout `src/` e instalação editável. O código requer Python 3.11–3.13; a instalação de referência usa 3.12. Não versione `.venv/`, `.python/`, caches, pesos, áudio ou transcrições pessoais.

## Testes automatizados

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src
bash -n scripts/install.sh
```

`test_core.py` cobre configurações e transições do gatilho. `test_audio.py` cobre limite de captura, níveis, perda de áudio e limpeza em falhas. `test_portal.py` cobre registro de identidade, ordem das respostas e isolamento dos eventos. Os testes não precisam de modelo nem de GPU, mas importar sounddevice pode inicializar o backend de áudio do sistema.

Para testar apenas a lógica independente do desktop:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p test_core.py -v
```

## Prévia visual

```sh
.venv/bin/whisper-transcriber --preview
```

A prévia não grava áudio nem carrega Whisper. O diálogo de preferências enumera os dispositivos de entrada, portanto ainda precisa de um backend de áudio funcional. As ondas nessa opção são demonstrativas. Para verificar a aparência, confira transparência, textos, dimensões e foco em uma sessão Wayland real; renderização offscreen não valida comportamento do compositor.

## Teste integrado na GPU

Requer `espeak-ng`, ffmpeg, driver NVIDIA e instalação CUDA do PyTorch:

```sh
.venv/bin/python scripts/smoke_gpu.py
```

O script carrega large-v3 e transcreve uma frase sintética em português, sem usar o microfone. Pode baixar vários GB de pesos. O áudio é gerado e reamostrado em memória. O processo retorna sucesso quando a saída contém os termos esperados. Isso verifica o caminho de execução, não estabelece uma métrica de precisão em fala real.

## Alterações

Mantenha acesso ao áudio e inferência fora da thread gráfica. Não contorne o portal com captura global de teclado. Para alterar atalhos, preserve o cancelamento da pressão curta e o tratamento de repetição. Mudanças de preferências precisam atualizar validação, interface e documentação em conjunto.

Ao relatar uma validação, diferencie testes automatizados, renderização visual, inferência real e interação manual com o desktop. Atualize [o registro de validação](validacao.md) com evidências, sem transformar verificações pendentes em resultados aprovados.
