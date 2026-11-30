"""Adaptador restrito à Graph API v27.0 e ao upload oficial da Meta.

Não repete requisições: a fila durável decide quando reconciliar ou tentar outra
vez. Erros públicos nunca incluem respostas, URLs ou exceções HTTP originais.
"""
from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
import re
from urllib.parse import urlsplit

import requests
from ..trava_publicacao import ErroPublicacao

VERSAO = "v27.0"
GRAPH = "https://graph.facebook.com/" + VERSAO
UPLOAD = "https://rupload.facebook.com/ig-api-upload/" + VERSAO
PERMISSOES = frozenset(("instagram_basic", "instagram_content_publish", "pages_show_list", "pages_read_engagement"))


class ErroInstagram(ErroPublicacao):
    """Mensagem segura, apropriada para exibição no painel."""

    def __init__(self, mensagem, *, recuperavel=False):
        super().__init__(mensagem)
        self.recuperavel = recuperavel


def _id(valor):
    valor = str(valor or "")
    if not re.fullmatch(r"[0-9]{1,64}", valor):
        raise ErroInstagram("O identificador do Instagram não é válido.")
    return valor


def _inteiro(valor, *, minimo=0):
    if isinstance(valor, bool):
        raise ErroInstagram("A Meta retornou uma informação numérica inválida.")
    try:
        numero = int(valor)
        if str(numero) != str(valor) or numero < minimo:
            raise ValueError
        return numero
    except (TypeError, ValueError, OverflowError):
        raise ErroInstagram("A Meta retornou uma informação numérica inválida.") from None


def _erro_api(dados, status, *, aplicativo=False):
    """Apenas códigos numéricos remotos; nunca message, URL ou trace da Meta."""
    erro = dados.get("error") if isinstance(dados, dict) else None
    erro = erro if isinstance(erro, dict) else {}
    codigo, subcodigo = erro.get("code"), erro.get("error_subcode")
    valido = lambda valor: type(valor) is int and 0 <= valor <= 99999999
    detalhes = [f"HTTP {status}"]
    if valido(codigo):
        detalhes.append(f"código {codigo}")
    if valido(subcodigo):
        detalhes.append(f"subcódigo {subcodigo}")
    mensagem = "A Meta recusou a operação (" + "; ".join(detalhes) + "). "
    if aplicativo and valido(codigo) and codigo in (102, 190):
        mensagem += "A Meta recusou a autorização do aplicativo usada para conferir o token. Confira o ID e o segredo do aplicativo em Configurações do app → Básico e salve-os na etapa Preparar da Esteira. Confira também se Aplicativo nativo ou para computador está desligado. Essa resposta não confirma que o token de usuário venceu."
    elif valido(codigo) and codigo in (102, 190):
        mensagem += "A autorização é inválida, venceu ou foi revogada. Confira o aplicativo selecionado e gere um novo token de usuário."
    elif valido(codigo) and (codigo == 10 or 200 <= codigo <= 299):
        mensagem += "Confira as permissões concedidas e o acesso da sua conta à Página e ao aplicativo."
    else:
        mensagem += "Confira as permissões e o ID e segredo do aplicativo na Esteira."
    return ErroInstagram(mensagem)


class Meta:
    def __init__(self, access_token, app_id, app_secret, *, session=None):
        self.access_token = access_token
        self.app_id = _id(app_id)
        self.app_secret = app_secret
        self.http = session if session is not None else requests.Session()

    def _requisicao(self, metodo, url, *, token=None, params=None, data=None, headers=None, timeout=(10, 60), autenticar=True):
        # Só os métodos abaixo constroem URLs. Mesmo assim, recusar antes de enviar
        # Authorization evita que um erro futuro transforme dados remotos em destino.
        u = urlsplit(url)
        if (u.scheme != "https" or u.netloc not in ("graph.facebook.com", "rupload.facebook.com")
                or u.query or u.fragment):
            raise ErroInstagram("Endereço da Meta inválido.")
        cabecalhos = dict(headers or {})
        if autenticar and "Authorization" not in cabecalhos:
            cabecalhos["Authorization"] = "Bearer " + (self.access_token if token is None else token)
        try:
            resposta = self.http.request(metodo, url, params=params, data=data,
                                         headers=cabecalhos, timeout=timeout, allow_redirects=False)
        except (requests.Timeout, requests.ConnectionError):
            raise ErroInstagram("A Meta não respondeu agora. A Esteira tentará conferir este mesmo envio novamente.", recuperavel=True) from None
        except Exception:
            raise ErroInstagram("Não consegui consultar a Meta. Confira a conexão do Instagram.") from None
        if resposta.status_code == 429 or resposta.status_code >= 500:
            raise ErroInstagram("A Meta está indisponível ou limitou as consultas. Aguarde a próxima tentativa.", recuperavel=True)
        if not 200 <= resposta.status_code < 300:
            try:
                erro = resposta.json()
            except Exception:
                erro = {}
            raise _erro_api(erro, resposta.status_code, aplicativo=token is not None or not autenticar)
        try:
            dados = resposta.json()
            if not isinstance(dados, dict) or "debug_info" in dados:
                raise ValueError
        except Exception:
            raise ErroInstagram("Não consegui concluir a consulta à Meta. Confira a conexão e autorize novamente se necessário.") from None
        if "error" in dados:
            raise _erro_api(dados, resposta.status_code, aplicativo=token is not None or not autenticar)
        return dados

    def verificar_aplicativo(self):
        """Confere ID/segredo antes de gravar; não guarda nem devolve app token."""
        dados = self._requisicao("GET", GRAPH + "/oauth/access_token", autenticar=False,
                                params={"client_id": self.app_id, "client_secret": self.app_secret,
                                        "grant_type": "client_credentials"})
        if not isinstance(dados.get("access_token"), str) or not dados["access_token"]:
            raise ErroInstagram("A Meta não confirmou o ID e a Chave Secreta do Aplicativo. Copie os valores de Configurações do app → Básico.")

    def _graph(self, metodo, caminho, *, params=None, data=None):
        consulta = dict(params or {})
        if self.access_token and self.app_secret:
            consulta["appsecret_proof"] = hmac.new(self.app_secret.encode(), self.access_token.encode(), hashlib.sha256).hexdigest()
        return self._requisicao(metodo, GRAPH + "/" + caminho, params=consulta, data=data)

    def inspecionar_token(self):
        """Privado: debug_token autenticado pelo aplicativo, sem confiar no retorno OAuth."""
        dados = self._requisicao("GET", GRAPH + "/debug_token", token=self.app_id + "|" + self.app_secret,
                                params={"input_token": self.access_token})
        if not isinstance(dados.get("data"), dict):
            raise ErroInstagram("Não consegui validar a autorização na Meta.")
        return dados["data"]

    def trocar_token(self):
        """Privado: troca de User access token curta pela duradoura, somente no servidor."""
        dados = self._requisicao("GET", GRAPH + "/oauth/access_token",
                                params={"grant_type": "fb_exchange_token", "client_id": self.app_id,
                                        "client_secret": self.app_secret, "fb_exchange_token": self.access_token})
        if not isinstance(dados.get("access_token"), str) or not dados["access_token"]:
            raise ErroInstagram("Não consegui obter uma autorização duradoura na Meta.")
        return {"access_token": dados["access_token"], "expires_in": _inteiro(dados.get("expires_in"), minimo=1)}

    def listar_perfis(self):
        """Privado: perfis profissionais ligados às Páginas; tokens nunca vão à interface."""
        perfis, cursor, vistos = {}, None, set()
        paginas_encontradas = 0
        instagram_encontrado = False
        for _ in range(100):
            consulta = {"fields": "id,tasks,access_token,instagram_business_account{id,username,name}", "limit": 100}
            if cursor:
                consulta["after"] = cursor
            dados = self._graph("GET", "me/accounts", params=consulta)
            if not isinstance(dados.get("data"), list):
                raise ErroInstagram("Não consegui listar as Páginas vinculadas à conta.")
            for pagina in dados["data"]:
                paginas_encontradas += 1
                perfil = pagina.get("instagram_business_account") or {}
                instagram_encontrado = instagram_encontrado or bool(perfil.get("id"))
                if (not perfil.get("id") or not pagina.get("access_token")
                        or not set(pagina.get("tasks") or []).intersection(("MANAGE", "CREATE_CONTENT"))):
                    continue
                identidade = _id(perfil["id"])
                perfis[identidade] = {"id": identidade, "username": str(perfil.get("username") or "")[:100],
                                     "nome": str(perfil.get("name") or "")[:200], "page_id": _id(pagina.get("id")),
                                     "access_token": pagina["access_token"]}
            pagina = dados.get("paging") or {}
            if not pagina.get("next"):
                if not perfis:
                    if not paginas_encontradas:
                        raise ErroInstagram("A Meta não retornou nenhuma Página para esse usuário. Confira se sua conta tem acesso à Página e se ela foi selecionada na autorização do aplicativo.")
                    if not instagram_encontrado:
                        raise ErroInstagram("As Páginas autorizadas não retornaram um Instagram profissional vinculado. Vincule sua conta de Criador ou Empresa à Página e autorize a Página correta.")
                    raise ErroInstagram("A Meta encontrou o Instagram, mas não retornou acesso para publicar pela Página. Confira seu acesso para criar conteúdo ou administrar a Página.")
                return list(perfis.values())
            cursor = (pagina.get("cursors") or {}).get("after")
            if not isinstance(cursor, str) or not cursor or len(cursor) > 4096 or cursor in vistos:
                raise ErroInstagram("A listagem da Meta está incompleta. Tente conectar novamente.")
            vistos.add(cursor)
            # Não seguir paging.next: pode conter token ou apontar a outro host.
        raise ErroInstagram("A listagem da Meta é muito extensa. Reduza as Páginas autorizadas e tente novamente.")

    def perfil(self, perfil_id):
        dados = self._graph("GET", _id(perfil_id), params={"fields": "id,username,name"})
        if str(dados.get("id")) != str(perfil_id):
            raise ErroInstagram("A Meta retornou um perfil diferente do escolhido.")
        return {"id": _id(dados["id"]), "username": str(dados.get("username") or "")[:100],
                "nome": str(dados.get("name") or "")[:200]}

    def criar_container(self, perfil_id, legenda):
        dados = self._graph("POST", _id(perfil_id) + "/media",
                            data={"media_type": "REELS", "upload_type": "resumable", "caption": legenda})
        identidade = _id(dados.get("id"))
        # O protocolo oficial permite construir a URI a partir do ID. Não aceitar
        # URI arbitrária que uma resposta remota tenha incluído.
        return {"id": identidade, "uri": UPLOAD + "/" + identidade}

    def status_container(self, container_id):
        """Retorna {id,status_code,video_status?}; sem texto remoto de status.

        status_code: IN_PROGRESS, FINISHED, PUBLISHED, ERROR ou EXPIRED.
        video_status, quando informado, contém apenas uploading_phase.bytes_transferred.
        Não inventa ID de mídia quando o container já estiver PUBLISHED.
        """
        identidade = _id(container_id)
        dados = self._graph("GET", identidade, params={"fields": "id,status_code,video_status"})
        estado = dados.get("status_code")
        if estado not in ("IN_PROGRESS", "FINISHED", "PUBLISHED", "ERROR", "EXPIRED"):
            raise ErroInstagram("A Meta retornou uma situação de processamento desconhecida.")
        if dados.get("id") is not None and str(dados["id"]) != identidade:
            raise ErroInstagram("A Meta retornou outro container.")
        resultado = {"id": identidade, "status_code": estado}
        transferidos = ((dados.get("video_status") or {}).get("uploading_phase") or {}).get("bytes_transferred")
        if transferidos is not None:
            resultado["video_status"] = {"uploading_phase": {"bytes_transferred": _inteiro(transferidos)}}
        return resultado

    def enviar_arquivo(self, container_id, uri, arquivo):
        identidade = _id(container_id)
        if not isinstance(uri, str) or uri != UPLOAD + "/" + identidade:
            raise ErroInstagram("O endereço de envio do Instagram não é válido.")
        try:
            with Path(arquivo).open("rb") as fluxo:
                tamanho = Path(arquivo).stat().st_size
                if tamanho <= 0:
                    raise ErroInstagram("O vídeo selecionado está vazio.")
                estado = self.status_container(identidade)
                if estado["status_code"] in ("FINISHED", "PUBLISHED"):
                    return {"success": True, "ja_enviado": True}
                if estado["status_code"] in ("ERROR", "EXPIRED"):
                    raise ErroInstagram("O container do Instagram falhou ou venceu. Confira a fila.")
                fase = ((estado.get("video_status") or {}).get("uploading_phase") or {})
                offset = _inteiro(fase.get("bytes_transferred", 0))
                if offset > tamanho:
                    raise ErroInstagram("A posição de retomada do envio não corresponde ao arquivo.")
                if offset == tamanho:
                    return {"success": True, "ja_enviado": True}
                fluxo.seek(offset)
                dados = self._requisicao("POST", uri, data=fluxo, timeout=(10, 300),
                                        headers={"Authorization": "OAuth " + self.access_token,
                                                 "offset": str(offset), "file_size": str(tamanho),
                                                 "Content-Type": "application/octet-stream",
                                                 "Content-Length": str(tamanho - offset)})
                if dados.get("success") is not True:
                    raise ErroInstagram("A Meta não confirmou o recebimento do vídeo.")
                return {"success": True}
        except OSError:
            raise ErroInstagram("Não consegui abrir o vídeo para enviar ao Instagram.") from None

    def publicar_container(self, perfil_id, container_id):
        dados = self._graph("POST", _id(perfil_id) + "/media_publish", data={"creation_id": _id(container_id)})
        return {"id": _id(dados.get("id"))}

    def limite(self, perfil_id):
        """Retorna {quota_usage,quota_total,quota_duration} inteiros, sem supor cotas.

        A fila compara uso e total. quota_duration é a janela móvel em segundos.
        """
        dados = self._graph("GET", _id(perfil_id) + "/content_publishing_limit", params={"fields": "quota_usage,config"})
        lista = dados.get("data")
        if not isinstance(lista, list) or len(lista) != 1 or not isinstance(lista[0], dict):
            raise ErroInstagram("Não consegui conferir o limite de publicações do Instagram.")
        config = lista[0].get("config") or {}
        return {"quota_usage": _inteiro(lista[0].get("quota_usage")),
                "quota_total": _inteiro(config.get("quota_total"), minimo=1),
                "quota_duration": _inteiro(config.get("quota_duration"), minimo=1)}

    def midia(self, media_id):
        identidade = _id(media_id)
        dados = self._graph("GET", identidade, params={"fields": "id,permalink"})
        if str(dados.get("id")) != identidade:
            raise ErroInstagram("A Meta retornou uma publicação diferente da esperada.")
        link = str(dados.get("permalink") or "")
        u = urlsplit(link)
        if u.scheme != "https" or u.netloc not in ("www.instagram.com", "instagram.com") or u.query or u.fragment:
            raise ErroInstagram("A Meta ainda não forneceu o endereço da publicação.")
        return {"id": identidade, "permalink": link}
