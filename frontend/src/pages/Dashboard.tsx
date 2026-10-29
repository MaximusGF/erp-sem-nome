import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, brl } from '../api'

type Resumo = {
  vendas_mes: number
  compras_mes: number
  pedidos_pendentes: number
  produtos_abaixo_minimo: number
  receber_aberto: number
  receber_vencido: number
  pagar_aberto: number
  pagar_vencido: number
  saldo_bancos: number
}

export default function Dashboard() {
  const [r, setR] = useState<Resumo | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<Resumo>('/dashboard').then(setR).catch(e => setErro(e.message)) }, [])

  if (erro) return <div className="erro">{erro}</div>
  if (!r) return null
  const kpi = (rotulo: string, valor: React.ReactNode, link: string, alerta = false) => (
    <Link to={link} className={`card kpi${alerta ? ' alerta' : ''}`}>
      <div className="rotulo">{rotulo}</div>
      <div className="valor">{valor}</div>
    </Link>
  )
  return (
    <>
      <div className="topo"><h1>Início</h1><Link to="/bi/executivo">Painel executivo completo →</Link>{/* claude-1 — BI */}</div>
      <h2>Comercial e estoque</h2>
      <div className="cards">
        {kpi('Vendas no mês (NF-e)', brl(r.vendas_mes), '/vendas')}
        {kpi('Compras no mês', brl(r.compras_mes), '/compras')}
        {kpi('Pedidos pendentes', r.pedidos_pendentes, '/vendas')}
        {kpi('Produtos abaixo do mínimo', r.produtos_abaixo_minimo, '/estoque/saldos', r.produtos_abaixo_minimo > 0)}
      </div>
      <h2>Financeiro</h2>
      <div className="cards">
        {kpi('Saldo em bancos', brl(r.saldo_bancos), '/financeiro/contas')}
        {kpi('A receber (em aberto)', brl(r.receber_aberto), '/financeiro/receber')}
        {kpi('A receber vencido', brl(r.receber_vencido), '/financeiro/receber', r.receber_vencido > 0)}
        {kpi('A pagar (em aberto)', brl(r.pagar_aberto), '/financeiro/pagar')}
        {kpi('A pagar vencido', brl(r.pagar_vencido), '/financeiro/pagar', r.pagar_vencido > 0)}
      </div>
    </>
  )
}
