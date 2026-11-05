// Proteção contra perda de dados: formulário com alteração não salva se registra aqui. A casca pede confirmação antes de
// trocar de tela, a janela (Modal) antes de fechar por Esc/fora/×, e o navegador avisa antes de fechar ou recarregar a aba.
import { useEffect, useState } from 'react'

const sujos = new Set<symbol>()

export function marcarSujo(id: symbol, sujo: boolean) {
  if (sujo) sujos.add(id)
  else sujos.delete(id)
}

export const haAlteracoes = () => sujos.size > 0
export const descartarAlteracoes = () => sujos.clear()

window.addEventListener('beforeunload', e => {
  if (!sujos.size) return
  e.preventDefault()
  e.returnValue = '' // exigido por alguns navegadores para mostrar o aviso
})

/** Registra a tela enquanto `sujo` for verdadeiro (e limpa ao desmontar). */
export function useProtecao(sujo: boolean) {
  const [id] = useState(() => Symbol('formulario'))
  useEffect(() => {
    marcarSujo(id, sujo)
    return () => marcarSujo(id, false)
  }, [id, sujo])
}
