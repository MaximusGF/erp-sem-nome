import { useCallback, useEffect, useState } from 'react'
import { api, baixar, dataBR, hoje } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { Kpi, Situacao } from '../components/FichaDominio'
import { rotuloCodigo } from '../rotulos'

/** Projetos — linha de base (16-07), entregável com versão e hash e aceite técnico (16-08/16-11), revisão por
 *  mudança (16-10) e vários contratos/empresas por projeto (16-01). */
const P = '/projetos'

function useProjetos() {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api<any>(`${P}/projetos`).then(r => setLista(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setLista([])) }, [])
  return lista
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

function SeletorProjeto({ valor, mudar }: { valor: number | null; mudar: (id: number | null) => void }) {
  const projetos = useProjetos()
  return <div className="filtros"><label>Projeto<select value={valor ?? ''} onChange={e => mudar(Number(e.target.value) || null)}><option value="">Escolha…</option>
    {projetos.map(p => <option key={p.id} value={p.id}>{p.codigo} — {p.nome}</option>)}</select></label></div>
}

export function LinhaBaseProjeto() {
  const { pode } = useAuth()
  const [prj, setPrj] = useState<number | null>(null)
  const [lbs, setLbs] = useState<any[]>([])
  const [cmp, setCmp] = useState<any | null>(null)
  const carregar = useCallback(() => { if (prj) api<any[]>(`${P}/projetos/${prj}/linhas-base`).then(setLbs).catch(() => setLbs([])) }, [prj])
  useEffect(() => { setCmp(null); carregar() }, [carregar])
  const { erro, ok, exec } = useExec(carregar)
  const [nova, setNova] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Linha de base do cronograma</h1></div>
      <p className="muted">Fotografia imutável das datas, custo e esforço; a comparação mostra o desvio do cronograma atual.</p>
      <SeletorProjeto valor={prj} mudar={setPrj} />
      <Avisos erro={erro} ok={ok} />
      {prj && <>
        {pode('PRJ_CRONOGRAMA', 'alterar') && <div className="botoes"><button className="primario" onClick={() => setNova({ nome: '', motivo: '' })}>Fotografar linha de base</button></div>}
        <table><thead><tr><th>LB</th><th>Nome</th><th>Motivo</th><th>Atividades</th><th>Criada</th><th></th></tr></thead>
          <tbody>{lbs.map(l => <tr key={l.id}><td>LB{l.numero}</td><td>{l.nome}</td><td>{l.motivo}</td><td>{l.atividades}</td><td>{l.criada_por} — {dataBR(l.criada_em)}</td>
            <td><button onClick={() => api(`${P}/linhas-base/${l.id}/comparacao`).then(setCmp)}>Comparar</button></td></tr>)}</tbody></table>
        {cmp && <>
          <div className="cards"><Kpi rotulo="Linha de base" valor={`LB${cmp.linha_base} — ${cmp.nome}`} /><Kpi rotulo="Atividades atrasadas" valor={cmp.atrasadas} alerta={cmp.atrasadas > 0} />
            <Kpi rotulo="Maior atraso" valor={`${cmp.maior_atraso_dias} dias`} alerta={cmp.maior_atraso_dias > 0} /></div>
          <table><thead><tr><th>Atividade</th><th>Início base → atual</th><th>Fim base → atual</th><th>Desvio fim</th><th>Situação</th></tr></thead>
            <tbody>{cmp.atividades.map((a: any) => <tr key={`${a.id}-${a.situacao}`}><td>{a.codigo} {a.descricao}</td>
              <td>{a.inicio ? `${dataBR(a.inicio)} → ${a.inicio_atual ? dataBR(a.inicio_atual) : '—'}` : '—'}</td>
              <td>{a.fim ? `${dataBR(a.fim)} → ${a.fim_atual ? dataBR(a.fim_atual) : '—'}` : '—'}</td>
              <td>{a.desvio_fim_dias == null ? '—' : a.desvio_fim_dias > 0 ? <strong>+{a.desvio_fim_dias} d</strong> : `${a.desvio_fim_dias} d`}</td>
              <td>{rotuloCodigo(a.situacao)}</td></tr>)}</tbody></table>
        </>}
      </>}
      {nova && <Modal titulo="Nova linha de base" onFechar={() => setNova(null)} estreito>
        <label>Nome<input value={nova.nome} onChange={e => setNova({ ...nova, nome: e.target.value })} /></label>
        <label>Motivo (10+ caracteres)<textarea rows={2} value={nova.motivo} onChange={e => setNova({ ...nova, motivo: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => {
          const r = await exec(() => api(`${P}/projetos/${prj}/linhas-base`, { body: nova }), 'Linha de base criada.'); if (r) { setNova(null); setCmp(r) }
        }}>Fotografar</button></div>
      </Modal>}
    </>
  )
}

export function EntregasVersoes() {
  const { pode } = useAuth()
  const [prj, setPrj] = useState<number | null>(null)
  const [entregas, setEntregas] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [mudancas, setMudancas] = useState<any[]>([])
  const carregar = useCallback(() => {
    if (!prj) return
    api<any>(`${P}/entregas?projeto_id=${prj}`).then(r => setEntregas(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setEntregas([]))
    api<any>(`${P}/mudancas?projeto_id=${prj}`).then(r => setMudancas((Array.isArray(r) ? r : r.itens ?? []).filter((m: any) => m.status === 'APROVADA'))).catch(() => setMudancas([]))
  }, [prj])
  useEffect(() => { setSel(null); carregar() }, [carregar])
  const abrir = (e: any) => api(`${P}/entregas/${e.id}/arquivos`).then(a => setSel({ e, a }))
  const { erro, ok, exec } = useExec(() => { carregar(); if (sel) abrir(sel.e) })
  const [aceite, setAceite] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Entregáveis: versões, aceite técnico e revisões</h1></div>
      <p className="muted">Arquivos com versão e SHA-256 congelam no aceite. Com arquivo, o aceite técnico da última versão vem antes do aceite do cliente. Mudança aprovada sobre entrega aceita gera nova revisão.</p>
      <SeletorProjeto valor={prj} mudar={setPrj} />
      <Avisos erro={erro} ok={ok} />
      {prj && <table><thead><tr><th>Entrega</th><th>Versão</th><th>Data</th><th>Situação</th><th></th></tr></thead>
        <tbody>{entregas.map(e => <tr key={e.id}><td>{e.numero} — {e.entregavel}</td><td>{e.versao}</td><td>{dataBR(e.data_entrega)}</td><td><Situacao s={e.status} /></td>
          <td><button onClick={() => abrir(e)}>Abrir</button></td></tr>)}</tbody></table>}
      {sel && <Modal titulo={`${sel.e.entregavel} v${sel.e.versao}`} onFechar={() => setSel(null)} largo>
        {sel.a.revisao_de && <p className="muted">Revisão da entrega nº {sel.a.revisao_de}.</p>}
        <h3>Arquivos</h3>
        <table><thead><tr><th>Versão</th><th>Arquivo</th><th>SHA-256</th><th>Enviado</th></tr></thead>
          <tbody>{sel.a.arquivos.map((a: any) => <tr key={a.id}><td>v{a.versao_arquivo}</td>
            <td><a href="#" onClick={ev => { ev.preventDefault(); baixar(`${P}/entregas/arquivos/${a.id}`, { nome: a.nome }) }}>{a.nome}</a></td>
            <td><code title={a.sha256}>{a.sha256.slice(0, 16)}…</code></td><td>{a.enviado_por} — {dataBR(a.enviado_em)}</td></tr>)}</tbody></table>
        {!['ACEITA', 'ACEITA_COM_RESSALVA', 'CANCELADA'].includes(sel.a.status) && pode('PRJ_ENTREGAS', 'alterar') && <div className="filtros">
          <input type="file" onChange={async ev => {
            const arq = ev.target.files?.[0]; if (!arq) return
            const form = new FormData(); form.append('arquivo', arq)
            await exec(() => api(`${P}/entregas/${sel.e.id}/arquivos`, { form }), 'Nova versão do arquivo.'); ev.target.value = ''
          }} /></div>}
        <h3>Aceite técnico</h3>
        <table><thead><tr><th>Data</th><th>Avaliador</th><th>Resultado</th><th>Arquivo</th><th>Parecer</th></tr></thead>
          <tbody>{sel.a.aceites_tecnicos.map((t: any) => <tr key={t.id}><td>{dataBR(t.data)}</td><td>{t.avaliador}</td><td><Situacao s={t.resultado} /></td>
            <td>{t.sha256 ? <code>{t.sha256.slice(0, 12)}…</code> : '—'}</td><td>{t.parecer}</td></tr>)}</tbody></table>
        {['RASCUNHO', 'ENTREGUE'].includes(sel.a.status) && pode('PRJ_ACEITE_TECNICO', 'aprovar') &&
          <div className="botoes"><button className="primario" onClick={() => setAceite({ resultado: 'APROVADO', parecer: '', sha256: sel.a.arquivos.at(-1)?.sha256 ?? null })}>Registrar aceite técnico</button></div>}
        {['ACEITA', 'ACEITA_COM_RESSALVA'].includes(sel.a.status) && <>
          <h3>Revisão por mudança aprovada</h3>
          {sel.a.revisoes.length > 0 && <p>Revisões: {sel.a.revisoes.map((r: any) => `entrega ${r.entrega_id} (mudança ${r.mudanca_id})`).join(' · ')}</p>}
          {pode('PRJ_ENTREGAS', 'incluir') && <div className="filtros">{mudancas.map(m => <button key={m.id} onClick={() => exec(() => api(`${P}/entregas/${sel.e.id}/revisar`, { body: { mudanca_id: m.id } }), 'Nova revisão da entrega criada.')}>
            Revisar pela mudança {m.numero}</button>)}{mudancas.length === 0 && <span className="muted">Nenhuma mudança aprovada no projeto.</span>}</div>}
        </>}
      </Modal>}
      {aceite && <Modal titulo="Aceite técnico" onFechar={() => setAceite(null)} estreito>
        <label>Resultado<select value={aceite.resultado} onChange={e => setAceite({ ...aceite, resultado: e.target.value })}><option value="APROVADO">Aprovado</option><option value="REPROVADO">Reprovado</option></select></label>
        {aceite.sha256 && <p className="muted">Arquivo da última versão: <code>{aceite.sha256}</code></p>}
        <label>Parecer técnico<textarea rows={3} value={aceite.parecer} onChange={e => setAceite({ ...aceite, parecer: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${P}/entregas/${sel.e.id}/aceite-tecnico`, { body: aceite }), 'Aceite técnico registrado.')) setAceite(null) }}>Registrar</button></div>
      </Modal>}
    </>
  )
}

export function VinculosProjeto() {
  const { pode } = useAuth()
  const [prj, setPrj] = useState<number | null>(null)
  const [v, setV] = useState<any | null>(null)
  const [contratos, setContratos] = useState<any[]>([])
  const [parceiros, setParceiros] = useState<any[]>([])
  const carregar = useCallback(() => { if (prj) api(`${P}/projetos/${prj}/vinculos`).then(setV).catch(() => setV(null)) }, [prj])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => {
    api<any>('/contratos/contratos').then(r => setContratos(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setContratos([]))
    api<any>('/cadastros/parceiros').then(r => setParceiros(Array.isArray(r) ? r : r.itens ?? [])).catch(() => setParceiros([]))
  }, [])
  const { erro, ok, exec } = useExec(carregar)
  const [ct, setCt] = useState<any | null>(null)
  const [em, setEm] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Contratos e empresas do projeto</h1></div>
      <SeletorProjeto valor={prj} mudar={setPrj} />
      <Avisos erro={erro} ok={ok} />
      {v && <>
        <h2>Contratos {pode('PRJ_PROJETOS', 'alterar') && <button onClick={() => setCt({ contrato_id: contratos[0]?.id ?? '', papel: 'PRINCIPAL', observacao: '' })}>+ Contrato</button>}</h2>
        <table><thead><tr><th>Contrato</th><th>Papel</th><th>Situação</th><th>Observação</th></tr></thead>
          <tbody>{v.contratos.map((c: any) => <tr key={c.id}><td>{c.contrato}</td><td>{rotuloCodigo(c.papel)}</td><td>{c.status ? rotuloCodigo(c.status) : '—'}</td><td>{c.observacao ?? ''}</td></tr>)}</tbody></table>
        <h2>Empresas {pode('PRJ_PROJETOS', 'alterar') && <button onClick={() => setEm({ parceiro_id: parceiros[0]?.id ?? '', papel: 'CONTRATANTE', inicio: hoje(), fim: '' })}>+ Empresa</button>}</h2>
        <table><thead><tr><th>Empresa</th><th>Papel</th><th>Vigência</th></tr></thead>
          <tbody>{v.empresas.map((e: any) => <tr key={e.id}><td>{e.parceiro}</td><td>{rotuloCodigo(e.papel)}</td><td>{dataBR(e.inicio)} a {e.fim ? dataBR(e.fim) : 'atual'}</td></tr>)}</tbody></table>
      </>}
      {ct && <Modal titulo="Vincular contrato" onFechar={() => setCt(null)} estreito>
        <label>Contrato<select value={ct.contrato_id} onChange={e => setCt({ ...ct, contrato_id: Number(e.target.value) })}>{contratos.map(c => <option key={c.id} value={c.id}>{c.numero_interno ?? c.id} — {c.objeto ?? c.contraparte ?? ''}</option>)}</select></label>
        <label>Papel<select value={ct.papel} onChange={e => setCt({ ...ct, papel: e.target.value })}>{['PRINCIPAL', 'ADITIVO', 'FORNECIMENTO', 'SUBCONTRATO'].map(x => <option key={x} value={x}>{rotuloCodigo(x)}</option>)}</select></label>
        <label>Observação<input value={ct.observacao} onChange={e => setCt({ ...ct, observacao: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${P}/projetos/${prj}/contratos`, { body: { ...ct, observacao: ct.observacao || null } }), 'Contrato vinculado.')) setCt(null) }}>Vincular</button></div>
      </Modal>}
      {em && <Modal titulo="Vincular empresa" onFechar={() => setEm(null)} estreito>
        <label>Empresa<select value={em.parceiro_id} onChange={e => setEm({ ...em, parceiro_id: Number(e.target.value) })}>{parceiros.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
        <label>Papel<select value={em.papel} onChange={e => setEm({ ...em, papel: e.target.value })}>{['CONTRATANTE', 'EXECUTORA', 'PARCEIRA', 'FISCALIZADORA'].map(x => <option key={x} value={x}>{rotuloCodigo(x)}</option>)}</select></label>
        <label>Início<input type="date" value={em.inicio} onChange={e => setEm({ ...em, inicio: e.target.value })} /></label>
        <label>Fim<input type="date" value={em.fim} onChange={e => setEm({ ...em, fim: e.target.value })} /></label>
        <div className="botoes"><button className="primario" onClick={async () => { if (await exec(() => api(`${P}/projetos/${prj}/empresas`, { body: { ...em, fim: em.fim || null } }), 'Empresa vinculada.')) setEm(null) }}>Vincular</button></div>
      </Modal>}
    </>
  )
}
