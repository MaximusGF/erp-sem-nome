import { useCallback, useEffect, useState } from 'react'
import { api, dataBR } from '../api'
import Modal from '../components/Modal'
import { confirmar } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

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
const mostrar = (v: any) => v === null || v === undefined || v === '' ? '—' : v === true ? 'sim' : v === false ? 'não' : String(v)

// ---- central de parâmetros ------------------------------------------------------------------------

export function CentralParametros() {
  const secoes = useDado<any[]>('/plataforma/parametros')
  const historico = useDado<any[]>('/plataforma/parametros/historico')
  const [erro, setErro] = useState('')
  const [edit, setEdit] = useState<any | null>(null)
  const [filtro, setFiltro] = useState('')
  return (
    <>
      <div className="topo"><h1>Central de parâmetros</h1><input placeholder="Filtrar…" value={filtro} onChange={e => setFiltro(e.target.value)} /></div>
      {(erro || secoes.erro) && <div className="erro">{erro || secoes.erro}</div>}
      <p className="muted">Todos os parâmetros da empresa num lugar. Os de banco se alteram aqui, com motivo e histórico; os de ambiente (fiscal, agendador) vêm da
        configuração do servidor e só aparecem para consulta.</p>
      {(secoes.dado ?? []).map(s => <div key={s.secao} className="card">
        <h3>{s.titulo}</h3>
        <table><tbody>{s.itens.filter((i: any) => !filtro || `${i.chave} ${i.descricao}`.toLowerCase().includes(filtro.toLowerCase())).map((i: any) => (
          <tr key={i.chave} className={i.pendente ? 'alerta' : ''}><td style={{ width: '45%' }}>{i.descricao}<div className="muted">{i.chave}</div></td>
            <td><b>{mostrar(i.valor)}</b>{i.pendente && <span className="muted"> (não configurado)</span>}</td>
            <td className="muted">{i.origem === 'AMBIENTE' ? 'variável de ambiente' : i.origem === 'TELA' ? 'tela própria' : ''}</td>
            <td>{i.editavel && <button className="pequeno" onClick={() => setEdit({ secao: s.secao, ...i, novo: i.tipo === 'conta' ? (i.valor ?? '').split(' - ')[0] : mostrar(i.valor) === '—' ? '' : String(i.valor), motivo: '' })}>Alterar</button>}</td></tr>))}</tbody></table>
      </div>)}
      <h2>Histórico de alterações</h2>
      <div className="tabela"><table><thead><tr><th>Quando</th><th>Seção</th><th>Parâmetro</th><th>De</th><th>Para</th><th>Quem</th><th>Motivo</th></tr></thead>
        <tbody>{(historico.dado ?? []).map(h => <tr key={h.id}><td>{new Date(h.data_hora).toLocaleString('pt-BR')}</td><td>{h.secao}</td><td>{h.chave}</td>
          <td>{mostrar(h.valor_anterior)}</td><td>{mostrar(h.valor_novo)}</td><td>{h.usuario ?? '—'}</td><td>{h.motivo ?? ''}</td></tr>)}</tbody></table></div>
      {edit && <Modal titulo={edit.descricao} onFechar={() => setEdit(null)} estreito><div className="form">
        <label className="span4">{edit.tipo === 'conta' ? 'Código da conta analítica' : edit.tipo === 'bool' ? 'Valor (sim/não)' : 'Novo valor'}
          {edit.tipo === 'bool' ? <select value={edit.novo} onChange={e => setEdit({ ...edit, novo: e.target.value })}><option value="sim">sim</option><option value="não">não</option></select>
            : <input value={edit.novo} onChange={e => setEdit({ ...edit, novo: e.target.value })} />}</label>
        <label className="span4">Motivo<input value={edit.motivo} onChange={e => setEdit({ ...edit, motivo: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => api(`/plataforma/parametros/${edit.secao}/${edit.chave}`, { method: 'PUT', body: { valor: edit.novo, motivo: edit.motivo || null } }),
          setErro, () => { setEdit(null); secoes.recarregar(); historico.recarregar() })}>Salvar</button></div></div></Modal>}
    </>
  )
}

// ---- motor de regras ------------------------------------------------------------------------------

const NOME_EVENTO: Record<string, string> = { TITULO_INCLUIR: 'Inclusão de título', BAIXA_INCLUIR: 'Baixa de título', LANCAMENTO_MANUAL: 'Lançamento contábil manual' }

export function MotorRegras() {
  const meta = useDado<any>('/plataforma/regras/eventos')
  const lista = useDado<any[]>('/plataforma/regras')
  const [erro, setErro] = useState('')
  const [edit, setEdit] = useState<any | null>(null)
  const [execs, setExecs] = useState<{ r: any; lista: any[] } | null>(null)
  const [sim, setSim] = useState<any | null>(null)
  const campos = edit ? meta.dado?.eventos[edit.evento] ?? [] : []
  const setCond = (i: number, k: string, v: string) => setEdit({ ...edit, condicoes: edit.condicoes.map((c: any, j: number) => j === i ? { ...c, [k]: v } : c) })
  return (
    <>
      <div className="topo"><h1>Regras de negócio</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => setSim({ evento: 'TITULO_INCLUIR', contexto: '{"tipo": "PAGAR", "valor": 1000}', resultado: null })}>Simular</button>
          <button className="primario" onClick={() => setEdit({ codigo: '', descricao: '', evento: 'TITULO_INCLUIR', condicoes: [{ campo: 'valor', operador: '>', valor: '' }], combinacao: 'TODAS', acao: 'AVISAR', mensagem: '', prioridade: 0, vigencia_inicio: '', vigencia_fim: '', ativo: true })}>Nova regra</button></div></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
      <p className="muted">Sem programar: quando as condições valem no evento, a regra <b>bloqueia</b> (com a mensagem), <b>avisa</b> ou <b>exige aprovação</b> do título.
        O operador "em_tabela"/"fora_tabela" consulta uma tabela de referência. Avisos e aprovações ficam na trilha da regra; bloqueios, na auditoria da requisição.</p>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Evento</th><th>Condições</th><th>Ação</th><th>Mensagem</th><th>Vigência</th><th /></tr></thead>
        <tbody>{(lista.dado ?? []).map(r => <tr key={r.id} className={r.ativo ? '' : 'muted'}><td>{r.codigo}<div className="muted">{r.descricao}</div></td><td>{NOME_EVENTO[r.evento] ?? r.evento}</td>
          <td>{r.condicoes.map((c: any) => `${c.campo} ${c.operador} ${c.valor ?? ''}`).join(r.combinacao === 'TODAS' ? ' E ' : ' OU ')}</td>
          <td><span className={`status ${r.acao === 'BLOQUEAR' ? 'CANCELADO' : r.acao === 'AVISAR' ? 'ABERTO' : 'APROVADO'}`}>{rotuloCodigo(r.acao)}</span></td><td>{r.mensagem}</td>
          <td>{r.vigencia_inicio ? dataBR(r.vigencia_inicio) : '—'} a {r.vigencia_fim ? dataBR(r.vigencia_fim) : '—'}</td>
          <td><button className="pequeno" onClick={() => setEdit({ ...r, vigencia_inicio: r.vigencia_inicio ?? '', vigencia_fim: r.vigencia_fim ?? '' })}>Editar</button>
            <button className="pequeno" onClick={() => tentar(async () => setExecs({ r, lista: await api(`/plataforma/regras/${r.id}/execucoes`) }), setErro)}>Disparos</button></td></tr>)}</tbody></table>
        {lista.dado?.length === 0 && <div className="vazio">Nenhuma regra.</div>}</div>
      {edit && <Modal titulo={edit.id ? `Regra ${edit.codigo}` : 'Nova regra'} onFechar={() => setEdit(null)} largo><div className="form">
        <label>Código<input value={edit.codigo} onChange={e => setEdit({ ...edit, codigo: e.target.value })} /></label>
        <label className="span3">Descrição<input value={edit.descricao} onChange={e => setEdit({ ...edit, descricao: e.target.value })} /></label>
        <label>Evento<select value={edit.evento} onChange={e => setEdit({ ...edit, evento: e.target.value })}>{Object.keys(meta.dado?.eventos ?? {}).map(k => <option key={k} value={k}>{NOME_EVENTO[k] ?? k}</option>)}</select></label>
        <label>Combinação<select value={edit.combinacao} onChange={e => setEdit({ ...edit, combinacao: e.target.value })}><option value="TODAS">todas as condições</option><option value="QUALQUER">qualquer condição</option></select></label>
        <label>Ação<select value={edit.acao} onChange={e => setEdit({ ...edit, acao: e.target.value })}>{(meta.dado?.acoes ?? []).map((a: string) => <option key={a}>{a}</option>)}</select></label>
        <label>Prioridade<input type="number" value={edit.prioridade} onChange={e => setEdit({ ...edit, prioridade: Number(e.target.value) })} /></label>
        <div className="span4"><b>Condições</b>{edit.condicoes.map((c: any, i: number) => <div key={i} style={{ display: 'flex', gap: 6, marginTop: 4 }}>
          <select value={c.campo} onChange={e => setCond(i, 'campo', e.target.value)}>{campos.map((f: string) => <option key={f}>{f}</option>)}</select>
          <select value={c.operador} onChange={e => setCond(i, 'operador', e.target.value)}>{(meta.dado?.operadores ?? []).map((o: string) => <option key={o}>{o}</option>)}</select>
          <input value={c.valor ?? ''} placeholder="valor (lista: a,b,c; tabela: código)" onChange={e => setCond(i, 'valor', e.target.value)} />
          {edit.condicoes.length > 1 && <button className="pequeno perigo" onClick={() => setEdit({ ...edit, condicoes: edit.condicoes.filter((_: any, j: number) => j !== i) })}>×</button>}</div>)}
          <button className="pequeno" style={{ marginTop: 4 }} onClick={() => setEdit({ ...edit, condicoes: [...edit.condicoes, { campo: campos[0], operador: '=', valor: '' }] })}>+ Condição</button></div>
        <label className="span4">Mensagem<input value={edit.mensagem} onChange={e => setEdit({ ...edit, mensagem: e.target.value })} /></label>
        <label>Vigência de<input type="date" value={edit.vigencia_inicio} onChange={e => setEdit({ ...edit, vigencia_inicio: e.target.value })} /></label>
        <label>até<input type="date" value={edit.vigencia_fim} onChange={e => setEdit({ ...edit, vigencia_fim: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={edit.ativo} onChange={e => setEdit({ ...edit, ativo: e.target.checked })} /> Ativa</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => {
          const body = { ...edit, vigencia_inicio: edit.vigencia_inicio || null, vigencia_fim: edit.vigencia_fim || null }
          return edit.id ? api(`/plataforma/regras/${edit.id}`, { method: 'PUT', body }) : api('/plataforma/regras', { body })
        }, setErro, () => { setEdit(null); lista.recarregar() })}>Salvar</button></div></div></Modal>}
      {execs && <Modal titulo={`Disparos de ${execs.r.codigo}`} onFechar={() => setExecs(null)} largo>
        <table><thead><tr><th>Quando</th><th>Ação</th><th>Contexto</th></tr></thead>
          <tbody>{execs.lista.map(e => <tr key={e.id}><td>{new Date(e.data_hora).toLocaleString('pt-BR')}</td><td>{e.acao}</td>
            <td className="muted">{Object.entries(e.contexto).map(([k, v]) => `${k}=${v ?? ''}`).join(' · ')}</td></tr>)}</tbody></table>
        {execs.lista.length === 0 && <div className="vazio">Ainda não disparou.</div>}</Modal>}
      {sim && <Modal titulo="Simular regras" onFechar={() => setSim(null)}><div className="form">
        <label>Evento<select value={sim.evento} onChange={e => setSim({ ...sim, evento: e.target.value })}>{Object.keys(meta.dado?.eventos ?? {}).map(k => <option key={k} value={k}>{NOME_EVENTO[k] ?? k}</option>)}</select></label>
        <label className="span4">Contexto (JSON)<textarea rows={4} value={sim.contexto} onChange={e => setSim({ ...sim, contexto: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(async () => setSim({ ...sim, resultado: await api('/plataforma/regras/simular', { body: { evento: sim.evento, contexto: JSON.parse(sim.contexto) } }) }), setErro)}>Simular</button></div>
        {sim.resultado && <div className="span4">{sim.resultado.disparadas.length ? sim.resultado.disparadas.map((d: any) => <div key={d.codigo}><b>{d.codigo}</b> {d.acao}: {d.mensagem}</div>) : 'Nenhuma regra dispara.'}</div>}
      </div></Modal>}
    </>
  )
}

// ---- tabelas de referência ------------------------------------------------------------------------

export function TabelasReferencia() {
  const lista = useDado<any[]>('/plataforma/tabelas')
  const [aberta, setAberta] = useState<string | null>(null)
  const tabela = useDado<any>(aberta ? `/plataforma/tabelas/${aberta}?todos=true` : null)
  const [erro, setErro] = useState('')
  const [nova, setNova] = useState<any | null>(null)
  const [item, setItem] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Tabelas de referência</h1><button className="primario" onClick={() => setNova({ codigo: '', descricao: '', colunas: '', fonte: '' })}>Nova tabela</button></div>
      {(erro || lista.erro) && <div className="erro">{erro || lista.erro}</div>}
      <p className="muted">Domínios de códigos (oficiais ou da empresa) com vigência por item. As tabelas oficiais vêm prontas e não se excluem; as regras de negócio
        consultam qualquer tabela com o operador "em_tabela".</p>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th>Fonte</th><th className="num">Itens</th><th /></tr></thead>
        <tbody>{(lista.dado ?? []).map(t => <tr key={t.id} className="clicavel" onClick={() => setAberta(t.codigo)}><td>{t.codigo}{t.sistema && <span className="muted"> · oficial</span>}</td>
          <td>{t.descricao}</td><td>{t.fonte ?? ''}</td><td className="num">{t.total_itens}</td>
          <td>{!t.sistema && <button className="pequeno perigo" onClick={async ev => { ev.stopPropagation(); if (await confirmar('Excluir a tabela?')) tentar(() => api(`/plataforma/tabelas/${t.codigo}`, { method: 'DELETE' }), setErro, lista.recarregar) }}>Excluir</button>}</td></tr>)}</tbody></table></div>
      {aberta && tabela.dado && <Modal titulo={`${tabela.dado.codigo} — ${tabela.dado.descricao}`} onFechar={() => setAberta(null)} largo>
        <div className="botoes"><button onClick={() => setItem({ chave: '', descricao: '', valores: Object.fromEntries(tabela.dado.colunas.map((c: string) => [c, ''])), vigencia_inicio: '2000-01-01', vigencia_fim: '', ativo: true })}>Novo item</button></div>
        <table><thead><tr><th>Chave</th><th>Descrição</th>{tabela.dado.colunas.map((c: string) => <th key={c}>{c}</th>)}<th>Vigência</th><th /></tr></thead>
          <tbody>{tabela.dado.itens.map((i: any) => <tr key={i.id} className={i.ativo ? '' : 'muted'}><td>{i.chave}</td><td>{i.descricao}</td>
            {tabela.dado.colunas.map((c: string) => <td key={c}>{i.valores[c] ?? ''}</td>)}
            <td>{dataBR(i.vigencia_inicio)} a {i.vigencia_fim ? dataBR(i.vigencia_fim) : '—'}</td>
            <td><button className="pequeno" onClick={() => setItem({ ...i, vigencia_fim: i.vigencia_fim ?? '' })}>Editar</button></td></tr>)}</tbody></table></Modal>}
      {item && <Modal titulo={item.id ? `Item ${item.chave}` : 'Novo item'} onFechar={() => setItem(null)} estreito><div className="form">
        <label>Chave<input value={item.chave} onChange={e => setItem({ ...item, chave: e.target.value })} /></label>
        <label className="span3">Descrição<input value={item.descricao} onChange={e => setItem({ ...item, descricao: e.target.value })} /></label>
        {Object.keys(item.valores).map(c => <label key={c}>{c}<input value={item.valores[c] ?? ''} onChange={e => setItem({ ...item, valores: { ...item.valores, [c]: e.target.value } })} /></label>)}
        <label>Vigência de<input type="date" value={item.vigencia_inicio} onChange={e => setItem({ ...item, vigencia_inicio: e.target.value })} /></label>
        <label>até<input type="date" value={item.vigencia_fim} onChange={e => setItem({ ...item, vigencia_fim: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={item.ativo} onChange={e => setItem({ ...item, ativo: e.target.checked })} /> Ativo</label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => {
          const body = { chave: item.chave, descricao: item.descricao, valores: item.valores, vigencia_inicio: item.vigencia_inicio, vigencia_fim: item.vigencia_fim || null, ativo: item.ativo }
          return item.id ? api(`/plataforma/tabelas/${aberta}/itens/${item.id}`, { method: 'PUT', body }) : api(`/plataforma/tabelas/${aberta}/itens`, { body })
        }, setErro, () => { setItem(null); tabela.recarregar(); lista.recarregar() })}>Salvar</button></div></div></Modal>}
      {nova && <Modal titulo="Nova tabela" onFechar={() => setNova(null)} estreito><div className="form">
        <label>Código<input value={nova.codigo} onChange={e => setNova({ ...nova, codigo: e.target.value })} /></label>
        <label className="span3">Descrição<input value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
        <label className="span4">Colunas extras (separadas por vírgula)<input value={nova.colunas} onChange={e => setNova({ ...nova, colunas: e.target.value })} /></label>
        <label className="span4">Fonte<input value={nova.fonte} onChange={e => setNova({ ...nova, fonte: e.target.value })} /></label>
        <div className="botoes span4"><button className="primario" onClick={() => tentar(() => api('/plataforma/tabelas', { body: {
          codigo: nova.codigo, descricao: nova.descricao, fonte: nova.fonte || null, colunas: nova.colunas.split(',').map((c: string) => c.trim()).filter(Boolean) } }),
          setErro, () => { setNova(null); lista.recarregar() })}>Criar</button></div></div></Modal>}
    </>
  )
}
