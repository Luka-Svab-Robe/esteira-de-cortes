/* Rascunhos de formulários nesta aba, separados por usuário, projeto, etapa e Short. */
import { estado } from "./estado.js";

const memoria = new Map();
const chave = (p, tipo, indice) => `esteira:formulario:${estado.sessao?.usuario?.id || "local"}:${p.id}:${tipo}:${indice}`;

export function lerFormulario(p, tipo, indice) {
  const k = chave(p, tipo, indice);
  if (memoria.has(k)) return memoria.get(k);
  try {
    const salvo = JSON.parse(sessionStorage.getItem(k) || "null");
    if (salvo?.versao === 1 && typeof salvo.referencia === "string" && salvo.valor && typeof salvo.valor === "object") {
      memoria.set(k, salvo);
      return salvo;
    }
  } catch (_) { /* armazenamento indisponível não impede editar */ }
  return null;
}

export function guardarFormulario(p, tipo, indice, referencia, valor) {
  const k = chave(p, tipo, indice);
  const salvo = { versao: 1, referencia, valor };
  memoria.set(k, salvo);
  try { sessionStorage.setItem(k, JSON.stringify(salvo)); } catch (_) { /* mantém em memória */ }
}

export function limparFormulario(p, tipo, indice) {
  const k = chave(p, tipo, indice);
  memoria.delete(k);
  try { sessionStorage.removeItem(k); } catch (_) { /* sem armazenamento */ }
}

export function limparFormularioEnviado(p, tipo, indice, referencia, valor) {
  const atual = lerFormulario(p, tipo, indice);
  if (!atual) return true;
  if (atual.referencia !== referencia || JSON.stringify(atual.valor) !== JSON.stringify(valor)) return false;
  limparFormulario(p, tipo, indice);
  return true;
}
