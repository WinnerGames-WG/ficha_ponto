# Regras de apuração do ponto

Versão de 29/12/2026. Este documento descreve como o programa de ficha de ponto calcula as horas de cada dia.

## 1. Turnos

| Turno | Entrada | Saída | Intervalo | Jornada |
|---|---|---|---|---|
| 1 | 10:00 | 19:24 | 1h00 | 8h24 |
| 2 | 12:36 | 22:00 | 1h00 | 8h24 |
| 3 | 06:00 | 10:48 | sem intervalo | 4h48 |
| 4 | 11:00 | 20:24 | 1h00 | 8h24 |

Cada dia é comparado com os horários do turno informado no lançamento. Quando a saída ocorre depois da meia-noite, todas as horas ficam no dia da entrada.

## 2. Tolerância

- São comparados três itens: o horário de entrada, a duração do intervalo e o horário de saída.
- Diferença de **até 5 minutos** em um item é ignorada.
- Diferença **acima de 5 minutos** conta inteira, e não só o que passou de 5. Exemplo: 6 minutos a mais contam como 6 minutos.
- Cada item é avaliado separadamente. **Não é aplicado limite diário** para a soma das diferenças ignoradas.
- A coluna Trabalhadas mostra sempre o tempo real, mesmo quando a diferença é ignorada.

## 3. Compensação no mesmo dia

- Atrasos, saídas antecipadas e intervalos maiores se compensam com o tempo a mais feito **no mesmo dia**.
- O resultado do dia é um só: ou sobra extra, ou sobra falta.
- O atraso desconta primeiro do Extra Dia e, se não for suficiente, do Extra Noturno.
- Não há compensação entre dias diferentes.

## 4. Intervalo

- Intervalo maior que o previsto conta como falta.
- Intervalo menor que o previsto conta como extra.
- Intervalo **não feito** é pago como hora extra. Nos turnos com 1h00 de intervalo, gera 1h00 de Extra Dia.

Nos três casos valem a tolerância e a compensação dos itens 2 e 3.

## 5. Horas extras de dia e noturnas

As horas extras são separadas pelo horário em que foram feitas:

- **Extra Dia:** hora extra feita fora do período das 22:00 às 05:00.
- **Extra Noturno:** hora extra feita entre 22:00 e 05:00, com a redução do item 6.

As duas não se somam: cada hora aparece em uma só coluna.

## 6. Hora noturna reduzida

- O período noturno vai das **22:00 às 05:00**.
- Cada **52min30s** de trabalho nesse período vale **1 hora**.
- A conversão é feita pelo programa, com arredondamento para o minuto mais próximo em cada dia. O sistema de folha **não** deve converter de novo.

| Tempo no relógio | Conta como |
|---|---|
| 52min30s | 1h00 |
| 1h00 | 1h09 |
| 1h45 | 2h00 |
| 3h30 | 4h00 |
| 7h00 (22:00 às 05:00) | 8h00 |

A redução vale para as colunas Noturno, Extra Noturno e Extra Noturno 100%. A coluna Trabalhadas fica no tempo de relógio.

## 7. Coluna Noturno

Mostra as horas feitas entre 22:00 e 05:00 que **não são extras**, para pagamento só do adicional noturno. Com os turnos atuais, isso acontece quando:

- as horas noturnas serviram para compensar atraso do mesmo dia; ou
- a saída depois das 22:00 ficou dentro da tolerância de 5 minutos.

Exemplo: turno 2, entrada 12:51 e saída 22:15. Os 15 minutos depois das 22:00 valem 17 com a redução. Desses, 15 compensam o atraso e ficam em Noturno (0h15), e 2 ficam em Extra Noturno (0h02). Não há falta.

## 8. Feriado trabalhado

- Toda a jornada trabalhada é paga como 100%, separada em duas colunas:
  - **Horas 100%:** as horas feitas fora do período das 22:00 às 05:00.
  - **Extra Noturno 100%:** as horas feitas entre 22:00 e 05:00, com a redução do item 6.
- Em feriado não são apurados Extra Dia, Extra Noturno, Noturno nem Faltas.

Exemplo: das 11:00 às 23:45, com 1h00 de intervalo, são 11h45 trabalhadas. As 10h00 até as 22:00 vão para Horas 100%, e a 1h45 depois das 22:00 vai para Extra Noturno 100% como 2h00.

## 9. Folga, atestado e falta

| Situação | Trabalhadas | Faltas |
|---|---|---|
| Folga | jornada do turno | 0h00 |
| Atestado | jornada do turno | 0h00 |
| Falta | 0h00 | jornada do turno |

A jornada do turno é de 8h24 nos turnos 1, 2 e 4, e de 4h48 no turno 3.

## 10. Exemplos

| Turno | Entrada | Intervalo | Saída | Trabalhadas | Extra Dia | Faltas | Noturno | Extra Not. |
|---|---|---|---|---|---|---|---|---|
| 1 | 10:00 | 14:00 às 15:00 | 19:28 | 8h28 | 0h00 | 0h00 | 0h00 | 0h00 |
| 1 | 10:00 | 14:00 às 15:00 | 20:30 | 9h30 | 1h06 | 0h00 | 0h00 | 0h00 |
| 1 | 10:00 | 14:00 às 15:00 | 18:00 | 7h00 | 0h00 | 1h24 | 0h00 | 0h00 |
| 1 | 10:00 | não fez | 19:24 | 9h24 | 1h00 | 0h00 | 0h00 | 0h00 |
| 2 | 12:36 | 17:00 às 18:30 | 22:00 | 7h54 | 0h00 | 0h30 | 0h00 | 0h00 |
| 2 | 12:36 | 17:00 às 18:00 | 23:00 | 9h24 | 0h00 | 0h00 | 0h00 | 1h09 |
| 2 | 12:36 | 17:00 às 18:30 | 23:00 | 8h54 | 0h00 | 0h00 | 0h30 | 0h39 |
| 2 | 12:51 | 17:00 às 18:00 | 22:15 | 8h24 | 0h00 | 0h00 | 0h15 | 0h02 |
| 4 | 11:00 | 15:00 às 16:00 | 23:45 | 11h45 | 1h36 | 0h00 | 0h00 | 2h00 |
| 3 | 06:00 | sem intervalo | 12:00 | 6h00 | 1h12 | 0h00 | 0h00 | 0h00 |
| 3 | 06:00 | sem intervalo | 09:00 | 3h00 | 0h00 | 1h48 | 0h00 | 0h00 |

## 11. Situações ainda sem regra definida

Pedimos que a contabilidade informe como apurar:

1. **Trabalho em dia de folga ou domingo:** hoje é calculado como um dia normal, sem 100%.
2. **Feriado não trabalhado:** hoje não há lançamento próprio para essa situação.
