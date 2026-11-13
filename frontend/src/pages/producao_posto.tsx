// Terminal do posto de trabalho (claude-2 — V10 pacote B: AUT-028 / V10-PROD-02)
// AUT-027: abaixo da fila, a sequência proposta do centro (aceite) e o impedimento da operação informado pelo operador.
// Fila das operações liberadas do centro, leitura/digitação do QR da OP e botões iniciar, pausar, retomar e concluir.
// As horas são gravadas pelo servidor; a conclusão leva uma chave por toque, então o duplo clique não duplica.
import { useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Situacao, tentar } from './estoque_wms'

const TIPOS_IMPEDIMENTO = ['MATERIAL', 'FERRAMENTA', 'PROJETO', 'EQUIPAMENTO', 'OUTRO']
const MOTIVOS = ['SETUP', 'MANUTENCAO', 'QUEBRA', 'FALTA_MATERIAL', 'FALTA_OPERADOR', 'QUALIDADE', 'ENERGIA', 'OUTROS']

export function PostoProducao() {
  const { pode } = useAuth()
  const [centros, setCentros] = useState<any[]>([])
  const [centro, setCentro] = useState('')
  const [fila, setFila] = useState<any[]>([])
  const [qr, setQr] = useState('')
  const [operador, setOperador] = useState('')
  const [erro, setErro] = useState('')
  const [concluindo, setConcluindo] = useState<any>(null)
  const [motivo, setMotivo] = useState('FALTA_MATERIAL')
  const [seq, setSeq] = useState<any>(null)
  const [imp, setImp] = useState({ operacao_id: '', tipo: 'MATERIAL', descricao: '' })
  const [aviso, setAviso] = useState('')

  const carregar = () => api(`/producao/posto/fila${centro ? `?centro_trabalho_id=${centro}` : ''}`).then(setFila).catch(e => setErro(e.message))
  useEffect(() => { api('/producao/centros').then(setCentros).catch(() => undefined) }, [])
  useEffect(() => { carregar() }, [centro]) // eslint-disable-line react-hooks/exhaustive-deps

  const buscarQr = () => tentar(() => api(`/producao/posto/qr/${encodeURIComponent(qr.trim())}`), setErro, r => { setFila(r); setQr('') })
  const agir = (caminho: string, corpo?: unknown) => tentar(() => api(caminho, { method: 'POST', body: corpo ?? {} }), setErro, () => { setConcluindo(null); carregar() })
  const iniciar = (l: any) => {
    if (operador.trim().length < 2) { setErro('Informe o nome do operador'); return }
    agir('/producao/posto/iniciar', { operacao_id: l.operacao_id, operador: operador.trim() })
  }
  const concluir = () => agir(`/producao/posto/${concluindo.sessao_id}/concluir`, {
    quantidade_boa: Number(concluindo.boa || 0), quantidade_refugo: Number(concluindo.refugo || 0),
    justificativa_perda: concluindo.justificativa || null, finaliza_operacao: !!concluindo.finaliza, chave: concluindo.chave,
  })

  const propor = () => tentar(() => api(`/producao/centros-trabalho/${centro}/sequencia`), setErro, setSeq)
  const aceitar = () => tentar(() => api(`/producao/centros-trabalho/${centro}/sequencia/aceitar`, { method: 'POST', body: {} }), setErro, () => { setAviso('Sequência aceita e publicada'); propor() })
  const informarImpedimento = () => tentar(() => api('/producao/impedimentos', { method: 'POST', body: { operacao_id: Number(imp.operacao_id), tipo: imp.tipo, descricao: imp.descricao.trim() } }), setErro,
    () => { setAviso('Impedimento informado'); setImp({ ...imp, descricao: '' }); carregar(); propor() })
  const resolver = (id: number) => tentar(() => api(`/producao/impedimentos/${id}/resolver`, { method: 'POST', body: {} }), setErro, () => { setAviso('Impedimento resolvido'); carregar(); propor() })

  return <div>
    <div className="topo"><h1>Posto de trabalho</h1></div>
    {erro && <div className="erro">{erro}</div>}
    {aviso && <div className="ok">{aviso}</div>}
    <div className="filtros">
      <label>Centro de trabalho<select value={centro} onChange={e => setCentro(e.target.value)}><option value="">Todos</option>{centros.map(c => <option key={c.id} value={c.id}>{c.codigo} - {c.descricao}</option>)}</select></label>
      <label>Operador<input value={operador} onChange={e => setOperador(e.target.value)} placeholder="Nome" /></label>
      <label>QR da OP<input value={qr} onChange={e => setQr(e.target.value)} onKeyDown={e => e.key === 'Enter' && buscarQr()} placeholder="OP-123 (leitor ou digitação)" /></label>
      <button onClick={buscarQr} disabled={!qr.trim()}>Buscar OP</button>
      <button onClick={carregar}>Atualizar fila</button>
    </div>
    <div className="tabela-rolavel"><table>
      <thead><tr><th>OP</th><th>Etapa</th><th>Qtd</th><th>Prioridade</th><th>Situação</th><th></th></tr></thead>
      <tbody>{fila.map(l => <tr key={l.operacao_id}>
        <td>{l.ordem_numero}</td><td>{l.sequencia} - {l.descricao}</td><td>{l.prevista}</td><td>{l.prioridade}</td>
        <td>{l.sessao_status ? <Situacao s={l.sessao_status} /> : 'Aguardando'}</td>
        <td className="botoes">
          {!l.sessao_id && pode('PRD_APONTAMENTOS', 'incluir') && <button className="primario" onClick={() => iniciar(l)}>Iniciar</button>}
          {l.sessao_status === 'EM_ANDAMENTO' && <>
            <select value={motivo} onChange={e => setMotivo(e.target.value)}>{MOTIVOS.map(m => <option key={m} value={m}>{m.replace(/_/g, ' ')}</option>)}</select>
            <button onClick={() => agir(`/producao/posto/${l.sessao_id}/pausar`, { motivo })}>Pausar</button>
            <button className="primario" onClick={() => setConcluindo({ ...l, boa: '', refugo: '', justificativa: '', finaliza: false, chave: `${l.sessao_id}-${Date.now()}` })}>Concluir</button>
          </>}
          {l.sessao_status === 'PAUSADA' && <button className="primario" onClick={() => agir(`/producao/posto/${l.sessao_id}/retomar`)}>Retomar</button>}
        </td></tr>)}
        {!fila.length && <tr><td colSpan={6}>Nenhuma operação liberada para este centro.</td></tr>}</tbody>
    </table></div>
    {concluindo && <div className="cartao">
      <h3>Concluir OP {concluindo.ordem_numero} · etapa {concluindo.sequencia}</h3>
      <div className="filtros">
        <label>Quantidade boa<input type="number" min="0" value={concluindo.boa} onChange={e => setConcluindo({ ...concluindo, boa: e.target.value })} /></label>
        <label>Refugo<input type="number" min="0" value={concluindo.refugo} onChange={e => setConcluindo({ ...concluindo, refugo: e.target.value })} /></label>
        <label>Justificativa da perda<input value={concluindo.justificativa} onChange={e => setConcluindo({ ...concluindo, justificativa: e.target.value })} /></label>
        <label><input type="checkbox" checked={concluindo.finaliza} onChange={e => setConcluindo({ ...concluindo, finaliza: e.target.checked })} /> Etapa terminada</label>
      </div>
      <div className="botoes"><button onClick={() => setConcluindo(null)}>Cancelar</button><button className="primario" onClick={concluir}>Confirmar quantidade</button></div>
    </div>}
    <div className="cartao">
      <h3>Sequência do posto</h3>
      {!centro ? <p>Escolha um centro de trabalho para ver a sequência proposta.</p> : <>
        <div className="botoes">
          <button onClick={propor}>Propor sequência</button>
          {seq?.itens?.length > 0 && pode('PRD_CENTROS', 'alterar') && <button className="primario" onClick={aceitar}>Aceitar sequência</button>}
        </div>
        {seq && <div className="tabela-rolavel"><table>
          <thead><tr><th>#</th><th>OP</th><th>Etapa</th><th>Prazo</th><th>Horas</th><th>Início</th><th>Observação</th><th></th></tr></thead>
          <tbody>{seq.itens.map((i: any) => <tr key={i.operacao_id}>
            <td>{i.posicao}</td><td>{i.ordem_numero}</td><td>{i.sequencia}</td><td>{i.prazo}</td><td>{i.horas}</td><td>{i.inicio ?? '—'}</td>
            <td>{i.motivo ? `Fim da fila: ${i.motivo}` : i.setup_agrupado ? 'Setup agrupado' : ''}</td>
            <td>{i.impedimento_id && pode('PRD_APONTAMENTOS', 'incluir') && <button onClick={() => resolver(i.impedimento_id)}>Resolver impedimento</button>}</td></tr>)}
            {!seq.itens.length && <tr><td colSpan={8}>Nenhuma operação aberta neste centro.</td></tr>}</tbody>
        </table></div>}
        {pode('PRD_APONTAMENTOS', 'incluir') && <div className="filtros">
          <label>Operação impedida<select value={imp.operacao_id} onChange={e => setImp({ ...imp, operacao_id: e.target.value })}><option value="">Escolha</option>{fila.map(l => <option key={l.operacao_id} value={l.operacao_id}>{l.ordem_numero} · etapa {l.sequencia}</option>)}</select></label>
          <label>Tipo<select value={imp.tipo} onChange={e => setImp({ ...imp, tipo: e.target.value })}>{TIPOS_IMPEDIMENTO.map(t => <option key={t} value={t}>{t}</option>)}</select></label>
          <label>O que impede<input value={imp.descricao} onChange={e => setImp({ ...imp, descricao: e.target.value })} placeholder="Descreva (mín. 5 letras)" /></label>
          <button onClick={informarImpedimento} disabled={!imp.operacao_id || imp.descricao.trim().length < 5}>Informar impedimento</button>
        </div>}
      </>}
    </div>
  </div>
}
