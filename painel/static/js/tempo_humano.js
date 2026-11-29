/* Mede o tempo humano ativo em cada live do Painel (B10): soma só os intervalos curtos entre interações
   (clique, tecla, digitação) dentro do cartão da live e envia o acumulado a cada minuto. Nenhum conteúdo é enviado. */
import { api, projetoUrl } from "./base.js";

export const OCIOSO_MS = 60000;  // pausa maior que isso não conta como trabalho
const ENVIO_MS = 60000;
const pendente = new Map();  // id do projeto -> segundos ainda não enviados
let ultimo = { id: null, quando: 0 };

export function registrarInteracao(id, agora = Date.now()) {
  if (!id) return;
  if (ultimo.id === id && agora - ultimo.quando <= OCIOSO_MS) {
    pendente.set(id, (pendente.get(id) || 0) + (agora - ultimo.quando) / 1000);
  }
  ultimo = { id, quando: agora };
}

export async function enviarTempo() {
  const lote = [...pendente.entries()].filter(([, s]) => s >= 1);
  for (const [id, segundos] of lote) {
    pendente.delete(id);
    const [canal, pasta] = id.split("/");
    try {
      await api(`${projetoUrl({ id, canal })}/tempo-humano`, { method: "POST", keepalive: true,
        body: JSON.stringify({ segundos: Math.min(300, Math.round(segundos * 10) / 10) }) });
    } catch (_) {
      if (pasta) pendente.set(id, (pendente.get(id) || 0) + segundos);  // tenta de novo no próximo envio
    }
  }
}

export function ligarTempoHumano(raiz) {
  if (!raiz || raiz.dataset.tempoHumano) return;
  raiz.dataset.tempoHumano = "1";
  for (const tipo of ["pointerdown", "keydown", "input"]) {
    raiz.addEventListener(tipo, (ev) => registrarInteracao(ev.target.closest?.("[data-projeto]")?.dataset.projeto), true);
  }
  setInterval(enviarTempo, ENVIO_MS);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") enviarTempo(); });
}
