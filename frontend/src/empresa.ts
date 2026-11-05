// Dados da empresa em uso para preencher padrões de formulário (só sugestão: o usuário pode trocar e o backend valida).
import { useEffect, useState } from 'react'
import { api, getFilial } from './api'

/** UF da filial selecionada no topo (ou da primeira filial da empresa). Até carregar — ou sem permissão para ler
 *  filiais — fica em SP, o padrão de antes. Evita cadastro de cliente/fornecedor com UF de outro estado por engano. */
export function useUfDaEmpresa(): string {
  const [uf, setUf] = useState('SP')
  useEffect(() => {
    api<any[]>('/filiais').then(fs => {
      const ativa = fs.find(f => String(f.id) === String(getFilial())) ?? fs[0]
      if (ativa?.uf) setUf(ativa.uf)
    }).catch(() => undefined)
  }, [])
  return uf
}
