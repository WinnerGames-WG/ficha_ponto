"""Atualização automática pelas releases públicas do GitHub.

Só funciona na versão instalada (com desinstalador ao lado do .exe). Qualquer falha
é avisada e o programa segue na versão atual.
"""
import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date

URL_RELEASE = "https://api.github.com/repos/WinnerGames-WG/ficha_ponto/releases/latest"
NOME_INSTALADOR = "FichaPonto-Setup.exe"

def numeros(versao):
    achado = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", versao)
    if not achado:
        raise ValueError(f"versão inválida: {versao}")
    return tuple(map(int, achado.groups()))

def abrir(url, espera):
    pedido = urllib.request.Request(url, headers={"User-Agent": "atualizador"})
    return urllib.request.urlopen(pedido, timeout=espera)

def baixar(arquivo, destino):
    """Baixa o instalador e confere com o SHA-256 informado pelo GitHub."""
    esperado = arquivo.get("digest") or ""
    if not esperado.startswith("sha256:"):
        raise ValueError("a release não informa o SHA-256 do instalador")
    soma = hashlib.sha256()
    with abrir(arquivo["browser_download_url"], 30) as resposta, open(destino, "wb") as saida:
        while bloco := resposta.read(1 << 18):
            saida.write(bloco)
            soma.update(bloco)
    if soma.hexdigest() != esperado[7:].lower():
        raise ValueError("o arquivo baixado está incompleto ou foi alterado")

def iniciar_instalador(caminho):
    # Sem isso o programa reaberto pelo instalador herdaria a pasta temporária deste .exe
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    ambiente["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen([caminho, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], env=ambiente)

def atualizar(versao_atual):
    """Devolve True se o instalador foi iniciado; nesse caso o programa deve fechar."""
    pasta = os.path.dirname(sys.executable)
    if not getattr(sys, "frozen", False) or not os.path.exists(os.path.join(pasta, "unins000.exe")):
        return False
    try:
        with abrir(URL_RELEASE, 5) as resposta:
            release = json.load(resposta)
        nova = release["tag_name"]
        if numeros(nova) <= numeros(versao_atual):
            return False
        arquivo = next(a for a in release["assets"] if a["name"] == NOME_INSTALADOR)

        # Uma tentativa por dia para cada versão, para não ficar reabrindo se a instalação falhar
        marca = os.path.join(pasta, "atualizacao.txt")
        tentativa = f"{nova} {date.today().isoformat()}"
        if os.path.exists(marca):
            with open(marca, encoding="utf-8") as arq:
                if arq.read().strip() == tentativa:
                    print(f"⚠ A versão {nova} não pôde ser instalada hoje. Instale manualmente: {release['html_url']}")
                    return False

        print(f"Atualizando para a versão {nova}. O programa vai fechar e abrir de novo sozinho...")
        destino = os.path.join(tempfile.mkdtemp(prefix="ficha_ponto_"), NOME_INSTALADOR)
        baixar(arquivo, destino)
        with open(marca, "w", encoding="utf-8") as arq:
            arq.write(tentativa)
        iniciar_instalador(destino)
        return True
    except (OSError, ValueError, KeyError, StopIteration) as erro:
        # URLError e falta de internet são OSError
        print(f"⚠ Não foi possível verificar ou baixar atualizações ({type(erro).__name__}). Seguindo na versão atual.")
        return False
