from datetime import datetime, timedelta, date, time
from fpdf import FPDF
from tabulate import tabulate
import re

# Configurações
TOLERANCIA_MINUTOS = 5
HORA_INICIO_NOTURNO = 22
HORA_FIM_NOTURNO = 5
INTERVALO = 60

# Tabelas de referência
REFERENCIAS = {
    "1": {"entrada_ref": (10, 0), "saida_ref": (18, 20)},
    "2": {"entrada_ref": (11, 0), "saida_ref": (19, 20)},
    "3": {"entrada_ref": (13, 40), "saida_ref": (22, 0)}
}

dias = {}

def converter(hora_time):
    hoje = date.today()
    return datetime.combine(hoje, hora_time)

def pedir_referencia():
    while True:
        ref = input("Horário de referência (1=10:00, 2=11:00, 3=13:40): ").strip()
        if ref in REFERENCIAS:
            return ref
        print("⚠ Opção inválida. Digite 1, 2 ou 3.")

def calcular_noturno(entrada, saida):
    minutos = 0
    atual = entrada
    while atual < saida:
        if atual.hour >= HORA_INICIO_NOTURNO or atual.hour < HORA_FIM_NOTURNO:
            minutos += 1
        atual += timedelta(minutes=1)
    return minutos

def calcular_dia(entrada, saida_intervalo, volta_intervalo, saida_final, entrada_ref, saida_ref):
    # 1. Total trabalhado
    periodo1 = int((saida_intervalo - entrada).total_seconds() // 60)
    periodo2 = int((saida_final - volta_intervalo).total_seconds() // 60)
    minutos_trabalhados = periodo1 + periodo2

    noturno = 0

    # 2. Diferença na entrada
    diff_entrada = int((entrada - entrada_ref).total_seconds() // 60)
    
    saldo = 0
    if diff_entrada > TOLERANCIA_MINUTOS:
        saldo -= diff_entrada
    elif diff_entrada < -TOLERANCIA_MINUTOS:
        saldo += abs(diff_entrada)

    # 3. Diferença no intervalo
    diff_intervalo = int((volta_intervalo - saida_intervalo).total_seconds() // 60)
    
    if diff_intervalo > INTERVALO + TOLERANCIA_MINUTOS:
        saldo -= (diff_intervalo - INTERVALO)
    elif diff_intervalo < INTERVALO - TOLERANCIA_MINUTOS:
        saldo += (INTERVALO - diff_intervalo)

    # 4. Diferença na saída
    diff_saida = int((saida_final - saida_ref).total_seconds() // 60)

    if saida_final.hour < 22 or (saida_final.hour == 22 and saida_final.minute == 0):
        if diff_saida > TOLERANCIA_MINUTOS:
            saldo += diff_saida
        elif diff_saida < -TOLERANCIA_MINUTOS:
            saldo -= abs(diff_saida)
    else:
        diff_ate_22 = int((saida_final - saida_ref).total_seconds() // 60)
        noturno += diff_ate_22
    
    # 5. Definir extras/faltas
    extras = faltas = 0
    if saldo > 0:
        extras = saldo
    elif saldo < 0:
        faltas = abs(saldo)

    return minutos_trabalhados, extras, faltas, noturno

def input_horario(mensagem):
    padrao = re.compile(r'^\d{2}:\d{2}$')
    while True:
        entrada = input(mensagem).strip()
        if entrada == "FOLGA":
            return "FOLGA"
        elif entrada == "ATESTADO":
            return "ATESTADO"
        elif entrada == "FALTA":
            return "FALTA"
        if not padrao.match(entrada):
            print("⚠ Formato inválido! Digite no formato HH:MM (ex: 08:30).")
            continue
        try:
            horario = datetime.strptime(entrada, "%H:%M").time()
            return horario
        except ValueError:
            print("⚠ Horário inválido! Digite um horário válido (ex: 23:59).")

def mostrar_tabela():
    tabela = []
    for dia in sorted(dias.keys()):
        reg = dias[dia]
        tabela.append([
            f"{dia:02d}", reg['status'], reg['entrada'], reg['saida_int'], reg['volta_int'], reg['saida_final'],
            f"{reg['trabalhados']//60}h{reg['trabalhados']%60:02d}",
            f"{reg['extras']//60}h{reg['extras']%60:02d}",
            f"{reg['faltas']//60}h{reg['faltas']%60:02d}",
            f"{reg['noturno']//60}h{reg['noturno']%60:02d}",
            f"{reg['horas_100']//60}h{reg['horas_100']%60:02d}" if reg['horas_100'] > 0 else "-"
        ])
    print(tabulate(tabela, headers=["Dia","Status","Entrada","Saída Int.","Volta Int.","Saída Final",
                                    "Trabalhadas","Extras","Faltas","Noturno","Horas 100%"], tablefmt="grid"))

class PDF(FPDF):
    def header(self):
        self.set_font("Arial", "B", 12)
        self.cell(0, 10, "Relatório de Ponto", border=False, ln=True, align="C")
        self.ln(3)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.cell(0, 10, f"Página {self.page_no()}", 0, 0, "C")

def gerar_pdf(funcionario, nome_arquivo=None):
    if nome_arquivo is None:
        nome_arquivo = f"ficha_ponto_{funcionario.replace(' ', '_')}.pdf"

    pdf = PDF()
    pdf.add_page()

    pdf.set_font("Arial", size=9)
    pdf.cell(200, 8, f"Funcionário: {funcionario}", ln=True, align="L")
    pdf.ln(2)

    colunas = ["Dia","Status","Entrada","Saída Int.","Volta Int.","Saída Final",
               "Trabalhadas","Extras","Faltas","Noturno","Horas 100%"]
    larguras = [10, 20, 15, 17, 17, 17, 22, 17, 17, 17, 22]

    def formatar_hora(h):
        if isinstance(h, time):
            return h.strftime("%H:%M")
        elif isinstance(h, str):
            return h
        else:
            return "-"

    def cabecalho():
        pdf.set_fill_color(180, 200, 255)
        pdf.set_font("Arial", "B", 7)
        for i, col in enumerate(colunas):
            pdf.cell(larguras[i], 6, col, border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_font("Arial", size=7)

    cabecalho()

    total_trab = total_ext = total_falt = total_not = total_100 = 0
    qtd_feriados = qtd_folgas = 0
    fill = False

    for dia in sorted(dias.keys()):
        if pdf.get_y() > 270:
            pdf.add_page()
            cabecalho()

        reg = dias[dia]

        if reg["status"] == "FERIADO":
            qtd_feriados += 1
        if reg["status"] == "FOLGA":
            qtd_folgas += 1

        linha = [
            f"{dia:02d}",
            reg['status'],
            formatar_hora(reg['entrada']),
            formatar_hora(reg['saida_int']),
            formatar_hora(reg['volta_int']),
            formatar_hora(reg['saida_final']),
            f"{reg['trabalhados']//60}h{reg['trabalhados']%60:02d}",
            f"{reg['extras']//60}h{reg['extras']%60:02d}",
            f"{reg['faltas']//60}h{reg['faltas']%60:02d}",
            f"{reg['noturno']//60}h{reg['noturno']%60:02d}",
            f"{reg['horas_100']//60}h{reg['horas_100']%60:02d}" if reg['horas_100'] > 0 else "-"
        ]

        total_trab += reg['trabalhados']
        total_ext += reg['extras']
        total_falt += reg['faltas']
        total_not += reg['noturno']
        total_100 += reg['horas_100']

        pdf.set_fill_color(240, 240, 240) if fill else pdf.set_fill_color(255, 255, 255)
        for i, dado in enumerate(linha):
            pdf.cell(larguras[i], 6, dado, border=1, align="C", fill=True)
        pdf.ln()
        fill = not fill

    pdf.ln(5)
    pdf.set_font("Arial", "B", 9)
    pdf.cell(0, 8, "Resumo Final", ln=True)
    pdf.set_font("Arial", size=8)
    pdf.cell(0, 6, f"Total Trabalhadas: {total_trab//60}h{total_trab%60:02d}", ln=True)
    pdf.cell(0, 6, f"Total Extras: {total_ext//60}h{total_ext%60:02d}", ln=True)
    pdf.cell(0, 6, f"Total Faltas: {total_falt//60}h{total_falt%60:02d}", ln=True)
    pdf.cell(0, 6, f"Total Noturno: {total_not//60}h{total_not%60:02d}", ln=True)
    pdf.cell(0, 6, f"Horas 100% (Feriados): {total_100//60}h{total_100%60:02d}", ln=True)
    pdf.cell(0, 6, f"Dias de Feriado Trabalhados: {qtd_feriados}", ln=True)
    pdf.cell(0, 6, f"Dias de Folga: {qtd_folgas}", ln=True)

    pdf.output(nome_arquivo)
    print(f"\n✅ PDF gerado: {nome_arquivo}")

# Loop Principal
while True:
    print("\n=== MENU ===")
    print("1 - Inserir/editar um dia")
    print("2 - Mostrar tabela")
    print("3 - Gerar PDF e sair")
    print("4 - Definir feriados")
    opcao = input("Escolha: ")

    if opcao == "1":
        dia = int(input("Digite o dia (1-31): "))
        entrada = input_horario("  Entrada (HH:MM) ou digite 'FOLGA', 'ATESTADO' ou 'FALTA': ")

        if entrada == "FOLGA":
            dias[dia] = {
                "status": "FOLGA",
                "entrada": "-","saida_int": "-","volta_int": "-","saida_final": "-",
                "trabalhados": 440,"extras": 0,"faltas": 0,"noturno": 0,"horas_100": 0
            }
            print(f"✅ Dia {dia:02d} marcado como FOLGA.")
        elif entrada == "ATESTADO":
            dias[dia] = {
                "status": "ATESTADO",
                "entrada": "-","saida_int": "-","volta_int": "-","saida_final": "-",
                "trabalhados": 440,"extras": 0,"faltas": 0,"noturno": 0,"horas_100": 0
            }
            print(f"✅ Dia {dia:02d} marcado como ATESTADO.")
        elif entrada == "FALTA":
            dias[dia] = {
                "status": "FALTA",
                "entrada": "-","saida_int": "-","volta_int": "-","saida_final": "-",
                "trabalhados": 0,"extras": 0,"faltas": 440,"noturno": 0,"horas_100": 0
            }
            print(f"✅ Dia {dia:02d} marcado como FALTA.")
        else:
            ref = pedir_referencia()
            print("Referência escolhida:", ref)
            entrada_ref = datetime.now().replace(
                hour=REFERENCIAS[ref]["entrada_ref"][0],
                minute=REFERENCIAS[ref]["entrada_ref"][1],
                second=0, microsecond=0
            )
            saida_ref = datetime.now().replace(
                hour=REFERENCIAS[ref]["saida_ref"][0],
                minute=REFERENCIAS[ref]["saida_ref"][1],
                second=0, microsecond=0
            )

            saida_int = input_horario("  Saída Intervalo (HH:MM): ")
            volta_int = input_horario("  Volta Intervalo (HH:MM): ")
            saida_final = input_horario("  Saída Final (HH:MM): ")

            e = converter(entrada)
            si = converter(saida_int)
            vi = converter(volta_int)
            sf = converter(saida_final)

            trab, ext, falt, noturno = calcular_dia(e, si, vi, sf, entrada_ref, saida_ref)
            
            dias[dia] = {
                "status": "NORMAL",
                "entrada": entrada,"saida_int": saida_int,"volta_int": volta_int,"saida_final": saida_final,
                "trabalhados": trab,"extras": ext,"faltas": falt,"noturno": noturno,
                "horas_100": 0
            }
            print(f"✅ Dia {dia:02d} salvo com sucesso.")

    elif opcao == "2":
        if dias:
            mostrar_tabela()
        else:
            print("⚠ Nenhum dado cadastrado.")

    elif opcao == "3":
        if dias:
            funcionario = input("Digite o nome do funcionário: ")
            gerar_pdf(funcionario)
        else:
            print("⚠ Nenhum dado para gerar PDF.")

    elif opcao == "4":
        if not dias:
            print("⚠ Nenhum dado cadastrado para marcar feriado.")
            continue
        entrada = input("Digite os dias de feriado (ex: 1,7,15): ").strip()
        if entrada:
            feriados = [int(d.strip()) for d in entrada.split(",") if d.strip().isdigit()]
            for dia in feriados:
                if dia in dias and dias[dia]["status"] not in ["FOLGA", "ATESTADO", "FALTA"]:
                    dias[dia]["status"] = "FERIADO"
                    dias[dia]["horas_100"] = dias[dia]["trabalhados"]
                    dias[dia]["extras"] = 0
                    dias[dia]["faltas"] = 0
            print(f"✅ Dias {feriados} marcados como FERIADO.")
        else:
            print("⚠ Nenhum dia informado.")

    else:
        print("⚠ Opção inválida.")