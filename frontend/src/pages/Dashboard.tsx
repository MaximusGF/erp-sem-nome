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

// Uma linha de número num painel de área: rótulo à esquerda, valor à direita; zero fica discreto e o que pede
// atenção (vencido, atrasado, abaixo do mínimo) ganha a cor de alerta — claude-2, revisão de design.
type Linha = { rotulo: string; valor: number; dinheiro?: boolean; link: string; alerta?: boolean }

const saudacao = () => { const h = new Date().getHours(); return h < 12 ? 'Bom dia' : h < 18 ? 'Boa tarde' : 'Boa noite' }

function PainelArea({ titulo, icone, linhas, link }: { titulo: string; icone: string; linhas: Linha[]; link: string }) {
  const pendencias = linhas.filter(l => l.alerta && l.valor > 0).length
  return (
    <section className="card painel-area" aria-label={titulo}>
      <header>
        <Icone nome={icone} tamanho={18} />
        <h2>{titulo}</h2>
        {pendencias > 0 && <span className="status alerta-contagem">{pendencias} {pendencias === 1 ? 'ponto de atenção' : 'pontos de atenção'}</span>}
        <Link to={link} className="painel-area-link" aria-label={`Abrir ${titulo}`}>Abrir →</Link>
      </header>
      <ul className="lista-numeros">
        {linhas.map(l => (
          <li key={l.rotulo} className={l.valor === 0 ? 'zero' : l.alerta ? 'alerta' : ''}>
            <Link to={l.link}><span>{l.rotulo}</span><strong>{l.dinheiro ? brl(l.valor) : l.valor.toLocaleString('pt-BR')}</strong></Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

export default function Dashboard() {
  const { me, pode } = useAuth()
  const { telas, areas, favoritos, recentes, abrirBusca } = useNavegacao()
  const [r, setR] = useState<Blocos | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<{ blocos: Blocos }>('/dashboard').then(x => setR(x.blocos)).catch(e => setErro(e.message)) }, [])

  const porRota = new Map(telas.map(l => [l.tela[0], l]))
  const fav = favoritos.map(x => porRota.get(x)).filter(Boolean)
  const rec = recentes.filter(x => !favoritos.includes(x)).map(x => porRota.get(x)).filter(Boolean).slice(0, 6)
  const tarefas = r?.voce.tarefas_pendentes ?? 0

  const paineis: { titulo: string; icone: string; link: string; linhas: Linha[] }[] = []
  if (r?.vendas || r?.compras || r?.estoque) paineis.push({ titulo: 'Comercial, compras e estoque', icone: 'comercial', link: '/area/comercial', linhas: [
    ...(r.vendas ? [{ rotulo: 'Vendas no mês (NF-e)', valor: r.vendas.vendas_mes, dinheiro: true, link: '/vendas' },
      { rotulo: 'Pedidos de venda pendentes', valor: r.vendas.pedidos_pendentes, link: '/vendas' }] : []),
    ...(r.compras ? [{ rotulo: 'Compras no mês', valor: r.compras.compras_mes, dinheiro: true, link: '/compras' },
      { rotulo: 'Pedidos de compra pendentes', valor: r.compras.pedidos_pendentes, link: '/compras' }] : []),
    ...(r.estoque ? [{ rotulo: 'Produtos abaixo do mínimo', valor: r.estoque.produtos_abaixo_minimo, link: '/estoque/saldos', alerta: true }] : []),
  ] })
  if (r?.financeiro) paineis.push({ titulo: 'Financeiro', icone: 'financeiro', link: '/area/financeiro', linhas: [
    ...(r.financeiro.saldo_bancos !== undefined ? [{ rotulo: 'Saldo em bancos', valor: r.financeiro.saldo_bancos, dinheiro: true, link: '/financeiro/contas' }] : []),
    { rotulo: 'A receber em aberto', valor: r.financeiro.receber_aberto, dinheiro: true, link: '/financeiro/receber' },
    { rotulo: 'A receber vencido', valor: r.financeiro.receber_vencido, dinheiro: true, link: '/financeiro/receber', alerta: true },
    { rotulo: 'A pagar em aberto', valor: r.financeiro.pagar_aberto, dinheiro: true, link: '/financeiro/pagar' },
    { rotulo: 'A pagar vencido', valor: r.financeiro.pagar_vencido, dinheiro: true, link: '/financeiro/pagar', alerta: true },
  ] })
  if (r?.pessoas) paineis.push({ titulo: 'Pessoas', icone: 'pessoas', link: '/area/pessoas', linhas: [
    { rotulo: 'Colaboradores', valor: r.pessoas.headcount, link: '/folha/funcionarios' },
    { rotulo: 'Admissões no mês', valor: r.pessoas.admissoes_mes, link: '/folha/admissoes' },
    { rotulo: 'Desligamentos no mês', valor: r.pessoas.desligamentos, link: '/folha/rescisoes' },
    { rotulo: 'Férias nos próximos 60 dias', valor: r.pessoas.ferias_previstas, link: '/folha/ferias' },
    { rotulo: 'Afastados', valor: r.pessoas.afastamentos, link: '/folha/afastamentos' },
    { rotulo: 'Vagas abertas', valor: r.pessoas.vagas_abertas, link: '/folha/vagas' },
  ] })
  if (r?.desenvolvimento) paineis.push({ titulo: 'Desenvolvimento (PDI)', icone: 'pessoas', link: '/rh/pdi', linhas: [
    { rotulo: 'Propostas para revisar', valor: r.desenvolvimento.propostas_para_revisar, link: '/rh/pdi', alerta: true },
    { rotulo: 'Em rascunho', valor: r.desenvolvimento.rascunho, link: '/rh/pdi' },
    { rotulo: 'Em andamento', valor: r.desenvolvimento.em_andamento, link: '/rh/pdi' },
    { rotulo: 'Aguardando avaliação', valor: r.desenvolvimento.aguardando_avaliacao, link: '/rh/pdi' },
    { rotulo: 'Atrasados', valor: r.desenvolvimento.atrasados, link: '/rh/pdi', alerta: true },
  ] })

  return (
    <>
      <div className="inicio-topo">
        <div>
          <p className="inicio-data">{new Date().toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' })}</p>
          <h1>{saudacao()}, {me.usuario.nome.split(' ')[0]}</h1>
          <p className="muted">{me.coligada.nome}</p>
        </div>
        <div className="inicio-acoes">
          <button onClick={abrirBusca} className="inicio-busca" aria-label="O que você quer fazer? Buscar telas e registros (Ctrl+K)">
            <Icone nome="busca" /><span>O que você quer fazer?</span><kbd>Ctrl K</kbd></button>
          {pode('BI_PAINEL') && <Link to="/bi/executivo" className="inicio-link">Painel executivo →</Link>}
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}

      <div className="inicio-destaque">
        <Link to="/workflow/tarefas" className={`card inicio-tarefas${tarefas > 0 ? ' com-pendencia' : ''}`}>
          <span className="rotulo">Para você</span>
          {!r && !erro ? <div className="esqueleto"><i /><i /></div> : <>
            <strong className="numero">{tarefas}</strong>
            <span>{tarefas === 0 ? 'Nenhuma tarefa ou aprovação esperando por você.' : tarefas === 1 ? 'tarefa ou aprovação esperando por você' : 'tarefas e aprovações esperando por você'}</span>
            <span className="inicio-cta">{tarefas > 0 ? 'Resolver agora →' : 'Ver minhas tarefas →'}</span>
          </>}
        </Link>
        <section className="card" aria-labelledby="ini-fav">
          <h2 id="ini-fav" className="bloco-titulo">Seus favoritos</h2>
          {fav.length ? <ul className="lista-links">{fav.map(l => <li key={l!.tela[0]}><Link to={l!.tela[0]}><Icone nome="estrela" tamanho={15} cheio />{l!.tela[1]}<small>{l!.area.nome}</small></Link></li>)}</ul>
            : <p className="muted inicio-dica"><Icone nome="estrela" tamanho={15} /><span>Marque a estrela ao lado do nome de uma tela para ela ficar aqui, a um clique.</span></p>}
        </section>
        <section className="card" aria-labelledby="ini-rec">
          <h2 id="ini-rec" className="bloco-titulo">Usadas recentemente</h2>
          {rec.length ? <ul className="lista-links">{rec.map(l => <li key={l!.tela[0]}><Link to={l!.tela[0]}><Icone nome="relogio" tamanho={15} />{l!.tela[1]}<small>{l!.sub.nome}</small></Link></li>)}</ul>
            : <p className="muted inicio-dica"><Icone nome="relogio" tamanho={15} /><span>As telas que você abrir aparecem aqui. Para achar qualquer uma, aperte <kbd>Ctrl</kbd> <kbd>K</kbd>.</span></p>}
        </section>
      </div>

      {!r && !erro && <div className="inicio-paineis" aria-busy="true">{Array.from({ length: 3 }, (_, i) => <div key={i} className="card painel-area"><div className="esqueleto"><i /><i /><i /></div></div>)}</div>}
      {paineis.length > 0 && <>
        <h2 className="bloco-titulo inicio-secao">Números do dia</h2>
        <div className="inicio-paineis">{paineis.map(p => <PainelArea key={p.titulo} {...p} />)}</div>
      </>}

      <h2 className="bloco-titulo inicio-secao">Áreas do sistema <span className="contagem">{telas.length} telas no seu perfil</span></h2>
      <div className="inicio-areas">
        {areas.filter(a => a.id !== 'meu').map(a => (
          <Link key={a.id} to={`/area/${a.id}`} className="inicio-area">
            <Icone nome={a.icone} tamanho={20} />
            <span><strong>{a.nome}</strong><small>{a.resumo}</small></span>
          </Link>
        ))}
      </div>
    </>
  )
}
