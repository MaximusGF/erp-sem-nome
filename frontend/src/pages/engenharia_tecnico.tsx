import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, baixar, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Engenharia — briefing versionado, desenvolvimento técnico por ambiente, revisões presas ao hash, liberação e aceite. */
const E = '/engenharia'
const ITEM_VAZIO = { codigo: '', descricao: '', material: '', acabamento: '', largura_mm: '', altura_mm: '', profundidade_mm: '', eletrica: '', observacao: '' }
const STATUS: Record<string, string> = {
  EM_DESENVOLVIMENTO: 'Em desenvolvimento', EM_CONFERENCIA: 'Em conferência', REVISAO_REQUERIDA: 'Revisão requerida', APROVADO: 'Aprovado tecnicamente',
  LIBERADO: 'Liberado (fábrica, compras, logística)', AGUARDANDO_ACEITE: 'Aguardando aceite do cliente', ACEITO: 'Aceito pelo cliente', CANCELADO: 'Cancelado',
}

function useExec(depois: () => void) {
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const exec = async (fn: () => Promise<unknown>, msg = 'Registrado.') => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); depois(); return r ?? true } catch (e: any) { setErro(e.message); return null }
  }
  return { erro, ok, exec }
}
const Avisos = ({ erro, ok }: { erro?: string; ok?: string }) => <>{erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}</>

function usePedido() {
  const [p, setP] = useState<{ titulo: string; rotulo: string; minimo: number; fn: (t: string) => Promise<unknown> } | null>(null)
  const [t, setT] = useState('')
  const el = p && <Modal titulo={p.titulo} onFechar={() => setP(null)} estreito>
    <label>{p.rotulo} (mínimo {p.minimo} caracteres)<textarea rows={3} value={t} onChange={e => setT(e.target.value)} /></label>
    <div className="botoes"><button className="primario" disabled={t.trim().length < p.minimo} onClick={async () => { if (await p.fn(t)) { setP(null); setT('') } }}>Confirmar</button></div>
  </Modal>
  return { pedir: (x: NonNullable<typeof p>) => { setT(''); setP(x) }, el }
}

// ---- briefing ----------------------------------------------------------------------------------------------------

export function BriefingContrato({ contratoId }: { contratoId: number }) {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const carregar = useCallback(() => { api<any[]>(`${E}/contratos/${contratoId}/briefings`).then(setLista).catch(() => setLista([])) }, [contratoId])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, exec } = useExec(carregar)
  const { pedir, el } = usePedido()
  const [f, setF] = useState<any | null>(null)
  const rascunho = lista.find(b => b.status === 'RASCUNHO')
  return (
    <>
      <Avisos erro={erro} ok={ok} />{el}
      <p className="muted">O briefing aprovado é a base do desenho; aprovado, não muda — uma nova versão substitui a anterior, que fica no histórico.</p>
      {pode('ENG_BRIEFING', 'alterar') && !rascunho && <div className="botoes"><button className="primario" onClick={() => {
        const base = lista[0]
        setF(base ? { ...base, id: undefined, versao: undefined } : { estilo: '', moradores: '', necessidades: '', restricoes: '', orcamento_referencia: '', prazo_desejado: '', stakeholders: [{ nome: '', papel: 'Cliente', contato: '', decisor: true }] })
      }}>{lista.length ? 'Nova versão do briefing' : 'Criar briefing'}</button></div>}
      {lista.map(b => <div key={b.id} className="card" style={{ marginBottom: 12 }}>
        <h3>Briefing v{b.numero} <Situacao s={b.status} /></h3>
        <dl className="ficha"><dt>Estilo</dt><dd>{b.estilo}</dd><dt>Moradores e rotina</dt><dd>{b.moradores}</dd><dt>Necessidades</dt><dd>{b.necessidades}</dd>
          {b.restricoes && <><dt>Restrições</dt><dd>{b.restricoes}</dd></>}
          {b.orcamento_referencia && <><dt>Orçamento de referência</dt><dd>R$ {b.orcamento_referencia}</dd></>}
          {b.prazo_desejado && <><dt>Prazo desejado</dt><dd>{dataBR(b.prazo_desejado)}</dd></>}
          <dt>Envolvidos</dt><dd>{b.stakeholders.map((s: any) => `${s.nome} (${s.papel}${s.decisor ? ', decisor' : ''})`).join(' · ')}</dd>
          {b.aprovado_em && <><dt>Aprovação</dt><dd>{b.aprovado_por} em {dataBR(b.aprovado_em)} — {b.evidencia_aprovacao}</dd></>}</dl>
        {b.status === 'RASCUNHO' && <div className="botoes">
          {pode('ENG_BRIEFING', 'alterar') && <button onClick={() => setF(b)}>Editar</button>}
          {pode('ENG_BRIEFING', 'aprovar') && <button className="primario" onClick={() => pedir({ titulo: `Aprovar briefing v${b.numero}`, rotulo: 'Evidência da aprovação do cliente', minimo: 10,
            fn: t => exec(() => api(`${E}/briefings/${b.id}/aprovar`, { body: { evidencia: t, versao: b.versao } }), 'Briefing aprovado.') })}>Aprovar</button>}</div>}
      </div>)}
      {f && <Modal titulo={f.id ? `Briefing v${f.numero}` : 'Novo briefing'} onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span2">Estilo<input value={f.estilo} onChange={e => setF({ ...f, estilo: e.target.value })} /></label>
          <label className="span1">Orçamento de referência<input type="number" value={f.orcamento_referencia ?? ''} onChange={e => setF({ ...f, orcamento_referencia: e.target.value })} /></label>
          <label className="span1">Prazo desejado<input type="date" value={f.prazo_desejado ?? ''} onChange={e => setF({ ...f, prazo_desejado: e.target.value })} /></label>
          <label className="span4">Moradores e rotina<textarea rows={2} value={f.moradores} onChange={e => setF({ ...f, moradores: e.target.value })} /></label>
          <label className="span4">Necessidades<textarea rows={3} value={f.necessidades} onChange={e => setF({ ...f, necessidades: e.target.value })} /></label>
          <label className="span4">Restrições<textarea rows={2} value={f.restricoes ?? ''} onChange={e => setF({ ...f, restricoes: e.target.value })} /></label>
        </div>
        <h3>Envolvidos</h3>
        {f.stakeholders.map((s: any, i: number) => <div key={i} className="filtros">
          <input placeholder="Nome" value={s.nome} onChange={e => setF({ ...f, stakeholders: f.stakeholders.map((x: any, j: number) => j === i ? { ...x, nome: e.target.value } : x) })} />
          <input placeholder="Papel" value={s.papel} onChange={e => setF({ ...f, stakeholders: f.stakeholders.map((x: any, j: number) => j === i ? { ...x, papel: e.target.value } : x) })} />
          <input placeholder="Contato" value={s.contato ?? ''} onChange={e => setF({ ...f, stakeholders: f.stakeholders.map((x: any, j: number) => j === i ? { ...x, contato: e.target.value } : x) })} />
          <label className="check"><input type="checkbox" checked={s.decisor} onChange={e => setF({ ...f, stakeholders: f.stakeholders.map((x: any, j: number) => j === i ? { ...x, decisor: e.target.checked } : x) })} />Decisor</label>
          <button className="perigo" onClick={() => setF({ ...f, stakeholders: f.stakeholders.filter((_: any, j: number) => j !== i) })}>Remover</button></div>)}
        <div className="botoes"><button onClick={() => setF({ ...f, stakeholders: [...f.stakeholders, { nome: '', papel: '', contato: '', decisor: false }] })}>+ Envolvido</button>
          <button className="primario" onClick={async () => {
            const corpo = { estilo: f.estilo, moradores: f.moradores, necessidades: f.necessidades, restricoes: f.restricoes || null,
              orcamento_referencia: f.orcamento_referencia === '' || f.orcamento_referencia == null ? null : Number(f.orcamento_referencia),
              prazo_desejado: f.prazo_desejado || null, stakeholders: f.stakeholders, versao: f.versao }
            if (await exec(() => api(f.id ? `${E}/briefings/${f.id}` : `${E}/contratos/${contratoId}/briefings`, { method: f.id ? 'PUT' : 'POST', body: corpo }), 'Briefing salvo.')) setF(null)
          }}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- desenvolvimento técnico ----------------------------------------------------------------------------------

export function DesenvolvimentoContrato({ contratoId, ambientes }: { contratoId: number; ambientes: any[] }) {
  const { pode, me } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const carregar = useCallback(() => { api<any[]>(`${E}/contratos/${contratoId}/desenvolvimentos`).then(setLista).catch(() => setLista([])) }, [contratoId])
  useEffect(() => { carregar() }, [carregar])
  const { erro, ok, exec } = useExec(carregar)
  const [ini, setIni] = useState<any | null>(null)
  const [usuarios, setUsuarios] = useState<any[]>([])
  useEffect(() => { api<any>(`${E}/referencias`).then(r => setUsuarios([...(r.consultores ?? []), ...(r.gerentes ?? [])])).catch(() => setUsuarios([])) }, [])
  const semDesenvolvimento = ambientes.filter(a => ['APROVADO', 'PASSADO'].includes(a.situacao) && !lista.some(d => d.ambiente_id === a.id && d.status !== 'CANCELADO'))
  return (
    <>
      <Avisos erro={erro} ok={ok} />
      <p className="muted">Começa com a medição aprovada e o briefing aprovado. A revisão submetida congela; a aprovação vale só para o hash do documento conferido; apontamento crítico ou pendência crítica bloqueiam. A liberação avisa fábrica (Focco), compras e logística; o aceite do cliente é separado do aceite técnico.</p>
      {pode('ENG_TECNICO', 'desenvolver') && semDesenvolvimento.length > 0 && <div className="botoes">
        <button className="primario" onClick={() => setIni({ ambiente_id: semDesenvolvimento[0].id, projetista_id: me.usuario.id })}>Iniciar desenho de ambiente</button></div>}
      {lista.map(d => <FichaDesenvolvimento key={d.id} d={d} exec={exec} />)}
      {lista.length === 0 && <div className="vazio">Nenhum ambiente em desenvolvimento técnico.</div>}
      {ini && <Modal titulo="Iniciar desenvolvimento técnico" onFechar={() => setIni(null)} estreito>
        <label>Ambiente (medição aprovada)<select value={ini.ambiente_id} onChange={e => setIni({ ...ini, ambiente_id: Number(e.target.value) })}>
          {semDesenvolvimento.map(a => <option key={a.id} value={a.id}>{a.nome}</option>)}</select></label>
        <label>Projetista<select value={ini.projetista_id} onChange={e => setIni({ ...ini, projetista_id: Number(e.target.value) })}>
          <option value={me.usuario.id}>{me.usuario.nome} (eu)</option>{usuarios.filter(u => u.id !== me.usuario.id).map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${E}/contratos/${contratoId}/desenvolvimentos`, { body: ini }), 'Desenvolvimento iniciado (R0).')) setIni(null) }}>Iniciar</button></div>
      </Modal>}
    </>
  )
}

function FichaDesenvolvimento({ d, exec }: { d: any; exec: (fn: () => Promise<unknown>, msg?: string) => Promise<unknown> }) {
  const { pode } = useAuth()
  const { pedir, el } = usePedido()
  const [itens, setItens] = useState<any | null>(null)
  const [ap, setAp] = useState<any | null>(null)
  const [aprov, setAprov] = useState<any | null>(null)
  const [aceite, setAceite] = useState<any | null>(null)
  const [pend, setPend] = useState<any | null>(null)
  const [diff, setDiff] = useState<any | null>(null)
  const atual = d.revisoes.find((r: any) => r.numero === d.revisao_atual)
  const v = d.versao
  const gerente = pode('ENG_EXCECOES', 'aprovar')
  const projetista = d.sou_projetista || gerente
  return (
    <div className="card" style={{ marginBottom: 16 }}>{el}
      <h3>{d.ambiente} — R{d.revisao_atual} · {STATUS[d.status] ?? d.status}</h3>
      <p className="muted">Projetista: {d.projetista} · briefing v{d.briefing}{d.aprovada_numero != null && ` · aprovada R${d.aprovada_numero} (sha256 ${d.aprovada_hash?.slice(0, 12)}…)`}
        {d.aceito_em && ` · aceite de ${d.aceite_cliente_nome} em ${dataBR(d.aceito_em)}`}{d.motivo && ` · ${d.motivo}`}</p>
      <div className="botoes">
        {d.status === 'EM_DESENVOLVIMENTO' && projetista && <>
          <button onClick={() => setItens({ versao_descritivo: atual.versao_descritivo ?? '', itens: atual.itens.length ? atual.itens.map((i: any) => ({ ...ITEM_VAZIO, ...i })) : [{ ...ITEM_VAZIO }] })}>Itens técnicos</button>
          <label className="botao">Documento {atual.documento_nome ? '(substituir)' : ''}<input type="file" hidden onChange={async e => {
            const arq = e.target.files?.[0]; if (!arq) return
            const form = new FormData(); form.append('arquivo', arq)
            await exec(() => api(`${E}/desenvolvimentos/${d.id}/documento`, { form }), 'Documento anexado.'); e.target.value = ''
          }} /></label>
          <button className="primario" onClick={() => exec(() => api(`${E}/desenvolvimentos/${d.id}/submeter`, { body: { versao: v } }), `R${d.revisao_atual} submetida para conferência.`)}>Submeter</button></>}
        {d.status === 'EM_CONFERENCIA' && d.posso_conferir && <>
          <button onClick={() => setAp({ item: '', gravidade: 'MAIOR', localizacao: '', descricao: '' })}>Apontar</button>
          <button onClick={() => pedir({ titulo: `Devolver R${d.revisao_atual}`, rotulo: 'Parecer', minimo: 10, fn: t => exec(() => api(`${E}/desenvolvimentos/${d.id}/devolver`, { body: { parecer: t, versao: v } }), 'Revisão devolvida.') })}>Devolver</button>
          <button className="primario" onClick={() => setAprov({ hash_documento: '', parecer: '' })}>Aprovar</button></>}
        {d.status === 'REVISAO_REQUERIDA' && projetista && <button className="primario" onClick={() => pedir({ titulo: 'Abrir revisão corrigida', rotulo: 'Motivo', minimo: 10,
          fn: t => exec(() => api(`${E}/desenvolvimentos/${d.id}/nova-revisao`, { body: { motivo: t, versao: v } }), `R${d.revisao_atual + 1} aberta.`) })}>Corrigir em nova revisão</button>}
        {d.status === 'APROVADO' && pode('ENG_TECNICO', 'liberar') && <button className="primario" onClick={() => exec(() => api(`${E}/desenvolvimentos/${d.id}/liberar`, { body: { versao: v } }), 'Liberado para fábrica, compras e logística.')}>Liberar</button>}
        {d.status === 'LIBERADO' && pode('ENG_TECNICO', 'liberar') && <button className="primario" onClick={() => exec(() => api(`${E}/desenvolvimentos/${d.id}/entregar`, { body: { versao: v } }), 'Entregue para aceite do cliente.')}>Entregar para aceite</button>}
        {d.status === 'AGUARDANDO_ACEITE' && pode('ENG_TECNICO', 'aceite') && <button className="primario" onClick={() => setAceite({ revisao: d.aprovada_numero, aceito: true, cliente_nome: '', evidencia: '', ressalvas: '' })}>Registrar aceite do cliente</button>}
        {['APROVADO', 'LIBERADO', 'AGUARDANDO_ACEITE', 'ACEITO'].includes(d.status) && (pode('ENG_TECNICO', 'liberar') || pode('ENG_ALTERACOES', 'incluir')) &&
          <button onClick={() => pedir({ titulo: 'Mudança técnica (nova revisão)', rotulo: 'Motivo da mudança', minimo: 10,
            fn: t => exec(() => api(`${E}/desenvolvimentos/${d.id}/mudanca`, { body: { motivo: t, versao: v } }), 'Nova revisão aberta; a anterior fica no histórico.') })}>Mudança técnica</button>}
        {!['ACEITO', 'CANCELADO'].includes(d.status) && <button onClick={() => setPend({ descricao: '', prazo: hoje(), critica: false })}>+ Pendência</button>}
        {!['ACEITO', 'CANCELADO'].includes(d.status) && gerente && <button className="perigo" onClick={() => pedir({ titulo: 'Cancelar desenvolvimento', rotulo: 'Motivo', minimo: 10,
          fn: t => exec(() => api(`${E}/desenvolvimentos/${d.id}/cancelar`, { body: { motivo: t, versao: v } }), 'Cancelado.') })}>Cancelar</button>}
      </div>

      <table><thead><tr><th>Revisão</th><th>Situação</th><th>Documento</th><th>Itens</th><th>Conferência</th><th></th></tr></thead>
        <tbody>{[...d.revisoes].reverse().map((r: any) => <tr key={r.id}>
          <td>R{r.numero}{r.versao_descritivo && <div className="muted">{r.versao_descritivo}</div>}{r.motivo && <div className="muted">{r.motivo}</div>}</td>
          <td><Situacao s={r.status} /></td>
          <td>{r.documento_nome ? <><a href="#" onClick={e => { e.preventDefault(); baixar(`${E}/revisoes/${r.id}/documento`, { nome: r.documento_nome }) }}>{r.documento_nome}</a>
            <div className="muted"><code title={r.documento_sha256}>{r.documento_sha256.slice(0, 16)}…</code></div></> : '—'}</td>
          <td>{r.itens.map((i: any) => `${i.codigo} ${i.descricao} ${i.largura_mm}×${i.altura_mm}×${i.profundidade_mm} mm`).join(' · ') || '—'}</td>
          <td>{r.revisor && `${r.revisor}: `}{r.parecer ?? ''}
            {r.apontamentos.map((a: any) => <div key={a.id} className={a.gravidade === 'CRITICA' ? 'erro' : 'muted'}>{rotuloCodigo(a.gravidade)} · {a.item} · {a.localizacao}: {a.descricao} — <Situacao s={a.estado} />{a.tratativa && ` (${a.tratativa})`}
              {a.estado === 'ABERTO' && r.status === 'DEVOLVIDA' && projetista && <button onClick={() => pedir({ titulo: 'Registrar correção', rotulo: 'Como foi corrigido', minimo: 10,
                fn: t => exec(() => api(`${E}/desenvolvimentos/${d.id}/apontamentos/${a.id}/tratar`, { body: { estado: 'CORRIGIDO', tratativa: t } }), 'Correção registrada.') })}>Corrigido</button>}
              {a.estado === 'ABERTO' && a.gravidade !== 'CRITICA' && d.posso_conferir && <button onClick={() => pedir({ titulo: 'Aceitar com ressalva', rotulo: 'Ressalva', minimo: 10,
                fn: t => exec(() => api(`${E}/desenvolvimentos/${d.id}/apontamentos/${a.id}/tratar`, { body: { estado: 'ACEITO_RESSALVA', tratativa: t } }), 'Aceito com ressalva.') })}>Aceitar com ressalva</button>}
            </div>)}</td>
          <td>{r.numero > 0 && <button onClick={() => Promise.all([api<any>(`${E}/desenvolvimentos/${d.id}/revisoes/${r.numero}/diff`), api<any>(`${E}/desenvolvimentos/${d.id}/impacto`).catch(() => null)]).then(([x, imp]) => setDiff({ ...x, impacto: imp }))}>Diferenças</button>}</td></tr>)}</tbody></table>

      {d.pendencias.length > 0 && <><h4>Pendências</h4><table><thead><tr><th>Pendência</th><th>Prazo</th><th>Crítica</th><th>Situação</th><th></th></tr></thead>
        <tbody>{d.pendencias.map((p: any) => <tr key={p.id}><td>{p.descricao}</td><td>{dataBR(p.prazo)}</td><td>{p.critica ? 'Sim — bloqueia' : 'Não'}</td>
          <td><Situacao s={p.estado} />{p.evidencia && <div className="muted">{p.evidencia}</div>}</td>
          <td>{p.estado === 'ABERTA' && <button onClick={() => pedir({ titulo: 'Resolver pendência', rotulo: 'Evidência', minimo: 10,
            fn: t => exec(() => api(`${E}/desenvolvimentos/${d.id}/pendencias/${p.id}/resolver`, { body: { evidencia: t } }), 'Pendência resolvida.') })}>Resolver</button>}</td></tr>)}</tbody></table></>}

      {itens && <Modal titulo={`Itens técnicos — R${d.revisao_atual}`} onFechar={() => setItens(null)} largo>
        <label>Descrição da versão<input value={itens.versao_descritivo} onChange={e => setItens({ ...itens, versao_descritivo: e.target.value })} /></label>
        <table><thead><tr><th>Código</th><th>Descrição</th><th>Material</th><th>Acabamento</th><th>L (mm)</th><th>A (mm)</th><th>P (mm)</th><th>Elétrica</th><th></th></tr></thead>
          <tbody>{itens.itens.map((i: any, k: number) => <tr key={k}>{(['codigo', 'descricao', 'material', 'acabamento', 'largura_mm', 'altura_mm', 'profundidade_mm', 'eletrica'] as const).map(c =>
            <td key={c}><input type={c.endsWith('_mm') ? 'number' : 'text'} value={i[c] ?? ''} onChange={e => setItens({ ...itens, itens: itens.itens.map((x: any, j: number) => j === k ? { ...x, [c]: e.target.value } : x) })} /></td>)}
            <td><button className="perigo" onClick={() => setItens({ ...itens, itens: itens.itens.filter((_: any, j: number) => j !== k) })}>×</button></td></tr>)}</tbody></table>
        <div className="botoes"><button onClick={() => setItens({ ...itens, itens: [...itens.itens, { ...ITEM_VAZIO }] })}>+ Item</button>
          <button className="primario" onClick={async () => {
            const num = (x: any) => x === '' || x == null ? null : Number(x)
            const corpo = { versao_descritivo: itens.versao_descritivo || null, versao: v, itens: itens.itens.map((i: any) => ({ ...i, largura_mm: num(i.largura_mm), altura_mm: num(i.altura_mm), profundidade_mm: num(i.profundidade_mm), material: i.material || null, acabamento: i.acabamento || null, eletrica: i.eletrica || null, observacao: i.observacao || null })) }
            if (await exec(() => api(`${E}/desenvolvimentos/${d.id}/revisao`, { method: 'PUT', body: corpo }), 'Itens salvos.')) setItens(null)
          }}>Salvar</button></div>
      </Modal>}
      {ap && <Modal titulo="Apontamento de conferência" onFechar={() => setAp(null)}>
        <label>Item<input value={ap.item} onChange={e => setAp({ ...ap, item: e.target.value })} /></label>
        <label>Gravidade<select value={ap.gravidade} onChange={e => setAp({ ...ap, gravidade: e.target.value })}><option value="CRITICA">Crítica (bloqueia)</option><option value="MAIOR">Maior</option><option value="MENOR">Menor</option></select></label>
        <label>Localização<input value={ap.localizacao} onChange={e => setAp({ ...ap, localizacao: e.target.value })} /></label>
        <label>Descrição<textarea rows={3} value={ap.descricao} onChange={e => setAp({ ...ap, descricao: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${E}/desenvolvimentos/${d.id}/apontamentos`, { body: ap }), 'Apontamento registrado.')) setAp(null) }}>Registrar</button></div>
      </Modal>}
      {aprov && <Modal titulo={`Aprovar R${d.revisao_atual}`} onFechar={() => setAprov(null)}>
        <p className="muted">Confirme o hash do documento que você conferiu. Hash do documento em conferência: <code>{atual.documento_sha256}</code></p>
        <label>Hash conferido<input value={aprov.hash_documento} onChange={e => setAprov({ ...aprov, hash_documento: e.target.value })} placeholder="cole ou digite o SHA-256" /></label>
        <button onClick={() => setAprov({ ...aprov, hash_documento: atual.documento_sha256 })}>Usar o hash exibido</button>
        <label>Parecer<textarea rows={3} value={aprov.parecer} onChange={e => setAprov({ ...aprov, parecer: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${E}/desenvolvimentos/${d.id}/aprovar`, { body: { ...aprov, versao: v } }), 'Aprovado tecnicamente.')) setAprov(null) }}>Aprovar</button></div>
      </Modal>}
      {aceite && <Modal titulo={`Aceite do cliente — R${aceite.revisao}`} onFechar={() => setAceite(null)}>
        <label className="check"><input type="radio" checked={aceite.aceito} onChange={() => setAceite({ ...aceite, aceito: true })} />Cliente aceitou</label>
        <label className="check"><input type="radio" checked={!aceite.aceito} onChange={() => setAceite({ ...aceite, aceito: false })} />Cliente recusou (volta para revisão)</label>
        {aceite.aceito && <label>Nome de quem aceitou<input value={aceite.cliente_nome} onChange={e => setAceite({ ...aceite, cliente_nome: e.target.value })} /></label>}
        <label>{aceite.aceito ? 'Evidência (termo, e-mail, assinatura)' : 'Motivo da recusa'}<textarea rows={2} value={aceite.evidencia} onChange={e => setAceite({ ...aceite, evidencia: e.target.value })} /></label>
        {aceite.aceito && <label>Ressalvas (uma por linha)<textarea rows={2} value={aceite.ressalvas} onChange={e => setAceite({ ...aceite, ressalvas: e.target.value })} /></label>}
        <div className="botoes"><button className="primario" onClick={async () => {
          const corpo = { ...aceite, ressalvas: aceite.ressalvas.split('\n'), versao: v }
          if (await exec(() => api(`${E}/desenvolvimentos/${d.id}/aceite`, { body: corpo }), aceite.aceito ? 'Aceite registrado.' : 'Recusa registrada.')) setAceite(null)
        }}>Registrar</button></div>
      </Modal>}
      {pend && <Modal titulo="Nova pendência técnica" onFechar={() => setPend(null)}>
        <label>Descrição<textarea rows={2} value={pend.descricao} onChange={e => setPend({ ...pend, descricao: e.target.value })} /></label>
        <label>Prazo<input type="date" value={pend.prazo} onChange={e => setPend({ ...pend, prazo: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={pend.critica} onChange={e => setPend({ ...pend, critica: e.target.checked })} />Crítica (bloqueia aprovação e liberação)</label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${E}/desenvolvimentos/${d.id}/pendencias`, { body: pend }), 'Pendência registrada.')) setPend(null) }}>Registrar</button></div>
      </Modal>}
      {diff && <Modal titulo={`Diferenças R${diff.de} → R${diff.para}`} onFechar={() => setDiff(null)} largo>
        <p>{diff.documento_mudou ? 'O documento mudou.' : 'Mesmo documento.'}</p>
        {/* claude-2 — V10 pacote B2 (AUT-034) */}
        {diff.impacto && (diff.impacto.ordens_producao.length > 0 || diff.impacto.ordens_compra.length > 0) && <p><strong>Impacto:</strong> {[...diff.impacto.ordens_producao.map((o: any) => `OP ${o.numero}`), ...diff.impacto.ordens_compra.map((o: any) => `OC ${o.numero}`)].join(' · ')} — Produção e Compras foram avisadas.</p>}
        {diff.incluidos.length > 0 && <p><strong>Incluídos:</strong> {diff.incluidos.map((i: any) => `${i.codigo} ${i.descricao}`).join(' · ')}</p>}
        {diff.removidos.length > 0 && <p><strong>Removidos:</strong> {diff.removidos.map((i: any) => `${i.codigo} ${i.descricao}`).join(' · ')}</p>}
        <table><thead><tr><th>Item</th><th>Campo</th><th>Antes</th><th>Depois</th></tr></thead>
          <tbody>{diff.alterados.flatMap((a: any) => Object.entries(a.campos).map(([k, [x, y]]: any) => <tr key={a.codigo + k}><td>{a.codigo}</td><td>{k}</td><td>{String(x ?? '—')}</td><td>{String(y ?? '—')}</td></tr>))}</tbody></table>
      </Modal>}
    </div>
  )
}

/** Fila geral do desenvolvimento técnico (conferência, liberação, aceite). */
export function FilaDesenvolvimento() {
  const [status, setStatus] = useState('EM_CONFERENCIA')
  const [lista, setLista] = useState<any[]>([])
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>(`${E}/desenvolvimentos${status ? `?status=${status}` : ''}`).then(setLista).catch(e => setErro(e.message)) }, [status])
  return (
    <>
      <div className="topo"><h1>Desenvolvimento técnico e revisões</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>
        {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></div>
      <table><thead><tr><th>Contrato</th><th>Ambiente</th><th>Revisão</th><th>Projetista</th><th>Situação</th><th>Apontamentos abertos</th></tr></thead>
        <tbody>{lista.map(d => <tr key={d.id}><td><Link to={`/engenharia/contratos/${d.contrato_id}`}>{d.contrato ?? `#${d.contrato_id}`}</Link></td><td>{d.ambiente}</td>
          <td>R{d.revisao_atual}</td><td>{d.projetista}</td><td>{STATUS[d.status]}</td>
          <td>{d.revisoes.flatMap((r: any) => r.apontamentos).filter((a: any) => a.estado === 'ABERTO').length}</td></tr>)}
          {lista.length === 0 && <tr><td colSpan={6} className="vazio">Nada nesta situação.</td></tr>}</tbody></table>
    </>
  )
}
