import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Administração corporativa (v5 IJPN-01-01 e 01-05): mudança organizacional e societária com simulação,
 *  pareceres, revalidação de acessos e versões do organograma (hierarquia vigente à época). */
const B = '/corporativo/mudancas-org'
const ACOES_ORG: Record<string, string> = { CRIAR: 'Criar área', MOVER: 'Mover área', RENOMEAR: 'Renomear área', CHEFIA: 'Trocar chefia', INATIVAR: 'Inativar área' }
const ACOES_SOC: Record<string, string> = { RAZAO_SOCIAL: 'Razão social', NOME_FANTASIA: 'Nome fantasia', INSCRICAO_ESTADUAL: 'Inscrição estadual', INATIVAR_FILIAL: 'Inativar filial' }

function achatar(nos: any[], saida: any[] = []): any[] {
  for (const n of nos) { saida.push(n); if (n.filhos) achatar(n.filhos, saida) }
  return saida
}

export default function MudancasOrganizacionais() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [form, setForm] = useState<any | null>(null)
  const [areas, setAreas] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  const [versoes, setVersoes] = useState<any[]>([])
  const [comp, setComp] = useState<{ a: number; b: number; dif: any[] } | null>(null)
  const [acao, setAcao] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const carregar = useCallback(() => {
    api<any[]>(B).then(l => { setLista(l); setSel((s: any) => s && l.find(x => x.id === s.id)) }).catch(e => setErro(e.message))
    api<any[]>('/corporativo/organograma-versoes').then(setVersoes).catch(() => setVersoes([]))
    api<any>('/corporativo/organograma?incluir_inativos=true').then(r => setAreas(achatar(Array.isArray(r) ? r : r.arvore ?? []))).catch(() => setAreas([]))
  }, [])
  useEffect(() => {
    carregar()
    api<any[]>('/usuarios').then(l => setUsuarios(l.filter(u => u.ativo !== false))).catch(() => setUsuarios([]))
    api<any[]>('/filiais').then(setFiliais).catch(() => setFiliais([]))
  }, [carregar])
  const nome = (id: number | null) => usuarios.find(u => u.id === id)?.nome ?? (id ? `#${id}` : '—')
  const area = (id: number | null) => areas.find(a => a.id === id)?.codigo ?? (id ? `#${id}` : '—')
  const exec = async (fn: () => Promise<any>, msg: string) => {
    try { setErro(''); setOk(''); const r = await fn(); setOk(msg); if (r?.id) setSel(r); carregar(); return true } catch (e: any) { setErro(e.message); return false }
  }
  const agir = (p: any, a: string, dados: any = {}, msg = 'Feito.') => exec(() => api(`${B}/${p.id}/${a}`, { body: { versao: p.versao, ...dados } }), msg)
  const descreve = (m: any) => {
    const r = ACOES_ORG[m.acao] ?? ACOES_SOC[m.acao] ?? m.acao
    if (m.acao === 'CRIAR') return `${r} ${m.codigo} — ${m.nome} (${m.tipo}) sob ${m.pai_codigo || area(m.pai_id)}`
    if (m.acao === 'MOVER') return `${r} ${area(m.no_id)} para baixo de ${m.pai_codigo || area(m.pai_id)}`
    if (m.acao === 'RENOMEAR') return `${r} ${area(m.no_id)} para "${m.nome}"`
    if (m.acao === 'CHEFIA') return `${r} de ${area(m.no_id)}: chefe ${nome(m.chefe_id)}, substituto ${nome(m.substituto_id)}`
    if (m.acao === 'INATIVAR') return `${r} ${area(m.no_id)}`
    const f = filiais.find(x => x.id === m.filial_id)
    return `${r} da filial ${f?.codigo ?? m.filial_id}${m.valor ? `: ${m.valor}` : ''}`
  }
  const pend = lista.filter(p => ['EM_ANALISE', 'APROVADA', 'AGENDADA'].includes(p.estado)).length
  return (
    <>
      <div className="topo"><h1>Mudanças organizacionais e societárias</h1>
        {pode('CORP_MUDANCA_ORG', 'incluir') && <button className="primario" onClick={() => setForm({ tipo: 'ORGANIZACIONAL', titulo: '', justificativa: '', vigencia: hoje(), mudancas: [] })}>Nova proposta</button>}</div>
      <p className="muted">A simulação aplica a mudança numa cópia do organograma (sem ciclo, uma área de topo, chefe diferente do substituto) e lista quem ganha ou
        perde chefia. Quem propõe não aprova; mudança societária exige parecer favorável do Jurídico e do Fiscal; antes de vigorar a Segurança revalida os
        acessos das pessoas afetadas. Ao vigorar, a estrutura anterior fica guardada como versão.</p>
      {erro && <div className="erro">{erro}</div>}{ok && <div className="ok">{ok}</div>}
      <div className="cards"><Kpi rotulo="Propostas" valor={lista.length} /><Kpi rotulo="Em andamento" valor={pend} /><Kpi rotulo="Versões do organograma" valor={versoes.length} /></div>
      <table><thead><tr><th>Proposta</th><th>Tipo</th><th>Vigência</th><th>Solicitante</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={sel?.id === p.id ? 'selecionada' : ''} style={{ cursor: 'pointer' }} onClick={() => setSel(p)}>
          <td>{p.titulo}</td><td>{rotuloCodigo(p.tipo)}</td><td>{dataBR(p.vigencia)}</td><td>{p.solicitante}</td><td><Situacao s={p.estado} /></td></tr>)}</tbody></table>
      {lista.length === 0 && <div className="vazio">Nenhuma proposta.</div>}

      {sel && <div className="painel" style={{ marginTop: 16 }}>
        <div className="topo"><h2>{sel.titulo} <Situacao s={sel.estado} /></h2>
          <div className="botoes" style={{ marginTop: 0 }}>
            {sel.estado === 'RASCUNHO' && pode('CORP_MUDANCA_ORG', 'incluir') && <>
              <button onClick={() => setForm({ ...sel })}>Editar</button>
              <button onClick={() => agir(sel, 'simular', {}, 'Simulação atualizada.')}>Simular</button>
              <button className="primario" onClick={() => agir(sel, 'enviar', {}, 'Enviada para análise.')}>Enviar</button></>}
            {sel.estado === 'EM_ANALISE' && <>
              {pode('CORP_MUDANCA_ORG', 'incluir') && <button onClick={() => setAcao({ tipo: 'solicitar-parecer', area: sel.tipo === 'SOCIETARIA' ? 'JURIDICO' : 'RH', parecerista_id: '' })}>Pedir parecer</button>}
              {sel.pareceres.some((x: any) => x.favoravel === null) && <button onClick={() => setAcao({ tipo: 'parecer', favoravel: true, texto: '' })}>Emitir meu parecer</button>}
              {pode('CORP_MUDANCA_ORG', 'aprovar') && <><button className="primario" onClick={() => agir(sel, 'aprovar', {}, 'Aprovada.')}>Aprovar</button>
                <button className="perigo" onClick={() => setAcao({ tipo: 'recusar', texto: '' })}>Recusar</button></>}</>}
            {['APROVADA', 'AGENDADA'].includes(sel.estado) && <>
              {pode('CORP_MUDANCA_ORG', 'revalidar') && <button onClick={() => setAcao({ tipo: 'revalidar-acessos', usuarios: (sel.simulacao?.afetados ?? []).map((a: any) => a.usuario_id).filter((u: number) => !sel.acessos_revalidados.includes(u)) })}>Revalidar acessos</button>}
              {sel.estado === 'APROVADA' && pode('CORP_MUDANCA_ORG', 'aprovar') && <button onClick={() => agir(sel, 'agendar', {}, 'Agendada para a vigência.')}>Agendar</button>}
              {pode('CORP_MUDANCA_ORG', 'aprovar') && <button className="primario" onClick={() => agir(sel, 'efetivar', {}, 'Mudança vigente; versão do organograma publicada.')}>Efetivar</button>}</>}
            {['RASCUNHO', 'EM_ANALISE', 'APROVADA', 'AGENDADA'].includes(sel.estado) && pode('CORP_MUDANCA_ORG', 'incluir') && <button className="perigo" onClick={() => setAcao({ tipo: 'cancelar', texto: '' })}>Cancelar</button>}
          </div></div>
        <p>{sel.justificativa}</p>
        <h3>Mudanças</h3>
        <ol>{sel.mudancas.map((m: any, i: number) => <li key={i}>{descreve(m)}</li>)}</ol>
        {sel.simulacao && <>
          <h3>Simulação ({new Date(sel.simulacao.em).toLocaleString('pt-BR')})</h3>
          {sel.simulacao.erros.length > 0 ? <div className="erro">{sel.simulacao.erros.join('; ')}</div> : <div className="ok">Sem impedimentos. Áreas ativas: {sel.simulacao.areas_antes} → {sel.simulacao.areas_depois}.</div>}
          <table><thead><tr><th>Pessoa afetada</th><th>O que muda</th><th>Acesso revalidado</th></tr></thead>
            <tbody>{sel.simulacao.afetados.map((a: any) => <tr key={a.usuario_id}><td>{a.nome}</td><td>{a.motivos.join('; ')}</td>
              <td>{sel.acessos_revalidados.includes(a.usuario_id) ? 'sim' : <span className="status ABERTO">pendente</span>}</td></tr>)}</tbody></table>
        </>}
        {sel.pareceres.length > 0 && <><h3>Pareceres</h3>
          <table><thead><tr><th>Área</th><th>Parecerista</th><th>Resultado</th><th>Parecer</th></tr></thead>
            <tbody>{sel.pareceres.map((x: any, i: number) => <tr key={i}><td>{rotuloCodigo(x.area)}</td><td>{x.parecerista}</td>
              <td>{x.favoravel === null ? 'pendente' : x.favoravel ? 'favorável' : 'desfavorável'}</td><td>{x.texto ?? '—'}</td></tr>)}</tbody></table></>}
        <h3>Histórico</h3>
        <ul className="muted">{sel.historico.map((h: any, i: number) => <li key={i}>{new Date(h.em).toLocaleString('pt-BR')} — {h.usuario}: {h.acao}{h.detalhe ? ` (${h.detalhe})` : ''}</li>)}</ul>
      </div>}

      <h2 style={{ marginTop: 24 }}>Versões do organograma</h2>
      <table><thead><tr><th>Versão</th><th>Vigente de</th><th>até</th><th>Áreas ativas</th><th>Publicada por</th><th></th></tr></thead>
        <tbody>{versoes.map(v => <tr key={v.id}><td>{v.numero}</td><td>{dataBR(v.vigente_desde)}</td><td>{v.vigente_ate ? dataBR(v.vigente_ate) : 'atual'}</td><td>{v.areas}</td><td>{v.publicada_por}</td>
          <td>{v.numero > 1 && <button className="pequeno" onClick={async () => { try { setComp({ a: v.numero - 1, b: v.numero, dif: await api<any[]>(`/corporativo/organograma-versoes/comparar?a=${v.numero - 1}&b=${v.numero}`) }) } catch (e: any) { setErro(e.message) } }}>Comparar com a anterior</button>}</td></tr>)}</tbody></table>
      {versoes.length === 0 && <div className="vazio">A primeira versão é guardada quando a primeira mudança vigorar.</div>}

      {comp && <Modal titulo={`Versão ${comp.a} → ${comp.b}`} onFechar={() => setComp(null)}>
        <table><thead><tr><th>Área</th><th>Mudança</th><th>Detalhe</th></tr></thead>
          <tbody>{comp.dif.map((d, i) => <tr key={i}><td>{d.area}</td><td>{d.mudanca}</td><td>{d.detalhe}</td></tr>)}</tbody></table>
        {comp.dif.length === 0 && <div className="vazio">Sem diferenças.</div>}
      </Modal>}

      {form && <FormProposta form={form} setForm={setForm} areas={areas} usuarios={usuarios} filiais={filiais} descreve={descreve}
        salvar={() => exec(() => form.id ? api(`${B}/${form.id}`, { method: 'PUT', body: form }) : api(B, { body: form }), 'Proposta salva.').then(r => r && setForm(null))} />}

      {acao && sel && <Modal titulo={rotuloCodigo(acao.tipo.replace('-', '_'))} onFechar={() => setAcao(null)} estreito>
        {acao.tipo === 'solicitar-parecer' && <>
          <label>Área<select value={acao.area} onChange={e => setAcao({ ...acao, area: e.target.value })}>{['JURIDICO', 'FISCAL', 'RH', 'SEGURANCA', 'CONTROLADORIA'].map(a => <option key={a} value={a}>{rotuloCodigo(a)}</option>)}</select></label>
          <label>Parecerista<select value={acao.parecerista_id} onChange={e => setAcao({ ...acao, parecerista_id: Number(e.target.value) })}><option value="">—</option>
            {usuarios.filter(u => u.id !== sel.solicitante_id).map(u => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label></>}
        {acao.tipo === 'parecer' && <label className="check"><input type="checkbox" checked={acao.favoravel} onChange={e => setAcao({ ...acao, favoravel: e.target.checked })} />Favorável</label>}
        {acao.tipo === 'revalidar-acessos' && <>
          <p className="muted">Confirme que os acessos de cada pessoa foram revistos para a nova estrutura.</p>
          {(sel.simulacao?.afetados ?? []).map((a: any) => <label key={a.usuario_id} className="check"><input type="checkbox" checked={acao.usuarios.includes(a.usuario_id)}
            onChange={e => setAcao({ ...acao, usuarios: e.target.checked ? [...acao.usuarios, a.usuario_id] : acao.usuarios.filter((x: number) => x !== a.usuario_id) })} />{a.nome} — {a.motivos.join('; ')}</label>)}</>}
        {['parecer', 'recusar', 'cancelar'].includes(acao.tipo) && <label>{acao.tipo === 'parecer' ? 'Parecer' : 'Motivo'} (10+ caracteres)<textarea rows={3} value={acao.texto} onChange={e => setAcao({ ...acao, texto: e.target.value })} /></label>}
        <div className="botoes"><button className="primario" onClick={async () => { const { tipo, ...d } = acao; if (await agir(sel, tipo, d)) setAcao(null) }}>Confirmar</button></div>
      </Modal>}
    </>
  )
}

function FormProposta({ form, setForm, areas, usuarios, filiais, descreve, salvar }: any) {
  const [m, setM] = useState<any>({ acao: form.tipo === 'SOCIETARIA' ? 'RAZAO_SOCIAL' : 'CRIAR', tipo: 'SETOR' })
  const acoes = form.tipo === 'SOCIETARIA' ? { ...ACOES_SOC, ...ACOES_ORG } : ACOES_ORG
  const selArea = (campo: string, rotulo: string) => <label>{rotulo}<select value={m[campo] ?? ''} onChange={e => setM({ ...m, [campo]: Number(e.target.value) || null })}><option value="">—</option>
    {areas.filter((a: any) => a.ativo !== false).map((a: any) => <option key={a.id} value={a.id}>{a.codigo} — {a.nome}</option>)}</select></label>
  const selUsuario = (campo: string, rotulo: string) => <label>{rotulo}<select value={m[campo] ?? ''} onChange={e => setM({ ...m, [campo]: Number(e.target.value) || null })}><option value="">—</option>
    {usuarios.map((u: any) => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
  return <Modal titulo={form.id ? 'Editar proposta' : 'Nova proposta'} onFechar={() => setForm(null)} largo>
    <div className="form">
      <label>Tipo<select value={form.tipo} disabled={!!form.id} onChange={e => setForm({ ...form, tipo: e.target.value, mudancas: [] })}><option value="ORGANIZACIONAL">Organizacional</option><option value="SOCIETARIA">Societária</option></select></label>
      <label>Vigência<input type="date" value={form.vigencia} onChange={e => setForm({ ...form, vigencia: e.target.value })} /></label>
      <label className="span2">Título<input value={form.titulo} onChange={e => setForm({ ...form, titulo: e.target.value })} /></label>
      <label className="span4">Justificativa (15+ caracteres)<textarea rows={2} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
    </div>
    <h3>Mudanças</h3>
    <ol>{form.mudancas.map((x: any, i: number) => <li key={i}>{descreve(x)} <button className="pequeno perigo" onClick={() => setForm({ ...form, mudancas: form.mudancas.filter((_: any, j: number) => j !== i) })}>remover</button></li>)}</ol>
    <div className="form">
      <label>Ação<select value={m.acao} onChange={e => setM({ acao: e.target.value, tipo: 'SETOR' })}>{Object.entries(acoes).map(([k, v]) => <option key={k} value={k}>{v as string}</option>)}</select></label>
      {m.acao === 'CRIAR' && <>
        <label>Código<input value={m.codigo ?? ''} onChange={e => setM({ ...m, codigo: e.target.value.toUpperCase() })} /></label>
        <label>Nome<input value={m.nome ?? ''} onChange={e => setM({ ...m, nome: e.target.value })} /></label>
        <label>Tipo<select value={m.tipo} onChange={e => setM({ ...m, tipo: e.target.value })}>{['PRESIDENCIA', 'DIRETORIA', 'GERENCIA', 'COORDENACAO', 'SETOR', 'EQUIPE'].map(t => <option key={t}>{t}</option>)}</select></label>
        {selArea('pai_id', 'Área superior')}
        <label>ou código de área criada nesta proposta<input value={m.pai_codigo ?? ''} onChange={e => setM({ ...m, pai_codigo: e.target.value.toUpperCase() })} /></label>
        {selUsuario('chefe_id', 'Chefe')}{selUsuario('substituto_id', 'Substituto')}</>}
      {['MOVER', 'RENOMEAR', 'CHEFIA', 'INATIVAR'].includes(m.acao) && selArea('no_id', 'Área')}
      {m.acao === 'MOVER' && selArea('pai_id', 'Nova área superior')}
      {m.acao === 'RENOMEAR' && <label>Nome novo<input value={m.nome ?? ''} onChange={e => setM({ ...m, nome: e.target.value })} /></label>}
      {m.acao === 'CHEFIA' && <>{selUsuario('chefe_id', 'Chefe')}{selUsuario('substituto_id', 'Substituto')}</>}
      {m.acao in ACOES_SOC && <label>Filial<select value={m.filial_id ?? ''} onChange={e => setM({ ...m, filial_id: Number(e.target.value) || null })}><option value="">—</option>
        {filiais.map((f: any) => <option key={f.id} value={f.id}>{f.codigo} — {f.razao_social}</option>)}</select></label>}
      {m.acao in ACOES_SOC && m.acao !== 'INATIVAR_FILIAL' && <label>Novo valor<input value={m.valor ?? ''} onChange={e => setM({ ...m, valor: e.target.value })} /></label>}
    </div>
    <div className="botoes"><button onClick={() => { setForm({ ...form, mudancas: [...form.mudancas, m] }); setM({ acao: m.acao, tipo: 'SETOR' }) }}>Incluir mudança</button>
      <button className="primario" onClick={salvar}>Salvar</button></div>
  </Modal>
}
