import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje } from '../api'
import Modal from '../components/Modal'
import { confirmar, pedirTexto } from '../components/Dialogo'

async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
function useDado<T = any>(caminho: string | null) {
  const [dado, setDado] = useState<T | null>(null)
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => { if (caminho) api<T>(caminho).then(d => { setErro(''); setDado(d) }).catch(e => setErro(e.message)) }, [caminho])
  useEffect(recarregar, [recarregar])
  return { dado, recarregar, erro }
}
const quando = (v?: string | null) => v ? new Date(v).toLocaleString('pt-BR') : '—'
const FREQ: Record<string, string> = { MANUAL: 'Manual', HORARIA: 'A cada hora', DIARIA: 'Diária', SEMANAL: 'Semanal' }
const DIAS = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
const jsonOuNulo = (t: string) => { if (!t.trim()) return null; try { return JSON.parse(t) } catch { throw new Error('Mapeamento/cabeçalhos/padrões devem ser JSON') } }

// ---- conectores -----------------------------------------------------------------------------------

export function Conectores() {
  const lista = useDado<any[]>('/importacao/conectores')
  const entidades = useDado<any[]>('/importacao/entidades').dado ?? []
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const [edit, setEdit] = useState<any | null>(null)
  const [amostra, setAmostra] = useState<any | null>(null)
  const [execucoes, setExecucoes] = useState<{ c: any; lista: any[] } | null>(null)
  const novo = () => setEdit({ nome: '', tipo: 'BANCO', entidade: entidades[0]?.entidade ?? '', modo: 'OPERACIONAL', endereco: '', consulta: '', cabecalhos: '', campo_proxima_pagina: '',
    mapeamento: '', padroes: '', limite_linhas: 5000, executar_automatico: false, atualizar_existentes: false, frequencia: 'MANUAL', hora: 2, dia_semana: 0, ativo: true })
  const salvar = () => tentar(() => {
    const body = { ...edit, endereco: edit.endereco || null, consulta: edit.consulta || null, campo_proxima_pagina: edit.campo_proxima_pagina || null,
      cabecalhos: edit.cabecalhos ? jsonOuNulo(edit.cabecalhos) : null, mapeamento: jsonOuNulo(edit.mapeamento || ''), padroes: jsonOuNulo(edit.padroes || ''),
      limite_linhas: Number(edit.limite_linhas), hora: Number(edit.hora), dia_semana: Number(edit.dia_semana) }
    return edit.id ? api(`/importacao/conectores/${edit.id}`, { method: 'PUT', body }) : api('/importacao/conectores', { body })
  }, setErro, () => { setEdit(null); lista.recarregar() })
  return (
    <>
      <div className="topo"><h1>Conectores de importação</h1><button className="primario" onClick={novo}>Novo conector</button></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">Traz as linhas direto do sistema antigo, sem arquivo: <b>banco legado</b> (só consulta SELECT, em transação somente leitura e com limite de linhas)
        ou <b>API</b> (GET com cabeçalhos guardados cifrados, a lista no caminho do JSON e paginação pela URL da próxima página). A carga gerada passa pela mesma validação,
        aprovação e reversão das cargas por arquivo. Com agendamento, a rotina roda sozinha; com "executar automático", a carga sem pendência já entra.</p>
      <div className="tabela"><table><thead><tr><th>Conector</th><th>Tipo</th><th>Entidade</th><th>Agendamento</th><th>Próxima</th><th>Automático</th><th></th></tr></thead>
        <tbody>{(lista.dado ?? []).map(c => <tr key={c.id} className={c.ativo ? '' : 'muted'}><td>{c.nome}</td><td>{c.tipo}</td><td>{c.entidade} ({c.modo})</td>
          <td>{FREQ[c.frequencia]}{c.frequencia === 'DIARIA' && ` às ${c.hora}h`}{c.frequencia === 'SEMANAL' && ` (${DIAS[c.dia_semana]} às ${c.hora}h)`}</td>
          <td>{quando(c.proxima_execucao)}</td><td>{c.executar_automatico ? 'sim' : 'não'}</td>
          <td><button className="pequeno" onClick={() => tentar(async () => setAmostra({ c, ...(await api(`/importacao/conectores/${c.id}/testar`, { method: 'POST' })) }), setErro)}>Testar</button>
            <button className="pequeno" onClick={() => tentar(async () => { const r: any = await api(`/importacao/conectores/${c.id}/executar`, { method: 'POST' }); setMsg(`${c.nome}: ${r.mensagem}`) }, setErro, lista.recarregar)}>Executar</button>
            <button className="pequeno" onClick={() => tentar(async () => setExecucoes({ c, lista: await api(`/importacao/conectores/${c.id}/execucoes`) }), setErro)}>Histórico</button>
            <button className="pequeno" onClick={() => setEdit({ ...c, endereco: '', cabecalhos: '', consulta: c.consulta ?? '', campo_proxima_pagina: c.campo_proxima_pagina ?? '',
              mapeamento: c.mapeamento ? JSON.stringify(c.mapeamento) : '', padroes: c.padroes ? JSON.stringify(c.padroes) : '' })}>Editar</button>
            <button className="pequeno perigo" onClick={async () => (await confirmar('Excluir o conector? (com histórico, só desativa)')) && tentar(() => api(`/importacao/conectores/${c.id}`, { method: 'DELETE' }), setErro, lista.recarregar)}>Excluir</button></td></tr>)}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nenhum conector.</div>}</div>
      {edit && <Modal titulo={edit.id ? `Conector ${edit.nome}` : 'Novo conector'} onFechar={() => setEdit(null)} largo><div className="form">
        <label className="span2">Nome<input value={edit.nome} onChange={e => setEdit({ ...edit, nome: e.target.value })} /></label>
        <label>Tipo<select value={edit.tipo} onChange={e => setEdit({ ...edit, tipo: e.target.value })}><option value="BANCO">Banco legado</option><option value="API">API</option></select></label>
        <label>Entidade<select value={edit.entidade} onChange={e => setEdit({ ...edit, entidade: e.target.value })}>{entidades.map(x => <option key={x.entidade} value={x.entidade}>{x.nome}</option>)}</select></label>
        <label>Modo<select value={edit.modo} onChange={e => setEdit({ ...edit, modo: e.target.value })}>{(entidades.find(x => x.entidade === edit.entidade)?.modos ?? ['OPERACIONAL']).map((m: string) => <option key={m}>{m}</option>)}</select></label>
        <label className="span3">{edit.tipo === 'BANCO' ? 'DSN (ex.: postgresql+psycopg://usuario:senha@host/banco)' : 'URL da API'}{edit.id && ' — vazio mantém o guardado'}
          <input type="password" value={edit.endereco} onChange={e => setEdit({ ...edit, endereco: e.target.value })} /></label>
        <label className="span4">{edit.tipo === 'BANCO' ? 'Consulta (SELECT)' : 'Caminho da lista no JSON (ex.: dados.itens)'}
          {edit.tipo === 'BANCO' ? <textarea rows={4} value={edit.consulta} onChange={e => setEdit({ ...edit, consulta: e.target.value })} />
            : <input value={edit.consulta} onChange={e => setEdit({ ...edit, consulta: e.target.value })} />}</label>
        {edit.tipo === 'API' && <>
          <label className="span2">Cabeçalhos (JSON){edit.id && edit.cabecalhos_cadastrados && ' — vazio mantém'}<input type="password" value={edit.cabecalhos} placeholder='{"Authorization": "Bearer ..."}' onChange={e => setEdit({ ...edit, cabecalhos: e.target.value })} /></label>
          <label className="span2">Caminho da próxima página<input value={edit.campo_proxima_pagina} placeholder="ex.: links.next" onChange={e => setEdit({ ...edit, campo_proxima_pagina: e.target.value })} /></label></>}
        <label className="span2">Mapeamento coluna → campo (JSON)<input value={edit.mapeamento} placeholder='{"cod": "codigo"}' onChange={e => setEdit({ ...edit, mapeamento: e.target.value })} /></label>
        <label className="span2">Valores padrão (JSON)<input value={edit.padroes} onChange={e => setEdit({ ...edit, padroes: e.target.value })} /></label>
        <label>Limite de linhas<input type="number" value={edit.limite_linhas} onChange={e => setEdit({ ...edit, limite_linhas: e.target.value })} /></label>
        <label>Agendamento<select value={edit.frequencia} onChange={e => setEdit({ ...edit, frequencia: e.target.value })}>{Object.entries(FREQ).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        {['DIARIA', 'SEMANAL'].includes(edit.frequencia) && <label>Hora<input type="number" min={0} max={23} value={edit.hora} onChange={e => setEdit({ ...edit, hora: e.target.value })} /></label>}
        {edit.frequencia === 'SEMANAL' && <label>Dia<select value={edit.dia_semana} onChange={e => setEdit({ ...edit, dia_semana: e.target.value })}>{DIAS.map((d, i) => <option key={i} value={i}>{d}</option>)}</select></label>}
        <label className="check"><input type="checkbox" checked={edit.executar_automatico} onChange={e => setEdit({ ...edit, executar_automatico: e.target.checked })} /> Executar automático</label>
        <label className="check"><input type="checkbox" checked={edit.atualizar_existentes} onChange={e => setEdit({ ...edit, atualizar_existentes: e.target.checked })} /> Atualizar existentes</label>
        <label className="check"><input type="checkbox" checked={edit.ativo} onChange={e => setEdit({ ...edit, ativo: e.target.checked })} /> Ativo</label>
        <div className="botoes span4"><button className="primario" onClick={salvar}>Salvar</button></div></div></Modal>}
      {amostra && <Modal titulo={`Teste: ${amostra.c.nome}`} onFechar={() => setAmostra(null)} largo>
        <p>{amostra.linhas} linha(s) · colunas: {amostra.colunas.join(', ')}</p>
        <div className="tabela"><table><thead><tr>{amostra.colunas.map((c: string) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>{amostra.amostra.map((l: any, i: number) => <tr key={i}>{amostra.colunas.map((c: string) => <td key={c}>{String(l[c] ?? '')}</td>)}</tr>)}</tbody></table></div></Modal>}
      {execucoes && <Modal titulo={`Execuções: ${execucoes.c.nome}`} onFechar={() => setExecucoes(null)} largo>
        <table><thead><tr><th>Início</th><th>Origem</th><th className="num">Linhas</th><th>Carga</th><th>Resultado</th></tr></thead>
          <tbody>{execucoes.lista.map(e => <tr key={e.id}><td>{quando(e.inicio)}</td><td>{e.origem}</td><td className="num">{e.linhas}</td><td>{e.job_id ?? '—'}</td>
            <td><span className={`status ${e.sucesso ? 'FATURADO' : 'CANCELADO'}`}>{e.sucesso ? 'OK' : 'ERRO'}</span> {e.mensagem}</td></tr>)}</tbody></table></Modal>}
    </>
  )
}

// ---- pendências e de-para -------------------------------------------------------------------------

export function PendenciasImportacao() {
  const [entidade, setEntidade] = useState('')
  const pend = useDado<any[]>(`/importacao/pendencias${entidade ? `?entidade=${entidade}` : ''}`)
  const depara = useDado<any[]>(`/importacao/de-para${entidade ? `?entidade=${entidade}` : ''}`)
  const entidades = useDado<any[]>('/importacao/entidades').dado ?? []
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const [novo, setNovo] = useState<any | null>(null)
  const [linha, setLinha] = useState<any | null>(null)
  const recarregar = () => { pend.recarregar(); depara.recarregar() }
  return (
    <>
      <div className="topo"><h1>Pendências de importação</h1>
        <select value={entidade} onChange={e => setEntidade(e.target.value)}><option value="">Todas as entidades</option>{entidades.map(x => <option key={x.entidade} value={x.entidade}>{x.nome}</option>)}</select></div>
      {(erro || pend.erro) && <div className="erro">{erro || pend.erro}</div>}{msg && <div className="aviso">{msg}</div>}
      <p className="muted">Linhas com erro nas cargas abertas, agrupadas pela causa. Um <b>de-para</b> troca o valor da origem pelo do ERP em todas as cargas da entidade
        (e nas próximas) e revalida as abertas; para um erro pontual, corrija a linha.</p>
      {(pend.dado ?? []).map((g, i) => <div key={i} className="card">
        <div className="topo"><h3>{g.entidade} · {g.causa} <span className="muted">({g.ocorrencias})</span></h3>
          <button onClick={() => setNovo({ entidade: g.entidade, campo: g.campo_sugerido ?? '', valor_origem: g.valor_sugerido ?? '', valor_destino: '' })}>Criar de-para</button></div>
        <table><thead><tr><th>Carga</th><th>Linha</th><th>Dados</th><th>Erro</th><th /></tr></thead>
          <tbody>{g.linhas.map((l: any) => <tr key={l.linha_id}><td>{l.job_id}</td><td>{l.numero}</td>
            <td className="muted">{Object.entries(l.dados).filter(([k]) => !k.startsWith('_')).map(([k, v]) => `${k}=${v ?? ''}`).join(' · ').slice(0, 200)}</td><td>{l.erros}</td>
            <td><button className="pequeno" onClick={() => setLinha({ ...l, edit: Object.fromEntries(Object.entries(l.dados).filter(([k]) => !k.startsWith('_')).map(([k, v]) => [k, v ?? ''])) })}>Corrigir</button></td></tr>)}</tbody></table>
      </div>)}
      {pend.dado?.length === 0 && <div className="vazio">Nenhuma pendência.</div>}
      <h2>De-para cadastrados</h2>
      <div className="tabela"><table><thead><tr><th>Entidade</th><th>Campo</th><th>Origem</th><th>ERP</th><th /></tr></thead>
        <tbody>{(depara.dado ?? []).map(d => <tr key={d.id}><td>{d.entidade}</td><td>{d.campo}</td><td>{d.valor_origem}</td><td>{d.valor_destino}</td>
          <td><button className="pequeno perigo" onClick={() => tentar(() => api(`/importacao/de-para/${d.id}`, { method: 'DELETE' }), setErro, recarregar)}>Excluir</button></td></tr>)}</tbody></table></div>
      {novo && <Modal titulo="Novo de-para" onFechar={() => setNovo(null)} estreito><div className="form">
        <label>Entidade<select value={novo.entidade} onChange={e => setNovo({ ...novo, entidade: e.target.value })}><option value="*">Todas</option>{entidades.map(x => <option key={x.entidade} value={x.entidade}>{x.nome}</option>)}</select></label>
        <label>Campo<input value={novo.campo} onChange={e => setNovo({ ...novo, campo: e.target.value })} /></label>
        <label>Valor na origem<input value={novo.valor_origem} onChange={e => setNovo({ ...novo, valor_origem: e.target.value })} /></label>
        <label>Valor no ERP<input value={novo.valor_destino} onChange={e => setNovo({ ...novo, valor_destino: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(async () => { const r: any = await api('/importacao/de-para', { body: novo }); setMsg(`De-para gravado; ${r.cargas_revalidadas} carga(s) revalidada(s)`) }, setErro, () => { setNovo(null); recarregar() })}>Salvar e revalidar</button></div></div></Modal>}
      {linha && <Modal titulo={`Carga ${linha.job_id}, linha ${linha.numero}`} onFechar={() => setLinha(null)}><div className="form">
        <p className="span4 erro">{linha.erros}</p>
        {Object.entries(linha.edit).map(([k, v]) => <label key={k}>{k}<input value={String(v)} onChange={e => setLinha({ ...linha, edit: { ...linha.edit, [k]: e.target.value } })} /></label>)}
        <div className="botoes span4"><button className="primario" onClick={() => tentar(async () => { const r: any = await api(`/importacao/linhas/${linha.linha_id}`, { method: 'PUT', body: { dados: linha.edit } })
          setMsg(r.estado === 'VALIDA' ? 'Linha corrigida e válida' : `Ainda com erro: ${r.erros}`) }, setErro, () => { setLinha(null); recarregar() })}>Salvar e revalidar</button></div></div></Modal>}
    </>
  )
}

// ---- aprovações ------------------------------------------------------------------------------------

export function AprovacoesCarga() {
  const pend = useDado<any[]>('/importacao/aprovacoes?estado=PENDENTE')
  const regras = useDado<any[]>('/importacao/regras-aprovacao')
  const entidades = useDado<any[]>('/importacao/entidades').dado ?? []
  const [erro, setErro] = useState('')
  const [nova, setNova] = useState<any | null>(null)
  const decidir = async (ap: any, aprovar: boolean) => {
    const comentario = aprovar ? (await pedirTexto('Comentário (opcional):')) ?? '' : await pedirTexto('Motivo da rejeição:')
    if (!aprovar && !comentario) return
    tentar(() => api(`/importacao/jobs/${ap.job_id}/aprovacao/decidir`, { body: { aprovar, comentario: comentario || null } }), setErro, pend.recarregar)
  }
  return (
    <>
      <div className="topo"><h1>Aprovação de cargas</h1><button onClick={() => setNova({ entidade: '*', valor_minimo: 0, linhas_minimas: 0, ativo: true })}>Nova regra</button></div>
      {(erro || pend.erro) && <div className="erro">{erro || pend.erro}</div>}
      <p className="muted">Carga que cai numa regra (entidade, valor ou quantidade de linhas) só executa depois de aprovada por outra pessoa. Se as linhas mudarem depois da
        aprovação, é preciso aprovar de novo.</p>
      <h2>Aguardando decisão</h2>
      <div className="tabela"><table><thead><tr><th>Carga</th><th>Entidade</th><th>Arquivo</th><th className="num">Linhas</th><th className="num">Valor</th><th>Pedida em</th><th /></tr></thead>
        <tbody>{(pend.dado ?? []).map(a => <tr key={a.id}><td>{a.job_id}</td><td>{a.entidade}</td><td>{a.arquivo}</td><td className="num">{a.linhas}</td><td className="num">{brl(a.valor_total)}</td>
          <td>{quando(a.solicitado_em)}</td><td><button className="pequeno" onClick={() => decidir(a, true)}>Aprovar</button><button className="pequeno perigo" onClick={() => decidir(a, false)}>Rejeitar</button></td></tr>)}</tbody></table>
        {pend.dado?.length === 0 && <div className="vazio">Nada aguardando.</div>}</div>
      <h2>Regras</h2>
      <div className="tabela"><table><thead><tr><th>Entidade</th><th className="num">Valor mínimo</th><th className="num">Linhas mínimas</th><th>Ativa</th><th /></tr></thead>
        <tbody>{(regras.dado ?? []).map(r => <tr key={r.id}><td>{r.entidade === '*' ? 'Todas' : r.entidade}</td><td className="num">{brl(r.valor_minimo)}</td><td className="num">{r.linhas_minimas}</td><td>{r.ativo ? 'sim' : 'não'}</td>
          <td><button className="pequeno" onClick={() => setNova(r)}>Editar</button></td></tr>)}</tbody></table></div>
      {nova && <Modal titulo={nova.id ? 'Editar regra' : 'Nova regra'} onFechar={() => setNova(null)} estreito><div className="form">
        <label>Entidade<select value={nova.entidade} onChange={e => setNova({ ...nova, entidade: e.target.value })}><option value="*">Todas</option>{entidades.map(x => <option key={x.entidade} value={x.entidade}>{x.nome}</option>)}</select></label>
        <label>Valor mínimo<input type="number" value={nova.valor_minimo} onChange={e => setNova({ ...nova, valor_minimo: e.target.value })} /></label>
        <label>Linhas mínimas<input type="number" value={nova.linhas_minimas} onChange={e => setNova({ ...nova, linhas_minimas: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={nova.ativo} onChange={e => setNova({ ...nova, ativo: e.target.checked })} /> Ativa</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => {
          const body = { entidade: nova.entidade, valor_minimo: Number(nova.valor_minimo), linhas_minimas: Number(nova.linhas_minimas), perfil_id: nova.perfil_id ?? null, ativo: nova.ativo }
          return nova.id ? api(`/importacao/regras-aprovacao/${nova.id}`, { method: 'PUT', body }) : api('/importacao/regras-aprovacao', { body })
        }, setErro, () => { setNova(null); regras.recarregar() })}>Salvar</button></div></div></Modal>}
    </>
  )
}

// ---- histórico legado e marcações ------------------------------------------------------------------

export function HistoricoLegado() {
  const [f, setF] = useState({ q: '', entidade: '', referencia: '' })
  const [busca, setBusca] = useState('')
  const lista = useDado<any[]>(`/importacao/historico-legado${busca}`)
  const [aberto, setAberto] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Histórico do sistema legado</h1></div>
      {lista.erro && <div className="erro">{lista.erro}</div>}
      <p className="muted">Registros do sistema antigo trazidos só para consulta (pedidos, notas, ocorrências...): não viram movimento no ERP.</p>
      <div className="filtros">
        <label>Texto<input value={f.q} onChange={e => setF({ ...f, q: e.target.value })} /></label>
        <label>Entidade<input value={f.entidade} onChange={e => setF({ ...f, entidade: e.target.value })} /></label>
        <label>Referência (CPF/CNPJ, código)<input value={f.referencia} onChange={e => setF({ ...f, referencia: e.target.value })} /></label>
        <button onClick={() => setBusca('?' + new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString())}>Buscar</button></div>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Sistema</th><th>Entidade</th><th>Chave</th><th>Descrição</th><th className="num">Valor</th></tr></thead>
        <tbody>{(lista.dado ?? []).map(h => <tr key={h.id} className="clicavel" onClick={() => setAberto(h)}><td>{h.data ? dataBR(h.data) : '—'}</td><td>{h.sistema}</td><td>{h.entidade}</td>
          <td>{h.chave_externa}</td><td>{h.descricao}</td><td className="num">{h.valor != null ? brl(h.valor) : ''}</td></tr>)}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nada encontrado.</div>}</div>
      {aberto && <Modal titulo={`${aberto.sistema} · ${aberto.entidade} ${aberto.chave_externa}`} onFechar={() => setAberto(null)}>
        <p>{aberto.descricao}</p><table><tbody>{Object.entries(aberto.dados).map(([k, v]) => <tr key={k}><th>{k}</th><td>{String(v)}</td></tr>)}</tbody></table></Modal>}
    </>
  )
}

export function MarcacoesPonto() {
  const [p, setP] = useState({ inicio: hoje().slice(0, 8) + '01', fim: hoje() })
  const lista = useDado<any[]>(`/importacao/marcacoes-ponto?inicio=${p.inicio}&fim=${p.fim}`)
  const por = (lista.dado ?? []).reduce((acc: Record<string, any[]>, m) => { const k = `${m.matricula} ${m.funcionario}|${m.data_hora.slice(0, 10)}`; (acc[k] ||= []).push(m); return acc }, {})
  return (
    <>
      <div className="topo"><h1>Marcações de ponto importadas</h1></div>
      {lista.erro && <div className="erro">{lista.erro}</div>}
      <p className="muted">Marcações vindas do AFD do relógio (Portaria 671 ou 1510) ou de planilha, pela Central de importações (entidade Marcações de ponto). A apuração da
        jornada, horas extras e banco de horas é feita pela folha.</p>
      <div className="filtros"><label>De<input type="date" value={p.inicio} onChange={e => setP({ ...p, inicio: e.target.value })} /></label>
        <label>Até<input type="date" value={p.fim} onChange={e => setP({ ...p, fim: e.target.value })} /></label></div>
      <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Dia</th><th>Marcações</th><th>Origem</th></tr></thead>
        <tbody>{Object.entries(por).map(([k, ms]) => { const [func, dia] = k.split('|')
          return <tr key={k}><td>{func}</td><td>{dataBR(dia)}</td><td>{ms.map(m => m.data_hora.slice(11, 16)).join(' · ')}</td><td>{[...new Set(ms.map(m => m.origem))].join(', ')}{ms[0].rep && ` · REP ${ms[0].rep}`}</td></tr> })}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nenhuma marcação no período.</div>}</div>
    </>
  )
}
