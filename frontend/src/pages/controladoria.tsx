import { useCallback, useEffect, useState } from 'react'
import { api, brl, hoje, MESES } from '../api'
import Modal from '../components/Modal'
import { rotuloCodigo } from '../rotulos'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useAuxiliares() {
  const [naturezas, setNaturezas] = useState<any[]>([])
  const [centros, setCentros] = useState<any[]>([])
  useEffect(() => {
    api<any[]>('/cadastros/naturezas?ativo=true').then(setNaturezas).catch(() => undefined)
    api<any[]>('/contabil/centros-custo').then(setCentros).catch(() => undefined)
  }, [])
  return { naturezas, centros }
}
const Sel = ({ itens, value, onChange, vazio }: { itens: any[]; value: any; onChange: (v: number | null) => void; vazio: string }) => (
  <select value={value ?? ''} onChange={e => onChange(e.target.value ? Number(e.target.value) : null)}>
    <option value="">{vazio}</option>{itens.map(i => <option key={i.id} value={i.id}>{i.codigo} {i.descricao}</option>)}
  </select>
)
const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${['APROVADO', 'APROVADA', 'APLICADO', 'OK', 'CONCLUIDO'].includes(s) ? 'FATURADO' : ['REPROVADA', 'REPROVADO', 'CRITICO', 'CANCELADO'].includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>

// ---- Orçamento: versões, linhas, acompanhamento, forecast e remanejamento (ERP-0170, 0173, 0175) ----

export function Orcamento() {
  const { naturezas, centros } = useAuxiliares()
  const [ano, setAno] = useState(new Date().getFullYear())
  const [versoes, setVersoes] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [aba, setAba] = useState<'linhas' | 'acompanhamento' | 'forecast' | 'remanejamentos'>('acompanhamento')
  const [linhas, setLinhas] = useState<any[]>([])
  const [acomp, setAcomp] = useState<any | null>(null)
  const [fc, setFc] = useState<any | null>(null)
  const [corte, setCorte] = useState(new Date().getMonth())
  const [ajuste, setAjuste] = useState(0)
  const [rems, setRems] = useState<any[]>([])
  const [nova, setNova] = useState<any | null>(null)
  const [copia, setCopia] = useState<any | null>(null)
  const [rem, setRem] = useState<any | null>(null)
  const [grade, setGrade] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(`/controladoria/versoes?ano=${ano}`).then(vs => { setVersoes(vs); setSel((s: any) => vs.find(v => v.id === s?.id) ?? vs[0] ?? null) }).catch(e => setErro(e.message))
  }, [ano])
  useEffect(carregar, [carregar])
  const detalhar = useCallback(() => {
    if (!sel) return
    api<any[]>(`/controladoria/versoes/${sel.id}/linhas`).then(setLinhas).catch(e => setErro(e.message))
    api(`/controladoria/versoes/${sel.id}/acompanhamento`).then(setAcomp).catch(e => setErro(e.message))
    api<any[]>(`/controladoria/versoes/${sel.id}/remanejamentos`).then(setRems).catch(e => setErro(e.message))
  }, [sel])
  useEffect(detalhar, [detalhar])
  useEffect(() => {
    if (sel && aba === 'forecast') api(`/controladoria/versoes/${sel.id}/forecast?mes_corte=${corte}&ajuste_percentual=${ajuste}`).then(setFc).catch(e => setErro(e.message))
  }, [sel, aba, corte, ajuste])
  const nome = (lista: any[], id: number | null) => { const x = lista.find(i => i.id === id); return x ? `${x.codigo} ${x.descricao}` : '—' }

  // grade: natureza × centro com 12 meses, a partir das linhas salvas
  const abrirGrade = () => {
    const mapa = new Map<string, any>()
    for (const l of linhas) {
      const k = `${l.natureza_id}|${l.centro_custo_id ?? ''}`
      if (!mapa.has(k)) mapa.set(k, { natureza_id: l.natureza_id, centro_custo_id: l.centro_custo_id, tipo: l.tipo, meses: Array(12).fill('') })
      mapa.get(k).meses[l.mes - 1] = l.valor
    }
    setGrade([...mapa.values(), ...(mapa.size ? [] : [{ natureza_id: null, centro_custo_id: null, tipo: 'DESPESA', meses: Array(12).fill('') }])])
  }
  const salvarGrade = () => tentar(() => api(`/controladoria/versoes/${sel.id}/linhas`, {
    method: 'PUT', body: grade.filter((g: any) => g.natureza_id).flatMap((g: any) => g.meses.map((v: any, i: number) => ({
      natureza_id: g.natureza_id, centro_custo_id: g.centro_custo_id, mes: i + 1, valor: Number(v || 0), tipo: g.tipo })))
  }), setErro, () => { setGrade(null); carregar(); detalhar() })

  return (
    <>
      <div className="topo"><h1>Orçamento empresarial</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <input type="number" value={ano} onChange={e => setAno(Number(e.target.value))} style={{ width: 90 }} />
          <button className="primario" onClick={() => setNova({ ano, codigo: '', descricao: '', tipo: 'ORCAMENTO', cenario: 'BASE', premissas: '' })}>Nova versão</button>
        </div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Natureza financeira × centro de custo × mês. Realizado = baixas do Financeiro; comprometido = saldo em aberto dos títulos
        emitidos no mês. Versão aprovada só muda por remanejamento, com segregação entre quem pede e quem aprova.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Descrição</th><th>Tipo</th><th>Cenário</th><th className="num">Total</th><th>Situação</th><th></th></tr></thead>
        <tbody>{versoes.map(v => (
          <tr key={v.id} className={sel?.id === v.id ? 'selecionada' : ''} onClick={() => setSel(v)} style={{ cursor: 'pointer' }}>
            <td>{v.codigo}</td><td>{v.descricao}</td><td>{v.tipo}</td><td>{v.cenario}</td><td className="num">{brl(v.total)}</td><td><Situacao s={v.estado} /></td>
            <td className="acoes" onClick={e => e.stopPropagation()}>
              <button className="pequeno" onClick={() => setCopia({ id: v.id, codigo: '', descricao: `Cópia de ${v.codigo}`, tipo: 'FORECAST', cenario: 'BASE', ajuste_percentual: 0 })}>Copiar</button>
              {v.estado === 'RASCUNHO' && <button className="pequeno primario" onClick={() => tentar(() => api(`/controladoria/versoes/${v.id}/aprovar`, { method: 'POST' }), setErro, carregar)}>Aprovar</button>}
            </td></tr>
        ))}</tbody>
      </table>{versoes.length === 0 && <div className="vazio">Nenhuma versão para {ano}.</div>}</div>

      {sel && <>
        <div className="abas">{(['acompanhamento', 'linhas', 'forecast', 'remanejamentos'] as const).map(a =>
          <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>{{ acompanhamento: 'Orçado × realizado', linhas: 'Linhas', forecast: 'Forecast', remanejamentos: 'Remanejamentos' }[a]}</button>)}</div>

        {aba === 'acompanhamento' && acomp && <>
          <div className="cards">
            <div className="card kpi"><div className="rotulo">Orçado</div><div className="valor">{brl(acomp.totais.orcado)}</div></div>
            <div className="card kpi"><div className="rotulo">Realizado</div><div className="valor">{brl(acomp.totais.realizado)}</div></div>
            <div className="card kpi"><div className="rotulo">Comprometido</div><div className="valor">{brl(acomp.totais.comprometido)}</div></div>
            <div className={`card kpi${acomp.estouros ? ' alerta' : ''}`}><div className="rotulo">Linhas estouradas</div><div className="valor">{acomp.estouros}</div></div>
          </div>
          <div className="tabela"><table>
            <thead><tr><th>Natureza</th><th>Centro</th><th>Mês</th><th className="num">Orçado</th><th className="num">Realizado</th><th className="num">Comprometido</th><th className="num">Disponível</th><th className="num">Desvio</th></tr></thead>
            <tbody>{acomp.linhas.map((l: any, i: number) => (
              <tr key={i} className={l.estourado ? 'alerta' : ''}><td>{l.natureza}</td><td>{l.centro_custo}</td><td>{MESES[l.mes - 1]}</td>
                <td className="num">{brl(l.orcado)}</td><td className="num">{brl(l.realizado)}</td><td className="num">{brl(l.comprometido)}</td>
                <td className="num">{brl(l.disponivel)}</td><td className="num">{l.desvio_percentual == null ? '—' : `${l.desvio_percentual.toFixed(1)}%`}</td></tr>
            ))}</tbody>
          </table>{acomp.linhas.length === 0 && <div className="vazio">Sem linhas nem realizado.</div>}</div>
        </>}

        {aba === 'linhas' && <>
          {sel.estado === 'RASCUNHO' && <div className="botoes"><button className="primario" onClick={abrirGrade}>Editar grade mensal</button></div>}
          <div className="tabela"><table>
            <thead><tr><th>Natureza</th><th>Centro</th><th>Tipo</th><th>Mês</th><th className="num">Valor</th></tr></thead>
            <tbody>{linhas.map(l => <tr key={l.id}><td>{nome(naturezas, l.natureza_id)}</td><td>{nome(centros, l.centro_custo_id)}</td><td>{l.tipo}</td><td>{MESES[l.mes - 1]}</td><td className="num">{brl(l.valor)}</td></tr>)}</tbody>
          </table>{linhas.length === 0 && <div className="vazio">Versão sem linhas.</div>}</div>
        </>}

        {aba === 'forecast' && <>
          <div className="filtros">
            <label className="campo">Realizado até o mês<input type="number" min={0} max={12} value={corte} onChange={e => setCorte(Number(e.target.value))} /></label>
            <label className="campo">Ajuste do cenário (%)<input type="number" value={ajuste} onChange={e => setAjuste(Number(e.target.value))} /></label>
          </div>
          {fc && <><div className="cards"><div className={`card kpi${fc.resultado_projetado_ano < 0 ? ' alerta' : ''}`}><div className="rotulo">Resultado projetado do ano</div><div className="valor">{brl(fc.resultado_projetado_ano)}</div></div></div>
            <div className="tabela"><table>
              <thead><tr><th>Mês</th><th>Base</th><th className="num">Receita</th><th className="num">Despesa</th><th className="num">Resultado</th><th className="num">Acumulado</th></tr></thead>
              <tbody>{fc.meses.map((m: any) => <tr key={m.mes}><td>{MESES[m.mes - 1]}</td><td>{m.base}</td><td className="num">{brl(m.receita)}</td><td className="num">{brl(m.despesa)}</td><td className="num">{brl(m.resultado)}</td><td className="num">{brl(m.acumulado)}</td></tr>)}</tbody>
            </table></div></>}
        </>}

        {aba === 'remanejamentos' && <>
          {sel.estado === 'APROVADO' && <div className="botoes"><button className="primario" onClick={() => setRem({ natureza_origem_id: null, centro_origem_id: null, mes_origem: new Date().getMonth() + 1, natureza_destino_id: null, centro_destino_id: null, mes_destino: new Date().getMonth() + 1, valor: '', motivo: '' })}>Solicitar remanejamento</button></div>}
          <div className="tabela"><table>
            <thead><tr><th>Origem</th><th>Destino</th><th className="num">Valor</th><th>Motivo</th><th>Situação</th><th></th></tr></thead>
            <tbody>{rems.map(r => (
              <tr key={r.id}><td>{nome(naturezas, r.natureza_origem_id)} / {nome(centros, r.centro_origem_id)} / {MESES[r.mes_origem - 1]}</td>
                <td>{nome(naturezas, r.natureza_destino_id)} / {nome(centros, r.centro_destino_id)} / {MESES[r.mes_destino - 1]}</td>
                <td className="num">{brl(r.valor)}</td><td>{r.motivo}</td><td><Situacao s={r.estado} /></td>
                <td className="acoes">{r.estado === 'PENDENTE' && <>
                  <button className="pequeno primario" onClick={() => tentar(() => api(`/controladoria/remanejamentos/${r.id}/decidir`, { body: { aprovar: true } }), setErro, () => { carregar(); detalhar() })}>Aprovar</button>
                  <button className="pequeno" onClick={() => tentar(() => api(`/controladoria/remanejamentos/${r.id}/decidir`, { body: { aprovar: false } }), setErro, detalhar)}>Reprovar</button></>}</td></tr>
            ))}</tbody>
          </table>{rems.length === 0 && <div className="vazio">Nenhum remanejamento.</div>}</div>
        </>}
      </>}

      {nova && <Modal titulo="Nova versão" onFechar={() => setNova(null)}>
        <div className="form">
          <label>Ano<input type="number" value={nova.ano} onChange={e => setNova({ ...nova, ano: Number(e.target.value) })} /></label>
          <label>Código<input value={nova.codigo} onChange={e => setNova({ ...nova, codigo: e.target.value })} /></label>
          <label className="span2">Descrição<input value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
          <label>Tipo<select value={nova.tipo} onChange={e => setNova({ ...nova, tipo: e.target.value })}><option>ORCAMENTO</option><option>FORECAST</option></select></label>
          <label>Cenário<select value={nova.cenario} onChange={e => setNova({ ...nova, cenario: e.target.value })}><option>BASE</option><option>OTIMISTA</option><option>PESSIMISTA</option></select></label>
          <label className="span4">Premissas<textarea value={nova.premissas} onChange={e => setNova({ ...nova, premissas: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/controladoria/versoes', { body: { ...nova, premissas: nova.premissas || null } }), setErro, () => { setNova(null); carregar() })}>Criar</button></div>
      </Modal>}

      {copia && <Modal titulo="Copiar versão (revisão ou cenário)" onFechar={() => setCopia(null)}>
        <div className="form">
          <label>Código<input value={copia.codigo} onChange={e => setCopia({ ...copia, codigo: e.target.value })} /></label>
          <label className="span2">Descrição<input value={copia.descricao} onChange={e => setCopia({ ...copia, descricao: e.target.value })} /></label>
          <label>Tipo<select value={copia.tipo} onChange={e => setCopia({ ...copia, tipo: e.target.value })}><option>ORCAMENTO</option><option>FORECAST</option></select></label>
          <label>Cenário<select value={copia.cenario} onChange={e => setCopia({ ...copia, cenario: e.target.value })}><option>BASE</option><option>OTIMISTA</option><option>PESSIMISTA</option></select></label>
          <label>Ajuste (%)<input type="number" value={copia.ajuste_percentual} onChange={e => setCopia({ ...copia, ajuste_percentual: Number(e.target.value) })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/controladoria/versoes/${copia.id}/copiar`, { body: copia }), setErro, () => { setCopia(null); carregar() })}>Copiar</button></div>
      </Modal>}

      {rem && <Modal titulo="Solicitar remanejamento" onFechar={() => setRem(null)} largo>
        <div className="form">
          <label className="span2">Natureza de origem<Sel itens={naturezas} value={rem.natureza_origem_id} vazio="Natureza…" onChange={v => setRem({ ...rem, natureza_origem_id: v })} /></label>
          <label>Centro de origem<Sel itens={centros} value={rem.centro_origem_id} vazio="Sem centro" onChange={v => setRem({ ...rem, centro_origem_id: v })} /></label>
          <label>Mês de origem<input type="number" min={1} max={12} value={rem.mes_origem} onChange={e => setRem({ ...rem, mes_origem: Number(e.target.value) })} /></label>
          <label className="span2">Natureza de destino<Sel itens={naturezas} value={rem.natureza_destino_id} vazio="Natureza…" onChange={v => setRem({ ...rem, natureza_destino_id: v })} /></label>
          <label>Centro de destino<Sel itens={centros} value={rem.centro_destino_id} vazio="Sem centro" onChange={v => setRem({ ...rem, centro_destino_id: v })} /></label>
          <label>Mês de destino<input type="number" min={1} max={12} value={rem.mes_destino} onChange={e => setRem({ ...rem, mes_destino: Number(e.target.value) })} /></label>
          <label>Valor<input type="number" step="0.01" value={rem.valor} onChange={e => setRem({ ...rem, valor: e.target.value })} /></label>
          <label className="span3">Motivo<input value={rem.motivo} onChange={e => setRem({ ...rem, motivo: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/controladoria/versoes/${sel.id}/remanejamentos`, { body: { ...rem, valor: Number(rem.valor) } }), setErro, () => { setRem(null); detalhar() })}>Solicitar</button></div>
      </Modal>}

      {grade && <Modal titulo={`Grade mensal — ${sel.codigo}`} onFechar={() => setGrade(null)} largo>
        <div className="tabela"><table>
          <thead><tr><th>Natureza</th><th>Centro</th><th>Tipo</th>{MESES.map(m => <th key={m} className="num">{m}</th>)}<th></th></tr></thead>
          <tbody>{grade.map((g: any, i: number) => {
            const set = (k: string, v: any) => setGrade(grade.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x))
            return <tr key={i}>
              <td><Sel itens={naturezas} value={g.natureza_id} vazio="Natureza…" onChange={v => set('natureza_id', v)} /></td>
              <td><Sel itens={centros} value={g.centro_custo_id} vazio="Sem centro" onChange={v => set('centro_custo_id', v)} /></td>
              <td><select value={g.tipo} onChange={e => set('tipo', e.target.value)}><option>DESPESA</option><option>RECEITA</option><option>INVESTIMENTO</option></select></td>
              {g.meses.map((v: any, m: number) => <td key={m}><input type="number" step="0.01" style={{ width: 80 }} value={v} onChange={e => set('meses', g.meses.map((x: any, n: number) => n === m ? e.target.value : x))} /></td>)}
              <td><button className="pequeno" onClick={() => setGrade(grade.filter((_: any, j: number) => j !== i))}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes">
          <button onClick={() => setGrade([...grade, { natureza_id: null, centro_custo_id: null, tipo: 'DESPESA', meses: Array(12).fill('') }])}>Adicionar linha</button>
          <button className="primario" onClick={salvarGrade}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Propostas orçamentárias (ERP-0171, 0172) ---------------------------------------------

export function Propostas() {
  const { naturezas, centros } = useAuxiliares()
  const [versoes, setVersoes] = useState<any[]>([])
  const [lista, setLista] = useState<any[]>([])
  const [nova, setNova] = useState<any | null>(null)
  const [decisao, setDecisao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/controladoria/propostas').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(() => { carregar(); api<any[]>('/controladoria/versoes').then(setVersoes).catch(() => undefined) }, [carregar])
  const nome = (l: any[], id: number) => { const x = l.find(i => i.id === id); return x ? `${x.codigo} ${x.descricao}` : id }
  const item = () => ({ natureza_id: null, mes: 1, quantidade: 1, valor_unitario: '', tipo: 'DESPESA', descricao: '' })
  return (
    <>
      <div className="topo"><h1>Propostas orçamentárias</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setNova({ versao_id: versoes.find(v => v.estado === 'RASCUNHO')?.id ?? null, centro_custo_id: null, titulo: '', justificativa: '', prioridade: 'MEDIA', itens: [item()] })}>Nova proposta</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">O centro de custo pede verba para a versão em elaboração; quem decide não pode ser quem pediu. Aprovada (total ou parcialmente),
        a proposta soma nas linhas do orçamento.</p>
      <div className="tabela"><table>
        <thead><tr><th>Título</th><th>Versão</th><th>Centro</th><th>Prioridade</th><th className="num">Pleiteado</th><th className="num">Aprovado</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(p => (
          <tr key={p.id}><td>{p.titulo}<div className="muted">{p.parecer}</div></td><td>{versoes.find(v => v.id === p.versao_id)?.codigo}</td><td>{nome(centros, p.centro_custo_id)}</td><td>{p.prioridade}</td>
            <td className="num">{brl(p.valor_pleiteado)}</td><td className="num">{p.valor_aprovado == null ? '—' : brl(p.valor_aprovado)}</td><td><Situacao s={p.estado} /></td>
            <td className="acoes">
              {['RASCUNHO', 'REPROVADA'].includes(p.estado) && <button className="pequeno" onClick={() => tentar(() => api(`/controladoria/propostas/${p.id}/enviar`, { method: 'POST' }), setErro, carregar)}>Enviar</button>}
              {p.estado === 'ENVIADA' && <button className="pequeno primario" onClick={() => setDecisao({ id: p.id, aprovar: true, percentual_aprovado: 100, parecer: '' })}>Decidir</button>}
            </td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma proposta.</div>}</div>

      {nova && <Modal titulo="Nova proposta" onFechar={() => setNova(null)} largo>
        <div className="form">
          <label>Versão<select value={nova.versao_id ?? ''} onChange={e => setNova({ ...nova, versao_id: Number(e.target.value) })}>
            <option value="">Versão…</option>{versoes.filter(v => v.estado === 'RASCUNHO').map(v => <option key={v.id} value={v.id}>{v.ano} {v.codigo}</option>)}</select></label>
          <label>Centro de custo<Sel itens={centros} value={nova.centro_custo_id} vazio="Centro…" onChange={v => setNova({ ...nova, centro_custo_id: v })} /></label>
          <label>Prioridade<select value={nova.prioridade} onChange={e => setNova({ ...nova, prioridade: e.target.value })}><option>ALTA</option><option>MEDIA</option><option>BAIXA</option></select></label>
          <label className="span4">Título<input value={nova.titulo} onChange={e => setNova({ ...nova, titulo: e.target.value })} /></label>
          <label className="span4">Justificativa<textarea value={nova.justificativa} onChange={e => setNova({ ...nova, justificativa: e.target.value })} /></label>
        </div>
        <div className="tabela" style={{ marginTop: 8 }}><table>
          <thead><tr><th>Natureza</th><th>Mês</th><th className="num">Qtde</th><th className="num">Valor unitário</th><th>Descrição</th><th></th></tr></thead>
          <tbody>{nova.itens.map((it: any, i: number) => {
            const set = (k: string, v: any) => setNova({ ...nova, itens: nova.itens.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><Sel itens={naturezas} value={it.natureza_id} vazio="Natureza…" onChange={v => set('natureza_id', v)} /></td>
              <td><input type="number" min={1} max={12} value={it.mes} onChange={e => set('mes', Number(e.target.value))} /></td>
              <td className="num"><input type="number" value={it.quantidade} onChange={e => set('quantidade', e.target.value)} /></td>
              <td className="num"><input type="number" step="0.01" value={it.valor_unitario} onChange={e => set('valor_unitario', e.target.value)} /></td>
              <td><input value={it.descricao} onChange={e => set('descricao', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setNova({ ...nova, itens: nova.itens.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes">
          <button onClick={() => setNova({ ...nova, itens: [...nova.itens, item()] })}>Adicionar item</button>
          <button className="primario" onClick={() => tentar(() => api('/controladoria/propostas', { body: { ...nova, itens: nova.itens.map((i: any) => ({ ...i, quantidade: Number(i.quantidade), valor_unitario: Number(i.valor_unitario), descricao: i.descricao || null })) } }),
            setErro, () => { setNova(null); carregar() })}>Criar</button></div>
      </Modal>}

      {decisao && <Modal titulo="Decidir proposta" onFechar={() => setDecisao(null)}>
        <div className="form">
          <label>Decisão<select value={decisao.aprovar ? 's' : 'n'} onChange={e => setDecisao({ ...decisao, aprovar: e.target.value === 's' })}><option value="s">Aprovar</option><option value="n">Reprovar</option></select></label>
          {decisao.aprovar && <label>Percentual aprovado<input type="number" min={1} max={100} value={decisao.percentual_aprovado} onChange={e => setDecisao({ ...decisao, percentual_aprovado: Number(e.target.value) })} /></label>}
          <label className="span4">Parecer<textarea value={decisao.parecer} onChange={e => setDecisao({ ...decisao, parecer: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/controladoria/propostas/${decisao.id}/decidir`, { body: { ...decisao, parecer: decisao.parecer || null } }), setErro, () => { setDecisao(null); carregar() })}>Confirmar</button></div>
      </Modal>}
    </>
  )
}

// ---- Rentabilidade por segmento (ERP-0176) ---------------------------------------------------

export function Rentabilidade() {
  const [de, setDe] = useState(hoje().slice(0, 8) + '01')
  const [ate, setAte] = useState(hoje())
  const [d, setD] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api(`/controladoria/rentabilidade?de=${de}&ate=${ate}`).then(setD).catch(e => setErro(e.message)) }, [de, ate])
  return (
    <>
      <div className="topo"><h1>Rentabilidade por segmento</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label className="campo">De<input type="date" value={de} onChange={e => setDe(e.target.value)} /></label>
        <label className="campo">Até<input type="date" value={ate} onChange={e => setAte(e.target.value)} /></label>
      </div>
      {d && <>
        <p className="muted">Segmento = centro de custo dos lançamentos contábeis. Custos e despesas sem centro ({brl(Number(d.indireto.custo) + Number(d.indireto.despesa))}) são
          rateados — {d.metodo_rateio.toLowerCase()}.</p>
        <div className="tabela"><table>
          <thead><tr><th>Segmento</th><th className="num">Receita</th><th className="num">Custo direto</th><th className="num">Margem de contribuição</th><th className="num">Despesa direta</th><th className="num">Rateio indireto</th><th className="num">Margem operacional</th><th className="num">%</th></tr></thead>
          <tbody>{d.segmentos.map((s: any) => (
            <tr key={s.centro_custo_id} className={s.margem_operacional < 0 ? 'alerta' : ''}><td>{s.segmento}</td><td className="num">{brl(s.receita)}</td><td className="num">{brl(s.custo_direto)}</td>
              <td className="num">{brl(s.margem_contribuicao)}</td><td className="num">{brl(s.despesa_direta)}</td><td className="num">{brl(s.rateio_indireto)}</td>
              <td className="num">{brl(s.margem_operacional)}</td><td className="num">{s.margem_percentual == null ? '—' : `${s.margem_percentual.toFixed(1)}%`}</td></tr>
          ))}</tbody>
        </table>{d.segmentos.length === 0 && <div className="vazio">Nenhum lançamento com centro de custo no período.</div>}</div>
      </>}
    </>
  )
}

// ---- CAPEX (ERP-0177) ------------------------------------------------------------------------

export function Capex() {
  const { naturezas, centros } = useAuxiliares()
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/controladoria/capex').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const proxima: Record<string, string> = { ESTUDO: 'APROVADO', APROVADO: 'EM_EXECUCAO', EM_EXECUCAO: 'CONCLUIDO' }
  const fluxo = () => ({ periodo: hoje().slice(0, 7), desembolso: '', retorno: '' })
  const salvar = () => {
    const body = { ...form, descricao: form.descricao || null, responsavel: form.responsavel || null,
      fluxos: form.fluxos.map((f: any) => ({ periodo: f.periodo, desembolso: Number(f.desembolso || 0), retorno: Number(f.retorno || 0) })) }
    return tentar(() => api(form.id ? `/controladoria/capex/${form.id}` : '/controladoria/capex', { method: form.id ? 'PUT' : 'POST', body }), setErro, () => { setForm(null); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Planejamento de CAPEX</h1>
        <div className="botoes" style={{ marginTop: 0 }}><button className="primario" onClick={() => setForm({ codigo: '', nome: '', descricao: '', centro_custo_id: null, natureza_id: null, taxa_desconto_anual: 12, responsavel: '', fluxos: [fluxo()] })}>Novo projeto</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">VPL à taxa mínima de atratividade (convertida para mensal), TIR anualizada e payback em meses. O realizado soma os pagamentos
        da natureza e do centro do projeto. Aprovado, o plano não muda.</p>
      <div className="tabela"><table>
        <thead><tr><th>Código</th><th>Projeto</th><th>Fase</th><th className="num">Investimento</th><th className="num">Realizado</th><th className="num">VPL</th><th className="num">TIR a.a.</th><th className="num">Payback</th><th></th></tr></thead>
        <tbody>{lista.map(p => (
          <tr key={p.id}><td>{p.codigo}</td><td>{p.nome}</td><td><Situacao s={p.fase} /></td><td className="num">{brl(p.avaliacao.investimento)}</td><td className="num">{brl(p.realizado)}</td>
            <td className="num">{p.avaliacao.vpl == null ? '—' : brl(p.avaliacao.vpl)}</td><td className="num">{p.avaliacao.tir_anual == null ? '—' : `${p.avaliacao.tir_anual.toFixed(1)}%`}</td>
            <td className="num">{p.avaliacao.payback_meses == null ? '—' : `${p.avaliacao.payback_meses} m`}</td>
            <td className="acoes">
              {p.fase === 'ESTUDO' && <button className="pequeno" onClick={() => setForm({ ...p, descricao: p.descricao ?? '', responsavel: p.responsavel ?? '' })}>Editar</button>}
              {proxima[p.fase] && <button className="pequeno primario" onClick={() => tentar(() => api(`/controladoria/capex/${p.id}/fase?fase=${proxima[p.fase]}`, { method: 'POST' }), setErro, carregar)}>{proxima[p.fase].replace('_', ' ').toLowerCase()}</button>}
              {!['CONCLUIDO', 'CANCELADO'].includes(p.fase) && <button className="pequeno" onClick={() => tentar(() => api(`/controladoria/capex/${p.id}/fase?fase=CANCELADO`, { method: 'POST' }), setErro, carregar)}>Cancelar</button>}
            </td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum projeto.</div>}</div>

      {form && <Modal titulo={form.id ? `Projeto ${form.codigo}` : 'Novo projeto'} onFechar={() => setForm(null)} largo>
        <div className="form">
          <label>Código<input value={form.codigo} onChange={e => setForm({ ...form, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={form.nome} onChange={e => setForm({ ...form, nome: e.target.value })} /></label>
          <label>Centro de custo<Sel itens={centros} value={form.centro_custo_id} vazio="—" onChange={v => setForm({ ...form, centro_custo_id: v })} /></label>
          <label>Natureza<Sel itens={naturezas} value={form.natureza_id} vazio="—" onChange={v => setForm({ ...form, natureza_id: v })} /></label>
          <label>Taxa de desconto (% a.a.)<input type="number" value={form.taxa_desconto_anual} onChange={e => setForm({ ...form, taxa_desconto_anual: Number(e.target.value) })} /></label>
          <label>Responsável<input value={form.responsavel} onChange={e => setForm({ ...form, responsavel: e.target.value })} /></label>
          <label className="span4">Descrição<textarea value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
        </div>
        <div className="tabela" style={{ marginTop: 8 }}><table>
          <thead><tr><th>Período</th><th className="num">Desembolso</th><th className="num">Retorno</th><th></th></tr></thead>
          <tbody>{form.fluxos.map((f: any, i: number) => {
            const set = (k: string, v: any) => setForm({ ...form, fluxos: form.fluxos.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><input type="month" value={f.periodo} onChange={e => set('periodo', e.target.value)} /></td>
              <td className="num"><input type="number" step="0.01" value={f.desembolso} onChange={e => set('desembolso', e.target.value)} /></td>
              <td className="num"><input type="number" step="0.01" value={f.retorno} onChange={e => set('retorno', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setForm({ ...form, fluxos: form.fluxos.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className="botoes"><button onClick={() => setForm({ ...form, fluxos: [...form.fluxos, fluxo()] })}>Adicionar período</button>
          <button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Custos e rateios (ERP-0178) ---------------------------------------------------------------

export function Rateios() {
  const { centros } = useAuxiliares()
  const [lista, setLista] = useState<any[]>([])
  const [nova, setNova] = useState<any | null>(null)
  const [comp, setComp] = useState(hoje().slice(0, 7))
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/controladoria/rateios').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const nome = (id: number) => { const c = centros.find(x => x.id === id); return c ? `${c.codigo} ${c.descricao}` : id }
  const soma = nova ? nova.destinos.reduce((s: number, d: any) => s + Number(d.percentual || 0), 0) : 0
  return (
    <>
      <div className="topo"><h1>Custos e rateios</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <input type="month" value={comp} onChange={e => setComp(e.target.value)} />
          <button className="primario" onClick={() => setNova({ descricao: '', centro_origem_id: null, criterio: '', destinos: [{ centro_custo_id: null, percentual: '' }] })}>Nova regra</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">O custo e a despesa lançados no centro de origem na competência são transferidos aos destinos, conta a conta, num lançamento
        contábil de origem RATEIO no último dia do mês. Uma execução por competência; para refazer, estorne.</p>
      <div className="tabela"><table>
        <thead><tr><th>Regra</th><th>Origem</th><th>Critério</th><th>Destinos</th><th>Execuções</th><th></th></tr></thead>
        <tbody>{lista.map(r => (
          <tr key={r.id}><td>{r.descricao}</td><td>{nome(r.centro_origem_id)}</td><td>{r.criterio}</td>
            <td>{r.destinos.map((d: any) => `${nome(d.centro_custo_id)} ${d.percentual}%`).join(' · ')}</td>
            <td>{r.execucoes.map((e: any) => <div key={e.id}>{e.competencia}: {brl(e.valor)} <button className="pequeno" onClick={() => tentar(() => api(`/controladoria/rateios/execucoes/${e.id}`, { method: 'DELETE' }), setErro, carregar)}>Estornar</button></div>)}</td>
            <td className="acoes">{r.ativo && <button className="pequeno primario" onClick={() => tentar(() => api(`/controladoria/rateios/${r.id}/executar?competencia=${comp}`, { method: 'POST' }), setErro, carregar)}>Executar {comp}</button>}</td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma regra de rateio.</div>}</div>

      {nova && <Modal titulo="Nova regra de rateio" onFechar={() => setNova(null)}>
        <div className="form">
          <label className="span2">Descrição<input value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
          <label>Centro de origem<Sel itens={centros} value={nova.centro_origem_id} vazio="Centro…" onChange={v => setNova({ ...nova, centro_origem_id: v })} /></label>
          <label>Critério<input value={nova.criterio} placeholder="Headcount, área, horas" onChange={e => setNova({ ...nova, criterio: e.target.value })} /></label>
        </div>
        <div className="tabela" style={{ marginTop: 8 }}><table>
          <thead><tr><th>Centro de destino</th><th className="num">%</th><th></th></tr></thead>
          <tbody>{nova.destinos.map((d: any, i: number) => {
            const set = (k: string, v: any) => setNova({ ...nova, destinos: nova.destinos.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
            return <tr key={i}><td><Sel itens={centros} value={d.centro_custo_id} vazio="Centro…" onChange={v => set('centro_custo_id', v)} /></td>
              <td className="num"><input type="number" step="0.01" value={d.percentual} onChange={e => set('percentual', e.target.value)} /></td>
              <td><button className="pequeno" onClick={() => setNova({ ...nova, destinos: nova.destinos.filter((_: any, j: number) => j !== i) })}>×</button></td></tr>
          })}</tbody>
        </table></div>
        <div className={Math.abs(soma - 100) < 0.01 ? 'muted' : 'aviso'}>Soma dos percentuais: {soma.toFixed(2)}%</div>
        <div className="botoes"><button onClick={() => setNova({ ...nova, destinos: [...nova.destinos, { centro_custo_id: null, percentual: '' }] })}>Adicionar destino</button>
          <button className="primario" onClick={() => tentar(() => api('/controladoria/rateios', { body: { ...nova, destinos: nova.destinos.map((d: any) => ({ ...d, percentual: Number(d.percentual) })) } }), setErro, () => { setNova(null); carregar() })}>Criar</button></div>
      </Modal>}
    </>
  )
}

// ---- Metas e indicadores (ERP-0179) ------------------------------------------------------------

export function Indicadores() {
  const [comp, setComp] = useState(hoje().slice(0, 7))
  const [lista, setLista] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [meta, setMeta] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`/controladoria/indicadores?competencia=${comp}`).then(setLista).catch(e => setErro(e.message)) }, [comp])
  useEffect(carregar, [carregar])
  const fmt = (i: any, v: any) => v == null ? '—' : ['MARGEM', 'INADIMPLENCIA'].includes(i.fonte) ? `${Number(v).toFixed(1)}%` : i.fonte === 'MANUAL' ? Number(v).toLocaleString('pt-BR') : brl(v)
  return (
    <>
      <div className="topo"><h1>Metas e indicadores</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <input type="month" value={comp} onChange={e => setComp(e.target.value)} />
          <button className="primario" onClick={() => setNovo({ codigo: '', nome: '', fonte: 'RECEITA', sentido: 'MAIOR', tolerancia_percentual: 5, responsavel: '' })}>Novo indicador</button></div></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">Receita, despesa, resultado e margem vêm da DRE da competência; inadimplência, dos títulos a receber vencidos. Dentro da
        tolerância o indicador fica em atenção; além dela, crítico.</p>
      <div className="tabela"><table>
        <thead><tr><th>Indicador</th><th>Fonte</th><th>Responsável</th><th className="num">Meta</th><th className="num">Realizado</th><th className="num">Desvio</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(i => (
          <tr key={i.id}><td>{i.codigo} {i.nome}<div className="muted">{i.justificativa}</div></td><td>{i.fonte} ({i.sentido === 'MAIOR' ? 'maior é melhor' : 'menor é melhor'})</td><td>{i.responsavel}</td>
            <td className="num">{fmt(i, i.meta)}</td><td className="num">{fmt(i, i.realizado)}</td><td className="num">{i.desvio_percentual == null ? '—' : `${i.desvio_percentual.toFixed(1)}%`}</td>
            <td><Situacao s={i.situacao} /></td>
            <td className="acoes"><button className="pequeno" onClick={() => setMeta({ id: i.id, fonte: i.fonte, competencia: comp, meta: i.meta ?? '', realizado_informado: i.fonte === 'MANUAL' ? (i.realizado ?? '') : '', justificativa: i.justificativa ?? '' })}>Meta</button></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum indicador.</div>}</div>

      {novo && <Modal titulo="Novo indicador" onFechar={() => setNovo(null)}>
        <div className="form">
          <label>Código<input value={novo.codigo} onChange={e => setNovo({ ...novo, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={novo.nome} onChange={e => setNovo({ ...novo, nome: e.target.value })} /></label>
          <label>Fonte<select value={novo.fonte} onChange={e => setNovo({ ...novo, fonte: e.target.value })}>{['RECEITA', 'DESPESA', 'RESULTADO', 'MARGEM', 'INADIMPLENCIA', 'MANUAL'].map(f => <option key={f}>{f}</option>)}</select></label>
          <label>Sentido<select value={novo.sentido} onChange={e => setNovo({ ...novo, sentido: e.target.value })}><option value="MAIOR">Maior é melhor</option><option value="MENOR">Menor é melhor</option></select></label>
          <label>Tolerância (%)<input type="number" value={novo.tolerancia_percentual} onChange={e => setNovo({ ...novo, tolerancia_percentual: Number(e.target.value) })} /></label>
          <label>Responsável<input value={novo.responsavel} onChange={e => setNovo({ ...novo, responsavel: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/controladoria/indicadores', { body: { ...novo, responsavel: novo.responsavel || null } }), setErro, () => { setNovo(null); carregar() })}>Criar</button></div>
      </Modal>}

      {meta && <Modal titulo={`Meta de ${meta.competencia}`} onFechar={() => setMeta(null)}>
        <div className="form">
          <label>Meta<input type="number" step="0.01" value={meta.meta} onChange={e => setMeta({ ...meta, meta: e.target.value })} /></label>
          {meta.fonte === 'MANUAL' && <label>Realizado<input type="number" step="0.01" value={meta.realizado_informado} onChange={e => setMeta({ ...meta, realizado_informado: e.target.value })} /></label>}
          <label className="span4">Justificativa do desvio<textarea value={meta.justificativa} onChange={e => setMeta({ ...meta, justificativa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/controladoria/indicadores/${meta.id}/metas`, { method: 'PUT', body: {
          competencia: meta.competencia, meta: Number(meta.meta), justificativa: meta.justificativa || null,
          realizado_informado: meta.fonte === 'MANUAL' && meta.realizado_informado !== '' ? Number(meta.realizado_informado) : null } }), setErro, () => { setMeta(null); carregar() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}
