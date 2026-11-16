// claude-2 — V10 pacote C2: telas de Serviços (pré-visita, agenda sugerida, kit, relatório, pós-venda e liberação técnica)
import { useCallback, useEffect, useState } from 'react'
import { api, baixar, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

const B = '/servicos'
const dataHora = (s?: string | null) => (s ? `${dataBR(s)} ${s.slice(11, 16)}` : '—')

function useExec(depois?: () => void) {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async <T,>(fn: () => Promise<T>, msg = 'Registrado.') => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); depois?.(); return r } catch (e: any) { setErro(e.message); return null }
  }
  return { erro, ok, exec }
}
const Avisos = ({ erro, ok }: { erro: string; ok: string }) => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="aviso">{ok}</div>}</>

// ---- chamado: motivo, busca por série e sugestões de solução (AUT-011) ----------------------------------------------

export function AssistenteChamado({ f, setF }: { f: any; setF: (v: any) => void }) {
  const [motivos, setMotivos] = useState<any[]>([])
  const [sug, setSug] = useState<any[]>([])
  const { erro, ok, exec } = useExec()
  useEffect(() => { api<any[]>(`${B}/motivos`).then(setMotivos).catch(() => undefined) }, [])
  useEffect(() => {
    if (!f.produto_id) { setSug([]); return }
    api<any[]>(`${B}/sugestoes-solucao?produto_id=${f.produto_id}${f.motivo_codigo ? `&motivo_codigo=${f.motivo_codigo}` : ''}`).then(setSug).catch(() => setSug([]))
  }, [f.produto_id, f.motivo_codigo])
  const buscar = () => exec(async () => {
    const r = await api<any>(`${B}/series/${encodeURIComponent(f.numero_serie ?? '')}`)
    setF({ ...f, cliente_id: r.cliente_id ?? f.cliente_id, produto_id: r.produto_id ?? f.produto_id, nf_origem_id: r.nf_origem_id ?? f.nf_origem_id })
    return r
  }, 'Série encontrada: cliente, produto e nota preenchidos.')
  return <>
    <h3>Motivo e série</h3>
    <Avisos erro={erro} ok={ok} />
    <div className="form">
      <label className="span2">Motivo do chamado
        <select value={f.motivo_codigo ?? ''} onChange={e => setF({ ...f, motivo_codigo: e.target.value || null })}>
          <option value="">—</option>{motivos.map(m => <option key={m.codigo} value={m.codigo}>{m.descricao}</option>)}</select></label>
      <div className="botoes" style={{ alignSelf: 'end' }}><button type="button" disabled={!(f.numero_serie ?? '').trim()} onClick={buscar}>Buscar pela série</button></div>
    </div>
    {sug.length > 0 && <div className="aviso"><strong>Soluções que já resolveram este produto:</strong>
      <ul>{sug.map(s => <li key={s.chamado_id}>#{s.numero} — {s.solucao}</li>)}</ul></div>}
  </>
}

export function HistoricoItem({ h }: { h: any }) {
  if (!h) return null
  return <>
    <h3>Histórico do item</h3>
    {h.reincidente && <div className="alerta">Reincidência: o mesmo item/série já teve chamado nos últimos 90 dias.</div>}
    {h.chamados.length === 0 ? <p className="muted">Sem chamados anteriores deste item.</p> :
      <div className="tabela"><table><thead><tr><th>Chamado</th><th>Aberto em</th><th>Assunto</th><th>Situação</th><th>Solução</th></tr></thead>
        <tbody>{h.chamados.map((c: any) => <tr key={c.id}><td>#{c.numero}</td><td>{dataBR(c.aberto_em)}</td><td>{c.assunto}</td><td><Situacao s={c.estado} /></td><td>{c.resolucao ?? '—'}</td></tr>)}</tbody></table></div>}
  </>
}

// ---- OS: pré-visita, agenda sugerida, kit e relatório --------------------------------------------------------------------

export function PainelOs({ os, onFechar, onMudou }: { os: any; onFechar: () => void; onMudou: () => void }) {
  const [previsitas, setPrevisitas] = useState<any[]>([])
  const [criterios, setCriterios] = useState<string[]>([])
  const [resp, setResp] = useState<Record<string, { resposta: string; evidencia: string }>>({})
  const [agenda, setAgenda] = useState<any | null>(null)
  const [kit, setKit] = useState<any | null>(null)
  const [troca, setTroca] = useState({ produto_id: '', substituto_id: '', quantidade: '1', motivo: '' })
  const [rel, setRel] = useState<any | null>(null)
  const [texto, setTexto] = useState('')
  const { erro, ok, exec } = useExec(onMudou)
  const id = os.id
  const carregar = useCallback(() => {
    api<any[]>(`${B}/ordens/${id}/previsita`).then(setPrevisitas).catch(() => undefined)
    api<any>(`${B}/ordens/${id}/kit`).then(setKit).catch(() => undefined)
    api<any>(`${B}/ordens/${id}/relatorio`).then(r => { setRel(r); setTexto(t => t || (r.versoes.at(-1)?.texto ?? r.rascunho)) }).catch(() => undefined)
  }, [id])
  useEffect(() => {
    carregar()
    api<string[]>(`${B}/previsita/criterios`).then(c => { setCriterios(c); setResp(Object.fromEntries(c.map(x => [x, { resposta: 'SIM', evidencia: '' }]))) }).catch(() => undefined)
  }, [carregar])
  const aberta = ['ABERTA', 'AGENDADA'].includes(os.estado)
  const ultima = previsitas.at(-1)
  return <Modal titulo={`OS ${os.numero} — preparação e relatório`} onFechar={onFechar} largo>
    <Avisos erro={erro} ok={ok} />

    <h3>Pré-visita {ultima && <Situacao s={ultima.resultado === 'APROVADA' ? 'OK' : 'NOK'} />} {ultima && <span className="muted">versão {ultima.versao}</span>}</h3>
    {ultima?.pendencias && <div className="alerta">Pendências: {ultima.pendencias}</div>}
    {aberta && <>
      <div className="tabela"><table><thead><tr><th>Critério</th><th>Resposta</th><th>Evidência / pendência</th></tr></thead>
        <tbody>{criterios.map(c => <tr key={c}><td>{c}</td>
          <td><select value={resp[c]?.resposta} onChange={e => setResp({ ...resp, [c]: { ...resp[c], resposta: e.target.value } })}><option value="SIM">Sim</option><option value="NAO">Não</option><option value="NA">Não se aplica</option></select></td>
          <td><input value={resp[c]?.evidencia ?? ''} onChange={e => setResp({ ...resp, [c]: { ...resp[c], evidencia: e.target.value } })} placeholder={resp[c]?.resposta === 'NAO' ? 'Descreva a pendência' : 'opcional'} /></td></tr>)}</tbody></table></div>
      <div className="botoes"><button className="primario" onClick={() => exec(() => api(`${B}/ordens/${id}/previsita`, { body: { respostas: criterios.map(c => ({ criterio: c, resposta: resp[c].resposta, evidencia: resp[c].evidencia || null })) } }).then(carregar), 'Pré-visita registrada (nova versão).')}>Registrar pré-visita</button></div></>}

    {aberta && <>
      <h3>Melhores técnicos e janelas</h3>
      <div className="botoes"><button onClick={() => exec(() => api<any>(`${B}/ordens/${id}/sugestoes-agenda`).then(setAgenda), 'Sugestões calculadas.')}>Sugerir agenda</button></div>
      {agenda && <>
        {agenda.aviso && <div className="aviso">{agenda.aviso}</div>}
        {agenda.ambiente_apto === false && <div className="alerta">Obra/ambiente não apto{agenda.ambiente_engenharia?.apto === false ? ' segundo a Engenharia' : ' na última pré-visita'}.</div>}
        {agenda.ambiente_engenharia && <p className="muted">Engenharia, contrato {agenda.ambiente_engenharia.contrato}: {agenda.ambiente_engenharia.ambientes.map((a: any) => `${a.nome} (${a.apto ? 'apto' : 'não apto'})`).join(' · ')}</p>}
        <div className="tabela"><table><thead><tr><th>Técnico</th><th>Janela</th><th>Deslocamento</th><th>Habilidade</th><th>Região</th><th></th></tr></thead>
          <tbody>{agenda.propostas.map((p: any, i: number) => <tr key={i}><td>{p.tecnico}</td><td>{dataHora(p.inicio)} a {p.fim.slice(11, 16)}</td><td>{p.deslocamento_min} min</td>
            <td>{p.habilidade_exata ? 'exata' : 'geral'}</td><td>{p.mesma_regiao ? 'sim' : '—'}</td>
            <td><button className="pequeno primario" onClick={() => exec(() => api(`${B}/ordens/${id}/agendar`, { body: { tecnico_id: p.tecnico_id, inicio: p.inicio, fim: p.fim, deslocamento_min: p.deslocamento_min } }), 'Visita agendada.')}>Agendar</button></td></tr>)}</tbody></table>
          {agenda.propostas.length === 0 && <div className="vazio">Nenhum técnico apto com janela livre nos próximos dias.</div>}</div></>}
    </>}

    <h3>Peças: reserva e kit do técnico</h3>
    <div className="botoes">
      <button onClick={() => exec(() => api<any>(`${B}/ordens/${id}/reservar-kit`, { body: {} }).then(r => { carregar(); return r }), 'Kit reservado; a falta virou requisição de compra.')}>Reservar peças</button>
      <button onClick={() => exec(() => api(`${B}/ordens/${id}/kit/retirar`, { body: {} }).then(carregar), 'Kit retirado para o estoque do técnico.')}>Retirar kit</button>
      <button onClick={() => exec(() => api(`${B}/ordens/${id}/kit/devolver`, { body: {} }).then(carregar), 'Saldo do kit devolvido.')}>Devolver saldo do kit</button></div>
    {kit && <div className="tabela"><table><thead><tr><th>Peça</th><th className="num">Previsto</th><th className="num">Reservado</th><th className="num">No kit</th><th className="num">Consumido</th><th className="num">Devolvido</th><th>Troca</th></tr></thead>
      <tbody>{kit.linhas.map((l: any) => <tr key={l.material_id}><td>{l.produto}</td><td className="num">{num(l.previsto, 2)}</td><td className="num">{num(l.reservado, 2)}</td><td className="num">{num(l.saldo_no_kit, 2)}</td>
        <td className="num">{num(l.consumido, 2)}</td><td className="num">{num(l.devolvido, 2)}</td><td>{l.motivo_substituicao ?? '—'}</td></tr>)}</tbody></table>
      <p className="muted">{kit.conciliado ? 'Kit conciliado.' : 'Há saldo no kit: consuma ou devolva antes do aceite.'}</p></div>}
    {!['CANCELADA', 'ENCERRADA', 'FATURADA', 'ACEITA'].includes(os.estado) && kit && kit.linhas.length > 0 && <div className="form">
      <label>Peça original<select value={troca.produto_id} onChange={e => setTroca({ ...troca, produto_id: e.target.value })}><option value="">—</option>{kit.linhas.map((l: any) => <option key={l.produto_id} value={l.produto_id}>{l.produto}</option>)}</select></label>
      <label>Peça substituta (id do produto)<input type="number" value={troca.substituto_id} onChange={e => setTroca({ ...troca, substituto_id: e.target.value })} /></label>
      <label>Quantidade<input type="number" value={troca.quantidade} onChange={e => setTroca({ ...troca, quantidade: e.target.value })} /></label>
      <label className="span2">Motivo da troca<input value={troca.motivo} onChange={e => setTroca({ ...troca, motivo: e.target.value })} /></label>
      <div className="botoes" style={{ alignSelf: 'end' }}><button onClick={() => exec(() => api(`${B}/ordens/${id}/substituir-peca`, { body: { produto_id: Number(troca.produto_id), substituto_id: Number(troca.substituto_id), quantidade: Number(troca.quantidade), motivo: troca.motivo } }).then(carregar), 'Peça substituída.')}>Registrar troca</button></div></div>}

    <h3>Relatório da OS</h3>
    <p className="muted">O rascunho é montado do que o técnico já registrou (atividades, checklist, medições, peças e fotos). Revise antes de salvar: a revisão do técnico é obrigatória.</p>
    <textarea rows={8} value={texto} onChange={e => setTexto(e.target.value)} style={{ width: '100%' }} />
    <div className="botoes">
      <button onClick={() => rel && setTexto(rel.rascunho)}>Refazer rascunho</button>
      <button className="primario" onClick={() => exec(() => api(`${B}/ordens/${id}/relatorio`, { body: { texto } }).then(carregar), 'Versão revisada salva.')}>Salvar revisão</button>
      <button onClick={() => baixar(`${B}/ordens/${id}/relatorio.pdf`, { nome: `os-${os.numero}-relatorio.pdf` })}>Baixar PDF</button></div>
    {rel?.versoes?.length > 0 && <p className="muted">Versões: {rel.versoes.map((v: any) => `v${v.versao} (${v.origem}, ${dataHora(v.criado_em)})`).join(' · ')}</p>}
  </Modal>
}

// ---- pós-venda: satisfação, reincidência e tarefas da liberação técnica ------------------------------------------------

export function PosVenda() {
  const [pesquisas, setPesquisas] = useState<any[]>([])
  const [ind, setInd] = useState<any | null>(null)
  const [tarefas, setTarefas] = useState<any[]>([])
  const [resp, setResp] = useState<any | null>(null)
  const { erro, ok, exec } = useExec()
  const carregar = useCallback(() => {
    api<any[]>(`${B}/pesquisas-satisfacao`).then(setPesquisas).catch(() => undefined)
    api<any>(`${B}/indicadores/reincidencia`).then(setInd).catch(() => undefined)
    api<any[]>(`${B}/tarefas-liberacao?estado=ABERTA`).then(setTarefas).catch(() => undefined)
  }, [])
  useEffect(carregar, [carregar])
  const respondidas = pesquisas.filter(p => p.estado === 'RESPONDIDA')
  const media = respondidas.length ? respondidas.reduce((a, p) => a + p.nota, 0) / respondidas.length : null
  return <>
    <div className="topo"><h1>Pós-venda e planejamento</h1></div>
    <Avisos erro={erro} ok={ok} />
    <div className="cards">
      <div className="card kpi"><div className="rotulo">Nota média de satisfação</div><div className="valor">{media === null ? '—' : num(media, 1)}</div></div>
      <div className={`card kpi${ind && ind.taxa_reincidencia > 0.1 ? ' alerta' : ''}`}><div className="rotulo">Chamados reincidentes</div><div className="valor">{ind ? `${ind.reincidentes} de ${ind.chamados}` : '—'}</div></div>
      <div className={`card kpi${ind && ind.reabertos > 0 ? ' alerta' : ''}`}><div className="rotulo">Chamados reabertos</div><div className="valor">{ind?.reabertos ?? '—'}</div></div>
    </div>

    <h2>Tarefas da liberação técnica</h2>
    <p className="muted">Cada revisão liberada pela Engenharia abre uma tarefa de planejamento para Serviços (instalação) e para a Logística (entrega).</p>
    <div className="tabela"><table><thead><tr><th>Setor</th><th>Contrato</th><th>Ambiente</th><th>Revisão</th><th>O que fazer</th><th></th></tr></thead>
      <tbody>{tarefas.map(t => <tr key={t.id}><td>{rotuloCodigo(t.setor)}</td><td>{t.contrato ?? '—'}</td><td>{t.ambiente ?? '—'}</td><td>R{t.revisao}</td><td>{t.descricao}</td>
        <td><button className="pequeno primario" onClick={() => exec(() => api(`${B}/tarefas-liberacao/${t.id}/concluir`, { body: {} }).then(carregar), 'Tarefa concluída.')}>Concluir</button></td></tr>)}</tbody></table>
      {tarefas.length === 0 && <div className="vazio">Nenhuma tarefa de liberação em aberto.</div>}</div>

    <h2>Itens com repetição de defeito</h2>
    <div className="tabela"><table><thead><tr><th>Item (série ou produto/cliente)</th><th className="num">Ocorrências</th><th className="num">Reaberturas</th><th>Chamados</th><th>Limite</th></tr></thead>
      <tbody>{(ind?.itens ?? []).map((i: any, n: number) => <tr key={n}><td>{i.chave[0] === 'serie' ? `Série ${i.chave[1]}` : `Produto ${i.chave[1]} · cliente ${i.chave[2]}`}</td><td className="num">{i.ocorrencias}</td><td className="num">{i.reaberturas}</td>
        <td>{i.chamados.join(', ')}</td><td>{i.acima_do_limite ? <Situacao s="NOK" /> : '—'}</td></tr>)}</tbody></table>
      {(ind?.itens ?? []).length === 0 && <div className="vazio">Sem repetição de defeito no período.</div>}</div>

    <h2>Pesquisas de satisfação</h2>
    <div className="tabela"><table><thead><tr><th>OS</th><th>Cliente</th><th>Situação</th><th className="num">Nota</th><th>Comentário</th><th></th></tr></thead>
      <tbody>{pesquisas.map(p => <tr key={p.id}><td>{p.os_id}</td><td>{p.cliente_id}</td><td><Situacao s={p.estado === 'RESPONDIDA' ? 'OK' : 'PENDENTE'} /></td><td className="num">{p.nota ?? '—'}</td><td>{p.comentario ?? '—'}</td>
        <td>{p.estado === 'PENDENTE' && <button className="pequeno" onClick={() => setResp({ id: p.id, nota: 5, comentario: '' })}>Registrar resposta</button>}</td></tr>)}</tbody></table>
      {pesquisas.length === 0 && <div className="vazio">Nenhuma pesquisa: elas nascem no aceite da OS.</div>}</div>
    {resp && <Modal titulo="Resposta do cliente" onFechar={() => setResp(null)} estreito>
      <div className="form">
        <label>Nota (1 a 5)<input type="number" min={1} max={5} value={resp.nota} onChange={e => setResp({ ...resp, nota: Number(e.target.value) })} /></label>
        <label className="span4">Comentário (obrigatório com nota 1 ou 2)<textarea value={resp.comentario} onChange={e => setResp({ ...resp, comentario: e.target.value })} /></label></div>
      <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${B}/pesquisas-satisfacao/${resp.id}/responder`, { body: { nota: resp.nota, comentario: resp.comentario || null } }).then(carregar), 'Resposta registrada.')) setResp(null) }}>Salvar</button></div>
    </Modal>}
  </>
}

