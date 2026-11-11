# Uso e configuração


1. Abra o aplicativo e aceite/configure o atalho no diálogo do KDE.
2. Aguarde “Pronto para ouvir”. O padrão é **Ctrl+Alt+Espaço**, pressionado por pelo menos **350 ms**.
3. Continue segurando enquanto fala. A cápsula translúcida exibe o nível real do microfone e a duração.
4. Solte para transcrever. O texto vai para a área de transferência: cole no aplicativo desejado.
5. Pelo ícone da bandeja, abra a última transcrição, grave manualmente ou ajuste as preferências.

Também há modo de alternância: mantenha o atalho pelo tempo mínimo para iniciar, solte e pressione novamente para finalizar. Configure 0 ms para alternância imediata. O limite padrão é de cinco minutos por gravação, configurável até trinta minutos.

As preferências incluem modelo (large-v3, large-v3-turbo ou medium), CUDA/CPU, idioma, microfone, contexto com termos próprios, atalho, pressão mínima e início automático. Reinicie após alterar preferências. O idioma padrão é português; há detecção automática.

## Atalhos e Wayland

Usa `org.freedesktop.portal.GlobalShortcuts`, sem ler todos os eventos do teclado e sem permissões de root. O atalho preferido segue a [especificação XDG](https://specifications.freedesktop.org/shortcuts-spec/latest/), por exemplo `CTRL+ALT+space` ou `CTRL+SHIFT+r`. A escolha final pertence ao ambiente gráfico e aparece no menu da bandeja.

**Super sozinha não é garantida**: o compositor pode reservar modificadores isolados, inclusive para abrir o menu. O aplicativo mede a pressão usando os eventos Activated/Deactivated do portal; só consegue fazer isso para um gatilho que o compositor aceite. Não intercepta nem altera os atalhos do KDE. Se o portal não estiver disponível ou o atalho for recusado, a gravação manual pela bandeja continua disponível.

A cápsula mede 328 × 88 px, tem cantos arredondados, transparência real, borda suave e ondas de áudio. Não pede foco. Posicionamento e permanência acima de outras janelas são sugestões Qt: no Wayland a decisão final é do compositor. Não há integração layer-shell ou desfoque garantido; no KDE pode-se criar uma regra de janela se necessário.

## Privacidade e limitações

- Áudio fica em RAM; não há histórico em disco. Apenas a última transcrição fica na janela.
- Texto é copiado automaticamente e pode ser retido pelo histórico da área de transferência do KDE.
- Pesos e preferências ficam nos diretórios locais usuais; a rede é necessária para instalar e baixar pesos, não para transcrever.
- O gráfico acompanha o áudio em tempo real; o texto é produzido **após** terminar a gravação.
- O filtro de silêncio é por energia, não um detector neural de fala. Whisper pode errar ou inventar palavras em ruído; revise resultados importantes.
- CUDA indisponível gera erro explícito; não há troca silenciosa para CPU. O primeiro carregamento pode demorar.
- Não há digitação automática no aplicativo focado; use colar. Isso evita depender de injeção de teclado no Wayland.
- Sair durante uma inferência aguarda a tarefa de GPU terminar antes do encerramento completo do processo.

## Campos da configuração

| Campo | Padrão | Valores / significado |
| --- | --- | --- |
| `model` | `large-v3` | `large-v3`, `large-v3-turbo`, `medium` |
| `device` | `cuda` | `cuda` ou `cpu` |
| `language` | `pt` | `pt`, `en`, `es`, `auto` |
| `shortcut` | `CTRL+ALT+space` | Sugestão submetida ao portal do sistema |
| `mode` | `hold` | `hold` para segurar; `toggle` para alternar |
| `hold_ms` | `350` | Pressão mínima, de 0 a 3000 ms |
| `max_seconds` | `300` | Limite de gravação, de 5 a 1800 segundos |
| `microphone` | string vazia | Dispositivo padrão ou nome do dispositivo |
| `prompt` | string vazia | Contexto de vocabulário para Whisper |
| `autostart` | `true` | Iniciar no login gráfico |

Prefira alterar pelo diálogo de preferências, que também atualiza a entrada de início automático. Editar apenas o JSON não altera essa entrada. O arquivo JSON é salvo com permissões de leitura/escrita apenas para o usuário.

![Cápsula de gravação](../artifacts/capsule.png)

![Preferências](../artifacts/preferences.png)
