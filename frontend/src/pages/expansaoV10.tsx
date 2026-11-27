// claude-2 — V10 pacote C3: QR por registro, vitrine da peça, custódia da amostra, funil da campanha, medição da melhoria,
// impacto calculado da ECO e agenda do dia do consultor. Ficam ao lado da ficha genérica do motor de expansão.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import Icone from '../components/Icone'
import Modal from '../components/Modal'

const X = '/expansao'
const COM_QR = ['amostra', 'peca_showroom', 'prototipo']
const reais = (v: number | null | undefined) => v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const hora = (s: string) => new Date(s).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })

function Qr({ tipo, id, fechar }: { tipo: string; id: number; fechar: () => void }) {
  const [q, setQ] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${X}/${tipo}/${id}/qr`).then(setQ).catch(x => setErro(x.message)) }, [tipo, id])
  return <Modal titulo="QR para imprimir" onFechar={fechar}>
    {erro && <div className="erro">{erro}</div>}
    {q && <div className="qr-impressao">
      <div className="qr-imagem" dangerouslySetInnerHTML={{ __html: q.svg }} aria-label={`QR de ${q.numero}`} />
      <strong>{q.numero}</strong><span>{q.titulo}</span><small>Abre {q.caminho}</small>
      <div className="botoes"><button className="primario" onClick={() => window.print()}>Imprimir etiqueta</button></div>
    </div>}
  </Modal>
}

function Vitrine({ id, fechar }: { id: number; fechar: () => void }) {
  const [v, setV] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${X}/peca_showroom/${id}/vitrine`).then(setV).catch(x => setErro(x.message)) }, [id])
  return <Modal titulo="Vitrine da peça" onFechar={fechar} largo>
    {erro && <div className="erro">{erro}</div>}
    {v && <>
      <p><strong>{v.peca.titulo}</strong> · {v.peca.ambiente} · {v.peca.condicao}</p>
      <p className="muted">Peça de mostruário: não é estoque vendável.</p>
      {v.produto ? <dl className="ficha ficha-compacta">
        <div><dt>Produto</dt><dd>{v.produto.codigo} · {v.produto.descricao}</dd></div>
        <div><dt>Preço vigente</dt><dd>{v.preco ? <>{reais(v.preco.valor)} <small className="muted">({v.preco.tabela}) {v.preco.aviso}</small></> : <span className="nada">sem tabela vigente</span>}</dd></div>
      </dl> : <p className="ficha-vazio">Peça sem produto de referência.</p>}
      {v.variantes.length > 0 && <div className="tabela"><table><caption className="sr-only">Variantes</caption><thead><tr><th>Variante</th><th>Atributos</th><th>Preço</th></tr></thead>
        <tbody>{v.variantes.map((x: any) => <tr key={x.produto_id}><td>{x.codigo} · {x.descricao}</td><td>{Object.entries(x.atributos).map(([k, a]) => `${k}: ${a}`).join(', ')}</td><td className="num">{reais(x.preco?.valor)}</td></tr>)}</tbody></table></div>}
      <h3>Disponível para venda</h3>
      {v.disponibilidade.length === 0 ? <p className="ficha-vazio">Sem saldo nos locais da loja.</p> : <ul>{v.disponibilidade.map((d: any, k: number) => <li key={k}>{d.local}: físico {d.saldo_fisico}, disponível {d.disponivel}</li>)}</ul>}
      <h3>Amostras do mesmo produto</h3>
      {v.amostras.length === 0 ? <p className="ficha-vazio">Nenhuma amostra.</p> : <ul>{v.amostras.map((a: any) => <li key={a.id}><Link to={`/expansao/amostra/${a.id}`}>{a.codigo}</Link> · {a.disponivel ? 'disponível' : a.estado.toLowerCase()}</li>)}</ul>}
    </>}
  </Modal>
}

function Custodia({ id }: { id: number }) {
  const [c, setC] = useState<any | null>(null)
  useEffect(() => { api(`${X}/amostra/${id}/custodia`).then(setC).catch(() => {}) }, [id])
  if (!c) return null
  return <section className="ficha-bloco" aria-labelledby="v10-custodia">
    <header><h2 id="v10-custodia">Custódia</h2></header>
    {c.emprestimo ? <p>Empréstimo <Link to={`/expansao/emprestimo_amostra/${c.emprestimo.id}`}>{c.emprestimo.numero}</Link> ({c.emprestimo.estado.toLowerCase()}), retorno previsto {c.emprestimo.retorno_previsto}.
      {c.acoes.length > 0 && <> Abra o empréstimo para {c.acoes.map((a: any) => a.rotulo.toLowerCase()).join(' ou ')}.</>}</p>
      : <p className="ficha-vazio">Sem empréstimo aberto.{c.amostra.estado === 'DISPONIVEL' ? ' Crie um empréstimo para retirar esta amostra.' : ''}</p>}
  </section>
}

function Funil({ r, recarregar }: { r: any; recarregar: () => void }) {
  const [f, setF] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const camp = r.dados.campanha_id
  useEffect(() => {
    if (!camp) return
    const q = new URLSearchParams({ campanha_id: String(camp) })
    if (r.dados.janela_inicio) q.set('inicio', r.dados.janela_inicio)
    if (r.dados.janela_fim) q.set('fim', r.dados.janela_fim)
    api(`${X}/analise_campanha/funil?${q}`).then(setF).catch(x => setErro(x.message))
  }, [camp, r.dados.janela_inicio, r.dados.janela_fim])
  return <section className="ficha-bloco" aria-labelledby="v10-funil">
    <header><h2 id="v10-funil">Funil da campanha</h2>
      {r.estado === 'RASCUNHO' && <button className="pequeno" onClick={async () => { try { setErro(''); await api(`${X}/analise_campanha/${r.id}/preencher`, { method: 'POST' }); recarregar() } catch (x: any) { setErro(x.message) } }}>Preencher com o funil</button>}</header>
    {erro && <div className="erro">{erro}</div>}
    {f && <dl className="ficha ficha-compacta">
      <div><dt>Leads</dt><dd className="num">{f.leads}</dd></div><div><dt>Oportunidades</dt><dd className="num">{f.oportunidades}</dd></div>
      <div><dt>Ganhas</dt><dd className="num">{f.ganhas}</dd></div><div><dt>Faturamento</dt><dd className="num">{reais(f.faturamento)}</dd></div>
      <div><dt>Margem</dt><dd className="num">{f.margem_visivel ? reais(f.margem) : <span className="nada">sem permissão</span>}</dd></div>
    </dl>}
  </section>
}

function Medicao({ id }: { id: number }) {
  const [m, setM] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`${X}/melhoria/${id}/medicao`).then(setM).catch(x => setErro(x.message)) }, [id])
  return <section className="ficha-bloco" aria-labelledby="v10-med">
    <header><h2 id="v10-med">Medição no BI</h2></header>
    {erro && <p className="ficha-vazio">{erro}</p>}
    {m && <dl className="ficha ficha-compacta"><div><dt>Indicador</dt><dd>{m.indicador}</dd></div>
      <div><dt>Antes ({m.janela_antes[0]} a {m.janela_antes[1]})</dt><dd className="num">{m.baseline_observado ?? '—'}</dd></div>
      <div><dt>Depois ({m.janela_depois[0]} a {m.janela_depois[1]})</dt><dd className="num">{m.observado ?? '—'}</dd></div>
      <div><dt>Meta</dt><dd className="num">{m.meta ?? '—'}</dd></div></dl>}
  </section>
}

function AgendaDoDia({ r }: { r: any }) {
  const [l, setL] = useState<any[]>([])
  const dia = String(r.dados.inicio ?? '').slice(0, 10)
  useEffect(() => { if (dia) api<any[]>(`${X}/agenda_showroom/agenda?dia=${dia}${r.dados.consultor_id ? `&consultor_id=${r.dados.consultor_id}` : ''}`).then(setL).catch(() => {}) }, [dia, r.dados.consultor_id])
  if (!dia) return null
  return <section className="ficha-bloco" aria-labelledby="v10-agenda">
    <header><h2 id="v10-agenda">Agenda do consultor no dia</h2></header>
    {l.length === 0 ? <p className="ficha-vazio">Sem outras visitas.</p> : <ul>{l.map(x => <li key={x.id}><Link to={`/expansao/agenda_showroom/${x.id}`}>{hora(x.inicio)}–{hora(x.fim)}</Link> · {x.espaco} · {x.visitante}</li>)}</ul>}
  </section>
}

function ImpactoEco({ r }: { r: any }) {
  const c = r.dados.impacto_calculado
  if (!c) return null
  return <section className="ficha-bloco" aria-labelledby="v10-eco">
    <header><h2 id="v10-eco">Impacto calculado (ficha v{c.ficha_versao})</h2></header>
    <p>{c.ops_abertas.length} OP(s) aberta(s) com a ficha atual{c.ops_abertas.length > 0 && <>: {c.ops_abertas.map((o: any) => o.numero).join(', ')}</>}. Variação de custo por unidade: {reais(c.variacao_custo_unitario)}.</p>
    <div className="tabela"><table><caption className="sr-only">Componentes alterados</caption><thead><tr><th>Componente</th><th>Papel</th><th>Saldo</th><th>OCs abertas</th></tr></thead>
      <tbody>{c.componentes.map((x: any, k: number) => <tr key={k}><td>{x.codigo} · {x.descricao}</td><td>{x.papel}</td><td className="num">{x.saldo}</td><td className="num">{x.oc_abertas}</td></tr>)}</tbody></table></div>
    {r.dados.ficha_nova_versao && <p className="ok">Ficha técnica v{r.dados.ficha_anterior_versao} substituída pela v{r.dados.ficha_nova_versao}; as OPs antigas mantêm a versão anterior.</p>}
  </section>
}

export function PainelV10({ tipo, r, recarregar }: { tipo: string; r: any; recarregar: () => void }) {
  const [qr, setQr] = useState(false)
  const [vit, setVit] = useState(false)
  return <>
    {COM_QR.includes(tipo) && <section className="ficha-bloco" aria-labelledby="v10-qr">
      <header><h2 id="v10-qr">Identificação física</h2></header>
      <div className="botoes"><button onClick={() => setQr(true)}><Icone nome="info" tamanho={16} /> QR / etiqueta</button>
        {tipo === 'peca_showroom' && <button onClick={() => setVit(true)}>Vitrine para o cliente</button>}</div>
    </section>}
    {tipo === 'amostra' && <Custodia id={r.id} />}
    {tipo === 'analise_campanha' && <Funil r={r} recarregar={recarregar} />}
    {tipo === 'melhoria' && r.dados.indicador_codigo && r.dados._implantar_em && <Medicao id={r.id} />}
    {tipo === 'agenda_showroom' && <AgendaDoDia r={r} />}
    {tipo === 'eco' && <ImpactoEco r={r} />}
    {qr && <Qr tipo={tipo} id={r.id} fechar={() => setQr(false)} />}
    {vit && <Vitrine id={r.id} fechar={() => setVit(false)} />}
  </>
}
