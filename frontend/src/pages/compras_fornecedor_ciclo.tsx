import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Compras — desenvolvimento e homologação de fornecedor (WF-05): convite, documentos, qualificação por categoria,
 *  scorecard sem presumir nota, plano de melhoria e bloqueio. */
const C = '/compras'
const ESTADOS = ['CADASTRO_SOLICITADO', 'EM_ANALISE', 'HABILITADO', 'EM_MONITORAMENTO', 'SOB_ACOMPANHAMENTO', 'BLOQUEADO']

function useExec(depois: () => void) {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async (fn: () => Promise<unknown>, msg = 'Registrado.') => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); depois(); return r ?? true } catch (e: any) { setErro(e.message); return null }
  }
  return { erro, ok, exec }
}

function usePedido() {
  const [p, setP] = useState<{ titulo: string; rotulo: string; minimo: number; fn: (t: string) => Promise<unknown> } | null>(null)
  const [t, setT] = useState('')
  const el = p && <Modal titulo={p.titulo} onFechar={() => setP(null)} estreito>
    <label>{p.rotulo} (mínimo {p.minimo} caracteres)<textarea rows={3} value={t} onChange={e => setT(e.target.value)} /></label>
    <div className="botoes"><button className="primario" disabled={t.trim().length < p.minimo} onClick={async () => { if (await p.fn(t)) { setP(null); setT('') } }}>Confirmar</button></div>
  </Modal>
  return { pedir: (x: NonNullable<typeof p>) => { setT(''); setP(x) }, el }
}

export function DesenvolvimentoFornecedores() {
  const { pode } = useAuth()
  const [estado, setEstado] = useState('')
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<number | null>(null)
  const [d, setD] = useState<any | null>(null)
  const [fornecedores, setFornecedores] = useState<any[]>([])
  const [categorias, setCategorias] = useState<any[]>([])
  const [regra, setRegra] = useState<any | null>(null)
  const carregar = useCallback(() => {
    api<any[]>(`${C}/fornecedores-ciclo${estado ? `?estado=${estado}` : ''}`).then(setLista).catch(() => setLista([]))
    if (sel) api(`${C}/fornecedores-ciclo/${sel}`).then(setD).catch(() => setD(null))
  }, [estado, sel])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => {
    api<any>('/cadastros/parceiros?eh_fornecedor=true').then(r => setFornecedores(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setFornecedores([]))
    api<any>(`${C}/categorias`).then(r => setCategorias(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setCategorias([]))
    api(`${C}/scorecard/regra`).then(setRegra).catch(() => setRegra(null))
  }, [])
  const { erro, ok, exec } = useExec(carregar)
  const { pedir, el } = usePedido()
  const [conv, setConv] = useState<any | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [doc, setDoc] = useState<any | null>(null)
  const [aval, setAval] = useState<any | null>(null)
  const [periodo, setPeriodo] = useState<any | null>(null)
  const [plano, setPlano] = useState<any | null>(null)
  const v = d?.versao
  const base = (r: string) => `${C}/fornecedores-ciclo/${sel}${r}`
  return (
    <>
      <div className="topo"><h1>Desenvolvimento de fornecedores</h1>
        {pode('CMP_DESENV_FORNECEDOR', 'convidar') && <button className="primario" onClick={() => setConv({ fornecedor_id: fornecedores[0]?.id, categorias: [] as number[], risco: 'MEDIO', validade_dias: 15 })}>Convidar fornecedor</button>}</div>
      <p className="muted">Convite de uso limitado → documentos com validade e hash → qualificação por categoria (risco alto: Compras e Qualidade, pessoas diferentes) → habilitado → scorecard publicado → acompanhamento → bloqueio só com falha grave recorrente. Métrica sem base não é avaliada.</p>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}{el}
      {regra && <p className="muted">Regra do scorecard v{regra.numero}: {regra.indicadores.map((i: any) => `${i.codigo} ${i.peso}%`).join(' · ')}; acompanhamento abaixo de {regra.limite_acompanhamento}, crítico abaixo de {regra.limite_critico}.</p>}
      <div className="filtros"><label>Situação<select value={estado} onChange={e => setEstado(e.target.value)}><option value="">Todas</option>{ESTADOS.map(s => <option key={s} value={s}>{rotuloCodigo(s)}</option>)}</select></label></div>
      <table><thead><tr><th>Fornecedor</th><th>Situação</th><th>Risco</th><th>Categorias</th><th>Responsável</th></tr></thead>
        <tbody>{lista.map(x => <tr key={x.id} className={x.id === sel ? 'selecionada' : ''} style={{ cursor: 'pointer' }} onClick={() => setSel(x.id)}>
          <td>{x.fornecedor}</td><td><Situacao s={x.estado} /></td><td>{rotuloCodigo(x.risco)}</td><td>{x.categorias}</td><td>{x.responsavel}</td></tr>)}</tbody></table>

      {d && <>
        <h2>{d.fornecedor} <Situacao s={d.estado} /></h2>
        <div className="cards"><Kpi rotulo="Risco" valor={rotuloCodigo(d.risco)} /><Kpi rotulo="Scorecards críticos" valor={d.falhas.scorecards_criticos} alerta={d.falhas.scorecards_criticos > 0} />
          <Kpi rotulo="NCs graves" valor={d.falhas.ncs_graves} alerta={d.falhas.ncs_graves > 0} /><Kpi rotulo="Planos ineficazes" valor={d.falhas.planos_ineficazes} /></div>
        <div className="botoes">
          {d.estado === 'CADASTRO_SOLICITADO' && pode('CMP_DESENV_FORNECEDOR', 'revisar') && <>
            <button onClick={() => setDoc({ tipo: d.documentos_exigidos[0] ?? '', emissao: hoje(), validade: '', arquivo: null })}>Anexar documento (interno)</button>
            <button className="primario" onClick={() => exec(() => api(base('/concluir-envio'), { body: {} }), 'Envio concluído: em análise.')}>Concluir envio</button></>}
          {['HABILITADO', 'EM_MONITORAMENTO', 'SOB_ACOMPANHAMENTO'].includes(d.estado) && pode('CMP_DESENV_FORNECEDOR', 'scorecard') && <button onClick={() => setPeriodo({ inicio: hoje().slice(0, 8) + '01', fim: hoje() })}>Calcular scorecard</button>}
          {d.estado === 'SOB_ACOMPANHAMENTO' && pode('CMP_DESENV_FORNECEDOR', 'avaliar') && <button onClick={() => setPlano({ prazo: hoje(), acoes: [{ acao: '', responsavel: '', prazo: hoje() }] })}>Abrir plano de melhoria</button>}
          {d.estado !== 'BLOQUEADO' && pode('CMP_DESENV_FORNECEDOR', 'bloquear') && <button className="perigo" disabled={!d.falhas.recorrente} title={d.falhas.recorrente ? '' : 'Exige falha grave recorrente documentada'}
            onClick={() => pedir({ titulo: 'Bloquear fornecedor', rotulo: 'Justificativa', minimo: 20, fn: t => exec(() => api(base('/bloquear'), { body: { motivo: t, versao: v } }), 'Fornecedor bloqueado.') })}>Bloquear</button>}
          {pode('CMP_DESENV_FORNECEDOR', 'avaliar') && <select value="" onChange={e => e.target.value && pedir({ titulo: 'Requalificar categoria', rotulo: 'Motivo', minimo: 10,
            fn: t => exec(() => api(base('/requalificar'), { body: { categoria_id: Number(e.target.value), motivo: t, versao: v } }), 'Requalificação aberta.') })}>
            <option value="">Requalificar categoria…</option>{categorias.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>}
        </div>
        {d.convite_expira && d.estado === 'CADASTRO_SOLICITADO' && <p className="muted">Convite válido até {new Date(d.convite_expira).toLocaleString('pt-BR')}. Documentos exigidos: {d.documentos_exigidos.join(', ') || 'nenhum específico'}.</p>}
        <h3>Documentos</h3>
        <table><thead><tr><th>Tipo</th><th>Emissão</th><th>Validade</th><th>Origem</th><th>SHA-256</th><th>Situação</th><th></th></tr></thead>
          <tbody>{d.documentos.map((x: any) => <tr key={x.id}><td>{x.tipo}</td><td>{dataBR(x.emissao)}</td><td>{x.validade ? dataBR(x.validade) : '—'}</td><td>{rotuloCodigo(x.origem)}</td>
            <td><code title={x.sha256}>{x.sha256.slice(0, 12)}…</code></td><td><Situacao s={x.status} />{x.motivo && <div className="muted">{x.motivo}</div>}</td>
            <td>{x.status === 'PENDENTE' && pode('CMP_DESENV_FORNECEDOR', 'revisar') && <>
              <button onClick={() => exec(() => api(base(`/documentos/${x.id}/revisar`), { body: { valido: true } }), 'Documento válido.')}>Válido</button>
              <button onClick={() => pedir({ titulo: 'Rejeitar documento', rotulo: 'Motivo', minimo: 10, fn: t => exec(() => api(base(`/documentos/${x.id}/revisar`), { body: { valido: false, motivo: t } }), 'Rejeitado.') })}>Rejeitar</button></>}</td></tr>)}</tbody></table>
        <h3>Qualificação por categoria</h3>
        <table><thead><tr><th>Categoria</th><th>Situação</th><th>Pontuação</th><th>Validade</th><th>Aprovações</th><th></th></tr></thead>
          <tbody>{d.qualificacoes.map((q: any) => <tr key={q.id}><td>{q.categoria}</td><td><Situacao s={q.status} /></td><td>{q.pontuacao ?? '—'}</td><td>{q.validade ? dataBR(q.validade) : '—'}</td>
            <td>{q.aprovado_compras && `Compras: ${q.aprovado_compras}`}{q.aprovado_qualidade && ` · Qualidade: ${q.aprovado_qualidade}`}</td>
            <td className="acoes">
              {q.status === 'EM_AVALIACAO' && pode('CMP_DESENV_FORNECEDOR', 'avaliar') && <button onClick={() => setAval({ q, criterios: q.criterios.length ? q.criterios : [{ criterio: '', peso: 100, nota: 0, evidencia: '' }], visitas: q.visitas ?? [] })}>Avaliar</button>}
              {q.status === 'EM_AVALIACAO' && pode('CMP_DESENV_FORNECEDOR', 'aprovar') && <button className="primario" onClick={() => pedir({ titulo: 'Aprovar (Compras)', rotulo: 'Parecer', minimo: 10,
                fn: t => exec(() => api(base(`/qualificacoes/${q.id}/aprovar`), { body: { papel: 'COMPRAS', parecer: t, versao: v } }), 'Aprovado por Compras.') })}>Aprovar (Compras)</button>}
              {q.status === 'AGUARDANDO_QUALIDADE' && pode('QUA_HOMOLOGACAO', 'avaliar') && <button className="primario" onClick={() => pedir({ titulo: 'Aprovar (Qualidade)', rotulo: 'Parecer da Qualidade', minimo: 10,
                fn: t => exec(() => api(base(`/qualificacoes/${q.id}/aprovar`), { body: { papel: 'QUALIDADE', parecer: t, versao: v } }), 'Aprovado pela Qualidade.') })}>Aprovar (Qualidade)</button>}
              {['EM_AVALIACAO', 'AGUARDANDO_QUALIDADE'].includes(q.status) && pode('CMP_DESENV_FORNECEDOR', 'aprovar') && <button className="perigo" onClick={() => pedir({ titulo: 'Reprovar', rotulo: 'Parecer', minimo: 10,
                fn: t => exec(() => api(base(`/qualificacoes/${q.id}/reprovar`), { body: { parecer: t, versao: v } }), 'Reprovada.') })}>Reprovar</button>}
            </td></tr>)}</tbody></table>
        <h3>Scorecards</h3>
        <table><thead><tr><th>Período</th><th>Regra</th><th>Nota</th><th>Métricas</th><th>Situação</th><th></th></tr></thead>
          <tbody>{d.scorecards.map((s: any) => <tr key={s.id}><td>{dataBR(s.periodo_inicio)} a {dataBR(s.periodo_fim)}</td><td>v{s.regra}</td><td>{s.nota ?? 'sem base'}</td>
            <td>{s.metricas.map((m: any) => `${m.indicador}: ${m.resultado ?? 'não avaliado'} (base ${m.base})`).join(' · ')}{s.contestacao && <div className="muted">Contestação: {s.contestacao}{s.resposta && ` — resposta: ${s.resposta}`}</div>}</td>
            <td><Situacao s={s.estado} /></td>
            <td className="acoes">
              {s.estado === 'CALCULADO' && <button onClick={() => pedir({ titulo: 'Contestar scorecard', rotulo: 'Motivo', minimo: 15, fn: t => exec(() => api(base(`/scorecards/${s.id}/contestar`), { body: { motivo: t, versao: s.versao } }), 'Contestado.') })}>Contestar</button>}
              {s.estado === 'CONTESTADO' && pode('CMP_DESENV_FORNECEDOR', 'scorecard') && <>
                <button onClick={() => pedir({ titulo: 'Responder e manter', rotulo: 'Resposta', minimo: 15, fn: t => exec(() => api(base(`/scorecards/${s.id}/responder`), { body: { resposta: t, recalcular: false, versao: s.versao } }), 'Respondido.') })}>Manter</button>
                <button onClick={() => pedir({ titulo: 'Responder e recalcular', rotulo: 'Resposta', minimo: 15, fn: t => exec(() => api(base(`/scorecards/${s.id}/responder`), { body: { resposta: t, recalcular: true, versao: s.versao } }), 'Recalculado.') })}>Recalcular</button></>}
              {s.estado === 'CALCULADO' && pode('CMP_DESENV_FORNECEDOR', 'scorecard') && <button className="primario" onClick={() => exec(() => api(base(`/scorecards/${s.id}/publicar`), { body: { versao: s.versao } }), 'Scorecard publicado.')}>Publicar</button>}
            </td></tr>)}</tbody></table>
        {d.planos.length > 0 && <><h3>Planos de melhoria</h3>
          <table><thead><tr><th>Prazo</th><th>Ações</th><th>Situação</th><th>Parecer</th><th></th></tr></thead>
            <tbody>{d.planos.map((p: any) => <tr key={p.id}><td>{dataBR(p.prazo)}</td><td>{p.acoes.map((a: any) => `${a.acao} (${a.responsavel}, ${dataBR(a.prazo)})`).join(' · ')}</td><td><Situacao s={p.estado} /></td><td>{p.parecer ?? ''}</td>
              <td>{p.estado === 'ABERTO' && <button onClick={() => pedir({ titulo: 'Concluir plano', rotulo: 'Evidências', minimo: 15, fn: t => exec(() => api(base(`/planos/${p.id}/concluir`), { body: { evidencia: t } }), 'Plano concluído.') })}>Concluir</button>}
                {p.estado === 'CONCLUIDO' && pode('CMP_DESENV_FORNECEDOR', 'aprovar') && <>
                  <button onClick={() => pedir({ titulo: 'Validar como eficaz', rotulo: 'Parecer', minimo: 10, fn: t => exec(() => api(base(`/planos/${p.id}/validar`), { body: { eficaz: true, parecer: t } }), 'Plano validado.') })}>Eficaz</button>
                  <button onClick={() => pedir({ titulo: 'Plano ineficaz', rotulo: 'Parecer', minimo: 10, fn: t => exec(() => api(base(`/planos/${p.id}/validar`), { body: { eficaz: false, parecer: t } }), 'Plano ineficaz.') })}>Ineficaz</button></>}</td></tr>)}</tbody></table></>}
        {d.estado === 'BLOQUEADO' && <Excecoes cicloId={d.id} pedir={pedir} exec={exec} />}
        <h3>Histórico</h3>
        <ul>{[...d.historico].reverse().slice(0, 30).map((h: any, k: number) => <li key={k}>{new Date(h.em).toLocaleString('pt-BR')} — {rotuloCodigo(h.acao)} ({rotuloCodigo(h.estado)}) {h.detalhe}</li>)}</ul>
      </>}

      {conv && <Modal titulo="Convidar fornecedor" onFechar={() => setConv(null)}>
        <label>Fornecedor<select value={conv.fornecedor_id} onChange={e => setConv({ ...conv, fornecedor_id: Number(e.target.value) })}>{fornecedores.map(f => <option key={f.id} value={f.id}>{f.nome}</option>)}</select></label>
        <label>Risco<select value={conv.risco} onChange={e => setConv({ ...conv, risco: e.target.value })}><option value="BAIXO">Baixo</option><option value="MEDIO">Médio</option><option value="ALTO">Alto (exige Qualidade e visita)</option></select></label>
        <label>Validade do convite (dias)<input type="number" value={conv.validade_dias} onChange={e => setConv({ ...conv, validade_dias: Number(e.target.value) })} /></label>
        <div className="lista-check">{categorias.map(c => <label key={c.id} className="check"><input type="checkbox" checked={conv.categorias.includes(c.id)}
          onChange={e => setConv({ ...conv, categorias: e.target.checked ? [...conv.categorias, c.id] : conv.categorias.filter((x: number) => x !== c.id) })} />{c.nome}{c.documentos_exigidos && ` (exige ${c.documentos_exigidos})`}</label>)}</div>
        <div className="botoes"><button className="primario" onClick={async () => {
          const r: any = await exec(() => api(`${C}/fornecedores-ciclo/convites`, { body: conv }), 'Convite criado.')
          if (r) { setConv(null); setToken(r.token_convite); setSel(r.id) }
        }}>Convidar</button></div>
      </Modal>}
      {token && <Modal titulo="Código do convite" onFechar={() => setToken(null)} estreito>
        <p>Envie este código ao fornecedor pelo canal oficial. Ele só serve para enviar os documentos deste cadastro, até a expiração, e não será exibido de novo.</p>
        <p><code style={{ wordBreak: 'break-all' }}>{token}</code></p>
      </Modal>}
      {doc && <Modal titulo="Anexar documento" onFechar={() => setDoc(null)} estreito>
        <label>Tipo<input value={doc.tipo} onChange={e => setDoc({ ...doc, tipo: e.target.value })} /></label>
        <label>Emissão<input type="date" value={doc.emissao} onChange={e => setDoc({ ...doc, emissao: e.target.value })} /></label>
        <label>Validade<input type="date" value={doc.validade} onChange={e => setDoc({ ...doc, validade: e.target.value })} /></label>
        <input type="file" onChange={e => setDoc({ ...doc, arquivo: e.target.files?.[0] ?? null })} />
        <div className="botoes"><button className="primario" disabled={!doc.arquivo} onClick={async () => {
          const form = new FormData(); form.append('tipo', doc.tipo); form.append('emissao', doc.emissao); if (doc.validade) form.append('validade', doc.validade); form.append('arquivo', doc.arquivo)
          if (await exec(() => api(base('/documentos'), { form }), 'Documento anexado.')) setDoc(null)
        }}>Anexar</button></div>
      </Modal>}
      {aval && <Modal titulo={`Avaliar — ${aval.q.categoria}`} onFechar={() => setAval(null)} largo>
        <table><thead><tr><th>Critério</th><th>Peso</th><th>Nota (0–100)</th><th>Evidência</th><th></th></tr></thead>
          <tbody>{aval.criterios.map((c: any, k: number) => <tr key={k}>
            {(['criterio', 'peso', 'nota', 'evidencia'] as const).map(f => <td key={f}><input type={f === 'peso' || f === 'nota' ? 'number' : 'text'} value={c[f]}
              onChange={e => setAval({ ...aval, criterios: aval.criterios.map((x: any, j: number) => j === k ? { ...x, [f]: f === 'peso' || f === 'nota' ? Number(e.target.value) : e.target.value } : x) })} /></td>)}
            <td><button className="perigo" onClick={() => setAval({ ...aval, criterios: aval.criterios.filter((_: any, j: number) => j !== k) })}>×</button></td></tr>)}</tbody></table>
        <p className="muted">Soma dos pesos: {aval.criterios.reduce((s: number, c: any) => s + (c.peso || 0), 0)} (deve ser 100). Risco alto exige visita.</p>
        <h4>Visitas</h4>
        {aval.visitas.map((x: any, k: number) => <div key={k} className="filtros"><input type="date" value={x.data} onChange={e => setAval({ ...aval, visitas: aval.visitas.map((y: any, j: number) => j === k ? { ...y, data: e.target.value } : y) })} />
          <input placeholder="Resultado" value={x.resultado} onChange={e => setAval({ ...aval, visitas: aval.visitas.map((y: any, j: number) => j === k ? { ...y, resultado: e.target.value } : y) })} />
          <input placeholder="Ações" value={x.acoes ?? ''} onChange={e => setAval({ ...aval, visitas: aval.visitas.map((y: any, j: number) => j === k ? { ...y, acoes: e.target.value } : y) })} /></div>)}
        <div className="botoes"><button onClick={() => setAval({ ...aval, criterios: [...aval.criterios, { criterio: '', peso: 0, nota: 0, evidencia: '' }] })}>+ Critério</button>
          <button onClick={() => setAval({ ...aval, visitas: [...aval.visitas, { data: hoje(), resultado: '', acoes: '' }] })}>+ Visita</button>
          <button className="primario" onClick={async () => { if (await exec(() => api(base(`/qualificacoes/${aval.q.id}/avaliar`), { body: { criterios: aval.criterios, visitas: aval.visitas, versao: v } }), 'Avaliação registrada.')) setAval(null) }}>Salvar</button></div>
      </Modal>}
      {periodo && <Modal titulo="Calcular scorecard" onFechar={() => setPeriodo(null)} estreito>
        <label>Início<input type="date" value={periodo.inicio} onChange={e => setPeriodo({ ...periodo, inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={periodo.fim} onChange={e => setPeriodo({ ...periodo, fim: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(base('/scorecards'), { body: periodo }), 'Scorecard calculado.')) setPeriodo(null) }}>Calcular</button></div>
      </Modal>}
      {plano && <Modal titulo="Plano de melhoria" onFechar={() => setPlano(null)} largo>
        <label>Prazo do plano<input type="date" value={plano.prazo} onChange={e => setPlano({ ...plano, prazo: e.target.value })} /></label>
        {plano.acoes.map((a: any, k: number) => <div key={k} className="filtros">
          <input placeholder="Ação" value={a.acao} onChange={e => setPlano({ ...plano, acoes: plano.acoes.map((x: any, j: number) => j === k ? { ...x, acao: e.target.value } : x) })} />
          <input placeholder="Responsável" value={a.responsavel} onChange={e => setPlano({ ...plano, acoes: plano.acoes.map((x: any, j: number) => j === k ? { ...x, responsavel: e.target.value } : x) })} />
          <input type="date" value={a.prazo} onChange={e => setPlano({ ...plano, acoes: plano.acoes.map((x: any, j: number) => j === k ? { ...x, prazo: e.target.value } : x) })} /></div>)}
        <div className="botoes"><button onClick={() => setPlano({ ...plano, acoes: [...plano.acoes, { acao: '', responsavel: '', prazo: hoje() }] })}>+ Ação</button>
          <button className="primario" onClick={async () => {
            const ultimo = d?.scorecards.find((s: any) => s.estado === 'PUBLICADO')
            if (await exec(() => api(base('/planos'), { body: { ...plano, scorecard_id: ultimo?.id ?? null } }), 'Plano aberto.')) setPlano(null)
          }}>Abrir</button></div>
      </Modal>}
    </>
  )
}

function Excecoes({ cicloId, pedir, exec }: { cicloId: number; pedir: (x: any) => void; exec: (fn: () => Promise<unknown>, msg?: string) => Promise<unknown> }) {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [nova, setNova] = useState<any | null>(null)
  const carregar = useCallback(() => { api<any[]>(`${C}/fornecedores-ciclo/${cicloId}/excecoes`).then(setLista).catch(() => setLista([])) }, [cicloId])
  useEffect(() => { carregar() }, [carregar])
  return <>
    <h3>Exceções para comprar de fornecedor bloqueado {pode('CMP_DESENV_FORNECEDOR', 'avaliar') && <button onClick={() => setNova({ motivo: '', validade: hoje(), usos: 1 })}>Pedir exceção</button>}</h3>
    <p className="muted">Sem exceção aprovada (por outra pessoa, com validade e limite de usos), o fornecedor bloqueado não passa em RFQ, OC, contrato ou nota.</p>
    <table><thead><tr><th>Motivo</th><th>Solicitante</th><th>Aprovador</th><th>Validade</th><th>Usos</th><th>Situação</th><th></th></tr></thead>
      <tbody>{lista.map(x => <tr key={x.id}><td>{x.motivo}</td><td>{x.solicitante}</td><td>{x.aprovado_por ?? '—'}</td><td>{dataBR(x.validade)}</td><td>{x.usos}/{x.usos_maximos}</td>
        <td><Situacao s={x.status} /></td>
        <td>{x.status === 'SOLICITADA' && pode('CMP_DESENV_FORNECEDOR', 'bloquear') && <>
          <button onClick={async () => { await exec(() => api(`${C}/fornecedores-ciclo/${cicloId}/excecoes/${x.id}/decidir`, { body: { aprovar: true } }), 'Exceção aprovada.'); carregar() }}>Aprovar</button>
          <button className="perigo" onClick={async () => { await exec(() => api(`${C}/fornecedores-ciclo/${cicloId}/excecoes/${x.id}/decidir`, { body: { aprovar: false } }), 'Exceção recusada.'); carregar() }}>Recusar</button></>}</td></tr>)}</tbody></table>
    {nova && <Modal titulo="Pedir exceção" onFechar={() => setNova(null)} estreito>
      <label>Motivo (20+ caracteres)<textarea rows={3} value={nova.motivo} onChange={e => setNova({ ...nova, motivo: e.target.value })} /></label>
      <label>Validade (até 90 dias)<input type="date" value={nova.validade} onChange={e => setNova({ ...nova, validade: e.target.value })} /></label>
      <label>Usos (1 a 10)<input type="number" min={1} max={10} value={nova.usos} onChange={e => setNova({ ...nova, usos: Number(e.target.value) })} /></label>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${C}/fornecedores-ciclo/${cicloId}/excecoes`, { body: nova }), 'Exceção pedida.')) { setNova(null); carregar() } }}>Pedir</button></div>
    </Modal>}
  </>
}
