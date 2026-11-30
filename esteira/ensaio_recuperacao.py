"""Ensaio descartável: não lê configuração, contas ou segredos da instalação."""
from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

from cryptography.fernet import Fernet, InvalidToken

from .backup import criar_copia, restaurar_copia


def ensaiar() -> dict:
    """Recupera uma instalação fictícia depois de remover sua origem temporária."""
    chave = Fernet.generate_key()
    conexao = b"conexao-ficticia-privada"
    registros = {
        "canais/ensaio/identidade.yaml": "nome: Canal de ensaio\ntipo_canal: cortes\n",
        "canais/ensaio/fontes.yaml": "fontes: []\n",
        "projetos/ensaio/live/status.json": json.dumps({"estado": "publicacao_incerta"}),
        "projetos/ensaio/live/metadados.json": json.dumps({"shorts": [{"indice": 1, "titulo": "Ensaio"}]}),
        "projetos/ensaio/live/publicacao/intencoes.json": json.dumps({"short_1": {
            "estado": "resultado_desconhecido", "tentativa": "tentativa-ficticia"}}),
        "projetos/ensaio/live/instagram_fila.json": json.dumps({"itens": [{
            "estado": "publicado", "media_id": "id-ficticio", "indice": 1}]}),
    }
    with tempfile.TemporaryDirectory(prefix="esteira-ensaio-") as tmp:
        trabalho = Path(tmp)
        with tempfile.TemporaryDirectory(prefix="origem-", dir=trabalho) as pasta_origem:
            origem = Path(pasta_origem)
            arquivos = {}
            for nome, texto in registros.items():
                arquivo = origem / nome
                arquivo.parent.mkdir(parents=True, exist_ok=True)
                arquivo.write_text(texto, encoding="utf-8")
                arquivos[nome] = arquivo
            plataforma = origem / "dados/plataforma.db"
            plataforma.parent.mkdir()
            with closing(sqlite3.connect(plataforma)) as con:
                con.executescript("CREATE TABLE usuarios (id INTEGER PRIMARY KEY, nome TEXT);"
                                  "CREATE TABLE canais_dono (canal_id TEXT, usuario_id INTEGER);"
                                  "CREATE TABLE conexoes (usuario_id INTEGER, chave TEXT, valor TEXT);")
                con.execute("INSERT INTO usuarios VALUES (1, 'Pessoa fictícia')")
                con.execute("INSERT INTO canais_dono VALUES ('ensaio', 1)")
                con.execute("INSERT INTO conexoes VALUES (1, 'OPENAI_API_KEY', ?)",
                            (Fernet(chave).encrypt(conexao).decode(),))
                con.commit()
            historico = origem / "canais/ensaio/historico.db"
            with closing(sqlite3.connect(historico)) as con:
                con.execute("CREATE TABLE agendamentos (projeto TEXT, youtube_id TEXT)")
                con.execute("INSERT INTO agendamentos VALUES ('ensaio/live', 'id-ficticio')")
                con.commit()
            arquivos.update({"dados/plataforma.db": plataforma, "canais/ensaio/historico.db": historico})
            criar_copia(arquivos, trabalho / "copia")
        # A origem já foi apagada pelo contexto antes de iniciar a restauração.
        verificacoes = {"origem_removida": not origem.exists()}
        restauracao = trabalho / "restaurado"
        resultado = restaurar_copia(trabalho / "copia", restauracao)
        verificacoes["registros_preservados"] = all(
            (restauracao / nome).read_text(encoding="utf-8") == texto for nome, texto in registros.items())
        with closing(sqlite3.connect(restauracao / "dados/plataforma.db")) as con:
            integro = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            token = con.execute("SELECT valor FROM conexoes WHERE usuario_id=1").fetchone()[0]
            dono = con.execute("SELECT usuario_id FROM canais_dono WHERE canal_id='ensaio'").fetchone()[0]
            verificacoes["conexao_recuperada"] = dono == 1 and Fernet(chave).decrypt(token) == conexao
        with closing(sqlite3.connect(restauracao / "canais/ensaio/historico.db")) as con:
            verificacoes["bancos_integros"] = integro and con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            verificacoes["registros_preservados"] &= con.execute(
                "SELECT youtube_id FROM agendamentos WHERE projeto='ensaio/live'").fetchone() == ("id-ficticio",)
        try:
            Fernet(Fernet.generate_key()).decrypt(token)
            verificacoes["chave_errada_recusada"] = False
        except InvalidToken:
            verificacoes["chave_errada_recusada"] = True
        verificacoes["chave_fora_da_copia"] = not resultado["chave_incluida"] and not any(
            p.name == ".chave_plataforma" for p in trabalho.rglob("*"))
        return {"sucesso": all(verificacoes.values()), "dados": "sinteticos",
                "arquivos": resultado["arquivos"], "verificacoes": verificacoes}
