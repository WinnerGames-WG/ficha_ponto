from datetime import datetime, timedelta, date, time
from fpdf import FPDF
from tabulate import tabulate
import calendar
import json
import msvcrt
import os
import re
import sqlite3
import sys

from atualizador import atualizar

# Ao mudar, publique a tag de mesmo número (ex: v1.0.1): é ela que dispara a atualização
VERSAO = "1.0.0"

# Saída redirecionada pode não aceitar os símbolos das mensagens
sys.stdout.reconfigure(errors="replace")

if "--versao" in sys.argv:
    print(VERSAO)
    sys.exit()

print(f"Ficha de Ponto {VERSAO}")
if atualizar(VERSAO):
    sys.exit()

# Configurações
TOLERANCIA_MINUTOS = 5
HORA_INICIO_NOTURNO = 22
HORA_FIM_NOTURNO = 5

# Turnos usados para criar o config.json quando ele não existe
TURNOS_PADRAO = {
    "1": {"entrada": "10:00", "saida": "19:24", "intervalo": "01:00", "jornada": "08:24"},
    "2": {"entrada": "12:36", "saida": "22:00", "intervalo": "01:00", "jornada": "08:24"},
    "3": {"entrada": "06:00", "saida": "10:48", "intervalo": "00:00", "jornada": "04:48"},
    "4": {"entrada": "11:00", "saida": "20:24", "intervalo": "01:00", "jornada": "08:24"}
}

def caminho_na_pasta(nome):
    # No .exe do PyInstaller, __file__ aponta para uma pasta temporária
    base = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    return os.path.join(os.path.dirname(base), nome)

def caminho_config():
    return caminho_na_pasta("config.json")

def ler_horario(codigo, turno, chave):
    """Lê um campo HH:MM obrigatório de um turno do config."""
    if not isinstance(turno, dict) or chave not in turno:
        raise ValueError(f'falta informar "{chave}" no turno "{codigo}" (formato HH:MM)')
    try:
        return datetime.strptime(turno[chave], "%H:%M").time()
    except (TypeError, ValueError):
        raise ValueError(f'"{chave}" do turno "{codigo}" precisa estar no formato HH:MM (ex: 08:30)')

def em_minutos(horario):
    return horario.hour * 60 + horario.minute

def carregar_config():
    caminho = caminho_config()
    if not os.path.exists(caminho):
        with open(caminho, "w", encoding="utf-8") as arq:
            json.dump({"turnos": TURNOS_PADRAO}, arq, ensure_ascii=False, indent=4)

    # utf-8-sig aceita arquivos salvos com BOM pelo Bloco de Notas
    with open(caminho, encoding="utf-8-sig") as arq:
        config = json.load(arq)

    turnos = config.get("turnos") if isinstance(config, dict) else None
    if not isinstance(turnos, dict) or not turnos:
        raise ValueError('é preciso ter ao menos um turno em "turnos"')

    referencias = {}
    for codigo, turno in turnos.items():
        entrada = ler_horario(codigo, turno, "entrada")
        saida = ler_horario(codigo, turno, "saida")
        intervalo = em_minutos(ler_horario(codigo, turno, "intervalo"))
        jornada = em_minutos(ler_horario(codigo, turno, "jornada"))

        # O % trata os turnos que viram a meia-noite
        calculada = (em_minutos(saida) - em_minutos(entrada)) % (24 * 60) - intervalo
        if jornada != calculada:
            raise ValueError(
                f'no turno "{codigo}" a jornada informada é {jornada//60}h{jornada%60:02d}, mas '
                f'saída - entrada - intervalo dá {max(calculada, 0)//60}h{max(calculada, 0)%60:02d}')

        referencias[codigo.strip()] = {
            "entrada_ref": entrada, "saida_ref": saida,
            "intervalo": intervalo, "jornada": jornada
        }
    return referencias

try:
    REFERENCIAS = carregar_config()
except (OSError, ValueError) as erro:
    print(f"⚠ Erro no arquivo {caminho_config()}: {erro}")
    input("Corrija o arquivo e abra o programa de novo. Pressione Enter para sair.")
    sys.exit(1)

# Dias do funcionário e mês abertos; toda alteração passa por salvar_dias/apagar_dia
dias = {}

# Banco de dados: um registro por funcionário, mês (AAAA-MM) e dia
CAMPOS_HORA = ["entrada", "saida_int", "volta_int", "saida_final"]
CAMPOS = ["status"] + CAMPOS_HORA + ["trabalhados", "extras", "faltas", "noturno", "extra_noturno", "horas_100", "extra_not_100"]

def abrir_banco():
    conexao = sqlite3.connect(caminho_na_pasta("ficha_ponto.db"))
    with conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS registros (
                funcionario TEXT NOT NULL,
                mes TEXT NOT NULL,
                dia INTEGER NOT NULL,
                status TEXT NOT NULL,
                entrada TEXT NOT NULL,
                saida_int TEXT NOT NULL,
                volta_int TEXT NOT NULL,
                saida_final TEXT NOT NULL,
                trabalhados INTEGER NOT NULL,
                extras INTEGER NOT NULL,
                faltas INTEGER NOT NULL,
                noturno INTEGER NOT NULL,
                extra_noturno INTEGER NOT NULL,
                horas_100 INTEGER NOT NULL,
                extra_not_100 INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (funcionario, mes, dia)
            )""")
        # Versão 1: feriado com extra_not_100 em coluna própria e horas_100 sem o tempo noturno de relógio
        if conexao.execute("PRAGMA user_version").fetchone()[0] < 1:
            colunas = [linha[1] for linha in conexao.execute("PRAGMA table_info(registros)")]
            conexao.execute("BEGIN")
            if "extra_not_100" not in colunas:
                conexao.execute("ALTER TABLE registros ADD COLUMN extra_not_100 INTEGER NOT NULL DEFAULT 0")
            conexao.execute("""
                UPDATE registros SET
                    extra_not_100 = noturno + extra_noturno + extra_not_100,
                    horas_100 = trabalhados - ((noturno + extra_noturno + extra_not_100) * 7 + 4) / 8,
                    noturno = 0, extra_noturno = 0
                WHERE status = 'FERIADO'""")
            conexao.execute("PRAGMA user_version = 1")
    return conexao

try:
    banco = abrir_banco()
except sqlite3.Error as erro:
    print(f"⚠ Erro ao abrir o banco {caminho_na_pasta('ficha_ponto.db')}: {erro}")
    input("Pressione Enter para sair.")
    sys.exit(1)

def listar_funcionarios():
    return [nome for (nome,) in banco.execute("SELECT DISTINCT funcionario FROM registros ORDER BY funcionario")]

def carregar_dias(funcionario, mes):
    dias.clear()
    consulta = f"SELECT dia, {', '.join(CAMPOS)} FROM registros WHERE funcionario = ? AND mes = ?"
    for dia, *valores in banco.execute(consulta, (funcionario, mes)):
        reg = dict(zip(CAMPOS, valores))
        for campo in CAMPOS_HORA:
            if reg[campo] != "-":
                reg[campo] = datetime.strptime(reg[campo], "%H:%M").time()
        dias[dia] = reg

def salvar_dias(funcionario, mes, novos):
    """Grava os dias no banco e só depois na memória. Devolve False se não conseguir."""
    linhas = []
    for dia, reg in novos.items():
        valores = [reg[c].strftime("%H:%M") if isinstance(reg[c], time) else reg[c] for c in CAMPOS]
        linhas.append([funcionario, mes, dia] + valores)
    marcas = ", ".join("?" * (len(CAMPOS) + 3))
    try:
        with banco:
            banco.executemany(
                f"INSERT OR REPLACE INTO registros (funcionario, mes, dia, {', '.join(CAMPOS)}) VALUES ({marcas})", linhas)
    except sqlite3.Error as erro:
        print(f"⚠ Não foi possível gravar no banco: {erro}. Nada foi alterado, tente de novo.")
        return False
    dias.update(novos)
    return True

def apagar_dia(funcionario, mes, dia):
    try:
        with banco:
            banco.execute("DELETE FROM registros WHERE funcionario = ? AND mes = ? AND dia = ?", (funcionario, mes, dia))
    except sqlite3.Error as erro:
        print(f"⚠ Não foi possível apagar no banco: {erro}. Nada foi alterado, tente de novo.")
        return False
    del dias[dia]
    return True

def converter(hora_time):
    hoje = date.today()
    return datetime.combine(hoje, hora_time)

def apos(momento, anterior):
    """Passa para o dia seguinte um horário menor que o anterior (virada da meia-noite)."""
    return momento + timedelta(days=1) if momento < anterior else momento

def pedir_referencia():
    print("  Turnos:")
    for codigo, turno in REFERENCIAS.items():
        print(f"    {codigo} = {turno['entrada_ref']:%H:%M} às {turno['saida_ref']:%H:%M}"
              + ("" if turno['intervalo'] else " (sem intervalo)"))
    while True:
        ref = input("Horário de referência: ").strip()
        if ref in REFERENCIAS:
            return ref
        print(f"⚠ Opção inválida. Digite uma destas: {', '.join(REFERENCIAS)}.")

def calcular_noturno(entrada, saida):
    minutos = 0
    atual = entrada
    while atual < saida:
        if atual.hour >= HORA_INICIO_NOTURNO or atual.hour < HORA_FIM_NOTURNO:
            minutos += 1
        atual += timedelta(minutes=1)
    return minutos

def reduzir_noturno(minutos):
    """Converte minutos de relógio em hora noturna reduzida: 52min30s valem 1 hora (x 8/7)."""
    return (minutos * 8 + 3) // 7  # + 3 arredonda para o minuto mais próximo

def noturno_no_relogio(minutos):
    """Desfaz reduzir_noturno: devolve os minutos de relógio que geraram a hora reduzida."""
    return (minutos * 7 + 4) // 8

def calcular_dia(entrada, saida_intervalo, volta_intervalo, saida_final, entrada_ref, saida_ref, intervalo):
    # 1. Total trabalhado
    periodo1 = int((saida_intervalo - entrada).total_seconds() // 60)
    periodo2 = int((saida_final - volta_intervalo).total_seconds() // 60)
    minutos_trabalhados = periodo1 + periodo2

    # 2. Diferença na entrada
    diff_entrada = int((entrada - entrada_ref).total_seconds() // 60)
    
    saldo = 0
    if diff_entrada > TOLERANCIA_MINUTOS:
        saldo -= diff_entrada
    elif diff_entrada < -TOLERANCIA_MINUTOS:
        saldo += abs(diff_entrada)

    # 3. Diferença no intervalo
    diff_intervalo = int((volta_intervalo - saida_intervalo).total_seconds() // 60)
    
    if diff_intervalo > intervalo + TOLERANCIA_MINUTOS:
        saldo -= (diff_intervalo - intervalo)
    elif diff_intervalo < intervalo - TOLERANCIA_MINUTOS:
        saldo += (intervalo - diff_intervalo)

    # 4. Diferença na saída
    diff_saida = int((saida_final - saida_ref).total_seconds() // 60)

    if diff_saida > TOLERANCIA_MINUTOS:
        saldo += diff_saida
    elif diff_saida < -TOLERANCIA_MINUTOS:
        saldo -= abs(diff_saida)

    # 5. Noturno: trabalho entre 22:00 e 05:00, sem o intervalo, em hora reduzida
    noturno = reduzir_noturno(
        calcular_noturno(entrada, saida_intervalo) + calcular_noturno(volta_intervalo, saida_final))

    # 6. Extra noturno: trabalho noturno fora do turno, em hora reduzida
    extra_noturno = 0
    if diff_entrada < -TOLERANCIA_MINUTOS:
        extra_noturno += calcular_noturno(entrada, min(entrada_ref, saida_intervalo))
        extra_noturno += calcular_noturno(volta_intervalo, min(entrada_ref, saida_final))
    if diff_saida > TOLERANCIA_MINUTOS:
        extra_noturno += calcular_noturno(max(saida_ref, entrada), saida_intervalo)
        extra_noturno += calcular_noturno(max(saida_ref, volta_intervalo), saida_final)
    # O saldo já tem esses minutos pelo relógio; soma só o acréscimo da redução
    saldo += reduzir_noturno(extra_noturno) - extra_noturno
    extra_noturno = reduzir_noturno(extra_noturno)

    # 7. Definir extras/faltas
    extras = faltas = 0
    if saldo > 0:
        extras = saldo
    elif saldo < 0:
        faltas = abs(saldo)
    # Extra de dia e extra noturno são separados; atrasos abatem primeiro o extra de dia
    extra_noturno = min(extra_noturno, extras)
    extras -= extra_noturno
    noturno -= extra_noturno  # noturno fica só com as horas que não são extra

    return minutos_trabalhados, extras, faltas, noturno, extra_noturno

def ler_com_mascara(mensagem, max_digitos=4, separador=":"):
    """Lê tecla a tecla só números; a partir do 3º dígito coloca o separador (HH:MM, MM/AAAA) sozinho."""
    if not sys.stdin.isatty():
        return input(mensagem)

    print(mensagem, end="", flush=True)
    digitos = texto = ""
    while True:
        tecla = msvcrt.getwch()
        if tecla == "\r":
            print()
            return texto
        if tecla == "\x03":  # Ctrl+C
            raise KeyboardInterrupt
        if tecla in "\x00\xe0":  # setas e teclas de função enviam um segundo código
            if msvcrt.kbhit():
                msvcrt.getwch()
            continue
        if tecla == "\b":
            digitos = digitos[:-1]
        elif tecla in "0123456789" and len(digitos) < max_digitos:
            digitos += tecla
        else:
            continue
        apagar = "\b \b" * len(texto)
        texto = digitos if len(digitos) < 3 else f"{digitos[:2]}{separador}{digitos[2:]}"
        print(apagar + texto, end="", flush=True)

def pedir_dia(mes):
    ano, numero = map(int, mes.split("-"))
    ultimo = calendar.monthrange(ano, numero)[1]
    while True:
        dia = ler_com_mascara(f"Digite o dia (1-{ultimo}): ", max_digitos=2).strip()
        if dia.isdecimal() and 1 <= int(dia) <= ultimo:
            return int(dia)
        print(f"⚠ Dia inválido! Digite um número de 1 a {ultimo}.")

def pedir_funcionario():
    """Devolve o nome escolhido, ou None se a pessoa só apertar Enter."""
    cadastrados = listar_funcionarios()
    if cadastrados:
        print("\nFuncionários já cadastrados:")
        for i, nome in enumerate(cadastrados, 1):
            print(f"  {i} - {nome}")
    pergunta = "Número da lista ou nome de um novo funcionário (Enter = voltar): " if cadastrados else "Nome do funcionário (Enter = voltar): "
    while True:
        nome = " ".join(input(pergunta).split())
        if nome.isdecimal():
            if 1 <= int(nome) <= len(cadastrados):
                return cadastrados[int(nome) - 1]
            print("⚠ Esse número não está na lista.")
            continue
        if not nome:
            return None
        try:
            nome.encode("latin-1")
        except UnicodeEncodeError:
            print("⚠ O nome tem um caractere que o PDF não aceita.")
            continue
        # "ana silva" e "Ana Silva" são a mesma pessoa
        for existente in cadastrados:
            if existente.casefold() == nome.casefold():
                return existente
        return nome

def pedir_mes():
    """Devolve o mês no formato AAAA-MM."""
    atual = date.today().strftime("%m/%Y")
    while True:
        texto = ler_com_mascara(f"Mês/ano (MM/AAAA, Enter = {atual}): ", max_digitos=6, separador="/").strip() or atual
        if re.fullmatch(r"(0[1-9]|1[0-2])/20[0-9]{2}", texto):
            return f"{texto[3:]}-{texto[:2]}"
        print("⚠ Mês inválido! Digite no formato MM/AAAA (ex: 03/2026).")

def mes_por_extenso(mes):
    return f"{mes[5:]}/{mes[:4]}"

def abrir_ficha():
    """Escolhe funcionário e mês e carrega os dias. Devolve None se a pessoa voltar ao menu."""
    funcionario = pedir_funcionario()
    if funcionario is None:
        return None
    mes = pedir_mes()
    carregar_dias(funcionario, mes)
    print(f"✅ {funcionario}, {mes_por_extenso(mes)}: {len(dias)} dia(s) já lançado(s).")
    return funcionario, mes

def input_horario(mensagem, aceita_status=False):
    padrao = re.compile(r'^\d{2}:\d{2}$')
    while True:
        entrada = (input(mensagem) if aceita_status else ler_com_mascara(mensagem)).strip()
        if aceita_status and entrada in ("FOLGA", "ATESTADO", "FALTA"):
            return entrada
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
            f"{reg['extra_noturno']//60}h{reg['extra_noturno']%60:02d}",
            f"{reg['horas_100']//60}h{reg['horas_100']%60:02d}" if reg['horas_100'] > 0 else "-",
            f"{reg['extra_not_100']//60}h{reg['extra_not_100']%60:02d}" if reg['extra_not_100'] > 0 else "-"
        ])
    print(tabulate(tabela, headers=["Dia","Status","Entrada","Saída Int.","Volta Int.","Saída Final",
                                    "Trabalhadas","Extra Dia","Faltas","Noturno","Extra Not.","Horas 100%","Extra Not. 100%"], tablefmt="grid"))

class PDF(FPDF):
    def header(self):
        self.set_font("Arial", "B", 12)
        self.cell(0, 10, "Relatório de Ponto", border=False, ln=True, align="C")
        self.ln(3)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.cell(0, 10, f"Página {self.page_no()}", 0, 0, "C")

def gerar_pdf(funcionario, mes, nome_arquivo=None):
    """Gera o PDF e devolve True, ou avisa o motivo e devolve False se não conseguir salvar."""
    if nome_arquivo is None:
        nome_arquivo = "ficha_ponto_" + re.sub(r'[\\/:*?"<>|\s]', "_", funcionario) + f"_{mes}.pdf"

    pdf = PDF()
    pdf.add_page()

    pdf.set_font("Arial", size=9)
    pdf.cell(200, 6, f"Funcionário: {funcionario}", ln=True, align="L")
    pdf.cell(200, 6, f"Mês: {mes_por_extenso(mes)}", ln=True, align="L")
    pdf.ln(2)

    colunas = ["Dia","Status","Entrada","Saída Int.","Volta Int.","Saída Final",
               "Trabalhadas","Extra Dia","Faltas","Noturno","Extra Not.","Horas 100%","Extra Not. 100%"]
    larguras = [8, 16, 13, 14, 14, 16, 17, 14, 12, 13, 15, 16, 22]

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

    total_trab = total_ext = total_falt = total_not = total_ext_not = total_100 = total_not_100 = 0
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
            f"{reg['extra_noturno']//60}h{reg['extra_noturno']%60:02d}",
            f"{reg['horas_100']//60}h{reg['horas_100']%60:02d}" if reg['horas_100'] > 0 else "-",
            f"{reg['extra_not_100']//60}h{reg['extra_not_100']%60:02d}" if reg['extra_not_100'] > 0 else "-"
        ]

        total_trab += reg['trabalhados']
        total_ext += reg['extras']
        total_falt += reg['faltas']
        total_not += reg['noturno']
        total_ext_not += reg['extra_noturno']
        total_100 += reg['horas_100']
        total_not_100 += reg['extra_not_100']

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
    pdf.cell(0, 6, f"Total Extra Dia: {total_ext//60}h{total_ext%60:02d}", ln=True)
    pdf.cell(0, 6, f"Total Faltas: {total_falt//60}h{total_falt%60:02d}", ln=True)
    pdf.cell(0, 6, f"Total Noturno (hora reduzida de 52min30s, sem o extra noturno): {total_not//60}h{total_not%60:02d}", ln=True)
    pdf.cell(0, 6, f"Total Extra Noturno (hora reduzida de 52min30s): {total_ext_not//60}h{total_ext_not%60:02d}", ln=True)
    pdf.cell(0, 6, f"Horas 100% (Feriados, sem o extra noturno 100%): {total_100//60}h{total_100%60:02d}", ln=True)
    pdf.cell(0, 6, f"Total Extra Noturno 100% (Feriados, hora reduzida de 52min30s): {total_not_100//60}h{total_not_100%60:02d}", ln=True)
    pdf.cell(0, 6, f"Dias de Feriado Trabalhados: {qtd_feriados}", ln=True)
    pdf.cell(0, 6, f"Dias de Folga: {qtd_folgas}", ln=True)

    try:
        # Monta tudo antes de abrir o arquivo, para não estragar um PDF já existente
        conteudo = pdf.output(dest="S").encode("latin-1")
        with open(nome_arquivo, "wb") as arq:
            arq.write(conteudo)
    except OSError as erro:
        print(f"⚠ Não foi possível salvar {nome_arquivo}: {erro.strerror}")
        print("  Se o PDF estiver aberto, feche-o. Os dias continuam salvos, tente de novo.")
        return False
    print(f"\n✅ PDF gerado: {os.path.abspath(nome_arquivo)}")
    return True

# Loop Principal
ficha = None  # (funcionario, mes) aberto; só é pedido quando uma opção precisa
while True:
    print(f"\n=== MENU - {ficha[0]} - {mes_por_extenso(ficha[1])} ===" if ficha else "\n=== MENU ===")
    print("1 - Inserir/editar um dia")
    print("2 - Mostrar tabela")
    print("3 - Gerar PDF e sair")
    print("4 - Definir feriados")
    print("5 - Escolher funcionário e mês")
    print("6 - Apagar um dia")
    print("7 - Sair")
    opcao = input("Escolha: ")

    if opcao == "5" or (ficha is None and opcao in ("1", "2", "3", "4", "6")):
        ficha = abrir_ficha() or ficha
        if opcao == "5" or ficha is None:
            continue
    if ficha:
        funcionario, mes = ficha

    if opcao == "1":
        dia = pedir_dia(mes)
        entrada = input_horario("  Entrada (HH:MM) ou digite 'FOLGA', 'ATESTADO' ou 'FALTA': ", aceita_status=True)

        ref = pedir_referencia()
        turno = REFERENCIAS[ref]

        if entrada in ("FOLGA", "ATESTADO", "FALTA"):
            falta = entrada == "FALTA"
            registro = {
                "status": entrada,
                "entrada": "-","saida_int": "-","volta_int": "-","saida_final": "-",
                "trabalhados": 0 if falta else turno["jornada"],"extras": 0,
                "faltas": turno["jornada"] if falta else 0,
                "noturno": 0,"extra_noturno": 0,"horas_100": 0,"extra_not_100": 0
            }
            if salvar_dias(funcionario, mes, {dia: registro}):
                print(f"✅ Dia {dia:02d} marcado como {entrada}.")
        else:
            print("Referência escolhida:", ref)
            if turno["intervalo"]:
                saida_int = input_horario("  Saída Intervalo (HH:MM): ")
                volta_int = input_horario("  Volta Intervalo (HH:MM): ")
            else:
                saida_int = volta_int = "-"
            saida_final = input_horario("  Saída Final (HH:MM): ")

            entrada_ref = converter(turno["entrada_ref"])
            saida_ref = apos(converter(turno["saida_ref"]), entrada_ref)

            # Entrada no dia mais próximo da referência (ex: turno 00:00, chegada 23:55)
            e = converter(entrada)
            if e - entrada_ref > timedelta(hours=12):
                e -= timedelta(days=1)
            elif entrada_ref - e > timedelta(hours=12):
                e += timedelta(days=1)
            if turno["intervalo"]:
                si = apos(converter(saida_int).replace(year=e.year, month=e.month, day=e.day), e)
                vi = apos(converter(volta_int).replace(year=si.year, month=si.month, day=si.day), si)
            else:
                # Sem intervalo: o dia inteiro conta como o segundo período
                si = vi = e
            sf = apos(converter(saida_final).replace(year=vi.year, month=vi.month, day=vi.day), vi)

            trab, ext, falt, noturno, ext_not = calcular_dia(e, si, vi, sf, entrada_ref, saida_ref, turno["intervalo"])

            registro = {
                "status": "NORMAL",
                "entrada": entrada,"saida_int": saida_int,"volta_int": volta_int,"saida_final": saida_final,
                "trabalhados": trab,"extras": ext,"faltas": falt,"noturno": noturno,"extra_noturno": ext_not,
                "horas_100": 0,"extra_not_100": 0
            }
            if salvar_dias(funcionario, mes, {dia: registro}):
                print(f"✅ Dia {dia:02d} salvo com sucesso.")

    elif opcao == "2":
        if dias:
            mostrar_tabela()
        else:
            print("⚠ Nenhum dado cadastrado.")

    elif opcao == "3":
        if dias:
            if gerar_pdf(funcionario, mes):
                input("Pressione Enter para sair.")
                break
        else:
            print("⚠ Nenhum dado para gerar PDF.")

    elif opcao == "4":
        if not dias:
            print("⚠ Nenhum dado cadastrado para marcar feriado.")
            continue
        entrada = input("Digite os dias de feriado (ex: 1,7,15): ").strip()
        if entrada:
            feriados = [int(d.strip()) for d in entrada.split(",") if d.strip().isdigit()]
            novos = {}
            for dia in feriados:
                if dia in dias and dias[dia]["status"] not in ["FOLGA", "ATESTADO", "FALTA"]:
                    reg = dias[dia]
                    # Em feriado toda hora noturna é extra noturno 100% (reduzido); as horas 100% são
                    # o restante, descontando o tempo noturno de relógio
                    extra_not_100 = reg["noturno"] + reg["extra_noturno"] + reg["extra_not_100"]
                    novos[dia] = {**reg, "status": "FERIADO",
                                  "horas_100": reg["trabalhados"] - noturno_no_relogio(extra_not_100),
                                  "extra_not_100": extra_not_100,
                                  "extras": 0, "faltas": 0, "noturno": 0, "extra_noturno": 0}
            if novos and salvar_dias(funcionario, mes, novos):
                print(f"✅ Dias marcados como FERIADO: {', '.join(map(str, novos))}.")
            ignorados = [str(dia) for dia in feriados if dia not in novos]
            if ignorados:
                print(f"⚠ Não marcados (sem horário lançado): {', '.join(ignorados)}.")
        else:
            print("⚠ Nenhum dia informado.")

    elif opcao == "6":
        dia = pedir_dia(mes)
        if dia not in dias:
            print(f"⚠ O dia {dia:02d} não está lançado.")
        elif input(f"Apagar o dia {dia:02d} ({dias[dia]['status']})? Digite S para confirmar: ").strip().upper() == "S":
            if apagar_dia(funcionario, mes, dia):
                print(f"✅ Dia {dia:02d} apagado.")
        else:
            print("Nada foi apagado.")

    elif opcao == "7":
        break

    else:
        print("⚠ Opção inválida.")