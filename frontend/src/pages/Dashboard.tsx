import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, brl } from '../api'
import { useAuth } from '../auth'
import { useNavegacao } from '../components/Casca'
import Icone from '../components/Icone'

// Cada bloco só vem do servidor para quem tem permissão na área (o RH não vê vendas nem financeiro).
type Blocos = {
  voce: { tarefas_pendentes: number }
  vendas?: { vendas_mes: number; pedidos_pendentes: number }
  compras?: { compras_mes: number; pedidos_pendentes: number }
  estoque?: { produtos_abaixo_minimo: number }
  financeiro?: { receber_aberto: number; receber_vencido: number; pagar_aberto: number; pagar_vencido: number; saldo_bancos?: number }
  pessoas?: { headcount: number; admissoes_mes: number; desligamentos: number; ferias_previstas: number; afastamentos: number; vagas_abertas: number }
  desenvolvimento?: { rascunho: number; propostas_para_revisar: number; em_andamento: number; aguardando_avaliacao: number; atrasados: number }
}

const saudacao = () => { const h = new Date().getHours(); return h < 12 ? 'Bom dia' : h < 18 ? 'Boa tarde' : 'Boa noite' }

export default function Dashboard() {
  const { me, pode } = useAuth()
  const { telas, areas, favoritos, recentes, abrirBusca } = useNavegacao()
  const [r, setR] = useState<Blocos | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<{ blocos: Blocos }>('/dashboard').then(x => setR(x.blocos)).catch(e => setErro(e.message)) }, [])

  const porRota = new Map(telas.map(l => [l.tela[0], l]))
  const fav = favoritos.map(x => porRota.get(x)).filter(Boolean)
  const rec = recentes.filter(x => !favoritos.includes(x)).map(x => porRota.get(x)).filter(Boolean).slice(0, 6)
  const kpi = (rotulo: string, valor: React.ReactNode, link: string, alerta = false) => (
    <Link to={link} className={`card kpi${alerta ? ' alerta' : ''}`}>
      <div className="rotulo">{rotulo}</div>
      <div className="valor">{valor}</div>
    </Link>
  )
  return (
    <>
      <div className="topo">
        <div><h1>{saudacao()}, {me.usuario.nome.split(' ')[0]}</h1><p className="muted" style={{ margin: '4px 0 0' }}>{me.coligada.nome}</p></div>
        <button onClick={abrirBusca} className="barra-busca" aria-label="O que você quer fazer? Buscar telas e registros (Ctrl+K)"><Icone nome="busca" /><span>O que você quer fazer?</span><kbd>Ctrl K</kbd></button>
        {pode('BI_PAINEL') && <Link to="/bi/executivo">Painel executivo completo →</Link>}
      </div>
      {erro && <div className="erro">{erro}</div>}
      {!r && !erro && <div className="cards" aria-busy="true">{Array.from({ length: 4 }, (_, i) => <div key={i} className="card kpi"><div className="esqueleto"><i /><i /></div></div>)}</div>}
      {r && <>
        <h2 className="bloco-titulo">Para você</h2>
        <div className="cards">
          {kpi('Tarefas e aprovações pendentes', r.voce.tarefas_pendentes, '/workflow/tarefas', r.voce.tarefas_pendentes > 0)}
        </div>
        {(r.vendas || r.compras || r.estoque) && <>
          <h2 className="bloco-titulo">Comercial, compras e estoque</h2>
          <div className="cards">
            {r.vendas && kpi('Vendas no mês (NF-e)', brl(r.vendas.vendas_mes), '/vendas')}
            {r.vendas && kpi('Pedidos de venda pendentes', r.vendas.pedidos_pendentes, '/vendas')}
            {r.compras && kpi('Compras no mês', brl(r.compras.compras_mes), '/compras')}
            {r.compras && kpi('Pedidos de compra pendentes', r.compras.pedidos_pendentes, '/compras')}
            {r.estoque && kpi('Produtos abaixo do mínimo', r.estoque.produtos_abaixo_minimo, '/estoque/saldos', r.estoque.produtos_abaixo_minimo > 0)}
          </div>
        </>}
        {r.financeiro && <>
          <h2 className="bloco-titulo">Financeiro</h2>
          <div className="cards">
            {r.financeiro.saldo_bancos !== undefined && kpi('Saldo em bancos', brl(r.financeiro.saldo_bancos), '/financeiro/contas')}
            {kpi('A receber (em aberto)', brl(r.financeiro.receber_aberto), '/financeiro/receber')}
            {kpi('A receber vencido', brl(r.financeiro.receber_vencido), '/financeiro/receber', r.financeiro.receber_vencido > 0)}
            {kpi('A pagar (em aberto)', brl(r.financeiro.pagar_aberto), '/financeiro/pagar')}
            {kpi('A pagar vencido', brl(r.financeiro.pagar_vencido), '/financeiro/pagar', r.financeiro.pagar_vencido > 0)}
          </div>
        </>}
        {r.pessoas && <>
          <h2 className="bloco-titulo">Pessoas</h2>
          <div className="cards">
            {kpi('Colaboradores', r.pessoas.headcount, '/folha/funcionarios')}
            {kpi('Admissões no mês', r.pessoas.admissoes_mes, '/folha/admissoes')}
            {kpi('Desligamentos no mês', r.pessoas.desligamentos, '/folha/rescisoes')}
            {kpi('Férias previstas (60 dias)', r.pessoas.ferias_previstas, '/folha/ferias')}
            {kpi('Afastados', r.pessoas.afastamentos, '/folha/afastamentos')}
            {kpi('Vagas abertas', r.pessoas.vagas_abertas, '/folha/vagas')}
          </div>
        </>}
        {r.desenvolvimento && <>
          <h2 className="bloco-titulo">Desenvolvimento (PDI)</h2>
          <div className="cards">
            {kpi('Propostas para revisar', r.desenvolvimento.propostas_para_revisar, '/rh/pdi', r.desenvolvimento.propostas_para_revisar > 0)}
            {kpi('Em rascunho', r.desenvolvimento.rascunho, '/rh/pdi')}
            {kpi('Em andamento', r.desenvolvimento.em_andamento, '/rh/pdi')}
            {kpi('Aguardando avaliação', r.desenvolvimento.aguardando_avaliacao, '/rh/pdi')}
            {kpi('Atrasados', r.desenvolvimento.atrasados, '/rh/pdi', r.desenvolvimento.atrasados > 0)}
          </div>
        </>}
      </>}
      <div className="bento">
        <section className="card" aria-labelledby="ini-fav">
          <h2 id="ini-fav" className="bloco-titulo">Seus favoritos</h2>
          {fav.length ? <ul className="lista-links">{fav.map(l => <li key={l!.tela[0]}><Link to={l!.tela[0]}><Icone nome="estrela" tamanho={15} cheio />{l!.tela[1]}<small>{l!.area.nome}</small></Link></li>)}</ul>
            : <p className="muted" style={{ margin: 0 }}>Marque a estrela ao lado do nome de qualquer tela para ela aparecer aqui e no menu.</p>}
        </section>
        <section className="card" aria-labelledby="ini-rec">
          <h2 id="ini-rec" className="bloco-titulo">Usadas recentemente</h2>
          {rec.length ? <ul className="lista-links">{rec.map(l => <li key={l!.tela[0]}><Link to={l!.tela[0]}><Icone nome="relogio" tamanho={15} />{l!.tela[1]}<small>{l!.sub.nome}</small></Link></li>)}</ul>
            : <p className="muted" style={{ margin: 0 }}>As telas que você abrir aparecem aqui para voltar com um clique.</p>}
        </section>
        <section className="card" aria-labelledby="ini-dica">
          <h2 id="ini-dica" className="bloco-titulo">Encontre qualquer tela</h2>
          <p style={{ margin: '0 0 10px' }}>Aperte <kbd>Ctrl</kbd> <kbd>K</kbd> (ou <kbd>/</kbd>) e digite o que precisa: “pagar”, “nota”, “férias”, “inventário”…</p>
          <p className="muted" style={{ margin: 0 }}>{telas.length} telas disponíveis para o seu perfil, organizadas em {areas.length} áreas.</p>
        </section>
        {areas.filter(a => a.id !== 'meu').map(a => (
          <Link key={a.id} to={`/area/${a.id}`} className="card area-atalho">
            <Icone nome={a.icone} tamanho={22} />
            <div><h2 style={{ margin: '0 0 4px', fontSize: 15 }}>{a.nome}</h2><p className="muted" style={{ margin: 0 }}>{a.resumo}</p></div>
          </Link>
        ))}
      </div>
    </>
  )
}
