# Ficha de Ponto

Programa de console para Windows que registra a ficha de ponto mensal dos funcionários, calcula extras, faltas e horas noturnas e gera o relatório em PDF.

## Instalar

Baixe e execute o [FichaPonto-Setup.exe](https://github.com/WinnerGames-WG/ficha_ponto/releases/latest/download/FichaPonto-Setup.exe). Não é preciso ter Python nem ser administrador.

O instalador não tem assinatura digital, então o Windows pode mostrar "O Windows protegeu o computador". Nesse caso, clique em **Mais informações** e em **Executar assim mesmo**.

## Atualizações

Ao abrir, o programa procura uma versão nova, instala e abre de novo sozinho. Sem internet, ele abre normalmente na versão atual.

## Onde ficam os arquivos

| O quê | Onde |
|---|---|
| PDFs | `Documentos\Ficha de Ponto` |
| Banco de dados (`ficha_ponto.db`) e turnos (`config.json`) | `%LOCALAPPDATA%\Programs\Ficha de Ponto` |

O banco fica só no computador e não tem senha: faça cópias dele. Atualizar ou desinstalar não apaga o banco nem os turnos.

## Regras de cálculo

Veja [regras/regras_apuracao_ponto.md](regras/regras_apuracao_ponto.md).

## Publicar uma versão

1. Mude `VERSAO` em `ficha.py` e envie o commit.
2. Envie a tag de mesmo número: `git tag v1.0.1` e `git push origin v1.0.1`.

O GitHub Actions gera o instalador e publica a release. Os computadores atualizam na próxima vez que o programa for aberto.
