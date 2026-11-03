import { useEffect, useState } from 'react'
import { api } from '../api'
import { rotuloCodigo } from '../rotulos'

/** Executa a chamada, mostra o erro do backend e roda o pós-processamento. */
export async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: (r: any) => void) {
  try { setErro(''); const r = await f(); depois?.(r) } catch (e: any) { setErro(e.message) }
}

const VERDES = ['APROVADA', 'APROVADO', 'ACEITO', 'LIBERADA', 'CONFERIDA', 'ADJUDICADA', 'VIGENTE', 'RECEBIDA',
  'VALIDADO', 'CONCLUIDA', 'EXPEDIDA', 'RESOLVIDA', 'OC_EMITIDA', 'CONFIRMADA', 'TRIADA', 'VALIDA', 'VALIDO', 'OK', 'ATENDIDA']
const VERMELHOS = ['REPROVADA', 'REPROVADO', 'CANCELADA', 'CANCELADO', 'DIVERGENTE', 'RECUSADA', 'ESTORNADO', 'SUSPENSA',
  'SUSPENSO', 'ENCERRADO', 'CONTESTADO', 'DESCLASSIFICADA', 'VENCIDO', 'REJEITADO', 'ABERTA', 'NOK', 'DEVOLVIDA']

export const Situacao = ({ s }: { s?: string | null }) => s
  ? <span className={`status ${VERDES.includes(s) ? 'FATURADO' : VERMELHOS.includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
  : null

export const n = (v: any) => (v === '' || v === null || v === undefined ? null : Number(v))

export function useCadastrosCompras() {
  const [fornecedores, setFornecedores] = useState<any[]>([])
  const [condicoes, setCondicoes] = useState<any[]>([])
  const [produtos, setProdutos] = useState<any[]>([])
  const [locais, setLocais] = useState<any[]>([])
  const [categorias, setCategorias] = useState<any[]>([])
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  useEffect(() => {
    api('/cadastros/parceiros?ativo=true&eh_fornecedor=true').then(setFornecedores).catch(() => undefined)
    api('/cadastros/condicoes-pagamento?ativo=true').then(setCondicoes).catch(() => undefined)
    api('/cadastros/produtos?ativo=true').then(setProdutos).catch(() => undefined)
    api('/estoque/locais').then(setLocais).catch(() => undefined)
    api('/compras/categorias?ativo=true').then(setCategorias).catch(() => undefined)
    api('/cadastros/naturezas?ativo=true').then((ns: any[]) => setNaturezas(ns.filter(x => x.tipo !== 'RECEITA'))).catch(() => undefined)
    api('/usuarios').then(setUsuarios).catch(() => undefined)
  }, [])
  const nomeFornecedor = (id: number) => fornecedores.find(f => f.id === id)?.nome ?? (id ? `#${id}` : '')
  const nomeUsuario = (id: number | null) => usuarios.find(u => u.id === id)?.nome ?? (id ? `#${id}` : '—')
  return { fornecedores, condicoes, produtos, locais, categorias, naturezas, usuarios, nomeFornecedor, nomeUsuario }
}

export function Selecao({ itens, value, onChange, vazio = '', rotulo, required }:
  { itens: any[]; value: any; onChange: (v: string) => void; vazio?: string; rotulo: (i: any) => string; required?: boolean }) {
  return (
    <select required={required} value={value ?? ''} onChange={e => onChange(e.target.value)}>
      <option value="">{vazio}</option>
      {itens.map(i => <option key={i.id} value={i.id}>{rotulo(i)}</option>)}
    </select>
  )
}

/** Abas de um formulário longo, na ordem das abas do contrato do Atlas. */
export function Abas({ abas, ativa, onTrocar }: { abas: [string, string][]; ativa: string; onTrocar: (a: string) => void }) {
  return <div className="abas">{abas.map(([k, r]) => <button key={k} type="button" className={ativa === k ? 'ativa' : ''} onClick={() => onTrocar(k)}>{r}</button>)}</div>
}

export function Kpi({ rotulo, valor, alerta }: { rotulo: string; valor: any; alerta?: boolean }) {
  return <div className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{rotulo}</div><div className="valor">{valor}</div></div>
}
