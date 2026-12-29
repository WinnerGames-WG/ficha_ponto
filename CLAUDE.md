# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Responda ao usuário em português.

## Visão geral

Programa interativo de console (interface em português) que registra a ficha de ponto mensal dos funcionários em SQLite e a exporta para PDF. Todo o código está em `ficha.py`; a distribuição é um executável único para Windows, `dist/ficha.exe`. `build/` e `dist/` são gerados pelo PyInstaller. Não há testes nem configuração de linter. **O repositório é público**: não inclua dados de funcionários. O banco, os PDFs e `dist/` ficam fora do git: os dois primeiros têm dados de funcionários.

## Comandos

```powershell
pip install -r requirements.txt                # Python 3.11
python ficha.py                                # executar
python -m PyInstaller ficha.spec               # regenerar dist/ficha.exe (necessário após cada mudança em ficha.py)
```

O menu é um laço `while True` no nível do módulo, sem a proteção `if __name__ == "__main__"`, então `import ficha` inicia o programa. Teste em uma cópia fora do projeto, porque o banco é criado ao lado do `ficha.py`. Para testar isoladamente funções como `calcular_dia`, primeiro mova o laço para dentro dessa proteção. Para exercitar o programa como está, envie as respostas por stdin com `PYTHONIOENCODING=utf-8` definido (os emojis das mensagens causam `UnicodeEncodeError` em cp1252); comece com a opção 5, o nome do funcionário e o mês, e termine com a opção 7, senão ele acaba em `EOFError`.

## Instalador e atualização

- Publicar: mude `VERSAO` em `ficha.py`, envie o commit e a tag `vX.Y.Z` de mesmo número. `.github/workflows/release.yml` gera `FichaPonto-Setup.exe` (Inno Setup, `instalador.iss`) e a release. Toda release chega sozinha aos usuários, então teste antes.
- `atualizador.py` roda ao abrir, só na versão instalada (existe `unins000.exe` ao lado do `.exe`): consulta a última release, confere o SHA-256, inicia o instalador silencioso e fecha; o instalador espera o `.exe` ser liberado e o reabre. `atualizacao.txt` limita a uma tentativa por dia por versão.
- O instalador nunca inclui `config.json` nem o banco. Por isso, mudar `TURNOS_PADRAO` **não** altera os turnos de quem já instalou.
- Não mude `AppId`, o nome do instalador nem `URL_RELEASE`: as versões já instaladas dependem deles.

## Arquitetura

- `dias` é um dicionário global, número do dia → registro, só do funcionário e mês abertos. O estado persistente fica em `ficha_ponto.db` (SQLite, tabela `registros`, chave `funcionario` + `mes` `AAAA-MM` + `dia`), na mesma pasta do `config.json`. Altere `dias` só por `salvar_dias`/`apagar_dia`, que gravam no banco antes da memória. O banco guarda os valores já calculados: mudar o `config.json` ou o cálculo não altera dias antigos. O PDF é gravado no diretório atual.
- Um campo novo no registro exige alterar `CAMPOS`, o `CREATE TABLE` e a migração em `abrir_banco`, controlada por `PRAGMA user_version` (hoje 1).
- Todo registro tem as mesmas chaves: `status`, `entrada`, `saida_int`, `volta_int`, `saida_final`, `trabalhados`, `extras`, `faltas`, `noturno`, `extra_noturno`, `horas_100`, `extra_not_100`. Todas as quantidades são minutos inteiros, formatados como `XhMM` só na saída. Os quatro horários são `datetime.time` nos dias trabalhados e `"-"` nos demais.
- Os turnos vêm de `config.json`, cada um com `entrada`, `saida`, `intervalo` e `jornada` (tudo em `HH:MM`), lido uma vez na inicialização da pasta do `ficha.py` ou, no executável, da pasta do `.exe` (ou seja, `dist/config.json` é separado do da raiz). Se não existir, é criado com `TURNOS_PADRAO`. Todos os campos são obrigatórios e `jornada` precisa ser igual a saída - entrada - intervalo; caso contrário, o programa mostra o erro e encerra.
- `mostrar_tabela` (console) e `gerar_pdf` (PDF) definem cada uma sua própria lista de colunas e montagem de linhas, então uma mudança de coluna precisa ser feita nas duas. No PDF, `larguras` também precisa corresponder a `colunas`.
- A biblioteca é a antiga `fpdf` 1.7.2, não a `fpdf2`. As fontes embutidas só aceitam latin-1, portanto nada de emoji ou `⚠` no texto do PDF.

## Regras de negócio

O texto enviado à contabilidade está em `regras/regras_apuracao_ponto.md` (e `.pdf`, gerado a partir dele). Ao mudar uma regra ou um turno, atualize os dois.

- `jornada` só é usada em folga, atestado e falta, que por isso também pedem o turno; `intervalo` é a referência do desvio de intervalo. Com `intervalo` `00:00` o programa não pergunta o intervalo, grava `"-"` e calcula com `si = vi = e`.
- `calcular_dia` não compara o total trabalhado com a jornada. Ela soma os desvios de entrada, intervalo e saída em um único `saldo`, que vira `extras` ou `faltas`. Cada desvio de até `TOLERANCIA_MINUTOS` (5) é ignorado; acima disso, conta o desvio inteiro, não só o excedente.
- Regras confirmadas pela contabilidade (12/2026): hora noturna reduzida de 52min30s, o sistema de folha não faz essa conversão, extras e atrasos do mesmo dia se compensam, intervalo não feito é hora extra, folga e atestado somam a jornada em `trabalhados`. Por decisão do usuário, não há limite diário de 10 minutos de tolerância.
- `reduzir_noturno` (x 8/7, arredondado por dia) é aplicada a `noturno`, `extra_noturno` e `extra_not_100`. `trabalhados` fica em horas de relógio. Horas noturnas dentro do turno não geram extra pela redução (nenhum turno atual tem).
- As horas entre 22:00 e 05:00, sem o intervalo, se dividem em `extra_noturno` (extra feito nesse horário) e `noturno` (as demais, inclusive as que só compensaram atraso). `extras` (coluna "Extra Dia") é o extra fora desse horário. As colunas não se sobrepõem. Atrasos do dia abatem primeiro `extras`, depois `extra_noturno`.
- Um horário menor que o anterior é tratado como do dia seguinte (`apos`), o que permite saída depois da meia-noite e turnos que viram o dia.
- `FOLGA` e `ATESTADO` creditam a jornada do turno como trabalhada; `FALTA` a registra em `faltas`.
- `FERIADO` é aplicado depois (opção 4 do menu) a dias já cadastrados: `extra_not_100` recebe todas as horas noturnas do dia, já reduzidas; `horas_100` é `trabalhados` menos essas horas em tempo de relógio (`noturno_no_relogio`); `extras`, `faltas`, `noturno` e `extra_noturno` são zerados. Ex.: 11h45 com 1h45 noturna = 10h00 + 2h00.

## Comportamentos atuais que podem surpreender

- A opção 3 só encerra se o PDF for salvo; em caso de erro, `gerar_pdf` avisa, devolve `False` e o menu continua.
- Só a pergunta de entrada aceita `FOLGA`/`ATESTADO`/`FALTA` (`aceita_status=True`). As outras, e a do dia (`pedir_dia`), usam `ler_com_mascara` (`msvcrt`, só Windows), que lê tecla a tecla; com stdin redirecionado ela cai no `input()` comum, então testes por pipe não passam pela máscara.
