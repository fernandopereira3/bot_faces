# eye

Coleção de descansos de tela animados em ASCII / pixel art (blocos Unicode de meio-bloco `▀`, `▄`, `█`) para o terminal, pensados para rodar leves em Raspberry Pi 3B+ usando apenas a biblioteca padrão do Python (e leitura opcional de `/proc` e `/sys`). Inclui também uma versão web interativa do mascote Clawd em `<canvas>`.

## Estrutura do projeto

| Arquivo / pasta | Descrição |
| --- | --- |
| `eye.py` | Rosto expressivo em ASCII/blocos Unicode com olhos independentes, vaga-lume, partículas e reação ao sistema |
| `clawd.py` | Mascotes **Clawd** (Claude), **Ferris** (Rust) ou **Python** (serpente azul e amarela) em pixel art no terminal, com animações, voos e reação ao sistema |
| `clawd.html` | Versão web standalone (HTML/CSS/JS) do Clawd com cliques, arrastar e soltar e autoteste |
| `otto_eye.py` | Port de `olhos.cpp` (OLED 128×64) para terminal; toca os GIFs de `otto_gifs/` se `Pillow` estiver instalado |
| `otto_gifs/` | 21 animações GIF do projeto [otto-emoji-gif-component](https://github.com/txp666/otto-emoji-gif-component) (licença MIT em `otto_gifs/LICENSE`) |
| `eye.py.bak` | Backup de uma versão anterior de `eye.py` (antes das sobrancelhas, bochechas coradas e agrupamento de trechos) |

## Requisitos

- **Python 3** (somente biblioteca padrão: `argparse`, `curses`, `itertools`, `math`, `random`, `signal`, `sys`, `time`, `functools`, `os`).
- **Linux** (opcional) para leitura de CPU (`/proc/stat`), RAM (`/proc/meminfo`) e temperatura (`/sys/class/thermal/thermal_zone0/temp` ou `/sys/class/hwmon/hwmon0/temp1_input`). Em outros sistemas ou com `--no-sys`, os scripts funcionam normalmente sem as métricas.
- **Pillow** (opcional, apenas para `otto_eye.py` reproduzir os GIFs de `otto_gifs/`):
  ```bash
  sudo apt install python3-pil
  ```
- **Navegador moderno** para abrir `clawd.html`.

## Uso rápido

```bash
# Rosto expressivo
python3 eye.py
python3 eye.py -i --hud

# Clawd, Ferris ou Python no terminal
python3 clawd.py
python3 clawd.py --mascot ferris -i --hud
python3 clawd.py --mascot python -i --hud
python3 clawd.py --mascot random -i --hud

# Port OLED / GIFs do Otto
python3 otto_eye.py
```

Sem a flag `-i`/`--interactive` (e no `otto_eye.py`), qualquer tecla encerra o descanso de tela. `eye.py` e `clawd.py` também tratam `SIGTERM` para restaurar o TTY corretamente quando executados como serviço `systemd`.

---

## `eye.py` — Rosto expressivo

- **Expressões e movimento:** 7 humores (`happy`, `neutral`, `curious`, `sleepy`, `angry`, `surprised`, `stressed`), sobrancelhas espelhadas, bocas variadas, bochechas coradas quando `happy`, respiração sutil, tremor leve quando `angry`/`stressed`, piscar fluido, piscada dupla ocasional e piscadela (`wink`).
- **Cores:** paleta básica de 8 cores (compatível com o console/TTY do Raspberry Pi), com fallback automático para monocromático caso o terminal não suporte pares suficientes. A íris varia de cor ocasionalmente nas piscadas, fica vermelha em `angry` e amarela em `stressed` (ou vermelha em superaquecimento).
- **Vaga-lume/mosca:** passeia pela tela com rastro curto e é perseguido pelos olhos (fica vesgo quando passa perto do nariz). Se rondar tempo demais (`2,4s` acordado ou `1,2s` dormindo, fora da madrugada), assusta o rosto e é espantado.
- **Partículas:** emite `z`/`Z` quando está dormindo de olhos fechados e gotas de suor em `stressed` ou superaquecimento.
- **Modo noturno:** entre `00h` e `06h` (hora local do sistema), fica em `sleepy` e reduz a atualização para `5 fps` (a menos que `--mood` fixe outro humor).
- **Reação ao sistema** (leitura a cada ~2s):
  - **Superaquecimento** (temperatura ≥ 75 °C): humor `angry`, íris vermelha e suor.
  - **Estresse** (CPU ≥ 75%, RAM ≥ 88% ou temperatura ≥ 68 °C): humor `stressed`, íris amarela, pupilas pequenas e suor.
  - **Ocioso** (CPU < 12%, RAM < 70% e temperatura < 55 °C ou indisponível): aumenta a chance de `sleepy`.

### Opções de linha de comando (`eye.py`)

| Flag | Descrição |
| --- | --- |
| `--no-sys` | Desativa a leitura de CPU, RAM e temperatura |
| `--hud` | Exibe barra discreta de status no rodapé (humor, métricas e atalhos quando `-i`) |
| `-i`, `--interactive` | Ativa atalhos de teclado (sair com `q` ou `Esc`) |
| `--fps N` | Taxa de quadros por segundo (padrão: `24`, limitado entre `5` e `60`) |
| `--mood HUMOR` | Fixa um humor (`happy`, `neutral`, `curious`, `sleepy`, `angry`, `surprised`, `stressed`) |

### Atalhos interativos (`eye.py -i`)

| Tecla | Ação |
| --- | --- |
| `1`–`7` | Troca o humor na ordem: `happy`, `neutral`, `curious`, `sleepy`, `angry`, `surprised`, `stressed` |
| `Espaço` | Pisca os dois olhos (lento se `sleepy`) |
| `w` | Piscadela (`wink`) em um olho aleatório |
| `f` | Faz o vaga-lume/mosca aparecer |
| `c` | Troca a cor base da íris |
| `h` | Mostra/oculta o HUD |
| `q` ou `Esc` | Sai |

---

## `clawd.py` — Clawd, Ferris e Python em pixel art

Segue a mesma base de `eye.py` (monitoramento de sistema, vaga-lume, modo noturno entre `00h` e `06h` a `5 fps` quando ocioso e mesmas flags principais), trocando o rosto pelo mascote de corpo inteiro com animações a `12 fps`:

- **Mascotes:** `clawd`, `ferris` ou `python` (serpente azul e amarela inspirada no logo do Python), alternáveis por CLI (`--mascot`; por padrão `random`, que sorteia um a cada inicialização) ou em tempo real (`m`). Usa 256 cores quando disponíveis e fallback para 8 cores no console do Pi (ou olhos vazados em modo monocromático).
- **Ações:** trabalha no notebook (`work`), dança (`dance`), dorme com `Z`s e volta voando em 4 modos — pulo (`hop`), paraquedas (`chute`), jetpack com fogo/fumaça (`jet`) e wingsuit com óculos de voo (`wing`).
- **Comportamento:** acorda dançando quando sai do modo adormecido para um humor calmo (`happy`, `neutral`, `curious`). No estresse digita suando; no superaquecimento fica vermelho e pisa forte.

### Opções extras (`clawd.py`)

Além de `--no-sys`, `--hud`, `-i`/`--interactive`, `--fps` e `--mood`:

| Flag | Descrição |
| --- | --- |
| `--mascot {clawd,ferris,python,random}` | Escolhe o personagem (padrão: `random`, que sorteia um mascote ao iniciar) |
| `--self-test` | Valida todas as poses (Clawd, Ferris e Python) e voos em vários tamanhos de tela sem abrir o `curses` |

### Atalhos interativos (`clawd.py -i`)

| Tecla | Ação |
| --- | --- |
| `1`–`7` | Troca o humor (`happy`, `neutral`, `curious`, `sleepy`, `angry`, `surprised`, `stressed`) |
| `t` | Trabalhar no notebook |
| `d` | Dançar |
| `j` | Pular (`hop`) |
| `p` | Paraquedas (`chute`) |
| `k` | Jetpack (`jet`) |
| `g` | Wingsuit (`wing`) |
| `f` | Faz o vaga-lume/mosca aparecer |
| `w` | Piscadela (`wink`) |
| `Espaço` | Pisca os dois olhos |
| `m` | Alterna entre Clawd, Ferris e Python |
| `h` | Mostra/oculta o HUD |
| `q` ou `Esc` | Sai |

---

## `clawd.html` — Versão web

Arquivo único HTML/CSS/JS sem dependências externas, com suporte automático a tema claro/escuro e `prefers-reduced-motion`.

- **Controles:** botões para `Trabalhar`, `Dormir`, `Dançar`, `Pular`, `Paraquedas`, `Jetpack` e `Wingsuit`.
- **Interação direta:** clicar no mascote aciona `Trabalhar`; arrastar e soltar de qualquer ponto da tela escolhe automaticamente o retorno (`hop`, `wing`, `jet` ou `chute`) conforme a distância e a velocidade do arremesso.
- **Inatividade:** dorme após 60 segundos sem interação e acorda dançando ao clicar ou pressionar qualquer tecla.
- **Autoteste:** abra `clawd.html#teste` no navegador para rodar a verificação de sequências e pousos (o resultado aparece no texto abaixo dos botões).

---

## `otto_eye.py` — Olhos estilo OLED / GIFs do Otto

- Port de `olhos.cpp` (resolução virtual 128×64) renderizado com blocos `▀`, `▄`, `█` a `30 fps`, com 6 emoções (`NEUTRAL`, `HAPPY`, `SAD`, `SURPRISED`, `SLEEPY`, `ANGRY`), suavização (*easing*), movimentos rápidos de olhar (*saccade*) e piscadas.
- Quando `Pillow` está instalado e `otto_gifs/` está ao lado do script, reproduz automaticamente os 21 GIFs do Otto (dando mais peso a `neutral.gif`, repetindo cada sorteio de 1 a 3 vezes, com cache por tamanho de terminal e redesenho incremental por linha).
- Não possui flags de linha de comando; pressione qualquer tecla ou `Ctrl+C` para sair.

## Créditos

As animações em `otto_gifs/` vêm de [txp666/otto-emoji-gif-component](https://github.com/txp666/otto-emoji-gif-component) e são distribuídas sob a licença MIT (veja [otto_gifs/LICENSE](otto_gifs/LICENSE)).
