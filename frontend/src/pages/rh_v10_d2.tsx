// claude-2 — V10 pacote D2: Meu espaço (início, jornada, documentos, perfil), ponto via REP, proposta de escala,
// lacunas com sugestão de curso, calibração e sucessão, elegibilidade SST e impacto de inativar filial.
import { useCallback, useEffect, useState } from 'react'
import { api, baixar, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { rotuloCodigo } from '../rotulos'

const hora = (s?: string | null) => (s ? s.slice(11, 16) : '')
const BATIDAS: Record<string, string> = { ENTRADA: 'Entrada', SAIDA_ALMOCO: 'Saída para o almoço', VOLTA_ALMOCO: 'Volta do almoço', SAIDA: 'Saída', EXTRA: 'Batida extra' } // claude-2 — ponto facial

function useCarga<T = any>(path: string | null, inicial: T) {
  const [dados, setDados] = useState<T>(inicial)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    if (!path) return
    api<T>(path).then(d => { setDados(d); setErro('') }).catch(e => setErro(e.message))
  }, [path])
  useEffect(() => { carregar() }, [carregar])
  return { dados, erro, setErro, carregar }
}

const Aviso = ({ texto }: { texto: string }) => (texto ? <div className="erro">{texto}</div> : null)

// ---- MEU-T01: início do Meu espaço ----------------------------------------------------------------------------------
export function MeuEspacoInicio() {
  const { dados: d, erro } = useCarga<any>('/folha/meu-espaco', null)
  const [widgets, setWidgets] = useState<Record<string, boolean>>(() => {
    try { return JSON.parse(localStorage.getItem('meu_espaco_widgets') || '{}') } catch { return {} }
  })
  const alternar = (k: string) => {
    const novo = { ...widgets, [k]: !(widgets[k] ?? true) }
    setWidgets(novo); localStorage.setItem('meu_espaco_widgets', JSON.stringify(novo))
  }
  const ver = (k: string) => widgets[k] ?? true
  if (!d) return <><div className="topo"><h1>Meu espaço</h1></div><Aviso texto={erro} /></>
  return <>
    <div className="topo"><h1>Olá, {d.usuario.nome}</h1></div>
    <p className="muted">{d.empresa}{d.filial ? ` · ${d.filial}` : ''}{d.colaborador ? ` · ${d.colaborador.cargo} · ${d.colaborador.departamento}` : ''}</p>
    {d.aviso && <div className="aviso">{d.aviso}</div>}
    <div className="filtros">
      {[['jornada', 'Jornada'], ['tarefas', 'Tarefas'], ['avisos', 'Avisos']].map(([k, r]) =>
        <label key={k}><input type="checkbox" checked={ver(k)} onChange={() => alternar(k)} /> {r}</label>)}
    </div>
    <div className="cards">
      {ver('jornada') && <div className="card kpi"><div className="rotulo">Minha escala</div>
        <div className="valor">{d.escala ? d.escala.codigo : '—'}</div>
        <div className="variacao">{d.escala ? `${d.escala.descricao} · ${d.escala.carga_semanal} h/semana` : 'Sem escala vigente'}</div>
        {d.ferias[0] && <div className="variacao">Férias: {dataBR(d.ferias[0].inicio)} a {dataBR(d.ferias[0].fim)}</div>}
        <a href="/meu-espaco/jornada">Ver jornada e registrar ponto</a></div>}
      {ver('tarefas') && <div className="card kpi"><div className="rotulo">Próximas tarefas</div>
        <div className="valor">{d.tarefas.length}</div>
        {d.tarefas.map((t: any, i: number) => <div key={i} className="variacao">{t.titulo ?? t.descricao ?? t.tipo}</div>)}
        <a href="/workflow/tarefas">Abrir central de tarefas</a></div>}
      {ver('avisos') && <div className="card kpi"><div className="rotulo">Avisos não lidos</div>
        <div className="valor">{d.notificacoes.length}</div>
        {d.notificacoes.map((n: any) => <div key={n.id} className="variacao">{n.titulo}</div>)}
        <a href="/meu-espaco/avisos">Ver todos</a></div>}
    </div>
    <p><a href="/meu-espaco/documentos">Meus documentos</a> · <a href="/meu-espaco/perfil">Meu perfil e acessos</a></p>
  </>
}

// ---- MEU-T06 + MEU-T03: jornada, ausências e registro de ponto pelo canal do REP --------------------------------------
// claude-2 — o mês do colaborador: o que passou da jornada fica em vermelho (prévia; a apuração oficial é do RH)
const hm = (min: number) => { const m = Math.abs(Math.round(min)); return `${min < 0 ? '-' : ''}${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}` }
function JornadaDoMes({ m }: { m: any }) {
  return <div className="card"><h3>Este mês</h3>
    <div className="cards">
      <div className={`kpi${m.saldo < 0 ? ' alerta' : ''}`}><span className="rotulo">{m.banco ? 'Banco de horas' : 'Saldo de horas'}</span><span className="valor">{hm(m.saldo)}</span></div>
      <div className={`kpi${m.atrasos ? ' alerta' : ''}`}><span className="rotulo">Atrasos</span><span className="valor">{m.atrasos ? `${m.atrasos}× · ${hm(m.atraso)}` : '0'}</span></div>
      <div className="kpi"><span className="rotulo">Horas a mais</span><span className="valor">{hm(m.extra)}</span></div>
      <div className={`kpi${m.acima_limite ? ' alerta' : ''}`}><span className="rotulo">Acima do limite (2h/dia)</span><span className="valor">{hm(m.acima_limite)}</span></div>
      <div className={`kpi${m.faltas ? ' alerta' : ''}`}><span className="rotulo">Faltas</span><span className="valor">{m.faltas}</span></div>
    </div>
    {m.dias.length > 0 && <ul className="muted">{m.dias.map((d: any) => <li key={d.data} className={d.atraso || d.acima_limite || d.falta || d.entrada_atrasada ? 'vencido' : ''}>
      {dataBR(d.data)}: {d.falta ? 'falta' : [d.entrada_atrasada ? `entrada ${hm(d.entrada_atrasada)} atrasada` : '', d.atraso ? `faltaram ${hm(d.atraso)}` : '', d.acima_limite ? `${hm(d.acima_limite)} acima do limite` : ''].filter(Boolean).join(', ')}</li>)}</ul>}
    <p className="muted">Prévia pelas batidas do tablet. Para corrigir uma batida esquecida, peça o reajuste; a apuração oficial do mês é feita pelo RH.</p>
  </div>
}

export function MinhaJornada() {
  const { dados: j, erro: e1 } = useCarga<any>('/folha/portal/jornada', null)
  const canal = useCarga<any>('/folha/ponto/rep/estado', null)
  const comp = useCarga<any[]>('/folha/portal/ponto/comprovantes', [])
  const facial = useCarga<any>('/folha/ponto-facial/meu', null)  // claude-2 — ponto facial: o dia pelas 4 batidas
  const pf = facial.dados?.ativo && facial.dados?.vinculado ? facial.dados : null
  const [online, setOnline] = useState(navigator.onLine)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false)
    window.addEventListener('online', on); window.addEventListener('offline', off)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off) }
  }, [])
  const registrar = async () => {
    setErro(''); setMsg('')
    try {
      // a hora NÃO vai do navegador: o registrador informa. A chave evita duplicar com duplo clique.
      const t: any = await api('/folha/portal/ponto/tentativas', { body: { chave: crypto.randomUUID() } })
      setMsg(t.estado === 'CONFIRMADA' ? `Marcação confirmada às ${hora(t.confirmada_em)}.` : 'Registro enviado; aguardando confirmação do relógio.')
      comp.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const consultar = async (t: any) => {
    try { await api(`/folha/portal/ponto/tentativas/${t.id}/consultar`, { method: 'POST' }); comp.carregar() } catch (e: any) { setErro(e.message) }
  }
  if (!j) return <><div className="topo"><h1>Minha jornada</h1></div><Aviso texto={e1} /></>
  if (!j.vinculado) return <><div className="topo"><h1>Minha jornada</h1></div><div className="aviso">{j.aviso}</div></>
  const estado = !online ? 'OFFLINE' : (canal.dados?.estado ?? '—')
  return <>
    <div className="topo"><h1>Minha jornada</h1></div>
    <Aviso texto={erro || canal.erro} />
    {j.escala ? <div className="card"><h2>{j.escala.descricao} ({j.escala.codigo})</h2>
      <p className="muted">{j.escala.carga_semanal} h por semana · intervalo de {j.escala.intervalo_minutos} min</p>
      <div className="tabela"><table><thead><tr><th>Dia</th><th>Entrada</th><th>Saída</th></tr></thead>
        <tbody>{j.escala.dias.map((d: any) => <tr key={d.dia}><td>{d.dia}</td><td>{d.entrada ?? '—'}</td><td>{d.saida ?? '—'}</td></tr>)}</tbody></table></div>
    </div> : <div className="vazio">Sem escala vigente. Fale com o RH.</div>}
    {j.proxima_escala && <p className="muted">Troca de escala em {dataBR(j.proxima_escala.inicio)}: {j.proxima_escala.escala.descricao}</p>}
    <h2>Ausências programadas</h2>
    <div className="tabela"><table><thead><tr><th>Tipo</th><th>De</th><th>Até</th></tr></thead><tbody>
      {j.ferias.map((f: any, i: number) => <tr key={`f${i}`}><td>Férias</td><td>{dataBR(f.inicio)}</td><td>{dataBR(f.fim)}</td></tr>)}
      {j.afastamentos.map((a: any, i: number) => <tr key={`a${i}`}><td>{rotuloCodigo(a.tipo)}</td><td>{dataBR(a.inicio)}</td><td>{dataBR(a.retorno)}</td></tr>)}
    </tbody></table>{!j.ferias.length && !j.afastamentos.length && <div className="vazio">Nenhuma ausência programada.</div>}</div>
    {pf ? <>{/* claude-2 — ponto facial: o ponto é batido no tablet da empresa; aqui o colaborador acompanha o dia */}
      <h2>Ponto de hoje</h2>
      <p className="muted">O ponto é batido no <b>tablet da empresa</b>, pelo rosto. Almoço de {pf.hoje.intervalo.minutos} min. A hora válida é a do relógio (REP).</p>
      <div className="fp-slots">{pf.hoje.batidas.map((b: any) => <div key={b.tipo} className={`fp-slot${b.tipo === pf.hoje.proxima ? ' proxima' : ''}`}>
        <span className="fp-slot-rotulo">{b.rotulo}</span><span className="fp-hora">{b.hora ? hora(b.hora) : '—'}</span>
        {b.origem === 'REAJUSTE' && <span className="muted fp-slot-obs">reajuste: {rotuloCodigo(b.estado)}</span>}</div>)}</div>
      {pf.jornada_mes && !pf.jornada_mes.sem_jornada && <JornadaDoMes m={pf.jornada_mes} />}{/* claude-2 */}
      <p><a href="/meu-espaco/ponto-facial">{pf.cadastrado ? 'Ver meus últimos dias e pedir reajuste de batida esquecida (+)' : 'Cadastrar meu rosto para bater o ponto no tablet'}</a></p>
    </> : <>
    <h2>Registrar ponto</h2>
    <p className="muted">Canal do relógio de ponto: <b>{rotuloCodigo(estado)}</b>. A hora válida é a do relógio (REP), não a do seu aparelho; o comprovante só aparece depois da confirmação.</p>
    <div className="botoes"><button className="primario" disabled={estado !== 'ONLINE'} onClick={registrar}>Registrar ponto agora</button></div>
    </>}
    {msg && <div className="ok">{msg}</div>}
    <h2>Comprovantes</h2>
    <div className="tabela"><table><thead><tr><th>Quando</th><th>Batida</th><th>Situação</th><th>Comprovante</th><th></th></tr></thead><tbody>
      {comp.dados.map((t: any) => <tr key={t.id}><td>{dataBR(t.hora_rep ?? t.criada_em)} {hora(t.hora_rep ?? t.criada_em)}</td>
        <td>{BATIDAS[t.tipo_batida] ?? '—'}{t.origem === 'TABLET' ? <div className="muted">no tablet, pelo rosto</div> : t.origem === 'ROSTO' ? <div className="muted">pelo rosto</div> : null}</td>
        <td><span className="status">{rotuloCodigo(t.estado)}</span></td>
        <td>{t.comprovante_ref ?? '—'}{t.nsr && <div className="muted">NSR {t.nsr}</div>}</td><td className="acoes">{t.estado !== 'CONFIRMADA' && <button className="pequeno" onClick={() => consultar(t)}>Consultar</button>}</td></tr>)}
    </tbody></table>{!comp.dados.length && <div className="vazio">Nenhuma batida registrada ainda.</div>}</div>
  </>
}

// ---- V10-MEU-07: meus documentos -----------------------------------------------------------------------------------
export function MeusDocumentos() {
  const { dados: d, erro, setErro, carregar } = useCarga<any>('/folha/portal/documentos', null)
  const ciente = async (c: any) => {
    try { await api(`/folha/portal/comunicados/${c.id}/ciencia`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
  }
  if (!d) return <><div className="topo"><h1>Meus documentos</h1></div><Aviso texto={erro} /></>
  return <>
    <div className="topo"><h1>Meus documentos</h1></div>
    <Aviso texto={erro} />
    <h2>Pendências</h2>
    <div className="tabela"><table><thead><tr><th>Item</th><th>O que fazer</th></tr></thead><tbody>
      {d.politicas_pendentes.map((p: any) => <tr key={`p${p.politica_id}`}><td>Política {p.codigo}: {p.titulo}</td><td><a href="/portal/politicas">Ler e dar ciência</a></td></tr>)}
      {d.assinaturas.map((a: any) => <tr key={`a${a.envelope_id}`}><td>Assinatura: {a.titulo}</td><td>Até {dataBR(a.prazo)} · <a href="/documentos/assinaturas">Assinar</a></td></tr>)}
      {d.comunicados.filter((c: any) => !c.ciente).map((c: any) => <tr key={`c${c.id}`}><td>Comunicado: {c.titulo}</td>
        <td className="acoes"><button className="pequeno" onClick={() => ciente(c)}>Estou ciente</button></td></tr>)}
    </tbody></table>
      {!d.politicas_pendentes.length && !d.assinaturas.length && d.comunicados.every((c: any) => c.ciente) && <div className="vazio">Nada pendente.</div>}</div>
    <h2>Comunicados do RH</h2>
    {d.comunicados.map((c: any) => <div className="card" key={c.id}><b>{c.titulo}</b> <span className="muted">{dataBR(c.publicado_em)}{c.ciente ? ' · ciente' : ''}</span><p>{c.texto}</p></div>)}
    <h2>Holerites</h2>
    <div className="tabela"><table><thead><tr><th>Competência</th><th>Tipo</th></tr></thead><tbody>
      {d.holerites.map((h: any) => <tr key={h.id}><td>{String(h.mes).padStart(2, '0')}/{h.ano}</td><td>{rotuloCodigo(h.tipo)}</td></tr>)}
    </tbody></table>{!d.holerites.length && <div className="vazio">Nenhum holerite publicado.</div>}
      <p><a href="/folha/portal">Abrir holerite no portal do colaborador</a></p></div>
    <h2>Informes de rendimentos</h2>
    {(d.informes_rendimentos || []).map((i: any) => <p key={i.id}>{i.titulo} · <button onClick={() => baixar(`/folha/dossie-documentos/${i.id}/arquivo`, { nome: i.arquivo }).catch(e => setErro(e.message))}>Baixar</button></p>)}
    {!d.informes_rendimentos?.length && <p className="muted">Nenhum informe publicado pelo DP.</p>}
  </>
}

// ---- MEU-T12: meu perfil e acessos ---------------------------------------------------------------------------------
const PERFIL_IDIOMAS: Record<string, Record<string, string>> = {
  "en-US": {
    "Meu perfil e acessos": "My profile and access",
    "Solicitar acesso": "Request access",
    "Idioma": "Language",
    "Perfis de acesso": "Access profiles",
    "Sistema": "System",
    "Perfil": "Profile",
    "O que posso fazer": "What I can do",
    "Recurso": "Resource",
    "Ações": "Actions",
    "Sessões ativas": "Active sessions",
    "Início": "Started",
    "Último uso": "Last used",
    "Escolha": "Choose",
    "Justificativa": "Reason",
    "Enviar pedido": "Send request",
    "Seu gestor (pelo organograma) e a Segurança decidem. Você não aprova o próprio acesso.": "Your manager and Security decide. You cannot approve your own access.",
    "Segundo fator ainda não contratado": "Second factor has not been contracted yet",
    "Abrir Meu MFA": "Open my MFA",
    "Segundo fator (MFA)": "Second factor (MFA)",
    "Para corrigir seus dados cadastrais, abra uma solicitação no portal.": "To correct your personal details, open a request in the portal.",
    "Solicitar alteração cadastral": "Request a personal data change",
    "Pedido enviado ao seu gestor. A concessão depende de aprovação.": "Request sent to your manager. Access requires approval."
  },
  "es-ES": {
    "Meu perfil e acessos": "Mi perfil y accesos",
    "Solicitar acesso": "Solicitar acceso",
    "Idioma": "Idioma",
    "Perfis de acesso": "Perfiles de acceso",
    "Sistema": "Sistema",
    "Perfil": "Perfil",
    "O que posso fazer": "Qué puedo hacer",
    "Recurso": "Recurso",
    "Ações": "Acciones",
    "Sessões ativas": "Sesiones activas",
    "Início": "Inicio",
    "Último uso": "Último uso",
    "Escolha": "Elija",
    "Justificativa": "Justificación",
    "Enviar pedido": "Enviar solicitud",
    "Seu gestor (pelo organograma) e a Segurança decidem. Você não aprova o próprio acesso.": "Su responsable y Seguridad deciden. No puede aprobar su propio acceso.",
    "Segundo fator ainda não contratado": "Segundo factor todavía no contratado",
    "Abrir Meu MFA": "Abrir mi MFA",
    "Segundo fator (MFA)": "Segundo factor (MFA)",
    "Para corrigir seus dados cadastrais, abra uma solicitação no portal.": "Para corregir sus datos personales, abra una solicitud en el portal.",
    "Solicitar alteração cadastral": "Solicitar cambio de datos",
    "Pedido enviado ao seu gestor. A concessão depende de aprovação.": "Solicitud enviada a su responsable. El acceso requiere aprobación."
  }
}

export function MeuPerfil() {
  const { dados: p, erro, setErro, carregar } = useCarga<any>('/folha/portal/perfil', null)
  const perfis = useCarga<any[]>('/perfis', [])
  const [form, setForm] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const t = (texto: string) => PERFIL_IDIOMAS[p?.idioma]?.[texto] || texto
  const idioma = async (v: string) => {
    try { await api('/folha/portal/perfil/idioma', { method: 'PUT', body: { idioma: v } }); carregar() } catch (e: any) { setErro(e.message) }
  }
  const pedir = async () => {
    try {
      const r: any = await api('/folha/portal/perfil/solicitar-acesso', { body: { perfil_id: Number(form.perfil_id), justificativa: form.justificativa } })
      setMsg(`${r.numero}: ${t("Pedido enviado ao seu gestor. A concessão depende de aprovação.")}`); setForm(null)
    } catch (e: any) { setErro(e.message) }
  }
  if (!p) return <><div className="topo"><h1>{t('Meu perfil e acessos')}</h1></div><Aviso texto={erro} /></>
  return <>
    <div className="topo"><h1>{t('Meu perfil e acessos')}</h1>
      <div className="botoes"><button onClick={() => setForm({ perfil_id: '', justificativa: '' })}>{t('Solicitar acesso')}</button></div></div>
    <Aviso texto={erro} />{msg && <div className="ok">{msg}</div>}
    <p className="muted">{p.usuario.nome} · {p.usuario.email}{p.colaborador ? ` · colaborador ${p.colaborador}` : ''}</p>
    <label>{t('Idioma')} <select value={p.idioma} onChange={e => idioma(e.target.value)}>{p.idiomas.map((i: string) => <option key={i}>{i}</option>)}</select></label>
    <h2>{t('Perfis de acesso')}</h2>
    <div className="tabela"><table><thead><tr><th>{t('Sistema')}</th><th>{t('Perfil')}</th></tr></thead><tbody>
      {p.acessos.map((a: any, i: number) => <tr key={i}><td>{rotuloCodigo(a.sistema)}</td><td>{a.perfil}</td></tr>)}</tbody></table></div>
    <h2>{t('O que posso fazer')}</h2>
    <div className="tabela"><table><thead><tr><th>{t('Recurso')}</th><th>{t('Ações')}</th></tr></thead><tbody>
      {Object.entries(p.permissoes).map(([r, a]: any) => <tr key={r}><td>{rotuloCodigo(r)}</td><td>{a.join(', ')}</td></tr>)}</tbody></table></div>
    <h2>{t('Sessões ativas')}</h2>
    <div className="tabela"><table><thead><tr><th>{t('Início')}</th><th>{t('Último uso')}</th><th>IP</th></tr></thead><tbody>
      {p.sessoes.map((s: any) => <tr key={s.id}><td>{dataBR(s.criada_em)} {hora(s.criada_em)}</td><td>{hora(s.ultimo_uso)}</td><td>{s.ip}</td></tr>)}</tbody></table></div>
    <p className="muted">{t('Segundo fator (MFA)')}: {p.mfa.disponivel ? '✓' : t(p.mfa.motivo)}. <a href="/seguranca/mfa">{t('Abrir Meu MFA')}</a> · {t('Para corrigir seus dados cadastrais, abra uma solicitação no portal.')} <a href="/portal">{t('Solicitar alteração cadastral')}</a></p>
    {form && <Modal titulo={t("Solicitar acesso")} onFechar={() => setForm(null)}>
      <div className="campos">
        <label>{t('Perfil')} <select value={form.perfil_id} onChange={e => setForm({ ...form, perfil_id: e.target.value })}>
          <option value="">{t('Escolha')}</option>{perfis.dados.filter((x: any) => x.ativo).map((x: any) => <option key={x.id} value={x.id}>{x.nome} ({rotuloCodigo(x.sistema)})</option>)}</select></label>
        <label>{t('Justificativa')} <textarea rows={3} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
      </div>
      <p className="muted">{t('Seu gestor (pelo organograma) e a Segurança decidem. Você não aprova o próprio acesso.')}</p>
      <div className="botoes"><button className="primario" onClick={pedir}>{t('Enviar pedido')}</button></div>
    </Modal>}
  </>
}

// ---- ponto via REP: registradores, pendências e apuração (DP) ---------------------------------------------------------
// claude-2 — tipos de relógio em português; só o piloto tem conector hoje (os outros dependem de contratar o fornecedor)
const TIPO_RELOGIO: Record<string, [string, string, boolean]> = {
  SIMULADO: ['Piloto do ERP (tablet)', 'Para começar a usar o ponto pelo tablet agora. Ainda não vale como ponto oficial.', true],
  'REP-P': ['REP-P (programa contratado)', 'Ponto oficial por programa registrado no INPI, com certificado digital. Precisa contratar o fornecedor.', false],
  'REP-C': ['REP-C (relógio físico)', 'Relógio de parede tradicional, certificado pelo Inmetro.', false],
  'REP-A': ['REP-A (alternativo)', 'Sistema alternativo permitido por acordo coletivo com o sindicato.', false],
}
const nomeFilial = (lista: any[], id: number) => { const f = lista.find(x => x.id === id); return f ? (f.nome_fantasia || f.razao_social) : id }
export function PontoRep() {
  const { pode } = useAuth()
  const reg = useCarga<any[]>('/folha/ponto/registradores', [])
  const pend = useCarga<any[]>('/folha/ponto/pendencias', [])
  const filiais = useCarga<any[]>('/filiais', [])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const salvar = async () => {
    try {
      await api('/folha/ponto/registradores', { body: { ...form, filial_id: Number(form.filial_id), endpoint: form.endpoint || null } })
      setForm(null); reg.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const decidir = async (p: any, aceitar: boolean) => {
    try { await api(`/folha/ponto/pendencias/${p.id}/decidir`, { body: { aceitar } }); pend.carregar() } catch (e: any) { setErro(e.message) }
  }
  const apurar = async () => {
    try { const r: any = await api('/folha/ponto/apurar-importadas', { method: 'POST' }); setMsg(`${r.apuracoes} apuração(ões) e ${r.avisos} aviso(s) ao colaborador.`) } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Relógios de ponto (REP)</h1>
      <div className="botoes">{pode('RH_APURACAO', 'calcular') && <button onClick={apurar}>Apurar marcações recentes</button>}
        {pode('RH_REGISTRADOR', 'incluir') && <button className="primario" onClick={() => { setErro(''); setForm({ filial_id: filiais.dados.length === 1 ? String(filiais.dados[0].id) : '', modalidade: 'SIMULADO', identificador: '', endpoint: '' }) }}>Novo relógio de ponto</button>}</div></div>
    <Aviso texto={erro || reg.erro} />{msg && <div className="ok">{msg}</div>}
    {/* claude-2 — explicação para o RH: cada empresa precisa de um relógio de ponto para o tablet registrar as batidas */}
    <p className="muted">Toda batida de ponto precisa ser registrada por um relógio de ponto (REP) da empresa. O tablet reconhece o rosto, e o relógio da filial é quem grava a batida com hora e número. Sem um relógio cadastrado, o tablet não registra ponto. Cada empresa (filial) precisa de um.</p>
    <div className="tabela"><table><thead><tr><th>Empresa</th><th>Tipo</th><th>Número</th><th>Situação</th></tr></thead><tbody>
      {reg.dados.map((r: any) => <tr key={r.id}><td>{nomeFilial(filiais.dados, r.filial_id)}</td><td>{TIPO_RELOGIO[r.modalidade]?.[0] ?? r.modalidade}</td><td>{r.identificador}</td>
        <td>{!r.ativo ? <span className="status CANCELADO">Desativado</span> : r.modalidade === 'SIMULADO' ? <span className="status APROVADO">Funcionando (piloto)</span> : <span className="status ABERTO">Aguardando o conector</span>}</td></tr>)}
    </tbody></table>{!reg.dados.length && <div className="vazio">Nenhum relógio de ponto cadastrado: os tablets ainda não registram batidas.</div>}</div>
    <h2>Marcações em pendência</h2>
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Motivo</th><th>Situação</th><th></th></tr></thead><tbody>
      {pend.dados.map((p: any) => <tr key={p.id}><td>{p.funcionario}</td><td>{p.motivo}</td><td>{rotuloCodigo(p.estado)}</td>
        <td className="acoes">{pode('RH_PONTO', 'aprovar') && p.estado === 'ABERTA' && <><button className="pequeno" onClick={() => decidir(p, true)}>Aceitar</button><button className="pequeno" onClick={() => decidir(p, false)}>Recusar</button></>}</td></tr>)}
    </tbody></table>{!pend.dados.length && <div className="vazio">Nenhuma pendência.</div>}</div>
    {form && <Modal titulo="Novo relógio de ponto" onFechar={() => setForm(null)}>{/* claude-2 — formulário simples para o RH */}
      {erro && <div className="erro">{erro}</div>}
      <div className="campos">
        <label>Empresa <select value={form.filial_id} onChange={e => setForm({ ...form, filial_id: e.target.value })}><option value="">Escolha a empresa</option>
          {filiais.dados.map((f: any) => <option key={f.id} value={f.id}>{f.nome_fantasia || f.razao_social}</option>)}</select></label>
        <fieldset className="campos"><legend>Tipo de relógio</legend>
          {Object.entries(TIPO_RELOGIO).map(([k, [nome, explica, pronto]]) => <label key={k} className="facial-aceite">
            <input type="radio" name="tipo-relogio" checked={form.modalidade === k} disabled={!pronto} onChange={() => setForm({ ...form, modalidade: k })} />
            <span><b>{nome}</b>{!pronto && ' (ainda não disponível)'}<br /><span className="muted">{explica}</span></span></label>)}
        </fieldset>
        {form.modalidade === 'SIMULADO'
          ? <p className="muted">O número do relógio é criado pelo sistema. As batidas ficam registradas no ERP com hora e número, mas ainda não valem como ponto oficial: para isso é preciso contratar o REP-P.</p>
          : <label>Número de fabricação do relógio <input value={form.identificador} maxLength={17} onChange={e => setForm({ ...form, identificador: e.target.value })} placeholder="Está na etiqueta do aparelho ou no contrato" /></label>}
      </div>
      <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button>
        <button className="primario" disabled={!form.filial_id} onClick={salvar}>Cadastrar relógio</button></div>
    </Modal>}
  </>
}

// ---- AUT-061: proposta de escala ---------------------------------------------------------------------------------------
export function PropostasEscala() {
  const { pode } = useAuth()
  const lista = useCarga<any[]>('/folha/propostas-escala', [])
  const escalas = useCarga<any[]>('/folha/escalas', [])
  const deps = useCarga<any[]>('/folha/departamentos', [])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const propor = async () => {
    try {
      await api('/folha/propostas-escala', { body: { escala_id: Number(form.escala_id), departamento_id: Number(form.departamento_id), inicio: form.inicio, fim: form.fim,
        quantidade: form.quantidade ? Number(form.quantidade) : null } })
      setForm(null); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const decidir = async (p: any, aprovar: boolean) => {
    try { await api(`/folha/propostas-escala/${p.id}/decidir`, { body: { aprovar } }); lista.carregar() } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Propostas de escala</h1>
      {pode('RH_ESCALAS', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setForm({ escala_id: '', departamento_id: '', inicio: hoje(7), fim: hoje(21), quantidade: '' })}>Propor escala</button></div>}</div>
    <Aviso texto={erro || lista.erro} />
    <p className="muted">O sistema sugere só quem está ativo, sem férias ou afastamento no período, com a competência exigida e respeitando as 11 horas de interjornada. A escala só vale quando outra pessoa aprova.</p>
    {lista.dados.map((p: any) => <div className="card" key={p.id}>
      <b>Proposta {p.id}</b> · {dataBR(p.inicio)} a {dataBR(p.fim)} · <span className="status">{rotuloCodigo(p.status)}</span>
      <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Proposta</th><th>Motivo</th></tr></thead><tbody>
        {p.itens.map((i: any) => <tr key={i.funcionario_id}><td>{i.nome}</td><td>{i.escalar ? 'Escalar' : 'Não escalar'}</td><td>{i.motivo ?? ''}</td></tr>)}</tbody></table></div>
      {p.status === 'RASCUNHO' && pode('RH_ESCALAS', 'alterar') && <div className="botoes"><button className="pequeno" onClick={() => decidir(p, true)}>Aprovar</button><button className="pequeno" onClick={() => decidir(p, false)}>Reprovar</button></div>}
    </div>)}
    {!lista.dados.length && <div className="vazio">Nenhuma proposta.</div>}
    {form && <Modal titulo="Propor escala" onFechar={() => setForm(null)}>
      <div className="campos">
        <label>Escala <select value={form.escala_id} onChange={e => setForm({ ...form, escala_id: e.target.value })}><option value="">Escolha</option>
          {escalas.dados.filter((x: any) => x.ativa).map((x: any) => <option key={x.id} value={x.id}>{x.codigo} - {x.descricao}</option>)}</select></label>
        <label>Departamento <select value={form.departamento_id} onChange={e => setForm({ ...form, departamento_id: e.target.value })}><option value="">Escolha</option>
          {deps.dados.map((x: any) => <option key={x.id} value={x.id}>{x.descricao}</option>)}</select></label>
        <label>Início <input type="date" value={form.inicio} onChange={e => setForm({ ...form, inicio: e.target.value })} /></label>
        <label>Fim <input type="date" value={form.fim} onChange={e => setForm({ ...form, fim: e.target.value })} /></label>
        <label>Quantas pessoas (opcional) <input type="number" min={1} value={form.quantidade} onChange={e => setForm({ ...form, quantidade: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={propor}>Gerar proposta</button></div>
    </Modal>}
  </>
}

// ---- AUT-005 / V10-PES-03: lacunas com cursos e trilhas sugeridos -----------------------------------------------------
export function LacunasSugestoes() {
  const lista = useCarga<any[]>('/desenvolvimento/lacunas-sugestoes', [])
  const [erro, setErro] = useState('')
  const [msg, setMsg] = useState('')
  const criar = async (l: any) => {
    try {
      const corpo = { ...l.pdi_pre_preenchido, acoes: l.pdi_pre_preenchido.acoes }
      const p: any = await api('/desenvolvimento/pdis', { body: corpo })
      setMsg(`PDI ${p.numero} criado em rascunho para ${l.funcionario}.`); lista.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Lacunas e sugestões de desenvolvimento</h1></div>
    <Aviso texto={erro || lista.erro} />{msg && <div className="ok">{msg}</div>}
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Competência</th><th>Nível</th><th>Sugestões</th><th></th></tr></thead><tbody>
      {lista.dados.map((l: any, i: number) => <tr key={i}><td>{l.funcionario}<br /><span className="muted">{l.cargo}</span></td><td>{l.competencia}</td>
        <td>{l.nivel_comprovado} de {l.nivel_esperado}</td>
        <td>{l.sugestoes.cursos.map((c: any) => <div key={`c${c.id}`}>Curso: {c.nome} ({c.carga_horaria} h)</div>)}
          {l.sugestoes.trilhas.map((t: any) => <div key={`t${t.id}`}>Trilha: {t.nome}</div>)}
          {!l.sugestoes.cursos.length && !l.sugestoes.trilhas.length && <span className="muted">Nada publicado para esta competência</span>}</td>
        <td className="acoes">{l.pdi ? <span className="status">PDI {l.pdi}</span>
          : l.pdi_pre_preenchido ? <button className="pequeno" onClick={() => criar(l)}>Criar PDI</button> : <span className="muted">Sem ciclo aberto</span>}</td></tr>)}
    </tbody></table>{!lista.dados.length && <div className="vazio">Nenhuma lacuna de competência.</div>}</div>
  </>
}

// ---- V10-PES-04: calibração e sucessão ---------------------------------------------------------------------------------
export function CalibracaoSucessao() {
  const ciclos = useCarga<any[]>('/desenvolvimento/desempenho/ciclos', [])
  const [ciclo, setCiclo] = useState('')
  const painel = useCarga<any>(ciclo ? `/desenvolvimento/desempenho/ciclos/${ciclo}/calibracao` : null, null)
  const suc = useCarga<any[]>('/desenvolvimento/sucessao', [])
  const [form, setForm] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const calibrar = async () => {
    try {
      await api(`/desenvolvimento/desempenho/participacoes/${form.id}/${form.impedimento ? 'impedimento' : 'calibrar'}`, { body: form.impedimento ? { motivo: form.justificativa } : { nota: Number(form.nota), potencial: form.potencial ? Number(form.potencial) : null, justificativa: form.justificativa } })
      setForm(null); painel.carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const concluir = async (id: number) => {
    try { await api(`/desenvolvimento/desempenho/participacoes/${id}/calibracao/concluir`, { method: 'POST' }); painel.carregar() } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Calibração e sucessão</h1></div>
    <Aviso texto={erro || painel.erro || suc.erro} />
    <label>Ciclo <select value={ciclo} onChange={e => setCiclo(e.target.value)}><option value="">Escolha</option>
      {ciclos.dados.map((c: any) => <option key={c.id} value={c.id}>{c.codigo} - {c.nome}</option>)}</select></label>
    {painel.dados && <>
      <p className="muted">{painel.dados.calibracao ? 'Este ciclo exige calibração antes da devolutiva.' : 'Este ciclo não exige calibração.'} O gestor avaliador e o avaliado não calibram a própria nota; a nota original e a justificativa ficam guardadas.</p>
      <div className="cards">{painel.dados.distribuicao.map((d: any) => <div className="card kpi" key={d.faixa}><div className="rotulo">{d.rotulo}</div><div className="valor">{d.quantidade}</div></div>)}</div>
      <h2>Matriz de desempenho e potencial</h2>
      <p className="muted">Desempenho: baixo abaixo de 3, médio de 3 a menos de 4, alto de 4 a 5. Potencial informado pelo comitê: 1 baixo, 2 médio, 3 alto. Sem potencial informado: {painel.dados.sem_potencial}.</p>
      <div className="cards">{(painel.dados.nove_caixas || []).map((c: any) => <div className="card kpi" key={`${c.desempenho}-${c.potencial}`}><div className="rotulo">Desempenho {c.desempenho} · potencial {c.potencial}</div><div className="valor">{c.quantidade}</div></div>)}</div>
      <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Situação</th><th>Nota do gestor</th><th>Nota final</th><th></th></tr></thead><tbody>
        {painel.dados.itens.map((i: any) => <tr key={i.id}><td>{i.funcionario}</td><td>{rotuloCodigo(i.status)}</td><td>{i.nota_original ?? i.nota_final}</td><td>{i.nota_final}</td>
          <td className="acoes">{i.status === 'CALIBRACAO' && <><button className="pequeno" disabled={i.impedido} onClick={() => setForm({ id: i.id, nota: i.nota_final, potencial: i.potencial ?? '', justificativa: '' })}>Calibrar</button>
            <button className="pequeno" disabled={i.impedido} onClick={() => concluir(i.id)}>Concluir calibração</button>
            <button className="pequeno" disabled={i.impedido} onClick={() => setForm({ id: i.id, impedimento: true, justificativa: '' })}>{i.impedido ? 'Impedido' : 'Declarar vínculo ou parentesco'}</button></>}</td></tr>)}
      </tbody></table></div></>}
    <h2>Sucessão por posição crítica</h2>
    <div className="tabela"><table><thead><tr><th>Posição</th><th>Sucessor</th><th>Prontidão</th><th>Horizonte</th><th>Situação</th></tr></thead><tbody>
      {suc.dados.map((s: any) => <tr key={s.id}><td>{s.cargo}</td><td>{s.sucessor}</td><td>{s.prontidao}%</td><td>{rotuloCodigo(s.horizonte)}</td><td>{rotuloCodigo(s.status)}</td></tr>)}
    </tbody></table>{!suc.dados.length && <div className="vazio">Nenhuma indicação de sucessor. Registre pela simulação de carreira do colaborador.</div>}</div>
    {form && <Modal titulo={form.impedimento ? 'Declarar impedimento' : 'Calibrar nota'} onFechar={() => setForm(null)}>
      <div className="campos">
        {!form.impedimento && <><label>Nota calibrada (1 a 5) <input type="number" step="0.1" min={1} max={5} value={form.nota} onChange={e => setForm({ ...form, nota: e.target.value })} /></label>
        <label>Potencial <select value={form.potencial} onChange={e => setForm({ ...form, potencial: e.target.value })}><option value="">Não informado</option><option value="1">Baixo</option><option value="2">Médio</option><option value="3">Alto</option></select></label></>}
        <label>Justificativa (mínimo 30 caracteres) <textarea rows={4} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={calibrar}>{form.impedimento ? 'Registrar impedimento' : 'Registrar calibração'}</button></div>
    </Modal>}
  </>
}

// ---- AUT-065 / V10-PES-05: elegibilidade SST ---------------------------------------------------------------------------
export function ElegibilidadeSST() {
  const { pode } = useAuth()
  const reqs = useCarga<any[]>('/folha/sst/requisitos', [])
  const [form, setForm] = useState<any | null>(null)
  const [consulta, setConsulta] = useState<any>({ funcionario_id: '', escopo: 'SERVICO', chave: '' })
  const [res, setRes] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const salvar = async () => {
    try { await api('/folha/sst/requisitos', { body: { ...form, norma: form.norma || null } }); setForm(null); reqs.carregar() } catch (e: any) { setErro(e.message) }
  }
  const consultar = async () => {
    try { setRes(await api(`/folha/sst/elegibilidade?funcionario_id=${consulta.funcionario_id}&escopo=${consulta.escopo}&chave=${encodeURIComponent(consulta.chave)}`)); setErro('') } catch (e: any) { setErro(e.message) }
  }
  return <>
    <div className="topo"><h1>Elegibilidade SST para campo e projetos</h1>
      {pode('RH_SST', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setForm({ escopo: 'SERVICO', chave: '', norma: '', exige_aso: true, exige_epi: false, descricao: '' })}>Novo requisito</button></div>}</div>
    <Aviso texto={erro || reqs.erro} />
    <p className="muted">Agenda, despacho e alocação de projeto só aceitam quem tem ASO apto vigente e a norma exigida válida. A resposta mostra apenas apto ou não apto e o motivo curto, nunca o laudo. A liberação de exceção é do SST, com motivo e no máximo 30 dias.</p>
    <div className="tabela"><table><thead><tr><th>Escopo</th><th>Chave</th><th>Norma</th><th>ASO</th><th>EPI</th><th>Descrição</th></tr></thead><tbody>
      {reqs.dados.map((r: any) => <tr key={r.id}><td>{rotuloCodigo(r.escopo)}</td><td>{r.chave}</td><td>{r.norma ?? '—'}</td><td>{r.exige_aso ? 'Sim' : 'Não'}</td><td>{r.exige_epi ? 'Sim' : 'Não'}</td><td>{r.descricao}</td></tr>)}
    </tbody></table>{!reqs.dados.length && <div className="vazio">Nenhum requisito cadastrado: todos são considerados aptos.</div>}</div>
    <h2>Consultar elegibilidade</h2>
    <div className="filtros">
      <label>Funcionário (id) <input value={consulta.funcionario_id} onChange={e => setConsulta({ ...consulta, funcionario_id: e.target.value })} /></label>
      <label>Escopo <select value={consulta.escopo} onChange={e => setConsulta({ ...consulta, escopo: e.target.value })}>{['SERVICO', 'CATEGORIA', 'PROJETO', 'PAPEL', 'CENTRO'].map(x => <option key={x}>{x}</option>)}</select></label>
      <label>Chave <input value={consulta.chave} onChange={e => setConsulta({ ...consulta, chave: e.target.value })} /></label>
      <button onClick={consultar}>Consultar</button>
    </div>
    {res && <div className={res.apto ? 'ok' : 'erro'}>{res.apto ? (res.liberado_por_excecao ? 'Apto por liberação de exceção do SST' : 'Apto') : `Não apto: ${res.motivos.join('; ')}`}</div>}
    {form && <Modal titulo="Novo requisito de SST" onFechar={() => setForm(null)}>
      <div className="campos">
        <label>Escopo <select value={form.escopo} onChange={e => setForm({ ...form, escopo: e.target.value })}>{['SERVICO', 'CATEGORIA', 'PROJETO', 'PAPEL', 'CENTRO'].map(x => <option key={x}>{x}</option>)}</select></label>
        <label>Chave (id do serviço/projeto, categoria ou papel) <input value={form.chave} onChange={e => setForm({ ...form, chave: e.target.value })} /></label>
        <label>Norma exigida (ex.: NR-35) <input value={form.norma} onChange={e => setForm({ ...form, norma: e.target.value })} /></label>
        <label><input type="checkbox" checked={form.exige_aso} onChange={e => setForm({ ...form, exige_aso: e.target.checked })} /> Exige ASO apto vigente</label>
        <label><input type="checkbox" checked={form.exige_epi} onChange={e => setForm({ ...form, exige_epi: e.target.checked })} /> Exige EPI entregue</label>
        <label>Descrição <input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar</button></div>
    </Modal>}
  </>
}

// ---- V10-CAD-04: impacto de inativar filial ------------------------------------------------------------------------------
export function ImpactoFilial() {
  const filiais = useCarga<any[]>('/filiais', [])
  const [id, setId] = useState('')
  const imp = useCarga<any>(id ? `/corporativo/filiais/${id}/impacto-inativacao` : null, null)
  const nomes: Record<string, string> = { contratos_vigentes: 'Contratos vigentes', titulos_abertos: 'Títulos abertos', ordens_de_compra_abertas: 'Ordens de compra abertas', itens_com_saldo_em_estoque: 'Itens com saldo em estoque' }
  return <>
    <div className="topo"><h1>Impacto de inativar uma filial</h1></div>
    <Aviso texto={imp.erro || filiais.erro} />
    <label>Filial <select value={id} onChange={e => setId(e.target.value)}><option value="">Escolha</option>
      {filiais.dados.map((f: any) => <option key={f.id} value={f.id}>{f.codigo} - {f.razao_social}</option>)}</select></label>
    {imp.dados && <>
      <div className="cards">{Object.entries(imp.dados.pendencias).map(([k, v]: any) => <div className={`card kpi${v ? ' alerta' : ''}`} key={k}><div className="rotulo">{nomes[k]}</div><div className="valor">{v}</div></div>)}</div>
      <div className={imp.dados.pode_inativar ? 'ok' : 'erro'}>{imp.dados.pode_inativar ? 'Sem pendências: a filial pode ser inativada.' : 'Há pendências. A inativação exige uma mudança societária (Mudanças organizacionais) com a exceção justificada.'}</div></>}
  </>
}
