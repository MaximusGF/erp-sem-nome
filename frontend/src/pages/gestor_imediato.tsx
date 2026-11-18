// claude-2 — Gestor imediato: o colaborador pertence a uma área (cadastro do funcionário); quando a área tem mais de um
// líder, o RH indica o gestor imediato de cada colaborador. Quem aprova os pedidos (ex.: reajuste de ponto):
// gestor imediato → responsável da área (ou da área superior) → RH.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, dataBR } from '../api'
import Modal from '../components/Modal'

const G = '/folha/gestores'

type Linha = { funcionario_id: number; nome: string; matricula: string; cargo: string | null; departamento_id: number; departamento: string | null
  responsavel_area: string | null; gestor_imediato: null | { id: number; nome: string; cargo: string | null; desde: string; motivo: string; tem_usuario: boolean }
  aprovador: string | null; aprovador_origem: string }

export default function GestorImediato() {
  const [linhas, setLinhas] = useState<Linha[]>([])
  const [busca, setBusca] = useState('')
  const [area, setArea] = useState('')
  const [erro, setErro] = useState('')
  const [ok, setOk] = useState('')
  const [editar, setEditar] = useState<Linha | null>(null)
  const [gestor, setGestor] = useState('')
  const [filtroGestor, setFiltroGestor] = useState('')
  const [motivo, setMotivo] = useState('')
  const [historico, setHistorico] = useState<{ quem: Linha; itens: any[] } | null>(null)

  const carregar = useCallback(() => {
    api<Linha[]>(G).then(l => { setLinhas(l); setErro('') }).catch(e => setErro(e.message))
  }, [])
  useEffect(() => { carregar() }, [carregar])

  const areas = useMemo(() => Array.from(new Map(linhas.map(l => [l.departamento_id, l.departamento ?? '—'])).entries())
    .sort((a, b) => String(a[1]).localeCompare(String(b[1]))), [linhas])
  const vistas = linhas.filter(l => (!area || String(l.departamento_id) === area)
    && (!busca.trim() || l.nome.toLowerCase().includes(busca.trim().toLowerCase()) || l.matricula === busca.trim()))
  const candidatos = editar ? linhas.filter(l => l.funcionario_id !== editar.funcionario_id
    && (!filtroGestor.trim() || l.nome.toLowerCase().includes(filtroGestor.trim().toLowerCase()))) : []

  const abrir = (l: Linha) => { setEditar(l); setGestor(l.gestor_imediato ? String(l.gestor_imediato.id) : ''); setMotivo(''); setFiltroGestor(''); setOk('') }
  const salvar = async () => {
    try {
      await api(`${G}/${editar!.funcionario_id}`, { method: 'PUT', body: { gestor_id: Number(gestor), motivo } })
      setOk(`Gestor imediato de ${editar!.nome} definido.`); setEditar(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const retirar = async (l: Linha) => {
    try { await api(`${G}/${l.funcionario_id}`, { method: 'DELETE' }); setOk(`${l.nome} volta a responder ao responsável da área.`); carregar() } catch (e: any) { setErro(e.message) }
  }
  const verHistorico = async (l: Linha) => {
    try { setHistorico({ quem: l, itens: await api(`${G}/${l.funcionario_id}/historico`) }) } catch (e: any) { setErro(e.message) }
  }

  return <>
    <div className="topo"><h1>Gestor imediato</h1></div>
    <p className="muted">Cada colaborador pertence a uma área (cadastro do funcionário). Quem aprova os pedidos dele, como o reajuste de ponto: o <b>gestor imediato</b>, se houver; senão o <b>responsável da área</b> (ou da área superior); sem nenhum, o <b>RH</b>. O gestor precisa ter usuário no ERP para aprovar.</p>
    {erro && <div className="erro">{erro}</div>}
    {ok && <div className="ok">{ok}</div>}
    <div className="filtros">
      <label>Buscar<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Nome ou matrícula" /></label>
      <label>Área<select value={area} onChange={e => setArea(e.target.value)}><option value="">Todas</option>
        {areas.map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}</select></label>
    </div>
    <div className="tabela"><table><thead><tr><th>Colaborador</th><th>Cargo</th><th>Área</th><th>Responsável da área</th><th>Gestor imediato</th><th>Quem aprova os pedidos</th><th></th></tr></thead><tbody>
      {vistas.map(l => <tr key={l.funcionario_id}>
        <td>{l.nome} <span className="muted">({l.matricula})</span></td>
        <td>{l.cargo ?? '—'}</td>
        <td>{l.departamento ?? '—'}</td>
        <td>{l.responsavel_area ?? <span className="muted">sem responsável</span>}</td>
        <td>{l.gestor_imediato ? <>{l.gestor_imediato.nome}{l.gestor_imediato.cargo && <span className="muted"> · {l.gestor_imediato.cargo}</span>}<div className="muted">desde {dataBR(l.gestor_imediato.desde)}{!l.gestor_imediato.tem_usuario && ' · sem usuário no ERP'}</div></> : <span className="muted">—</span>}</td>
        <td>{l.aprovador ?? 'RH'}<div className="muted">{l.aprovador ? l.aprovador_origem : 'sem gestor nem responsável acima'}</div></td>
        <td className="acoes">
          <button className="pequeno" onClick={() => abrir(l)}>{l.gestor_imediato ? 'Trocar' : 'Definir'}</button>
          {l.gestor_imediato && <button className="pequeno" onClick={() => retirar(l)}>Retirar</button>}
          <button className="pequeno" onClick={() => verHistorico(l)}>Histórico</button>
        </td></tr>)}
    </tbody></table>{!vistas.length && <div className="vazio">Nenhum colaborador ativo encontrado.</div>}</div>

    {editar && <Modal titulo={`Gestor imediato — ${editar.nome}`} onFechar={() => setEditar(null)} estreito>
      <p className="muted">Cargo: {editar.cargo ?? '—'} · área: {editar.departamento ?? '—'} · responsável da área: {editar.responsavel_area ?? 'nenhum'}.</p>
      <div className="form">
        <label>Procurar gestor<input value={filtroGestor} onChange={e => setFiltroGestor(e.target.value)} placeholder="Nome" /></label>
        <label>Gestor imediato<select value={gestor} onChange={e => setGestor(e.target.value)}><option value="">Escolha</option>
          {candidatos.map(c => <option key={c.funcionario_id} value={c.funcionario_id}>{c.nome}{c.cargo ? ` · ${c.cargo}` : ''} — {c.departamento ?? 'sem área'}</option>)}</select></label>
        <label>Motivo<input value={motivo} onChange={e => setMotivo(e.target.value)} placeholder="Ex.: supervisora do turno da manhã" /></label>
      </div>
      <div className="botoes"><button onClick={() => setEditar(null)}>Voltar</button>
        <button className="primario" disabled={!gestor || motivo.trim().length < 3} onClick={salvar}>Salvar</button></div>
    </Modal>}

    {historico && <Modal titulo={`Histórico de gestores — ${historico.quem.nome}`} onFechar={() => setHistorico(null)} estreito>
      <div className="tabela"><table><thead><tr><th>Gestor</th><th>De</th><th>Até</th><th>Motivo</th></tr></thead><tbody>
        {historico.itens.map((h, i) => <tr key={i}><td>{h.gestor}</td><td>{dataBR(h.inicio)}</td><td>{h.fim ? dataBR(h.fim) : 'atual'}</td><td>{h.motivo}</td></tr>)}
      </tbody></table>{!historico.itens.length && <div className="vazio">Nunca teve gestor imediato: responde ao responsável da área.</div>}</div>
    </Modal>}
  </>
}
