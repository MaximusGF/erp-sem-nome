import { useCallback, useEffect, useState } from 'react'
import { api, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Domínio 14 (demais telas): universidade e trilhas, capacidade, carreira, onboarding, ciclo de desempenho,
 *  Pessoas 360, vagas (perfil e LGPD) e SST (CAT e exposições). */
const D = '/desenvolvimento'

function useCarga<T>(rota: string | null) {
  const [dados, setDados] = useState<T | null>(null)
  const [erro, setErro] = useState('')
  const recarregar = useCallback(() => {
    if (!rota) return
    api<T>(rota).then(d => { setDados(d); setErro('') }).catch(e => setErro(e.message))
  }, [rota])
  useEffect(() => { recarregar() }, [recarregar])
  return { dados, erro, recarregar }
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
const Abas = ({ abas, aba, setAba }: { abas: string[]; aba: string; setAba: (a: string) => void }) =>
  <div className="abas">{abas.map(a => <button key={a} className={aba === a ? 'ativa' : ''} onClick={() => setAba(a)}>{a}</button>)}</div>

/** Pede um texto (motivo, parecer) e executa. */
function usePedido() {
  const [p, setP] = useState<{ titulo: string; rotulo: string; minimo: number; fn: (t: string) => Promise<unknown> } | null>(null)
  const [t, setT] = useState('')
  const el = p && <Modal titulo={p.titulo} onFechar={() => setP(null)} estreito>
    <label>{p.rotulo} (mínimo {p.minimo} caracteres)<textarea rows={3} value={t} onChange={e => setT(e.target.value)} /></label>
    <div className="botoes"><button className="primario" disabled={t.trim().length < p.minimo} onClick={async () => { if (await p.fn(t)) { setP(null); setT('') } }}>Confirmar</button></div>
  </Modal>
  return { pedir: (x: NonNullable<typeof p>) => { setT(''); setP(x) }, el }
}

function useRefs() {
  const funcs = useCarga<any[]>('/folha/funcionarios')
  const comps = useCarga<any[]>(`${D}/competencias?status=ATIVA`)
  const cargos = useCarga<any[]>('/folha/cargos')
  return { funcs: funcs.dados ?? [], comps: comps.dados ?? [], cargos: cargos.dados ?? [] }
}

// ==== universidade corporativa ===================================================================================

export function Universidade() {
  const [aba, setAba] = useState('Cursos')
  return (
    <>
      <div className="topo"><h1>Universidade corporativa</h1></div>
      <p className="muted">Certificado só com frequência e nota mínimas. Trilha publicada não muda: nova versão; quem já estava matriculado continua na versão em que entrou. Concluir trilha não muda o nível de competência.</p>
      <Abas abas={['Cursos', 'Trilhas', 'Matrículas', 'Certificados']} aba={aba} setAba={setAba} />
      {aba === 'Cursos' && <Cursos />}
      {aba === 'Trilhas' && <Trilhas />}
      {aba === 'Matrículas' && <Matriculas />}
      {aba === 'Certificados' && <Certificados />}
    </>
  )
}

function Cursos() {
  const { pode } = useAuth()
  const { comps } = useRefs()
  const lista = useCarga<any[]>(`${D}/cursos`)
  const { erro, ok, exec } = useExec(lista.recarregar)
  const { pedir, el } = usePedido()
  const [f, setF] = useState<any | null>(null)
  return (
    <>
      <Avisos erro={erro || lista.erro} ok={ok} />{el}
      {pode('RH_UNIVERSIDADE', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setF({ codigo: '', nome: '', descricao: '', modalidade: 'EAD',
        carga_horaria: 8, competencia_id: null, nota_minima: 7, frequencia_minima: 75, validade_meses: '', aulas: [] })}>Novo curso</button></div>}
      <table><thead><tr><th>Código</th><th>Curso</th><th>Modalidade</th><th>Carga</th><th>Aprovação</th><th>Aulas</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(c => <tr key={c.id}><td>{c.codigo}</td><td>{c.nome}</td><td>{rotuloCodigo(c.modalidade)}</td><td>{c.carga_horaria} h</td>
          <td>nota ≥ {c.nota_minima} e frequência ≥ {c.frequencia_minima}%</td><td>{c.aulas.length}</td><td><Situacao s={c.status} /></td>
          <td className="acoes">
            {c.status === 'RASCUNHO' && <><button onClick={() => setF({ ...c, validade_meses: c.validade_meses ?? '' })}>Editar</button>
              <button className="primario" onClick={() => exec(() => api(`${D}/cursos/${c.id}/publicar`, { body: { versao: c.versao } }), 'Curso publicado.')}>Publicar</button></>}
            {c.status === 'PUBLICADO' && <button className="perigo" onClick={() => pedir({ titulo: `Descontinuar ${c.codigo}`, rotulo: 'Motivo', minimo: 10,
              fn: t => exec(() => api(`${D}/cursos/${c.id}/descontinuar`, { body: { motivo: t, versao: c.versao } }), 'Curso descontinuado.') })}>Descontinuar</button>}
          </td></tr>)}</tbody></table>
      {f && <Modal titulo={f.id ? `Curso ${f.codigo}` : 'Novo curso'} onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span1">Código<input value={f.codigo} onChange={e => setF({ ...f, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} /></label>
          <label className="span4">Descrição<textarea rows={2} value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} /></label>
          <label className="span1">Modalidade<select value={f.modalidade} onChange={e => setF({ ...f, modalidade: e.target.value })}>
            {['PRESENCIAL', 'EAD', 'HIBRIDO'].map(m => <option key={m} value={m}>{rotuloCodigo(m)}</option>)}</select></label>
          <label className="span1">Carga (h)<input type="number" value={f.carga_horaria} onChange={e => setF({ ...f, carga_horaria: Number(e.target.value) })} /></label>
          <label className="span1">Nota mínima<input type="number" step="0.5" value={f.nota_minima} onChange={e => setF({ ...f, nota_minima: Number(e.target.value) })} /></label>
          <label className="span1">Frequência mínima %<input type="number" value={f.frequencia_minima} onChange={e => setF({ ...f, frequencia_minima: Number(e.target.value) })} /></label>
          <label className="span2">Competência relacionada<select value={f.competencia_id ?? ''} onChange={e => setF({ ...f, competencia_id: Number(e.target.value) || null })}>
            <option value="">—</option>{comps.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
          <label className="span1">Validade (meses)<input type="number" value={f.validade_meses} onChange={e => setF({ ...f, validade_meses: e.target.value })} /></label>
        </div>
        <h3>Aulas</h3>
        {f.aulas.map((a: any, i: number) => <div key={i} className="filtros">
          <strong>{i + 1}</strong><input placeholder="Título" value={a.titulo} onChange={e => setF({ ...f, aulas: f.aulas.map((x: any, j: number) => j === i ? { ...x, titulo: e.target.value } : x) })} />
          <input type="number" placeholder="Minutos" value={a.duracao_min} onChange={e => setF({ ...f, aulas: f.aulas.map((x: any, j: number) => j === i ? { ...x, duracao_min: Number(e.target.value) } : x) })} />
          <button className="perigo" onClick={() => setF({ ...f, aulas: f.aulas.filter((_: any, j: number) => j !== i) })}>Remover</button></div>)}
        <div className="botoes"><button onClick={() => setF({ ...f, aulas: [...f.aulas, { ordem: f.aulas.length + 1, titulo: '', duracao_min: 60 }] })}>+ Aula</button>
          <button className="primario" onClick={async () => {
            const corpo = { ...f, validade_meses: Number(f.validade_meses) || null, aulas: f.aulas.map((a: any, i: number) => ({ ...a, ordem: i + 1 })) }
            if (await exec(() => api(f.id ? `${D}/cursos/${f.id}` : `${D}/cursos`, { method: f.id ? 'PUT' : 'POST', body: corpo }), 'Curso salvo.')) setF(null)
          }}>Salvar</button></div>
      </Modal>}
    </>
  )
}

function Trilhas() {
  const { pode } = useAuth()
  const { comps, cargos, funcs } = useRefs()
  const lista = useCarga<any[]>(`${D}/trilhas`)
  const cursos = useCarga<any[]>(`${D}/cursos`)
  const { erro, ok, exec } = useExec(lista.recarregar)
  const [f, setF] = useState<any | null>(null)
  const [mat, setMat] = useState<any | null>(null)
  const publicados = (cursos.dados ?? []).filter(c => c.status === 'PUBLICADO')
  return (
    <>
      <Avisos erro={erro || lista.erro} ok={ok} />
      {pode('RH_UNIVERSIDADE', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setF({ codigo: '', nome: '', competencia_id: comps[0]?.id ?? '',
        publico_cargo_id: null, vigencia_inicio: hoje(), etapas: [] })}>Nova trilha</button></div>}
      <table><thead><tr><th>Trilha</th><th>Versão</th><th>Competência-alvo</th><th>Etapas</th><th>Matrículas</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(t => <tr key={t.id}><td>{t.codigo} — {t.nome}</td><td>v{t.versao_trilha}</td><td>{t.competencia}</td>
          <td>{t.etapas.map((e: any) => `${e.ordem}. ${e.curso}${e.dependencia_ordem ? ` (após ${e.dependencia_ordem})` : ''}`).join(' · ')}</td><td>{t.matriculas}</td>
          <td><Situacao s={t.status} /></td>
          <td className="acoes">
            {t.status === 'RASCUNHO' && <><button onClick={() => setF(t)}>Editar</button>
              <button className="primario" onClick={() => exec(() => api(`${D}/trilhas/${t.id}/publicar`, { body: { versao: t.versao } }), 'Trilha publicada.')}>Publicar</button></>}
            {t.status === 'PUBLICADA' && <><button className="primario" onClick={() => setMat({ trilha: t, funcionarios: [] as number[] })}>Matricular</button>
              <button onClick={() => exec(() => api(`${D}/trilhas/${t.id}/nova-versao`, { body: {} }), 'Rascunho da nova versão criado.')}>Nova versão</button></>}
          </td></tr>)}</tbody></table>
      {f && <Modal titulo={f.id ? `Trilha ${f.codigo} v${f.versao_trilha}` : 'Nova trilha'} onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span1">Código<input disabled={!!f.id} value={f.codigo} onChange={e => setF({ ...f, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} /></label>
          <label className="span2">Competência-alvo<select value={f.competencia_id} onChange={e => setF({ ...f, competencia_id: Number(e.target.value) })}>
            {comps.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></label>
          <label className="span1">Público (cargo)<select value={f.publico_cargo_id ?? ''} onChange={e => setF({ ...f, publico_cargo_id: Number(e.target.value) || null })}>
            <option value="">Todos</option>{cargos.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="span1">Vigência<input type="date" value={f.vigencia_inicio} onChange={e => setF({ ...f, vigencia_inicio: e.target.value })} /></label>
        </div>
        <table><thead><tr><th>Ordem</th><th>Curso publicado</th><th>Depende da etapa</th><th>Prazo (dias)</th><th>Obrigatória</th><th></th></tr></thead>
          <tbody>{f.etapas.map((e: any, i: number) => <tr key={i}><td>{i + 1}</td>
            <td><select value={e.curso_id} onChange={ev => setF({ ...f, etapas: f.etapas.map((x: any, j: number) => j === i ? { ...x, curso_id: Number(ev.target.value) } : x) })}>
              {publicados.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></td>
            <td><select value={e.dependencia_ordem ?? ''} onChange={ev => setF({ ...f, etapas: f.etapas.map((x: any, j: number) => j === i ? { ...x, dependencia_ordem: Number(ev.target.value) || null } : x) })}>
              <option value="">—</option>{Array.from({ length: i }, (_, k) => <option key={k} value={k + 1}>{k + 1}</option>)}</select></td>
            <td><input type="number" value={e.prazo_dias} onChange={ev => setF({ ...f, etapas: f.etapas.map((x: any, j: number) => j === i ? { ...x, prazo_dias: Number(ev.target.value) } : x) })} /></td>
            <td><input type="checkbox" checked={e.obrigatoria} onChange={ev => setF({ ...f, etapas: f.etapas.map((x: any, j: number) => j === i ? { ...x, obrigatoria: ev.target.checked } : x) })} /></td>
            <td><button className="perigo" onClick={() => setF({ ...f, etapas: f.etapas.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>)}</tbody></table>
        <div className="botoes"><button disabled={!publicados.length} onClick={() => setF({ ...f, etapas: [...f.etapas, { curso_id: publicados[0].id, dependencia_ordem: null, prazo_dias: 30, obrigatoria: true }] })}>+ Etapa</button>
          <button className="primario" onClick={async () => {
            const corpo = { ...f, etapas: f.etapas.map((e: any, i: number) => ({ ordem: i + 1, curso_id: e.curso_id, dependencia_ordem: e.dependencia_ordem, prazo_dias: e.prazo_dias, obrigatoria: e.obrigatoria })) }
            if (await exec(() => api(f.id ? `${D}/trilhas/${f.id}` : `${D}/trilhas`, { method: f.id ? 'PUT' : 'POST', body: corpo }), 'Trilha salva.')) setF(null)
          }}>Salvar</button></div>
      </Modal>}
      {mat && <Modal titulo={`Matricular em ${mat.trilha.nome}`} onFechar={() => setMat(null)}>
        <div className="lista-check">{funcs.map(x => <label key={x.id} className="check"><input type="checkbox" checked={mat.funcionarios.includes(x.id)}
          onChange={e => setMat({ ...mat, funcionarios: e.target.checked ? [...mat.funcionarios, x.id] : mat.funcionarios.filter((y: number) => y !== x.id) })} />{x.nome}</label>)}</div>
        <div className="botoes"><button className="primario" disabled={!mat.funcionarios.length} onClick={async () => {
          if (await exec(() => api(`${D}/trilhas/${mat.trilha.id}/matricular`, { body: { funcionarios: mat.funcionarios } }), 'Matrículas feitas.')) setMat(null)
        }}>Matricular</button></div>
      </Modal>}
    </>
  )
}

function Matriculas() {
  const { pode } = useAuth()
  const lista = useCarga<any[]>(`${D}/matriculas`)
  const { erro, ok, exec } = useExec(lista.recarregar)
  const { pedir, el } = usePedido()
  const [res, setRes] = useState<any | null>(null)
  return (
    <>
      <Avisos erro={erro || lista.erro} ok={ok} />{el}
      <table><thead><tr><th>Colaborador</th><th>Trilha</th><th>Etapas</th><th>Estado</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(m => <tr key={m.id}><td>{m.funcionario}</td><td>{m.trilha}</td>
          <td>{m.etapas.map((e: any) => <div key={e.id}>{e.ordem}. {e.curso} — <Situacao s={e.status} />{e.nota != null && ` nota ${e.nota}, freq. ${e.frequencia}%`}
            {e.certificado && <code> {e.certificado}</code>}
            {['MATRICULADO', 'EM_ANDAMENTO'].includes(m.estado) && !['APROVADO', 'DISPENSADO'].includes(e.status) && pode('RH_UNIVERSIDADE', 'avaliar') && <>
              {' '}<button onClick={() => setRes({ m, e, frequencia: 100, nota: '', evidencia: '' })}>Resultado</button>
              <button onClick={() => pedir({ titulo: 'Dispensar etapa', rotulo: 'Motivo (ex.: certificado externo válido)', minimo: 15,
                fn: t => exec(() => api(`${D}/matriculas/${m.id}/etapas/${e.id}/dispensar`, { body: { motivo: t, versao: m.versao } }), 'Etapa dispensada.') })}>Dispensar</button></>}
          </div>)}</td>
          <td><Situacao s={m.estado} />{m.motivo && <div className="muted">{m.motivo}</div>}</td>
          <td>{['MATRICULADO', 'EM_ANDAMENTO'].includes(m.estado) && pode('RH_UNIVERSIDADE', 'matricular') && <button className="perigo" onClick={() => pedir({ titulo: 'Cancelar matrícula', rotulo: 'Motivo', minimo: 10,
            fn: t => exec(() => api(`${D}/matriculas/${m.id}/cancelar`, { body: { motivo: t, versao: m.versao } }), 'Matrícula cancelada.') })}>Cancelar</button>}</td></tr>)}</tbody></table>
      {res && <Modal titulo={`Resultado: ${res.e.curso}`} onFechar={() => setRes(null)} estreito>
        <label>Frequência (%)<input type="number" value={res.frequencia} onChange={e => setRes({ ...res, frequencia: Number(e.target.value) })} /></label>
        <label>Nota da avaliação (0 a 10)<input type="number" step="0.1" value={res.nota} onChange={e => setRes({ ...res, nota: e.target.value })} /></label>
        <label>Evidência<input value={res.evidencia} onChange={e => setRes({ ...res, evidencia: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          if (await exec(() => api(`${D}/matriculas/${res.m.id}/etapas/${res.e.id}/resultado`, { body: { frequencia: res.frequencia, nota: res.nota === '' ? null : Number(res.nota), evidencia: res.evidencia || null, versao: res.m.versao } }), 'Resultado registrado.')) setRes(null)
        }}>Registrar</button></div>
      </Modal>}
    </>
  )
}

function Certificados() {
  const lista = useCarga<any[]>(`${D}/certificados`)
  const [cod, setCod] = useState('')
  const [ver, setVer] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  return (
    <>
      <div className="filtros"><input placeholder="Código do certificado (CERT-…)" value={cod} onChange={e => setCod(e.target.value)} />
        <button onClick={() => api(`${D}/certificados/verificar/${encodeURIComponent(cod)}`).then(v => { setVer(v); setErro('') }).catch(e => { setVer(null); setErro(e.message) })}>Verificar</button></div>
      <Avisos erro={erro || lista.erro} />
      {ver && <div className="ok">Válido: {ver.funcionario} — {ver.curso}, {ver.carga_horaria} h, nota {ver.nota}, frequência {ver.frequencia}%. SHA-256 {ver.sha256.slice(0, 16)}…</div>}
      <table><thead><tr><th>Código</th><th>Colaborador</th><th>Curso</th><th>Emitido</th><th>Validade</th><th>Nota / freq.</th></tr></thead>
        <tbody>{(lista.dados ?? []).map(c => <tr key={c.codigo}><td><code>{c.codigo}</code></td><td>{c.funcionario}</td><td>{c.curso}</td><td>{dataBR(c.emitido_em)}</td>
          <td>{c.validade ? dataBR(c.validade) : '—'}</td><td>{c.nota} / {c.frequencia}%</td></tr>)}</tbody></table>
    </>
  )
}

// ==== planejamento de capacidade ===============================================================================

export function Capacidade() {
  const { me } = useAuth()
  const { comps, cargos } = useRefs()
  const lista = useCarga<any[]>(`${D}/capacidade`)
  const filiais = useCarga<any[]>('/filiais')
  const usuarios = useCarga<any>(`${D}/referencias`)
  const [sel, setSel] = useState<number | null>(null)
  const det = useCarga<any>(sel ? `${D}/capacidade/${sel}` : null)
  const recarregar = () => { lista.recarregar(); det.recarregar() }
  const { erro, ok, exec } = useExec(recarregar)
  const { pedir, el } = usePedido()
  const [f, setF] = useState<any | null>(null)
  const p = det.dados
  return (
    <>
      <div className="topo"><h1>Planejamento de capacidade e competências</h1>
        <button className="primario" onClick={() => setF({ filial_id: filiais.dados?.[0]?.id ?? '', periodo: `${new Date().getFullYear()}-T1`, responsavel_id: me.usuario.id,
          cenario: 'BASE', observacao: '', demandas: [] })}>Novo plano</button></div>
      <p className="muted">A oferta conta pessoas com a competência comprovada no nível — só números, sem avaliações. Publicar avisa PMO e Projetos (evento staffing_requirement_published).</p>
      <Avisos erro={erro || lista.erro || det.erro} ok={ok} />{el}
      <table><thead><tr><th>Período</th><th>Cenário</th><th>Responsável</th><th>Demandas</th><th>Situação</th></tr></thead>
        <tbody>{(lista.dados ?? []).map(x => <tr key={x.id} className={x.id === sel ? 'selecionada' : ''} onClick={() => setSel(x.id)} style={{ cursor: 'pointer' }}>
          <td>{x.periodo}</td><td>{rotuloCodigo(x.cenario)}</td><td>{x.responsavel}</td><td>{x.demandas.length}</td><td><Situacao s={x.status} /></td></tr>)}</tbody></table>
      {p && <>
        <h2>Plano {p.periodo} — {rotuloCodigo(p.cenario)} <Situacao s={p.status} /></h2>
        <div className="botoes">
          {p.status === 'SIMULADO' && <><button onClick={() => setF({ ...p })}>Editar</button>
            <button className="primario" onClick={() => exec(() => api(`${D}/capacidade/${p.id}/validar`, { body: { versao: p.versao } }), 'Plano validado.')}>Validar</button></>}
          {p.status === 'VALIDADO' && <button className="primario" onClick={() => exec(() => api(`${D}/capacidade/${p.id}/publicar`, { body: { versao: p.versao } }), 'Plano publicado.')}>Publicar</button>}
          {['VALIDADO', 'PUBLICADO'].includes(p.status) && <button onClick={() => pedir({ titulo: 'Replanejar', rotulo: 'Motivo', minimo: 15,
            fn: t => exec(async () => { const n: any = await api(`${D}/capacidade/${p.id}/replanejar`, { body: { motivo: t, versao: p.versao } }); setSel(n.id) }, 'Novo plano em simulação.') })}>Replanejar</button>}
        </div>
        <table><thead><tr><th>Competência</th><th>Nível</th><th>Cargo</th><th>Demanda</th><th>Oferta</th><th>Em desenvolvimento</th><th>Lacuna</th><th>Ação</th></tr></thead>
          <tbody>{p.simulacao.map((s: any) => <tr key={s.demanda_id}><td>{s.competencia}</td><td>{s.nivel_minimo}+</td><td>{s.cargo ?? 'qualquer'}</td><td>{s.demanda}</td>
            <td>{s.oferta}</td><td>{s.em_desenvolvimento}</td><td>{s.lacuna > 0 ? <strong>{s.lacuna}</strong> : 0}</td><td>{rotuloCodigo(s.acao)}</td></tr>)}</tbody></table>
      </>}
      {f && <Modal titulo={f.id ? 'Editar plano' : 'Novo plano'} onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span1">Unidade<select disabled={!!f.id} value={f.filial_id} onChange={e => setF({ ...f, filial_id: Number(e.target.value) })}>
            {(filiais.dados ?? []).map(x => <option key={x.id} value={x.id}>{x.nome ?? x.razao_social ?? x.id}</option>)}</select></label>
          <label className="span1">Período<input disabled={!!f.id} value={f.periodo} onChange={e => setF({ ...f, periodo: e.target.value })} placeholder="2026-T1 ou 2026-03" /></label>
          <label className="span1">Cenário<select value={f.cenario} onChange={e => setF({ ...f, cenario: e.target.value })}>{['BASE', 'OTIMISTA', 'PESSIMISTA'].map(c => <option key={c} value={c}>{rotuloCodigo(c)}</option>)}</select></label>
          <label className="span1">Responsável<select value={f.responsavel_id} onChange={e => setF({ ...f, responsavel_id: Number(e.target.value) })}>
            {(usuarios.dados?.usuarios ?? []).map((u: any) => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
          <label className="span4">Observação<input value={f.observacao ?? ''} onChange={e => setF({ ...f, observacao: e.target.value })} /></label>
        </div>
        <table><thead><tr><th>Competência</th><th>Nível mínimo</th><th>Cargo</th><th>Quantidade</th><th></th></tr></thead>
          <tbody>{f.demandas.map((d: any, i: number) => <tr key={i}>
            <td><select value={d.competencia_id} onChange={e => setF({ ...f, demandas: f.demandas.map((x: any, j: number) => j === i ? { ...x, competencia_id: Number(e.target.value) } : x) })}>
              {comps.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select></td>
            <td><input type="number" value={d.nivel_minimo} onChange={e => setF({ ...f, demandas: f.demandas.map((x: any, j: number) => j === i ? { ...x, nivel_minimo: Number(e.target.value) } : x) })} /></td>
            <td><select value={d.cargo_id ?? ''} onChange={e => setF({ ...f, demandas: f.demandas.map((x: any, j: number) => j === i ? { ...x, cargo_id: Number(e.target.value) || null } : x) })}>
              <option value="">qualquer</option>{cargos.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></td>
            <td><input type="number" value={d.quantidade} onChange={e => setF({ ...f, demandas: f.demandas.map((x: any, j: number) => j === i ? { ...x, quantidade: Number(e.target.value) } : x) })} /></td>
            <td><button className="perigo" onClick={() => setF({ ...f, demandas: f.demandas.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>)}</tbody></table>
        <div className="botoes"><button disabled={!comps.length} onClick={() => setF({ ...f, demandas: [...f.demandas, { competencia_id: comps[0].id, nivel_minimo: 3, cargo_id: null, quantidade: 1, acao: null }] })}>+ Demanda</button>
          <button className="primario" onClick={async () => {
            const r: any = await exec(() => api(f.id ? `${D}/capacidade/${f.id}` : `${D}/capacidade`, { method: f.id ? 'PUT' : 'POST', body: f }), 'Plano salvo.')
            if (r) { setF(null); if (r.id) setSel(r.id) }
          }}>Salvar e simular</button></div>
      </Modal>}
    </>
  )
}

// ==== carreira =================================================================================================

export function Carreira() {
  const { pode } = useAuth()
  const { comps, cargos, funcs } = useRefs()
  const trilhas = useCarga<any[]>(`${D}/carreira/trilhas`)
  const interesses = useCarga<any[]>(`${D}/carreira/interesses`)
  const { erro, ok, exec } = useExec(() => { trilhas.recarregar(); interesses.recarregar() })
  const [f, setF] = useState<any | null>(null)
  const [sim, setSim] = useState<any | null>(null)
  const [aval, setAval] = useState<any | null>(null)
  const [aba, setAba] = useState('Trilhas de carreira')
  return (
    <>
      <div className="topo"><h1>Carreira</h1></div>
      <p className="muted">Interesse e prontidão nunca promovem: a mudança de cargo é uma movimentação aprovada no DP.</p>
      <Avisos erro={erro || trilhas.erro || interesses.erro} ok={ok} />
      <Abas abas={['Trilhas de carreira', 'Interesses e mobilidade']} aba={aba} setAba={setAba} />
      {aba === 'Trilhas de carreira' && <>
        {pode('RH_CARREIRA', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setF({ nome: '', cargo_origem_id: cargos[0]?.id, cargo_destino_id: cargos[1]?.id ?? cargos[0]?.id,
          tempo_minimo_meses: 12, requisitos: [], ativa: true })}>Nova trilha de carreira</button></div>}
        <table><thead><tr><th>Trilha</th><th>De → para</th><th>Tempo mínimo</th><th>Requisitos</th><th></th></tr></thead>
          <tbody>{(trilhas.dados ?? []).map(t => <tr key={t.id}><td>{t.nome}{!t.ativa && <span className="muted"> (inativa)</span>}</td><td>{t.cargo_origem} → {t.cargo_destino}</td>
            <td>{t.tempo_minimo_meses} meses</td><td>{t.requisitos.map((r: any) => `${r.competencia} ${r.nivel}+`).join(' · ')}</td>
            <td className="acoes">{pode('RH_CARREIRA', 'alterar') && <button onClick={() => setF(t)}>Editar</button>}
              {pode('RH_CARREIRA', 'consultar') && <button onClick={() => setSim({ trilha: t, funcionario_id: '', resultado: null })}>Simular</button>}</td></tr>)}</tbody></table>
      </>}
      {aba === 'Interesses e mobilidade' && <table><thead><tr><th>Colaborador</th><th>Trilha</th><th>Motivação</th><th>Prontidão</th><th>Situação</th><th>Parecer</th><th></th></tr></thead>
        <tbody>{(interesses.dados ?? []).map(i => <tr key={i.id}><td>{i.funcionario}</td><td>{i.trilha}</td><td>{i.motivacao}</td><td>{i.prontidao}%</td><td><Situacao s={i.status} /></td>
          <td>{i.parecer ?? '—'}{i.avaliado_por && <div className="muted">{i.avaliado_por}</div>}</td>
          <td>{['REGISTRADO', 'EM_AVALIACAO'].includes(i.status) && pode('RH_CARREIRA', 'avaliar') && <button onClick={() => setAval({ i, resultado: 'APTO', parecer: '' })}>Avaliar mobilidade</button>}</td></tr>)}</tbody></table>}
      {f && <Modal titulo={f.id ? f.nome : 'Nova trilha de carreira'} onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span4">Nome<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} /></label>
          <label className="span2">Cargo de origem<select value={f.cargo_origem_id} onChange={e => setF({ ...f, cargo_origem_id: Number(e.target.value) })}>{cargos.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="span2">Cargo de destino<select value={f.cargo_destino_id} onChange={e => setF({ ...f, cargo_destino_id: Number(e.target.value) })}>{cargos.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="span1">Tempo mínimo (meses)<input type="number" value={f.tempo_minimo_meses} onChange={e => setF({ ...f, tempo_minimo_meses: Number(e.target.value) })} /></label>
          <label className="check span1"><input type="checkbox" checked={f.ativa} onChange={e => setF({ ...f, ativa: e.target.checked })} />Ativa</label>
        </div>
        {f.requisitos.map((r: any, i: number) => <div key={i} className="filtros">
          <select value={r.competencia_id} onChange={e => setF({ ...f, requisitos: f.requisitos.map((x: any, j: number) => j === i ? { ...x, competencia_id: Number(e.target.value) } : x) })}>{comps.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>
          <input type="number" value={r.nivel} onChange={e => setF({ ...f, requisitos: f.requisitos.map((x: any, j: number) => j === i ? { ...x, nivel: Number(e.target.value) } : x) })} />
          <button className="perigo" onClick={() => setF({ ...f, requisitos: f.requisitos.filter((_: any, j: number) => j !== i) })}>Remover</button></div>)}
        <div className="botoes"><button disabled={!comps.length} onClick={() => setF({ ...f, requisitos: [...f.requisitos, { competencia_id: comps[0].id, nivel: 3 }] })}>+ Requisito</button>
          <button className="primario" onClick={async () => {
            const corpo = { ...f, requisitos: f.requisitos.map((r: any) => ({ competencia_id: r.competencia_id, nivel: r.nivel })) }
            if (await exec(() => api(f.id ? `${D}/carreira/trilhas/${f.id}` : `${D}/carreira/trilhas`, { method: f.id ? 'PUT' : 'POST', body: corpo }), 'Trilha salva.')) setF(null)
          }}>Salvar</button></div>
      </Modal>}
      {sim && <Modal titulo={`Simular: ${sim.trilha.nome}`} onFechar={() => setSim(null)}>
        <div className="filtros"><select value={sim.funcionario_id} onChange={e => setSim({ ...sim, funcionario_id: e.target.value })}><option value="">Colaborador…</option>
          {funcs.map(x => <option key={x.id} value={x.id}>{x.nome}</option>)}</select>
          <button disabled={!sim.funcionario_id} onClick={() => api(`${D}/carreira/simular?trilha_id=${sim.trilha.id}&funcionario_id=${sim.funcionario_id}`).then(r => setSim({ ...sim, resultado: r }))}>Simular</button></div>
        {sim.resultado && <ResultadoSimulacao r={sim.resultado} />}
      </Modal>}
      {aval && <Modal titulo={`Mobilidade: ${aval.i.funcionario}`} onFechar={() => setAval(null)}>
        <label>Resultado<select value={aval.resultado} onChange={e => setAval({ ...aval, resultado: e.target.value })}><option value="EM_AVALIACAO">Em avaliação</option><option value="APTO">Apto</option><option value="NAO_APTO">Não apto</option></select></label>
        <label>Parecer (20+ caracteres)<textarea rows={3} value={aval.parecer} onChange={e => setAval({ ...aval, parecer: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          if (await exec(() => api(`${D}/carreira/interesses/${aval.i.id}/avaliar`, { body: { resultado: aval.resultado, parecer: aval.parecer, versao: aval.i.versao } }), 'Parecer registrado.')) setAval(null)
        }}>Registrar</button></div>
      </Modal>}
    </>
  )
}

const ResultadoSimulacao = ({ r }: { r: any }) => <>
  <div className="cards"><Kpi rotulo="Prontidão" valor={`${r.prontidao}%`} /><Kpi rotulo="Tempo na empresa" valor={`${r.meses_na_empresa} meses`} alerta={!r.tempo_ok} /></div>
  <table><thead><tr><th>Competência</th><th>Exigido</th><th>Comprovado</th><th>Atende</th></tr></thead>
    <tbody>{r.requisitos.map((x: any) => <tr key={x.competencia_id}><td>{x.competencia}</td><td>{x.exigido}</td><td>{x.comprovado || '—'}</td><td>{x.atende ? 'Sim' : 'Não'}</td></tr>)}</tbody></table>
  <p className="muted">{r.aviso}</p>
</>

export function MinhaCarreira() {
  const trilhas = useCarga<any[]>(`${D}/carreira/trilhas`)
  const interesses = useCarga<any[]>(`${D}/carreira/interesses`)
  const { erro, ok, exec } = useExec(interesses.recarregar)
  const [sim, setSim] = useState<any | null>(null)
  const [mot, setMot] = useState('')
  return (
    <>
      <div className="topo"><h1>Minha carreira</h1></div>
      <Avisos erro={erro || trilhas.erro} ok={ok} />
      <table><thead><tr><th>Trilha</th><th>De → para</th><th>Requisitos</th><th></th></tr></thead>
        <tbody>{(trilhas.dados ?? []).filter(t => t.ativa).map(t => <tr key={t.id}><td>{t.nome}</td><td>{t.cargo_origem} → {t.cargo_destino}</td>
          <td>{t.requisitos.map((r: any) => `${r.competencia} ${r.nivel}+`).join(' · ')}</td>
          <td><button onClick={() => exec(async () => setSim({ t, r: await api(`${D}/carreira/simular?trilha_id=${t.id}`) }), 'Simulação pronta.')}>Simular e registrar interesse</button></td></tr>)}</tbody></table>
      <h2>Meus interesses</h2>
      <table><thead><tr><th>Trilha</th><th>Prontidão</th><th>Situação</th><th>Parecer</th></tr></thead>
        <tbody>{(interesses.dados ?? []).map(i => <tr key={i.id}><td>{i.trilha}</td><td>{i.prontidao}%</td><td><Situacao s={i.status} /></td><td>{i.parecer ?? '—'}</td></tr>)}</tbody></table>
      {sim && <Modal titulo={sim.t.nome} onFechar={() => setSim(null)}>
        <ResultadoSimulacao r={sim.r} />
        <label>Por que você quer esta trilha? (15+ caracteres)<textarea rows={3} value={mot} onChange={e => setMot(e.target.value)} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          if (await exec(() => api(`${D}/carreira/interesses`, { body: { trilha_id: sim.t.id, motivacao: mot } }), 'Interesse registrado.')) { setSim(null); setMot('') }
        }}>Registrar interesse</button></div>
      </Modal>}
    </>
  )
}

// ==== onboarding ================================================================================================

export function OnboardingRH() {
  const { pode } = useAuth()
  const { funcs, cargos } = useRefs()
  const ref = useCarga<any>(pode('RH_PDI') ? `${D}/referencias` : null)
  const modelos = useCarga<any[]>(pode('RH_ONBOARDING') ? `${D}/onboarding/modelos` : null)
  const lista = useCarga<any[]>(`${D}/onboarding`)
  const [sel, setSel] = useState<any | null>(null)
  const recarregar = () => { lista.recarregar(); modelos.recarregar(); if (sel) api(`${D}/onboarding/${sel.id}`).then(setSel) }
  const { erro, ok, exec } = useExec(recarregar)
  const { pedir, el } = usePedido()
  const [mod, setMod] = useState<any | null>(null)
  const [novo, setNovo] = useState<any | null>(null)
  const usuarios = ref.dados?.usuarios ?? []
  return (
    <>
      <div className="topo"><h1>Onboarding</h1>
        <div className="botoes">{pode('RH_ONBOARDING', 'incluir') && <><button onClick={() => setMod({ nome: '', cargo_id: null, itens: [], ativo: true })}>Novo modelo</button>
          <button className="primario" onClick={() => setNovo({ funcionario_id: '', modelo_id: modelos.dados?.[0]?.id ?? '', padrinho_id: null, inicio: hoje() })}>Iniciar onboarding</button></>}</div></div>
      <p className="muted">Só conclui com todos os itens críticos entregues. Item crítico não pode ser dispensado.</p>
      <Avisos erro={erro || lista.erro} ok={ok} />{el}
      {pode('RH_ONBOARDING') && <><h2>Modelos</h2>
        <table><thead><tr><th>Modelo</th><th>Itens</th><th>Críticos</th><th></th></tr></thead>
          <tbody>{(modelos.dados ?? []).map(m => <tr key={m.id}><td>{m.nome}{!m.ativo && ' (inativo)'}</td><td>{m.itens.length}</td><td>{m.itens.filter((i: any) => i.critico).length}</td>
            <td>{pode('RH_ONBOARDING', 'alterar') && <button onClick={() => setMod(m)}>Editar</button>}</td></tr>)}</tbody></table></>}
      <h2>Onboardings</h2>
      <table><thead><tr><th>Colaborador</th><th>Modelo</th><th>Início</th><th>Críticos pendentes</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(o => <tr key={o.id}><td>{o.funcionario}</td><td>{o.modelo}</td><td>{dataBR(o.inicio)}</td><td>{o.criticos_pendentes}</td><td><Situacao s={o.status} /></td>
          <td><button onClick={() => setSel(o)}>Abrir</button></td></tr>)}</tbody></table>
      {sel && <Modal titulo={`Onboarding — ${sel.funcionario}`} onFechar={() => setSel(null)} largo>
        <table><thead><tr><th>Item</th><th>Área</th><th>Responsável</th><th>Prazo</th><th>Situação</th><th>Evidência</th><th></th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.descricao}{i.critico && <strong> (crítico)</strong>}</td><td>{i.area}</td>
            <td>{sel.status === 'EM_ANDAMENTO' && pode('RH_ONBOARDING', 'alterar') ? <select value={i.responsavel_id ?? ''} onChange={e => exec(() => api(`${D}/onboarding/${sel.id}/itens/${i.id}/designar`, { body: { responsavel_id: Number(e.target.value), versao: sel.versao } }), 'Responsável designado.')}>
              <option value="">—</option>{usuarios.map((u: any) => <option key={u.id} value={u.id}>{u.nome}</option>)}</select> : i.responsavel ?? '—'}</td>
            <td>{dataBR(i.prazo)}</td><td><Situacao s={i.status} /></td><td>{i.evidencia ?? '—'}</td>
            <td className="acoes">{sel.status === 'EM_ANDAMENTO' && i.status === 'PENDENTE' && <>
              <button className="primario" onClick={() => i.exige_evidencia ? pedir({ titulo: `Concluir: ${i.descricao}`, rotulo: 'Evidência', minimo: 10,
                fn: t => exec(() => api(`${D}/onboarding/${sel.id}/itens/${i.id}/concluir`, { body: { evidencia: t, versao: sel.versao } }), 'Item concluído.') })
                : exec(() => api(`${D}/onboarding/${sel.id}/itens/${i.id}/concluir`, { body: { versao: sel.versao } }), 'Item concluído.')}>Concluir</button>
              {!i.critico && pode('RH_ONBOARDING', 'concluir') && <button onClick={() => pedir({ titulo: 'Dispensar item', rotulo: 'Motivo', minimo: 10,
                fn: t => exec(() => api(`${D}/onboarding/${sel.id}/itens/${i.id}/dispensar`, { body: { motivo: t, versao: sel.versao } }), 'Item dispensado.') })}>Dispensar</button>}</>}</td></tr>)}</tbody></table>
        <div className="botoes">
          {sel.status === 'EM_ANDAMENTO' && pode('RH_ONBOARDING', 'concluir') && <button className="primario" onClick={() => exec(() => api(`${D}/onboarding/${sel.id}/concluir`, { body: { versao: sel.versao } }), 'Onboarding concluído.')}>Concluir onboarding</button>}
          {sel.status === 'EM_ANDAMENTO' && pode('RH_ONBOARDING', 'cancelar') && <button className="perigo" onClick={() => pedir({ titulo: 'Cancelar onboarding', rotulo: 'Motivo', minimo: 10,
            fn: t => exec(() => api(`${D}/onboarding/${sel.id}/cancelar`, { body: { motivo: t, versao: sel.versao } }), 'Cancelado.') })}>Cancelar</button>}
          {sel.status === 'CONCLUIDO' && sel.avaliacao_nota == null && [1, 2, 3, 4, 5].map(n => <button key={n} onClick={() => exec(() => api(`${D}/onboarding/${sel.id}/avaliar`, { body: { nota: n } }), 'Obrigado pela avaliação.')}>Avaliar {n}★</button>)}
          {sel.avaliacao_nota != null && <span className="muted">Avaliação do colaborador: {sel.avaliacao_nota}★ {sel.avaliacao_comentario ?? ''}</span>}
        </div>
      </Modal>}
      {mod && <Modal titulo={mod.id ? mod.nome : 'Novo modelo'} onFechar={() => setMod(null)} largo>
        <div className="form"><label className="span3">Nome<input value={mod.nome} onChange={e => setMod({ ...mod, nome: e.target.value })} /></label>
          <label className="span1">Cargo<select value={mod.cargo_id ?? ''} onChange={e => setMod({ ...mod, cargo_id: Number(e.target.value) || null })}><option value="">Todos</option>
            {cargos.map(c => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label></div>
        <table><thead><tr><th>Item</th><th>Área</th><th>Prazo (dias)</th><th>Crítico</th><th>Exige evidência</th><th></th></tr></thead>
          <tbody>{mod.itens.map((i: any, k: number) => <tr key={k}>
            <td><input value={i.descricao} onChange={e => setMod({ ...mod, itens: mod.itens.map((x: any, j: number) => j === k ? { ...x, descricao: e.target.value } : x) })} /></td>
            <td><select value={i.area} onChange={e => setMod({ ...mod, itens: mod.itens.map((x: any, j: number) => j === k ? { ...x, area: e.target.value } : x) })}>{['RH', 'TI', 'GESTOR', 'SST', 'FACILITIES'].map(a => <option key={a}>{a}</option>)}</select></td>
            <td><input type="number" value={i.prazo_dias} onChange={e => setMod({ ...mod, itens: mod.itens.map((x: any, j: number) => j === k ? { ...x, prazo_dias: Number(e.target.value) } : x) })} /></td>
            <td><input type="checkbox" checked={i.critico} onChange={e => setMod({ ...mod, itens: mod.itens.map((x: any, j: number) => j === k ? { ...x, critico: e.target.checked } : x) })} /></td>
            <td><input type="checkbox" checked={i.exige_evidencia} onChange={e => setMod({ ...mod, itens: mod.itens.map((x: any, j: number) => j === k ? { ...x, exige_evidencia: e.target.checked } : x) })} /></td>
            <td><button className="perigo" onClick={() => setMod({ ...mod, itens: mod.itens.filter((_: any, j: number) => j !== k) })}>Remover</button></td></tr>)}</tbody></table>
        <div className="botoes"><button onClick={() => setMod({ ...mod, itens: [...mod.itens, { descricao: '', area: 'RH', prazo_dias: 0, critico: false, exige_evidencia: false }] })}>+ Item</button>
          <button className="primario" onClick={async () => { if (await exec(() => api(mod.id ? `${D}/onboarding/modelos/${mod.id}` : `${D}/onboarding/modelos`, { method: mod.id ? 'PUT' : 'POST', body: mod }), 'Modelo salvo.')) setMod(null) }}>Salvar</button></div>
      </Modal>}
      {novo && <Modal titulo="Iniciar onboarding" onFechar={() => setNovo(null)}>
        <label>Colaborador<select value={novo.funcionario_id} onChange={e => setNovo({ ...novo, funcionario_id: Number(e.target.value) })}><option value="">—</option>{funcs.map(x => <option key={x.id} value={x.id}>{x.nome}</option>)}</select></label>
        <label>Modelo<select value={novo.modelo_id} onChange={e => setNovo({ ...novo, modelo_id: Number(e.target.value) })}>{(modelos.dados ?? []).filter(m => m.ativo).map(m => <option key={m.id} value={m.id}>{m.nome}</option>)}</select></label>
        <label>Padrinho<select value={novo.padrinho_id ?? ''} onChange={e => setNovo({ ...novo, padrinho_id: Number(e.target.value) || null })}><option value="">—</option>{usuarios.map((u: any) => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></label>
        <label>Início<input type="date" value={novo.inicio} onChange={e => setNovo({ ...novo, inicio: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${D}/onboarding`, { body: novo }), 'Onboarding iniciado.')) setNovo(null) }}>Iniciar</button></div>
      </Modal>}
    </>
  )
}

// ==== ciclo de desempenho ========================================================================================

export function CiclosDesempenho() {
  const { pode } = useAuth()
  const { funcs } = useRefs()
  const ref = useCarga<any>(`${D}/referencias`)
  const ciclos = useCarga<any[]>(`${D}/desempenho/ciclos`)
  const { erro, ok, exec } = useExec(ciclos.recarregar)
  const [f, setF] = useState<any | null>(null)
  const [part, setPart] = useState<any | null>(null)
  const [verCiclo, setVerCiclo] = useState<number | null>(null)
  return (
    <>
      <div className="topo"><h1>Ciclos de desempenho</h1>
        {pode('RH_CICLO_DESEMPENHO', 'incluir') && <button className="primario" onClick={() => setF({ codigo: '', nome: '', inicio: hoje(), fim: '', criterios: [{ codigo: 'RES', nome: 'Resultados', peso: 50 }, { codigo: 'COMP', nome: 'Comportamento', peso: 50 }] })}>Novo ciclo</button>}</div>
      <p className="muted">Critérios com peso (soma 100) congelam ao abrir. Fluxo: autoavaliação → avaliação do gestor → devolutiva → ciência. A avaliação é privada (RH, gestor e colaborador).</p>
      <Avisos erro={erro || ciclos.erro} ok={ok} />
      <table><thead><tr><th>Ciclo</th><th>Período</th><th>Critérios (v)</th><th>Participantes</th><th>Andamento</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(ciclos.dados ?? []).map(c => <tr key={c.id}><td>{c.codigo} — {c.nome}</td><td>{dataBR(c.inicio)} a {dataBR(c.fim)}</td>
          <td>{c.criterios.map((x: any) => `${x.nome} ${x.peso}%`).join(' · ')} (v{c.versao_criterios})</td><td>{c.participantes}</td>
          <td>{Object.entries(c.por_status).map(([k, v]) => `${rotuloCodigo(k)}: ${v}`).join(' · ')}</td><td><Situacao s={c.status} /></td>
          <td className="acoes">
            {c.status !== 'ENCERRADO' && pode('RH_CICLO_DESEMPENHO', 'alterar') && <button onClick={() => setPart({ ciclo: c, linhas: [] })}>Participantes</button>}
            {c.status === 'PLANEJADO' && pode('RH_CICLO_DESEMPENHO', 'alterar') && <button className="primario" onClick={() => exec(() => api(`${D}/desempenho/ciclos/${c.id}/abrir`, { body: { versao: c.versao } }), 'Ciclo aberto.')}>Abrir</button>}
            {c.status === 'ABERTO' && pode('RH_CICLO_DESEMPENHO', 'alterar') && <button onClick={() => exec(() => api(`${D}/desempenho/ciclos/${c.id}/encerrar`, { body: { versao: c.versao } }), 'Ciclo encerrado.')}>Encerrar</button>}
            <button onClick={() => setVerCiclo(c.id)}>Avaliações</button>
          </td></tr>)}</tbody></table>
      {verCiclo && <Participacoes cicloId={verCiclo} />}
      {f && <Modal titulo="Novo ciclo de desempenho" onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span1">Código<input value={f.codigo} onChange={e => setF({ ...f, codigo: e.target.value })} /></label>
          <label className="span3">Nome<input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} /></label>
          <label className="span1">Início<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
          <label className="span1">Fim<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label>
        </div>
        {f.criterios.map((c: any, i: number) => <div key={i} className="filtros">
          <input placeholder="Código" value={c.codigo} onChange={e => setF({ ...f, criterios: f.criterios.map((x: any, j: number) => j === i ? { ...x, codigo: e.target.value } : x) })} />
          <input placeholder="Critério" value={c.nome} onChange={e => setF({ ...f, criterios: f.criterios.map((x: any, j: number) => j === i ? { ...x, nome: e.target.value } : x) })} />
          <input type="number" placeholder="Peso" value={c.peso} onChange={e => setF({ ...f, criterios: f.criterios.map((x: any, j: number) => j === i ? { ...x, peso: Number(e.target.value) } : x) })} />
          <button className="perigo" onClick={() => setF({ ...f, criterios: f.criterios.filter((_: any, j: number) => j !== i) })}>Remover</button></div>)}
        <p className="muted">Soma dos pesos: {f.criterios.reduce((s: number, c: any) => s + (Number(c.peso) || 0), 0)}</p>
        <div className="botoes"><button onClick={() => setF({ ...f, criterios: [...f.criterios, { codigo: '', nome: '', peso: 0 }] })}>+ Critério</button>
          <button className="primario" onClick={async () => { if (await exec(() => api(`${D}/desempenho/ciclos`, { body: f }), 'Ciclo criado.')) setF(null) }}>Salvar</button></div>
      </Modal>}
      {part && <Modal titulo={`Participantes — ${part.ciclo.codigo}`} onFechar={() => setPart(null)} largo>
        {part.linhas.map((l: any, i: number) => <div key={i} className="filtros">
          <select value={l.funcionario_id} onChange={e => setPart({ ...part, linhas: part.linhas.map((x: any, j: number) => j === i ? { ...x, funcionario_id: Number(e.target.value) } : x) })}>
            <option value="">Colaborador…</option>{funcs.map(x => <option key={x.id} value={x.id}>{x.nome}</option>)}</select>
          <select value={l.gestor_id} onChange={e => setPart({ ...part, linhas: part.linhas.map((x: any, j: number) => j === i ? { ...x, gestor_id: Number(e.target.value) } : x) })}>
            <option value="">Gestor…</option>{(ref.dados?.usuarios ?? []).map((u: any) => <option key={u.id} value={u.id}>{u.nome}</option>)}</select></div>)}
        <div className="botoes"><button onClick={() => setPart({ ...part, linhas: [...part.linhas, { funcionario_id: '', gestor_id: '' }] })}>+ Participante</button>
          <button className="primario" onClick={async () => { if (await exec(() => api(`${D}/desempenho/ciclos/${part.ciclo.id}/participantes`, { body: { participantes: part.linhas } }), 'Participantes incluídos.')) setPart(null) }}>Incluir</button></div>
      </Modal>}
    </>
  )
}

export function MinhasAvaliacoes() {
  return <><div className="topo"><h1>Minhas avaliações de desempenho</h1></div>
    <p className="muted">Como colaborador: autoavaliação e ciência da devolutiva. Como gestor: avaliação e devolutiva da sua equipe.</p>
    <Participacoes /></>
}

function Participacoes({ cicloId }: { cicloId?: number }) {
  const lista = useCarga<any[]>(`${D}/desempenho/participacoes${cicloId ? `?ciclo_id=${cicloId}` : ''}`)
  const { erro, ok, exec } = useExec(lista.recarregar)
  const { pedir, el } = usePedido()
  const [notas, setNotas] = useState<any | null>(null)
  return (
    <>
      <Avisos erro={erro || lista.erro} ok={ok} />{el}
      <table><thead><tr><th>Ciclo</th><th>Colaborador</th><th>Gestor</th><th>Nota final</th><th>Situação</th><th>Devolutiva</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(p => <tr key={p.id}><td>{p.ciclo}</td><td>{p.funcionario}</td><td>{p.gestor}</td><td>{p.nota_final ?? '—'}</td><td><Situacao s={p.status} /></td>
          <td>{p.devolutiva ?? '—'}{p.ciencia_em && <div className="muted">Ciência em {dataBR(p.ciencia_em)}</div>}</td>
          <td className="acoes">
            {p.status === 'AUTOAVALIACAO' && p.papeis.includes('COLABORADOR') && <button className="primario" onClick={() => setNotas({ p, rota: 'autoavaliar', valores: {} })}>Autoavaliar</button>}
            {p.status === 'AUTOAVALIACAO' && p.papeis.includes('RH') && <button onClick={() => pedir({ titulo: 'Dispensar autoavaliação', rotulo: 'Motivo', minimo: 15,
              fn: t => exec(() => api(`${D}/desempenho/participacoes/${p.id}/dispensar-autoavaliacao`, { body: { motivo: t, versao: p.versao } })) })}>Dispensar autoavaliação</button>}
            {p.status === 'AVALIACAO_GESTOR' && p.papeis.includes('GESTOR') && <button className="primario" onClick={() => setNotas({ p, rota: 'avaliar', valores: {} })}>Avaliar</button>}
            {p.status === 'DEVOLUTIVA' && p.papeis.includes('GESTOR') && <button className="primario" onClick={() => pedir({ titulo: 'Devolutiva', rotulo: 'Texto da devolutiva', minimo: 30,
              fn: t => exec(() => api(`${D}/desempenho/participacoes/${p.id}/devolutiva`, { body: { texto: t, versao: p.versao } }), 'Devolutiva registrada.') })}>Devolutiva</button>}
            {p.status === 'CONCLUIDA' && !p.ciencia_em && p.papeis.includes('COLABORADOR') && <button onClick={() => exec(() => api(`${D}/desempenho/participacoes/${p.id}/ciencia`, { body: {} }), 'Ciência registrada.')}>Dar ciência</button>}
            {!['CONCLUIDA', 'CANCELADA'].includes(p.status) && p.papeis.includes('RH') && <button className="perigo" onClick={() => pedir({ titulo: 'Cancelar participação', rotulo: 'Motivo', minimo: 10,
              fn: t => exec(() => api(`${D}/desempenho/participacoes/${p.id}/cancelar`, { body: { motivo: t, versao: p.versao } })) })}>Cancelar</button>}
          </td></tr>)}
          {lista.dados?.length === 0 && <tr><td colSpan={7} className="vazio">Nenhuma avaliação.</td></tr>}</tbody></table>
      {notas && <Modal titulo={notas.rota === 'autoavaliar' ? 'Autoavaliação' : `Avaliar ${notas.p.funcionario}`} onFechar={() => setNotas(null)}>
        {notas.p.criterios.map((c: any) => <label key={c.codigo}>{c.nome} (peso {c.peso}%)
          {notas.rota === 'avaliar' && notas.p.autoavaliacao.length > 0 && <span className="muted"> — autoavaliação: {notas.p.autoavaliacao.find((a: any) => a.codigo === c.codigo)?.nota}</span>}
          <select value={notas.valores[c.codigo] ?? ''} onChange={e => setNotas({ ...notas, valores: { ...notas.valores, [c.codigo]: Number(e.target.value) } })}>
            <option value="">—</option>{[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n}</option>)}</select></label>)}
        <div className="botoes"><button className="primario" onClick={async () => {
          const corpo = { notas: notas.p.criterios.map((c: any) => ({ codigo: c.codigo, nota: notas.valores[c.codigo] })), versao: notas.p.versao }
          if (await exec(() => api(`${D}/desempenho/participacoes/${notas.p.id}/${notas.rota}`, { body: corpo }), 'Registrado.')) setNotas(null)
        }}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ==== Pessoas 360 ================================================================================================

export function Pessoas360() {
  const { pode } = useAuth()
  const { funcs } = useRefs()
  const filiais = useCarga<any[]>('/filiais')
  const [fid, setFid] = useState<number | null>(null)
  const p = useCarga<any>(fid ? `${D}/pessoas/${fid}` : null)
  const { erro, ok, exec } = useExec(p.recarregar)
  const [vin, setVin] = useState<any | null>(null)
  const [pap, setPap] = useState<any | null>(null)
  const d = p.dados
  return (
    <>
      <div className="topo"><h1>Pessoas 360</h1></div>
      <div className="filtros"><label>Colaborador<select value={fid ?? ''} onChange={e => setFid(Number(e.target.value) || null)}><option value="">Escolha…</option>
        {funcs.map(x => <option key={x.id} value={x.id}>{x.nome} ({x.matricula})</option>)}</select></label></div>
      <Avisos erro={erro || p.erro} ok={ok} />
      {!fid && <div className="card vazio orientacao">Escolha um colaborador acima para ver vínculos, papéis, competências e histórico em uma só tela.</div>}{/* claude-2: orientação enquanto nada foi escolhido */}
      {d && <>
        <div className="cards"><Kpi rotulo="Colaborador" valor={d.funcionario.nome} /><Kpi rotulo="Cargo" valor={d.funcionario.cargo} />
          <Kpi rotulo="Admissão" valor={dataBR(d.funcionario.admissao)} /><Kpi rotulo="Situação" valor={rotuloCodigo(d.funcionario.situacao)} /></div>
        {d.blocos_ocultos.length > 0 && <p className="muted">Sem permissão para: {d.blocos_ocultos.join(', ')} (dados protegidos por finalidade).</p>}
        <h2>Vínculos {pode('RH_PESSOAS360', 'alterar') && <button onClick={() => setVin({ filial_id: filiais.dados?.[0]?.id, tipo: 'SECUNDARIO', inicio: hoje(), fim: '', observacao: '' })}>+ Vínculo</button>}</h2>
        <table><thead><tr><th>Tipo</th><th>Filial</th><th>Vigência</th><th></th></tr></thead>
          <tbody>{d.vinculos.map((v: any) => <tr key={v.id}><td>{rotuloCodigo(v.tipo)}</td><td>{filiais.dados?.find(x => x.id === v.filial_id)?.nome ?? v.filial_id}</td>
            <td>{dataBR(v.inicio)} a {v.fim ? dataBR(v.fim) : 'atual'} {v.vigente ? '' : '(encerrado)'}</td>
            <td>{v.vigente && pode('RH_PESSOAS360', 'alterar') && <button onClick={() => exec(() => api(`${D}/vinculos/${v.id}/encerrar`, { body: { fim: hoje() } }), 'Vínculo encerrado.')}>Encerrar hoje</button>}</td></tr>)}</tbody></table>
        <h2>Papéis {pode('RH_PESSOAS360', 'alterar') && <button onClick={() => setPap({ papel: '', inicio: hoje(), fim: '', publicavel: true })}>+ Papel</button>}</h2>
        <table><thead><tr><th>Papel</th><th>Vigência</th><th>Publicável</th><th></th></tr></thead>
          <tbody>{d.papeis.map((x: any) => <tr key={x.id}><td>{x.papel}</td><td>{dataBR(x.inicio)} a {x.fim ? dataBR(x.fim) : 'atual'}</td><td>{x.publicavel ? 'Sim' : 'Não'}</td>
            <td>{x.vigente && pode('RH_PESSOAS360', 'alterar') && <button onClick={() => exec(() => api(`${D}/papeis/${x.id}/encerrar`, { body: { fim: hoje() } }), 'Papel encerrado.')}>Encerrar hoje</button>}</td></tr>)}</tbody></table>
        <h2>Competências</h2>
        <p>{d.competencias.map((c: any) => `${c.competencia}${c.nivel ? ` (nível ${c.nivel})` : ''}`).join(' · ') || '—'}</p>
        {d.pdis && <><h2>PDIs</h2><p>{d.pdis.map((x: any) => `${x.numero} ${x.competencia} — ${rotuloCodigo(x.status)}`).join(' · ') || '—'}</p></>}
        {d.trilhas && <><h2>Trilhas e certificados</h2><p>{d.trilhas.map((x: any) => `${x.trilha} (${rotuloCodigo(x.estado)})`).join(' · ') || '—'}</p>
          <p>{d.certificados.map((c: any) => `${c.curso} — ${c.codigo}`).join(' · ')}</p></>}
        {d.onboarding && <><h2>Onboarding</h2><p>{d.onboarding.map((o: any) => `${dataBR(o.inicio)}: ${rotuloCodigo(o.status)}`).join(' · ') || '—'}</p></>}
        {d.carreira && <><h2>Carreira</h2><p>{d.carreira.map((i: any) => `${i.trilha}: ${rotuloCodigo(i.status)} (${i.prontidao}%)`).join(' · ') || '—'}</p></>}
        {d.desempenho && <><h2>Desempenho</h2><p>{d.desempenho.map((x: any) => `${x.ciclo}: ${rotuloCodigo(x.status)}${x.nota_final ? ` — ${x.nota_final}` : ''}`).join(' · ') || '—'}</p></>}
        {d.sst && <><h2>SST</h2><p>CATs emitidas: {d.sst.cats} · Exposições vigentes: {d.sst.exposicoes_vigentes}</p></>}
      </>}
      {vin && <Modal titulo="Novo vínculo" onFechar={() => setVin(null)}>
        <label>Tipo<select value={vin.tipo} onChange={e => setVin({ ...vin, tipo: e.target.value })}>{['PRINCIPAL', 'SECUNDARIO', 'CESSAO', 'EXPATRIACAO'].map(t => <option key={t} value={t}>{rotuloCodigo(t)}</option>)}</select></label>
        <label>Filial<select value={vin.filial_id} onChange={e => setVin({ ...vin, filial_id: Number(e.target.value) })}>{(filiais.dados ?? []).map(x => <option key={x.id} value={x.id}>{x.nome ?? x.id}</option>)}</select></label>
        <label>Início<input type="date" value={vin.inicio} onChange={e => setVin({ ...vin, inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={vin.fim} onChange={e => setVin({ ...vin, fim: e.target.value })} /></label>
        <label>Observação<input value={vin.observacao} onChange={e => setVin({ ...vin, observacao: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${D}/pessoas/${fid}/vinculos`, { body: { ...vin, fim: vin.fim || null } }), 'Vínculo incluído.')) setVin(null) }}>Salvar</button></div>
      </Modal>}
      {pap && <Modal titulo="Novo papel" onFechar={() => setPap(null)}>
        <label>Papel (ex.: brigadista, CIPA, instrutor interno)<input value={pap.papel} onChange={e => setPap({ ...pap, papel: e.target.value })} /></label>
        <label>Início<input type="date" value={pap.inicio} onChange={e => setPap({ ...pap, inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={pap.fim} onChange={e => setPap({ ...pap, fim: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={pap.publicavel} onChange={e => setPap({ ...pap, publicavel: e.target.checked })} />Publicável a outras áreas</label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${D}/pessoas/${fid}/papeis`, { body: { ...pap, fim: pap.fim || null } }), 'Papel incluído.')) setPap(null) }}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ==== vagas: perfil de competências e base legal =================================================================

export function VagasCompetencias() {
  const { comps } = useRefs()
  const vagas = useCarga<any[]>('/folha/vagas')
  const [vaga, setVaga] = useState<number | null>(null)
  const perfil = useCarga<any[]>(vaga ? `${D}/vagas/${vaga}/competencias` : null)
  const cands = useCarga<any[]>(vaga ? `/folha/candidaturas?requisicao_id=${vaga}` : null)
  const { erro, ok, exec } = useExec(perfil.recarregar)
  const [itens, setItens] = useState<any[] | null>(null)
  const [base, setBase] = useState<any | null>(null)
  const lista = Array.isArray(vagas.dados) ? vagas.dados : (vagas.dados as any)?.itens ?? []
  const candidatos = Array.isArray(cands.dados) ? cands.dados : (cands.dados as any)?.itens ?? []
  return (
    <>
      <div className="topo"><h1>Vagas: competências e LGPD dos candidatos</h1></div>
      <div className="filtros"><label>Vaga<select value={vaga ?? ''} onChange={e => { setVaga(Number(e.target.value) || null); setItens(null) }}><option value="">Escolha…</option>
        {lista.map((v: any) => <option key={v.id} value={v.id}>{v.numero ?? `#${v.id}`} — {v.cargo ?? v.cargo_nome ?? ''} ({rotuloCodigo(v.status)})</option>)}</select></label></div>
      <Avisos erro={erro || vagas.erro || perfil.erro} ok={ok} />
      {vaga && <>
        <h2>Perfil de competências da vaga</h2>
        <table><thead><tr><th>Competência</th><th>Nível mínimo</th><th>Eliminatória</th><th></th></tr></thead>
          <tbody>{(itens ?? perfil.dados ?? []).map((it: any, i: number) => <tr key={i}>
            <td>{itens ? <select value={it.competencia_id} onChange={e => setItens(itens.map((x, j) => j === i ? { ...x, competencia_id: Number(e.target.value) } : x))}>{comps.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}</select> : it.competencia}</td>
            <td>{itens ? <input type="number" value={it.nivel_minimo} onChange={e => setItens(itens.map((x, j) => j === i ? { ...x, nivel_minimo: Number(e.target.value) } : x))} /> : it.nivel_minimo}</td>
            <td>{itens ? <input type="checkbox" checked={it.eliminatoria} onChange={e => setItens(itens.map((x, j) => j === i ? { ...x, eliminatoria: e.target.checked } : x))} /> : it.eliminatoria ? 'Sim' : 'Não'}</td>
            <td>{itens && <button className="perigo" onClick={() => setItens(itens.filter((_, j) => j !== i))}>Remover</button>}</td></tr>)}</tbody></table>
        <div className="botoes">{!itens ? <button onClick={() => setItens((perfil.dados ?? []).map(x => ({ competencia_id: x.competencia_id, nivel_minimo: x.nivel_minimo, eliminatoria: x.eliminatoria })))}>Editar perfil</button> : <>
          <button disabled={!comps.length} onClick={() => setItens([...itens, { competencia_id: comps[0].id, nivel_minimo: 3, eliminatoria: false }])}>+ Competência</button>
          <button className="primario" onClick={async () => { if (await exec(() => api(`${D}/vagas/${vaga}/competencias`, { method: 'PUT', body: { itens } }), 'Perfil salvo.')) setItens(null) }}>Salvar</button></>}</div>
        <h2>Candidatos — base legal (LGPD)</h2>
        <table><thead><tr><th>Candidato</th><th>Situação</th><th></th></tr></thead>
          <tbody>{candidatos.map((c: any) => <tr key={c.id}><td>{c.nome}</td><td>{rotuloCodigo(c.status ?? c.etapa ?? '')}</td>
            <td><button onClick={() => api(`${D}/candidaturas/${c.id}/base-legal`).then(b => setBase({ c, ...(b ?? { base_legal: 'PROCEDIMENTO_PRECONTRATUAL', finalidade: 'Processo seletivo desta vaga', banco_talentos: false, retencao_ate: '' }) }))}>Base legal</button></td></tr>)}</tbody></table>
      </>}
      {base && <Modal titulo={`Base legal — ${base.c.nome}`} onFechar={() => setBase(null)}>
        <label>Base legal<select value={base.base_legal} onChange={e => setBase({ ...base, base_legal: e.target.value })}>
          <option value="PROCEDIMENTO_PRECONTRATUAL">Procedimento pré-contratual</option><option value="CONSENTIMENTO">Consentimento</option><option value="LEGITIMO_INTERESSE">Legítimo interesse</option></select></label>
        <label>Finalidade<input value={base.finalidade} onChange={e => setBase({ ...base, finalidade: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={base.banco_talentos} onChange={e => setBase({ ...base, banco_talentos: e.target.checked })} />Banco de talentos (exige consentimento)</label>
        <label>Reter até (máx. 24 meses)<input type="date" value={base.retencao_ate} onChange={e => setBase({ ...base, retencao_ate: e.target.value })} /></label>
        {base.registrado_em && <p className="muted">Registrado por {base.registrado_por} em {dataBR(base.registrado_em)}</p>}
        <div className="botoes"><button className="primario" onClick={async () => {
          if (await exec(() => api(`${D}/candidaturas/${base.c.id}/base-legal`, { method: 'PUT', body: { base_legal: base.base_legal, finalidade: base.finalidade, banco_talentos: base.banco_talentos, retencao_ate: base.retencao_ate } }), 'Base legal registrada.')) setBase(null)
        }}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ==== SST: CAT e exposições =======================================================================================

const CAT_VAZIA = (fid = '') => ({ funcionario_id: fid, tipo_cat: 'INICIAL', cat_origem_id: null, tipo_acidente: 'TIPICO', data_acidente: hoje(), hora_acidente: '',
  horas_trabalhadas: '', houve_afastamento: false, obito: false, data_obito: '', local_tipo: 'ESTABELECIMENTO', local_descricao: '', parte_corpo: '', lateralidade: 'NAO_APLICA',
  agente_causador: '', situacao_geradora: '', descricao: '', testemunhas: [], atendimento_data: '', atendimento_internacao: false, medico_nome: '', medico_crm: '', cid: '',
  natureza_lesao: '', diagnostico: '', dias_afastamento: '' })

export function SSTRegistros() {
  const [aba, setAba] = useState('CAT (S-2210)')
  return <><div className="topo"><h1>SST: CAT e exposições</h1></div>
    <p className="muted">Os eventos do eSocial ficam pendentes no painel do eSocial (homologação). Dados médicos só para quem tem a permissão de dados médicos.</p>
    <Abas abas={['CAT (S-2210)', 'Exposição a agentes (S-2240)']} aba={aba} setAba={setAba} />
    {aba.startsWith('CAT') ? <Cats /> : <Exposicoes />}</>
}

function Cats() {
  const { pode } = useAuth()
  const { funcs } = useRefs()
  const lista = useCarga<any[]>('/folha/cats')
  const { erro, ok, exec } = useExec(lista.recarregar)
  const { pedir, el } = usePedido()
  const [f, setF] = useState<any | null>(null)
  const medico = pode('RH_SST_MEDICO')
  const campo = (k: string, tipo = 'text') => <input type={tipo} value={f[k] ?? ''} onChange={e => setF({ ...f, [k]: e.target.value })} />
  const limpar = (x: any) => Object.fromEntries(Object.entries(x).map(([k, v]) => [k, v === '' ? null : v]))
  return (
    <>
      <Avisos erro={erro || lista.erro} ok={ok} />{el}
      {pode('RH_SST', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setF(CAT_VAZIA())}>Nova CAT</button></div>}
      <table><thead><tr><th>CAT</th><th>Trabalhador</th><th>Tipo</th><th>Acidente</th><th>Prazo legal</th><th>Situação</th>{medico && <th>CID</th>}<th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(c => <tr key={c.id}><td>{c.numero}</td><td>{c.funcionario}</td><td>{rotuloCodigo(c.tipo_cat)} · {rotuloCodigo(c.tipo_acidente)}</td>
          <td>{dataBR(c.data_acidente)} — {c.parte_corpo}</td><td>{c.prazo_legal ? dataBR(c.prazo_legal) : '—'}{c.emitida_no_prazo === false && <span className="status CANCELADO"> fora do prazo</span>}</td>
          <td><Situacao s={c.status} /></td>{medico && <td>{c.cid ?? '—'}</td>}
          <td className="acoes">{c.status === 'RASCUNHO' && <>
            <button onClick={() => setF({ ...CAT_VAZIA(), ...Object.fromEntries(Object.entries(c).map(([k, v]) => [k, v ?? ''])) })}>Editar</button>
            <button className="primario" onClick={() => c.prazo_legal && c.prazo_legal < hoje()
              ? pedir({ titulo: 'Emitir CAT fora do prazo', rotulo: 'Justificativa do atraso', minimo: 15, fn: t => exec(() => api(`/folha/cats/${c.id}/emitir`, { body: { justificativa_atraso: t, versao: c.versao } }), 'CAT emitida.') })
              : exec(() => api(`/folha/cats/${c.id}/emitir`, { body: { versao: c.versao } }), 'CAT emitida; S-2210 no painel do eSocial.')}>Emitir</button></>}
            {c.status !== 'CANCELADA' && pode('RH_SST', 'excluir') && <button className="perigo" onClick={() => pedir({ titulo: 'Cancelar CAT', rotulo: 'Motivo', minimo: 15,
              fn: t => exec(() => api(`/folha/cats/${c.id}/cancelar`, { body: { motivo: t, versao: c.versao } }), 'CAT cancelada.') })}>Cancelar</button>}
            {c.status === 'EMITIDA' && <button onClick={() => setF({ ...CAT_VAZIA(String(c.funcionario_id)), funcionario_id: c.funcionario_id, tipo_cat: 'REABERTURA', cat_origem_id: c.id, tipo_acidente: c.tipo_acidente, data_acidente: c.data_acidente })}>Reabertura/óbito</button>}
          </td></tr>)}</tbody></table>
      {f && <Modal titulo={f.id ? `CAT ${f.numero}` : 'Nova CAT'} onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span2">Trabalhador<select disabled={!!f.id} value={f.funcionario_id} onChange={e => setF({ ...f, funcionario_id: Number(e.target.value) })}><option value="">—</option>
            {funcs.map(x => <option key={x.id} value={x.id}>{x.nome}</option>)}</select></label>
          <label className="span1">Tipo de CAT<select value={f.tipo_cat} onChange={e => setF({ ...f, tipo_cat: e.target.value })}>{['INICIAL', 'REABERTURA', 'OBITO'].map(x => <option key={x} value={x}>{rotuloCodigo(x)}</option>)}</select></label>
          <label className="span1">Acidente<select value={f.tipo_acidente} onChange={e => setF({ ...f, tipo_acidente: e.target.value })}>{['TIPICO', 'DOENCA', 'TRAJETO'].map(x => <option key={x} value={x}>{rotuloCodigo(x)}</option>)}</select></label>
          <label className="span1">Data<input type="date" value={f.data_acidente} onChange={e => setF({ ...f, data_acidente: e.target.value })} /></label>
          <label className="span1">Hora{campo('hora_acidente', 'time')}</label>
          <label className="span1">Horas trabalhadas (HH:MM){campo('horas_trabalhadas')}</label>
          <label className="check span1"><input type="checkbox" checked={f.houve_afastamento} onChange={e => setF({ ...f, houve_afastamento: e.target.checked })} />Houve afastamento</label>
          <label className="check span1"><input type="checkbox" checked={f.obito} onChange={e => setF({ ...f, obito: e.target.checked })} />Óbito</label>
          {f.obito && <label className="span1">Data do óbito{campo('data_obito', 'date')}</label>}
          <label className="span1">Local<select value={f.local_tipo} onChange={e => setF({ ...f, local_tipo: e.target.value })}>{['ESTABELECIMENTO', 'TERCEIRO', 'VIA_PUBLICA', 'AREA_RURAL'].map(x => <option key={x} value={x}>{rotuloCodigo(x)}</option>)}</select></label>
          <label className="span3">Descrição do local{campo('local_descricao')}</label>
          <label className="span2">Parte do corpo{campo('parte_corpo')}</label>
          <label className="span1">Lateralidade<select value={f.lateralidade} onChange={e => setF({ ...f, lateralidade: e.target.value })}>{['NAO_APLICA', 'ESQUERDA', 'DIREITA', 'AMBAS'].map(x => <option key={x} value={x}>{rotuloCodigo(x)}</option>)}</select></label>
          <label className="span2">Agente causador{campo('agente_causador')}</label>
          <label className="span2">Situação geradora{campo('situacao_geradora')}</label>
          <label className="span4">Descrição do acidente (20+ caracteres)<textarea rows={3} value={f.descricao} onChange={e => setF({ ...f, descricao: e.target.value })} /></label>
        </div>
        {medico ? <><h3>Atendimento médico (restrito)</h3><div className="form">
          <label className="span1">Data do atendimento{campo('atendimento_data', 'date')}</label>
          <label className="check span1"><input type="checkbox" checked={f.atendimento_internacao} onChange={e => setF({ ...f, atendimento_internacao: e.target.checked })} />Internação</label>
          <label className="span2">Médico{campo('medico_nome')}</label>
          <label className="span1">CRM (número/UF){campo('medico_crm')}</label>
          <label className="span1">CID{campo('cid')}</label>
          <label className="span1">Dias de afastamento{campo('dias_afastamento', 'number')}</label>
          <label className="span2">Natureza da lesão{campo('natureza_lesao')}</label>
          <label className="span4">Diagnóstico<textarea rows={2} value={f.diagnostico ?? ''} onChange={e => setF({ ...f, diagnostico: e.target.value })} /></label>
        </div></> : <p className="muted">O atendimento médico (CID, diagnóstico) é registrado por quem tem acesso a dados médicos.</p>}
        <div className="botoes"><button className="primario" onClick={async () => {
          const corpo = limpar({ ...f, dias_afastamento: f.dias_afastamento === '' ? null : Number(f.dias_afastamento) })
          delete (corpo as any).id
          if (await exec(() => api(f.id ? `/folha/cats/${f.id}` : '/folha/cats', { method: f.id ? 'PUT' : 'POST', body: corpo }), 'CAT salva (rascunho).')) setF(null)
        }}>Salvar rascunho</button></div>
      </Modal>}
    </>
  )
}

function Exposicoes() {
  const { pode } = useAuth()
  const { funcs } = useRefs()
  const lista = useCarga<any[]>('/folha/exposicoes')
  const { erro, ok, exec } = useExec(lista.recarregar)
  const [f, setF] = useState<any | null>(null)
  const [fim, setFim] = useState<any | null>(null)
  const ag = (i: number, k: string, v: any) => setF({ ...f, agentes: f.agentes.map((x: any, j: number) => j === i ? { ...x, [k]: v } : x) })
  return (
    <>
      <Avisos erro={erro || lista.erro} ok={ok} />
      {pode('RH_SST', 'incluir') && <div className="botoes"><button className="primario" onClick={() => setF({ funcionario_id: '', inicio: hoje(), setor: '', atividade: '', agentes: [],
        responsavel_nome: '', responsavel_conselho: 'CREA', responsavel_registro: '' })}>Nova exposição</button></div>}
      <table><thead><tr><th>Trabalhador</th><th>Setor</th><th>Agentes</th><th>Período</th><th>Situação</th><th></th></tr></thead>
        <tbody>{(lista.dados ?? []).map(e => <tr key={e.id}><td>{e.funcionario}</td><td>{e.setor}</td>
          <td>{e.agentes.map((a: any) => `${a.codigo} ${a.descricao}${a.intensidade != null ? ` ${a.intensidade}/${a.limite} ${a.unidade}` : ''}`).join(' · ')}</td>
          <td>{dataBR(e.inicio)} a {e.fim ? dataBR(e.fim) : 'atual'}</td><td><Situacao s={e.status} /></td>
          <td className="acoes">
            {e.status === 'RASCUNHO' && <><button onClick={() => setF(e)}>Editar</button>
              <button className="primario" onClick={() => exec(() => api(`/folha/exposicoes/${e.id}/ativar`, { body: { versao: e.versao } }), 'Exposição vigente; S-2240 no painel do eSocial.')}>Ativar</button></>}
            {e.status === 'VIGENTE' && <><button onClick={() => setFim({ e, fim: hoje() })}>Encerrar</button>
              <button onClick={() => setF({ ...e, retificar: e.id })}>Retificar</button></>}
          </td></tr>)}</tbody></table>
      {f && <Modal titulo={f.retificar ? 'Retificar exposição' : f.id ? 'Editar exposição' : 'Nova exposição'} onFechar={() => setF(null)} largo>
        <div className="form">
          <label className="span2">Trabalhador<select disabled={!!f.id} value={f.funcionario_id} onChange={e => setF({ ...f, funcionario_id: Number(e.target.value) })}><option value="">—</option>
            {funcs.map(x => <option key={x.id} value={x.id}>{x.nome}</option>)}</select></label>
          <label className="span1">Início<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label>
          <label className="span1">Setor<input value={f.setor} onChange={e => setF({ ...f, setor: e.target.value })} /></label>
          <label className="span4">Atividade<input value={f.atividade} onChange={e => setF({ ...f, atividade: e.target.value })} /></label>
          <label className="span2">Responsável pelos registros ambientais<input value={f.responsavel_nome} onChange={e => setF({ ...f, responsavel_nome: e.target.value })} /></label>
          <label className="span1">Conselho<select value={f.responsavel_conselho} onChange={e => setF({ ...f, responsavel_conselho: e.target.value })}>{['CREA', 'CRM', 'OUTRO'].map(x => <option key={x}>{x}</option>)}</select></label>
          <label className="span1">Registro<input value={f.responsavel_registro} onChange={e => setF({ ...f, responsavel_registro: e.target.value })} /></label>
        </div>
        <table><thead><tr><th>Código (tab. 24)</th><th>Agente</th><th>Avaliação</th><th>Intensidade</th><th>Limite</th><th>Unidade</th><th>EPI</th><th>CA</th><th></th></tr></thead>
          <tbody>{f.agentes.map((a: any, i: number) => <tr key={i}>
            <td><input value={a.codigo} placeholder="02.01.001" onChange={e => ag(i, 'codigo', e.target.value)} /></td>
            <td><input value={a.descricao} onChange={e => ag(i, 'descricao', e.target.value)} /></td>
            <td><select value={a.avaliacao} onChange={e => ag(i, 'avaliacao', e.target.value)}><option value="QUALITATIVA">Qualitativa</option><option value="QUANTITATIVA">Quantitativa</option></select></td>
            <td><input type="number" value={a.intensidade ?? ''} onChange={e => ag(i, 'intensidade', e.target.value === '' ? null : Number(e.target.value))} /></td>
            <td><input type="number" value={a.limite ?? ''} onChange={e => ag(i, 'limite', e.target.value === '' ? null : Number(e.target.value))} /></td>
            <td><input value={a.unidade ?? ''} onChange={e => ag(i, 'unidade', e.target.value || null)} /></td>
            <td><input value={a.epi ?? ''} onChange={e => ag(i, 'epi', e.target.value || null)} /></td>
            <td><input value={a.ca_epi ?? ''} onChange={e => ag(i, 'ca_epi', e.target.value || null)} /></td>
            <td><button className="perigo" onClick={() => setF({ ...f, agentes: f.agentes.filter((_: any, j: number) => j !== i) })}>Remover</button></td></tr>)}</tbody></table>
        <div className="botoes"><button onClick={() => setF({ ...f, agentes: [...f.agentes, { codigo: '', descricao: '', avaliacao: 'QUALITATIVA', intensidade: null, limite: null, unidade: null, epc: null, epi: null, ca_epi: null, eficaz: true }] })}>+ Agente</button>
          <button className="primario" onClick={async () => {
            const corpo = { funcionario_id: f.funcionario_id, inicio: f.inicio, setor: f.setor, atividade: f.atividade, agentes: f.agentes, responsavel_nome: f.responsavel_nome,
              responsavel_conselho: f.responsavel_conselho, responsavel_registro: f.responsavel_registro, versao: f.versao }
            const rota = f.retificar ? `/folha/exposicoes/${f.retificar}/retificar` : f.id ? `/folha/exposicoes/${f.id}` : '/folha/exposicoes'
            if (await exec(() => api(rota, { method: f.id && !f.retificar ? 'PUT' : 'POST', body: corpo }), f.retificar ? 'Retificação criada (ative-a para gerar o S-2240).' : 'Exposição salva.')) setF(null)
          }}>Salvar</button></div>
      </Modal>}
      {fim && <Modal titulo="Encerrar exposição" onFechar={() => setFim(null)} estreito>
        <label>Fim da condição<input type="date" value={fim.fim} onChange={e => setFim({ ...fim, fim: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`/folha/exposicoes/${fim.e.id}/encerrar`, { body: { fim: fim.fim, versao: fim.e.versao } }), 'Exposição encerrada; S-2240 de fim gerado.')) setFim(null) }}>Encerrar</button></div>
      </Modal>}
    </>
  )
}
