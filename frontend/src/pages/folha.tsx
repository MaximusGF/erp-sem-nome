import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, MESES, num } from '../api'
import Modal from '../components/Modal'
import { useAuth } from '../auth'
import { confirmar } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const anoAtual = Number(hoje().slice(0, 4))
const mesAtual = Number(hoje().slice(5, 7))
const TIPOS_FOLHA: Record<string, string> = { MENSAL: 'Folha mensal', ADIANTAMENTO: 'Adiantamento', DECIMO_1: '13º - 1ª parcela', DECIMO_2: '13º - 2ª parcela', DECIMO_COMPL: '13º - complemento' }

function useFuncionarios(situacao = 'ATIVO') {
  const [lista, setLista] = useState<any[]>([])
  useEffect(() => { api(`/folha/funcionarios${situacao ? `?situacao=${situacao}` : ''}`).then(setLista) }, [situacao])
  return lista
}

export function Holerite({ h }: { h: any }) {
  const prov = h.itens.filter((i: any) => i.tipo === 'PROVENTO')
  const desc = h.itens.filter((i: any) => i.tipo === 'DESCONTO')
  return (
    <div className="holerite">
      <div className="holerite-topo"><strong>{h.matricula} - {h.funcionario_nome}</strong><span>{String(h.mes).padStart(2, '0')}/{h.ano} · {h.tipo}</span></div>
      <table>
        <thead><tr><th>Cód.</th><th>Descrição</th><th className="num">Ref.</th><th className="num">Proventos</th><th className="num">Descontos</th></tr></thead>
        <tbody>
          {[...prov, ...desc].map((i: any, n: number) => (
            <tr key={n}><td>{i.codigo}</td><td>{i.descricao}</td><td className="num">{i.referencia ? num(i.referencia, 2) : ''}</td>
              <td className="num">{i.tipo === 'PROVENTO' ? brl(i.valor) : ''}</td><td className="num">{i.tipo === 'DESCONTO' ? brl(i.valor) : ''}</td></tr>
          ))}
        </tbody>
        <tfoot>
          <tr><td colSpan={3}><strong>Totais</strong></td><td className="num"><strong>{brl(h.proventos)}</strong></td><td className="num"><strong>{brl(h.descontos)}</strong></td></tr>
          <tr><td colSpan={4}><strong>Líquido a receber</strong></td><td className="num"><strong>{brl(h.liquido)}</strong></td></tr>
        </tfoot>
      </table>
      <div className="holerite-bases">
        <span>Base INSS {brl(h.base_inss)}</span><span>Base IRRF {brl(h.base_irrf)}</span><span>Base FGTS {brl(h.base_fgts)}</span><span>FGTS do mês {brl(h.fgts)}</span>
      </div>
    </div>
  )
}

export function Lancamentos() {
  const funcionarios = useFuncionarios()
  const [eventos, setEventos] = useState<any[]>([])
  const [comp, setComp] = useState({ ano: anoAtual, mes: mesAtual })
  const [linhas, setLinhas] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api(`/folha/lancamentos?ano=${comp.ano}&mes=${comp.mes}`).then(setLinhas) }, [comp])
  useEffect(() => { carregar() }, [carregar])
  useEffect(() => { api('/folha/eventos').then(e => setEventos(e.filter((x: any) => !x.sistema))) }, [])
  const evento = (id: any) => eventos.find(e => String(e.id) === String(id))
  const nome = (id: number) => funcionarios.find(f => f.id === id)?.nome ?? id
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api('/folha/lancamentos', { body: { funcionario_id: Number(novo.funcionario_id), evento_id: Number(novo.evento_id), ano: comp.ano,
        mes: comp.mes, referencia: Number(novo.referencia || 0), valor: Number(novo.valor || 0) } })
      setNovo(null); carregar()
    } catch (e: any) { setErro(e.message) }
  }
  const excluir = async (id: number) => {
    try { await api(`/folha/lancamentos/${id}`, { method: 'DELETE' }); carregar() } catch (e: any) { setErro(e.message) }
  }
  const forma = evento(novo?.evento_id)?.forma
  return (
    <>
      <div className="topo"><h1>Lançamentos variáveis do mês</h1>
        <button className="primario" onClick={() => { setErro(''); setNovo({ funcionario_id: '', evento_id: '', referencia: '', valor: '' }) }}>Novo lançamento</button></div>
      <div className="filtros">
        <label>Mês<select value={comp.mes} onChange={e => setComp({ ...comp, mes: Number(e.target.value) })}>
          {MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
        <label>Ano<input type="number" style={{ width: 90 }} value={comp.ano} onChange={e => setComp({ ...comp, ano: Number(e.target.value) })} /></label>
      </div>
      {erro && !novo && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Funcionário</th><th>Evento</th><th className="num">Referência</th><th className="num">Valor</th><th /></tr></thead>
        <tbody>{linhas.map(l => (
          <tr key={l.id}><td>{nome(l.funcionario_id)}</td><td>{evento(l.evento_id)?.codigo} - {evento(l.evento_id)?.descricao}</td>
            <td className="num">{l.referencia ? num(l.referencia, 2) : ''}</td><td className="num">{l.valor ? brl(l.valor) : ''}</td>
            <td className="acoes"><button className="pequeno perigo" onClick={() => excluir(l.id)}>Excluir</button></td></tr>
        ))}</tbody>
      </table>{linhas.length === 0 && <div className="vazio">Nenhum lançamento na competência.</div>}</div>
      {novo && (
        <Modal estreito titulo="Lançamento variável" onFechar={() => setNovo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar} className="form">
            <label className="span4">Funcionário<select required value={novo.funcionario_id} onChange={e => setNovo({ ...novo, funcionario_id: e.target.value })}>
              <option value="" />{funcionarios.map(f => <option key={f.id} value={f.id}>{f.matricula} - {f.nome}</option>)}</select></label>
            <label className="span4">Evento<select required value={novo.evento_id} onChange={e => setNovo({ ...novo, evento_id: e.target.value })}>
              <option value="" />{eventos.map(ev => <option key={ev.id} value={ev.id}>{ev.codigo} - {ev.descricao} ({ev.forma.toLowerCase()})</option>)}</select></label>
            {forma && forma !== 'VALOR' && <label className="span4">{forma === 'HORA' ? 'Horas' : forma === 'DIA' ? 'Dias' : 'Percentual'}
              <input type="number" step="0.01" min="0.01" required value={novo.referencia} onChange={e => setNovo({ ...novo, referencia: e.target.value })} /></label>}
            {forma === 'VALOR' && <label className="span4">Valor<input type="number" step="0.01" min="0.01" required value={novo.valor} onChange={e => setNovo({ ...novo, valor: e.target.value })} /></label>}
            <div className="span4 botoes"><button type="button" onClick={() => setNovo(null)}>Cancelar</button><button className="primario">Salvar</button></div>
          </form>
        </Modal>
      )}
    </>
  )
}

export function Calculo() {
  const { pode } = useAuth()
  const [folhas, setFolhas] = useState<any[]>([])
  const [form, setForm] = useState({ ano: anoAtual, mes: mesAtual, tipo: 'MENSAL', data_pagamento: '' })
  const [sel, setSel] = useState<any | null>(null)
  const [resumo, setResumo] = useState<any | null>(null)
  const [holerites, setHolerites] = useState<any[]>([])
  const [historico, setHistorico] = useState<any[]>([])
  const [motivoReabertura, setMotivoReabertura] = useState<string | null>(null)
  const [erro, setErro] = useState('')
  const carregar = () => api('/folha/folhas').then(setFolhas)
  useEffect(() => { carregar() }, [])
  const abrir = async (f: any) => {
    setSel(f)
    setResumo(await api(`/folha/folhas/${f.id}/resumo`))
    setHolerites(await api(`/folha/folhas/${f.id}/holerites`))
    setHistorico(await api(`/folha/folhas/${f.id}/historico`))
  }
  const calcular = async () => {
    setErro('')
    try {
      const f = await api('/folha/folhas', { body: { ...form, data_pagamento: form.data_pagamento || null } })
      await carregar(); abrir(f)
    } catch (e: any) { setErro(e.message) }
  }
  const acao = async (nome: string) => {
    setErro('')
    try {
      const f = await api(`/folha/folhas/${sel.id}/${nome}`, {
        method: 'POST', ...(nome === 'reabrir' ? { body: { motivo: motivoReabertura } } : {}) })
      setMotivoReabertura(null); await carregar(); await abrir(f)
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Cálculo da folha</h1></div>
      <div className="filtros">
        <label>Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>
          {Object.entries(TIPOS_FOLHA).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Mês<select value={form.mes} onChange={e => setForm({ ...form, mes: Number(e.target.value) })}>
          {MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
        <label>Ano<input type="number" style={{ width: 90 }} value={form.ano} onChange={e => setForm({ ...form, ano: Number(e.target.value) })} /></label>
        <label>Pagamento<input type="date" value={form.data_pagamento} onChange={e => setForm({ ...form, data_pagamento: e.target.value })} /></label>
        <button className="primario" onClick={calcular}>Calcular / recalcular</button>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Competência</th><th>Tipo</th><th>Pagamento</th><th>Status</th></tr></thead>
        <tbody>{folhas.map(f => (
          <tr key={f.id} className={`clicavel${sel?.id === f.id ? ' selecionada' : ''}`} onClick={() => abrir(f)}>
            <td>{MESES[f.mes - 1]}/{f.ano}</td><td>{TIPOS_FOLHA[f.tipo]}</td><td>{dataBR(f.data_pagamento)}</td>
            <td><span className={`status ${f.status === 'FECHADA' ? 'BAIXADO' : 'ABERTO'}`}>{rotuloCodigo(f.status)}</span></td></tr>
        ))}</tbody>
      </table>{folhas.length === 0 && <div className="vazio">Nenhuma folha calculada.</div>}</div>
      {sel && resumo && (
        <>
          <div className="cards" style={{ marginTop: 16 }}>
            {[['Funcionários', resumo.funcionarios, false], ['Proventos', resumo.proventos, true], ['Descontos', resumo.descontos, true],
              ['Líquido', resumo.liquido, true], ['INSS segurados', resumo.inss, true], ['IRRF', resumo.irrf, true], ['FGTS', resumo.fgts, true],
              ['INSS patronal + RAT + terceiros', resumo.inss_patronal, true]].map(([r, v, m]) => (
              <div key={r as string} className="card kpi"><div className="rotulo">{r}</div><div className="valor">{m ? brl(v as number) : v as number}</div></div>
            ))}
          </div>
          <div className="botoes" style={{ justifyContent: 'flex-start' }}>
            {sel.status === 'ABERTA' ? pode('RH_FOLHA', 'fechar') && <button className="primario" onClick={() => acao('fechar')}>Fechar folha e contabilizar</button>
              : pode('RH_FOLHA', 'reabrir') && <button onClick={() => setMotivoReabertura('')}>Reabrir folha</button>}
          </div>
          {historico.length > 0 && <div className="card"><h2>Histórico de controle</h2>
            {historico.map(h => <p key={h.id}>{h.acao} · {dataBR(h.criado_em)} · Responsável #{h.usuario_id}: {h.motivo}</p>)}
          </div>}
          {holerites.map(h => <Holerite key={h.id} h={h} />)}
        </>
      )}
      {motivoReabertura !== null && <Modal titulo="Reabrir folha" onFechar={() => setMotivoReabertura(null)}>
        <p>Informe o ajuste necessário. A reabertura registra o responsável e estorna a contabilização original.</p>
        {erro && <div className="erro">{erro}</div>}
        <form onSubmit={e => { e.preventDefault(); acao('reabrir') }}>
          <label>Justificativa<textarea required minLength={10} maxLength={2000} value={motivoReabertura}
            onChange={e => setMotivoReabertura(e.target.value)} /></label>
          <div className="botoes"><button type="button" onClick={() => setMotivoReabertura(null)}>Cancelar</button>
            <button className="primario">Confirmar reabertura</button></div>
        </form>
      </Modal>}
    </>
  )
}

export function FeriasPage() {
  const funcionarios = useFuncionarios()
  const [lista, setLista] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [periodos, setPeriodos] = useState<any[]>([])
  const [recibo, setRecibo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = () => api('/folha/ferias').then(setLista)
  useEffect(() => { carregar() }, [])
  useEffect(() => {
    if (novo?.funcionario_id) api(`/folha/funcionarios/${novo.funcionario_id}/periodos-ferias`).then(setPeriodos)
    else setPeriodos([])
  }, [novo?.funcionario_id])
  const nome = (id: number) => funcionarios.find(f => f.id === id)?.nome ?? id
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const f = await api('/folha/ferias', { body: { funcionario_id: Number(novo.funcionario_id), inicio_gozo: novo.inicio_gozo, dias: Number(novo.dias),
        abono_dias: Number(novo.abono_dias || 0), faltas_periodo: Number(novo.faltas_periodo || 0), data_pagamento: novo.data_pagamento || null, adiantar_13: !!novo.adiantar_13 } })
      setNovo(null); carregar(); setRecibo(await api(`/folha/ferias/${f.id}/recibo`))
    } catch (e: any) { setErro(e.message) }
  }
  const cancelar = async (id: number) => {
    if (!(await confirmar('Cancelar estas férias?'))) return
    try { await api(`/folha/ferias/${id}/cancelar`, { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Férias</h1>
        <button className="primario" onClick={() => { setErro(''); setNovo({ funcionario_id: '', inicio_gozo: '', dias: 30, abono_dias: 0, faltas_periodo: 0, data_pagamento: '' }) }}>Programar férias</button></div>
      {erro && !novo && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Funcionário</th><th>Período aquisitivo</th><th>Início</th><th className="num">Dias</th><th className="num">Abono</th><th>Pagamento</th><th>Em dobro</th><th>Status</th><th /></tr></thead>
        <tbody>{lista.map(f => (
          <tr key={f.id}><td>{nome(f.funcionario_id)}</td><td>{dataBR(f.aquisitivo_inicio)} a {dataBR(f.aquisitivo_fim)}</td><td>{dataBR(f.inicio_gozo)}</td>
            <td className="num">{f.dias}</td><td className="num">{f.abono_dias}</td><td>{dataBR(f.data_pagamento)}</td><td>{f.em_dobro ? 'Sim' : 'Não'}</td>
            <td>{f.status}</td>
            <td className="acoes">{f.status === 'CALCULADA' && <>
              <button className="pequeno" onClick={async () => setRecibo(await api(`/folha/ferias/${f.id}/recibo`))}>Recibo</button>
              <button className="pequeno perigo" onClick={() => cancelar(f.id)}>Cancelar</button></>}</td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma férias programada.</div>}</div>
      {novo && (
        <Modal titulo="Programar férias" onFechar={() => setNovo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar}>
            <div className="form">
              <label className="span4">Funcionário<select required value={novo.funcionario_id} onChange={e => setNovo({ ...novo, funcionario_id: e.target.value })}>
                <option value="" />{funcionarios.map(f => <option key={f.id} value={f.id}>{f.matricula} - {f.nome}</option>)}</select></label>
              <label className="span1">Início do gozo<input type="date" required value={novo.inicio_gozo} onChange={e => setNovo({ ...novo, inicio_gozo: e.target.value })} /></label>
              <label className="span1">Dias de gozo<input type="number" min="5" max="30" required value={novo.dias} onChange={e => setNovo({ ...novo, dias: e.target.value })} /></label>
              <label className="span1">Abono (dias vendidos)<input type="number" min="0" max="10" value={novo.abono_dias} onChange={e => setNovo({ ...novo, abono_dias: e.target.value })} /></label>
              <label className="span1">Faltas no período<input type="number" min="0" value={novo.faltas_periodo} onChange={e => setNovo({ ...novo, faltas_periodo: e.target.value })} /></label>
              <label className="span2">Data de pagamento (padrão: 2 dias antes)<input type="date" value={novo.data_pagamento} onChange={e => setNovo({ ...novo, data_pagamento: e.target.value })} /></label>
              <label className="check span2"><input type="checkbox" checked={!!novo.adiantar_13} onChange={e => setNovo({ ...novo, adiantar_13: e.target.checked })} /> Adiantar a 1ª parcela do 13º com as férias</label>
            </div>
            {periodos.length > 0 && (
              <div className="tabela" style={{ marginTop: 12 }}><table>
                <thead><tr><th>Período aquisitivo</th><th>Concessivo até</th><th className="num">Direito</th><th className="num">Usados</th><th className="num">Saldo</th><th>Situação</th></tr></thead>
                <tbody>{periodos.map(p => (
                  <tr key={p.inicio}><td>{dataBR(p.inicio)} a {dataBR(p.fim)}</td><td>{dataBR(p.concessivo_fim)}</td><td className="num">{p.direito}</td>
                    <td className="num">{p.usados}</td><td className="num">{p.saldo}</td><td>{p.completo ? 'Completo' : 'Em aquisição'}</td></tr>
                ))}</tbody>
              </table></div>
            )}
            <div className="botoes"><button type="button" onClick={() => setNovo(null)}>Cancelar</button><button className="primario">Calcular férias</button></div>
          </form>
        </Modal>
      )}
      {recibo && <Modal titulo="Recibo de férias" onFechar={() => setRecibo(null)}><Holerite h={recibo} />
        <div className="botoes"><button onClick={() => setRecibo(null)}>Fechar</button></div></Modal>}
    </>
  )
}

export function Rescisoes() {
  const ativos = useFuncionarios()
  const todos = useFuncionarios('')
  const [lista, setLista] = useState<any[]>([])
  const [novo, setNovo] = useState<any | null>(null)
  const [recibo, setRecibo] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = () => api('/folha/rescisoes').then(setLista)
  useEffect(() => { carregar() }, [])
  const nome = (id: number) => todos.find(f => f.id === id)?.nome ?? id
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const r = await api('/folha/rescisoes', { body: { ...novo, funcionario_id: Number(novo.funcionario_id), faltas_periodo: Number(novo.faltas_periodo || 0),
        saldo_fgts: novo.saldo_fgts === '' ? null : Number(novo.saldo_fgts), data_pagamento: novo.data_pagamento || null } })
      setNovo(null); carregar(); setRecibo({ ...(await api(`/folha/rescisoes/${r.id}/recibo`)), resc: r })
    } catch (e: any) { setErro(e.message) }
  }
  const estornar = async (id: number) => {
    if (!(await confirmar('Estornar a rescisão e reativar o funcionário?'))) return
    try { await api(`/folha/rescisoes/${id}`, { method: 'DELETE' }); carregar() } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Rescisões</h1>
        <button className="primario" onClick={() => { setErro(''); setNovo({ funcionario_id: '', data_desligamento: hoje(), tipo: 'SEM_JUSTA_CAUSA', aviso: 'INDENIZADO', data_pagamento: '', saldo_fgts: '', faltas_periodo: 0 }) }}>Calcular rescisão</button></div>
      {erro && !novo && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Funcionário</th><th>Desligamento</th><th>Tipo</th><th>Aviso</th><th className="num">Dias aviso</th><th>Pagar até</th><th className="num">Multa FGTS</th><th /></tr></thead>
        <tbody>{lista.map(r => (
          <tr key={r.id}><td>{nome(r.funcionario_id)}</td><td>{dataBR(r.data_desligamento)}</td><td>{r.tipo.replaceAll('_', ' ')}</td><td>{r.aviso}</td>
            <td className="num">{r.dias_aviso}</td><td>{dataBR(r.data_limite_pagamento)}</td><td className="num">{brl(r.multa_fgts)}</td>
            <td className="acoes"><button className="pequeno" onClick={async () => setRecibo({ ...(await api(`/folha/rescisoes/${r.id}/recibo`)), resc: r })}>TRCT</button>
              <button className="pequeno perigo" onClick={() => estornar(r.id)}>Estornar</button></td></tr>
        ))}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma rescisão.</div>}</div>
      {novo && (
        <Modal titulo="Calcular rescisão" onFechar={() => setNovo(null)}>
          {erro && <div className="erro">{erro}</div>}
          <form onSubmit={salvar} className="form">
            <label className="span4">Funcionário<select required value={novo.funcionario_id} onChange={e => setNovo({ ...novo, funcionario_id: e.target.value })}>
              <option value="" />{ativos.map(f => <option key={f.id} value={f.id}>{f.matricula} - {f.nome}</option>)}</select></label>
            <label className="span2">Tipo de desligamento<select value={novo.tipo} onChange={e => setNovo({ ...novo, tipo: e.target.value })}>
              <option value="SEM_JUSTA_CAUSA">Dispensa sem justa causa</option><option value="PEDIDO_DEMISSAO">Pedido de demissão</option>
              <option value="JUSTA_CAUSA">Dispensa por justa causa</option><option value="ACORDO">Acordo (art. 484-A)</option>
              <option value="TERMINO_EXPERIENCIA">Término do contrato de experiência</option>
              <option value="ANTECIPADA_EXPERIENCIA">Rescisão antecipada da experiência (empregador)</option></select></label>
            <label className="span2">Aviso prévio<select value={novo.aviso} onChange={e => setNovo({ ...novo, aviso: e.target.value })}>
              <option value="INDENIZADO">Indenizado</option><option value="TRABALHADO">Trabalhado</option><option value="DISPENSADO">Dispensado</option>
              <option value="NAO_CUMPRIDO">Não cumprido pelo empregado</option><option value="NAO_SE_APLICA">Não se aplica</option></select></label>
            <label className="span1">Desligamento<input type="date" required value={novo.data_desligamento} onChange={e => setNovo({ ...novo, data_desligamento: e.target.value })} /></label>
            <label className="span1">Pagamento<input type="date" value={novo.data_pagamento} onChange={e => setNovo({ ...novo, data_pagamento: e.target.value })} /></label>
            <label className="span1">Saldo FGTS (vazio = calcular)<input type="number" step="0.01" value={novo.saldo_fgts} onChange={e => setNovo({ ...novo, saldo_fgts: e.target.value })} /></label>
            <label className="span1">Faltas no período aquisitivo<input type="number" min="0" value={novo.faltas_periodo} onChange={e => setNovo({ ...novo, faltas_periodo: e.target.value })} /></label>
            <div className="span4 botoes"><button type="button" onClick={() => setNovo(null)}>Cancelar</button><button className="primario">Calcular</button></div>
          </form>
        </Modal>
      )}
      {recibo && (
        <Modal titulo="Termo de rescisão (resumo)" onFechar={() => setRecibo(null)}>
          <Holerite h={recibo} />
          <p className="muted">Aviso: {recibo.resc.dias_aviso} dias · Data projetada: {dataBR(recibo.resc.data_projetada)} · Pagamento até {dataBR(recibo.resc.data_limite_pagamento)} (art. 477 §6º)<br />
            Saldo FGTS para fins rescisórios: {brl(recibo.resc.saldo_fgts)} · Multa FGTS (via guia): {brl(recibo.resc.multa_fgts)}</p>
          <div className="botoes"><button onClick={() => setRecibo(null)}>Fechar</button></div>
        </Modal>
      )}
    </>
  )
}

export function TabelasLegais() {
  const [tabelas, setTabelas] = useState<any[]>([])
  useEffect(() => { api('/folha/tabelas').then(setTabelas) }, [])
  return (
    <>
      <div className="topo"><h1>Tabelas legais (INSS, IRRF, salário mínimo)</h1></div>
      {tabelas.map(t => (
        <div key={t.vigencia} className="card" style={{ marginBottom: 16 }}>
          <h2>Vigência a partir de {dataBR(t.vigencia)}</h2>
          <p>Salário mínimo {brl(t.salario_minimo)} · Dedução por dependente {brl(t.deducao_dependente)} · Desconto simplificado {brl(t.desconto_simplificado)} · FGTS {t.fgts_aliquota}%</p>
          <p>Redução do IRRF (Lei 15.270/2025): isenção até {brl(t.reducao_limite_isencao)} (redução máx. {brl(t.reducao_maxima)}); redução decrescente até {brl(t.reducao_limite_final)}.</p>
          <div className="duas-colunas">
            <div className="tabela"><table>
              <thead><tr><th>INSS — salário de contribuição até</th><th className="num">Alíquota</th></tr></thead>
              <tbody>{t.faixas_inss.map((f: any) => <tr key={f.ate}><td>{brl(f.ate)}</td><td className="num">{f.aliquota}%</td></tr>)}</tbody>
            </table></div>
            <div className="tabela"><table>
              <thead><tr><th>IRRF — base até</th><th className="num">Alíquota</th><th className="num">Dedução</th></tr></thead>
              <tbody>{t.faixas_irrf.map((f: any, i: number) => <tr key={i}><td>{f.ate == null ? 'acima' : brl(f.ate)}</td><td className="num">{f.aliquota}%</td><td className="num">{brl(f.deducao)}</td></tr>)}</tbody>
            </table></div>
          </div>
        </div>
      ))}
    </>
  )
}

// lane B — movimentações com aprovação, vigência e histórico funcional.
export function MovimentacoesRH() {
  const { me, pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [funcionarios, setFuncionarios] = useState<any[]>([])
  const [cargos, setCargos] = useState<any[]>([])
  const [departamentos, setDepartamentos] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [cancelamento, setCancelamento] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [historico, setHistorico] = useState<any[]>([])
  useEffect(() => {
    if (detalhe?.funcionario_id) api(`/folha/funcionarios/${detalhe.funcionario_id}/historico-funcional`).then(setHistorico).catch(() => setHistorico([]))
    else setHistorico([])
  }, [detalhe?.funcionario_id])
  const carregar = useCallback(async () => {
    const [movs, funcs, cs, ds] = await Promise.all([api('/folha/movimentacoes'), api('/folha/funcionarios'),
      api('/folha/cargos'), api('/folha/departamentos')])
    setLista(movs); setFuncionarios(funcs); setCargos(cs); setDepartamentos(ds)
  }, [])
  useEffect(() => { carregar().catch(e => setErro(e.message)) }, [carregar])
  const funcionario = (id: any) => funcionarios.find(f => String(f.id) === String(id))
  const selecionar = (id: string) => {
    const f = funcionario(id)
    setForm({ ...form, funcionario_id: id, filial_destino_id: f?.filial_id ?? me.filial_id,
      cargo_id: f?.cargo_id ?? '', departamento_id: f?.departamento_id ?? '', salario: f?.salario ?? '' })
  }
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro(''); setOcupado(true)
    try {
      const body = { ...form, funcionario_id: Number(form.funcionario_id), cargo_id: Number(form.cargo_id),
        filial_destino_id: Number(form.filial_destino_id), departamento_id: Number(form.departamento_id), salario: Number(form.salario) }
      await api(`/folha/movimentacoes${form.id ? `/${form.id}` : ''}`, { method: form.id ? 'PUT' : 'POST', body })
      setForm(null); await carregar()
    } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }
  const acao = async (m: any, nome: string, motivo?: string) => {
    setErro(''); setOcupado(true)
    try {
      const novo = await api(`/folha/movimentacoes/${m.id}/${nome}`, { method: 'POST', ...(motivo ? { body: { motivo } } : {}) })
      setDetalhe(novo); setCancelamento(null); await carregar()
    } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }
  const editar = (m: any) => {
    setErro(''); setDetalhe(null)
    setForm({ id: m.id, funcionario_id: m.funcionario_id, tipo: m.tipo, vigencia: m.vigencia, motivo: m.motivo,
      filial_destino_id: m.novo.filial_id, cargo_id: m.novo.cargo_id, departamento_id: m.novo.departamento_id, salario: m.novo.salario })
  }
  const campos: [string, string, (v: any) => string][] = [
    ['filial_id', 'Filial', v => me.filiais.find(f => f.id === v)?.nome ?? `Filial ${v}`],
    ['cargo_id', 'Cargo', v => cargos.find(c => c.id === v)?.descricao ?? String(v)],
    ['departamento_id', 'Departamento', v => departamentos.find(d => d.id === v)?.descricao ?? String(v)],
    ['salario', 'Salário', v => brl(v)], ['tipo_salario', 'Modalidade salarial', String], ['horas_mensais', 'Horas mensais', String],
  ]
  return <>
    <div className="topo"><h1>Contratos e movimentações</h1>
      {pode('RH_MOVIMENTACOES', 'incluir') && <button className="primario" onClick={() => {
        setErro(''); setForm({ funcionario_id: '', tipo: 'SALARIO', vigencia: `${hoje().slice(0, 7)}-01`, motivo: '',
          filial_destino_id: me.filial_id, cargo_id: '', departamento_id: '', salario: '' })
      }}>Nova movimentação</button>}
    </div>
    <p className="muted">Salário, cargo e lotação são preservados por competência. A aprovação exige outro responsável; a aplicação ocorre a partir da vigência.</p>
    {erro && !form && !detalhe && !cancelamento && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Tipo</th><th>Vigência</th><th>Situação</th><th>Motivo</th><th /></tr></thead>
      <tbody>{lista.map(m => <tr key={m.id}><td>{funcionario(m.funcionario_id)?.nome ?? `Funcionário ${m.funcionario_id}`}</td>
        <td>{m.tipo}</td><td>{dataBR(m.vigencia)}</td><td>{m.status}</td><td>{m.motivo}</td>
        <td><button onClick={() => { setErro(''); setDetalhe(m) }}>Consultar</button></td></tr>)}</tbody>
    </table>{!lista.length && <div className="vazio">Nenhuma movimentação registrada nesta filial.</div>}</div>
    {form && <Modal titulo={form.id ? 'Editar movimentação' : 'Nova movimentação'} onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><h2>Contexto corporativo</h2><div className="form">
        <label className="span4">Funcionário<select required disabled={!!form.id} value={form.funcionario_id} onChange={e => selecionar(e.target.value)}>
          <option value="" />{funcionarios.filter(f => f.situacao === 'ATIVO').map(f => <option value={f.id} key={f.id}>{f.matricula} — {f.nome}</option>)}
        </select></label>
        <label className="span2">Filial de destino<select required value={form.filial_destino_id ?? ''} onChange={e => setForm({ ...form, filial_destino_id: e.target.value })}>
          <option value="" />{me.filiais.map(f => <option value={f.id} key={f.id}>{f.nome}</option>)}
        </select></label>
        <label className="span2">Departamento de destino<select required value={form.departamento_id} onChange={e => setForm({ ...form, departamento_id: e.target.value })}>
          <option value="" />{departamentos.map(d => <option value={d.id} key={d.id}>{d.descricao}</option>)}
        </select></label>
      </div><h2>Identificação e operação</h2><div className="form">
        <label className="span2">Tipo<select value={form.tipo} onChange={e => setForm({ ...form, tipo: e.target.value })}>
          <option value="SALARIO">Alteração salarial</option><option value="PROMOCAO">Promoção</option><option value="TRANSFERENCIA">Transferência</option>
        </select></label>
        <label className="span2">Cargo de destino<select required value={form.cargo_id} onChange={e => setForm({ ...form, cargo_id: e.target.value })}>
          <option value="" />{cargos.map(c => <option value={c.id} key={c.id}>{c.descricao}</option>)}
        </select></label>
        <label className="span2">Novo salário<input type="number" min="0.01" step="0.01" required value={form.salario} onChange={e => setForm({ ...form, salario: e.target.value })} /></label>
        <label className="span2">Vigência (primeiro dia do mês)<input type="date" required value={form.vigencia} onChange={e => setForm({ ...form, vigencia: e.target.value })} /></label>
      </div><h2>Processo e aprovação</h2>
      <label>Justificativa<textarea required minLength={10} maxLength={2000} value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
      <div className="botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button disabled={ocupado} className="primario">Salvar rascunho</button></div></form>
    </Modal>}
    {detalhe && !cancelamento && <Modal titulo={`Movimentação ${detalhe.id} — ${detalhe.status}`} onFechar={() => setDetalhe(null)}>
      {erro && <div className="erro">{erro}</div>}
      <p>{detalhe.motivo} · Vigência: {dataBR(detalhe.vigencia)}</p>
      <div className="tabela"><table><thead><tr><th>Histórico funcional</th><th>Anterior</th><th>Novo</th></tr></thead>
        <tbody>{campos.map(([campo, label, exibir]) => <tr key={campo}><td>{label}</td><td>{exibir(detalhe.anterior[campo])}</td><td>{exibir(detalhe.novo[campo])}</td></tr>)}</tbody></table></div>
      <p>Solicitante #{detalhe.solicitante_id}{detalhe.aprovador_id && ` · Aprovador #${detalhe.aprovador_id}`}{detalhe.aplicado_em && ` · Aplicada em ${dataBR(detalhe.aplicado_em)}`}</p>
      {detalhe.cancelamento_motivo && <p>Cancelamento: {detalhe.cancelamento_motivo}</p>}
      {historico.length > 0 && <div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th>Descrição</th><th className="num">Valor anterior</th><th className="num">Novo valor</th></tr></thead>
        <tbody>{historico.map((h, i) => <tr key={i}><td>{dataBR(h.data)}</td><td>{h.tipo}</td><td>{h.descricao}</td>
          <td className="num">{h.valor_anterior != null ? brl(h.valor_anterior) : ''}</td><td className="num">{h.novo_valor != null ? brl(h.novo_valor) : ''}</td></tr>)}</tbody></table></div>}
      <div className="botoes">
        {detalhe.status === 'RASCUNHO' && pode('RH_MOVIMENTACOES', 'alterar') && <button disabled={ocupado} onClick={() => editar(detalhe)}>Editar</button>}
        {detalhe.status === 'RASCUNHO' && pode('RH_MOVIMENTACOES', 'aprovar') && detalhe.solicitante_id !== me.usuario.id &&
          <button disabled={ocupado} onClick={() => acao(detalhe, 'aprovar')}>Aprovar</button>}
        {detalhe.status === 'APROVADA' && pode('RH_MOVIMENTACOES', 'executar') && <button disabled={ocupado} className="primario" onClick={() => acao(detalhe, 'executar')}>Aplicar na vigência</button>}
        {['RASCUNHO', 'APROVADA'].includes(detalhe.status) && pode('RH_MOVIMENTACOES', 'cancelar') && <button disabled={ocupado} onClick={() => setCancelamento({ id: detalhe.id, motivo: '' })}>Cancelar movimentação</button>}
      </div>
    </Modal>}
    {cancelamento && <Modal titulo="Cancelar movimentação" onFechar={() => setCancelamento(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={e => { e.preventDefault(); acao(cancelamento, 'cancelar', cancelamento.motivo) }}>
        <label>Justificativa<textarea required minLength={10} maxLength={2000} value={cancelamento.motivo} onChange={e => setCancelamento({ ...cancelamento, motivo: e.target.value })} /></label>
        <div className="botoes"><button type="button" onClick={() => setCancelamento(null)}>Voltar</button><button disabled={ocupado}>Confirmar cancelamento</button></div>
      </form></Modal>}
  </>
}

export function IdentidadesRH() {
  const { pode } = useAuth()
  const [lista, setLista] = useState<any[]>([])
  const [funcionarios, setFuncionarios] = useState<any[]>([])
  const [usuarios, setUsuarios] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [revogacao, setRevogacao] = useState<any | null>(null)
  const [detalhe, setDetalhe] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const carregar = useCallback(async () => { setLista(await api('/folha/identidades')) }, [])
  useEffect(() => { carregar().catch(e => setErro(e.message)) }, [carregar])
  const novo = async () => {
    setErro('')
    try {
      const [fs, us] = await Promise.all([api('/folha/funcionarios?situacao=ATIVO'), api('/folha/identidades/usuarios')])
      setFuncionarios(fs); setUsuarios(us); setForm({ funcionario_id: '', usuario_id: '', motivo: '' })
    } catch (e: any) { setErro(e.message) }
  }
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro(''); setOcupado(true)
    try {
      if (revogacao) await api(`/folha/identidades/${revogacao.id}/revogar`, { body: { motivo: revogacao.motivo } })
      else await api('/folha/identidades', { body: { ...form, funcionario_id: Number(form.funcionario_id), usuario_id: Number(form.usuario_id) } })
      setForm(null); setRevogacao(null); await carregar()
    } catch (e: any) { setErro(e.message) } finally { setOcupado(false) }
  }
  return <>
    <div className="topo"><h1>Identidades e desligamento</h1>
      {pode('RH_IDENTIDADES', 'incluir') && pode('SEG_USUARIOS', 'alterar') && <button className="primario" onClick={novo}>Vincular usuário</button>}
    </div>
    <p className="muted">O vínculo identifica a conta corporativa do funcionário. A rescisão revoga suas sessões e acessos; estornar a rescisão mantém a conta revogada.</p>
    {erro && !form && !revogacao && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Funcionário</th><th>Conta</th><th>Situação</th><th>Sessões revogadas</th><th /></tr></thead>
      <tbody>{lista.map(v => <tr key={v.id}><td>{v.funcionario_nome}</td><td>{v.usuario_nome}<br />{v.usuario_email}</td><td>{v.status}</td><td>{v.sessoes_revogadas}</td>
        <td className="acoes"><button onClick={() => setDetalhe(v)}>Histórico</button>
          {v.status === 'VINCULADA' && pode('RH_IDENTIDADES', 'revogar') && pode('SEG_USUARIOS', 'alterar') && <button className="perigo" onClick={() => { setErro(''); setRevogacao({ ...v, motivo: '' }) }}>Revogar</button>}
        </td></tr>)}</tbody></table>{!lista.length && <div className="vazio">Nenhuma conta vinculada nesta filial.</div>}</div>
    {form && <Modal titulo="Vincular conta do funcionário" onFechar={() => setForm(null)}>
      {erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar} className="form"><label className="span4">Funcionário<select required value={form.funcionario_id} onChange={e => setForm({ ...form, funcionario_id: e.target.value })}>
        <option value="" />{funcionarios.map(f => <option key={f.id} value={f.id}>{f.matricula} — {f.nome}</option>)}</select></label>
        <label className="span4">Usuário<select required value={form.usuario_id} onChange={e => setForm({ ...form, usuario_id: e.target.value })}>
          <option value="" />{usuarios.map(u => <option key={u.id} value={u.id}>{u.nome} — {u.email}</option>)}</select></label>
        <label className="span4">Justificativa<textarea required minLength={10} maxLength={2000} value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
        <div className="span4 botoes"><button type="button" onClick={() => setForm(null)}>Cancelar</button><button disabled={ocupado} className="primario">Vincular</button></div>
      </form></Modal>}
    {revogacao && <Modal titulo={`Revogar acesso — ${revogacao.funcionario_nome}`} onFechar={() => setRevogacao(null)}>
      <p>A conta ficará inativa e todas as sessões abertas serão encerradas.</p>{erro && <div className="erro">{erro}</div>}
      <form onSubmit={salvar}><label>Justificativa<textarea required minLength={10} maxLength={2000} value={revogacao.motivo} onChange={e => setRevogacao({ ...revogacao, motivo: e.target.value })} /></label>
        <div className="botoes"><button type="button" onClick={() => setRevogacao(null)}>Cancelar</button><button disabled={ocupado} className="perigo">Confirmar revogação</button></div>
      </form></Modal>}
    {detalhe && <Modal titulo={`Histórico — ${detalhe.funcionario_nome}`} onFechar={() => setDetalhe(null)}>
      <p>Vínculo: {dataBR(detalhe.criado_em)} · Responsável #{detalhe.vinculado_por_id}<br />{detalhe.motivo}</p>
      {detalhe.revogado_em && <><p>Revogação: {dataBR(detalhe.revogado_em)} · Responsável #{detalhe.revogado_por_id}<br />{detalhe.motivo_revogacao}</p>
        <p>{detalhe.sessoes_revogadas} sessão(ões) encerrada(s). {detalhe.acessos_revogados.length} acesso(s) removido(s).</p>
        <ul>{detalhe.acessos_revogados.map((a: any, i: number) => <li key={i}>{a.sistema} · Perfil {a.perfil_id ?? 'supervisor'}</li>)}</ul></>}
    </Modal>}
  </>
}
