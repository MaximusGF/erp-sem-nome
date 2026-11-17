import { useCallback, useEffect, useState } from 'react'
import { api, brl, dataBR, hoje, num } from '../api'
import { useAuth } from '../auth'
import Modal from '../components/Modal'
import { ProcedimentoVigente } from '../components/ProcedimentoVigente'
import { Abas, Kpi, Selecao, Situacao, n, tentar, useCadastrosCompras } from './compras_comum'
import { confirmar, pedirTexto } from '../components/Dialogo'

// ---- Aprovação da compra (ERP-0044) -------------------------------------------------------

export function AprovacaoCompra() {
  const { pode } = useAuth()
  const { nomeUsuario } = useCadastrosCompras()
  const [pendentes, setPendentes] = useState(true)
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [parecer, setParecer] = useState('')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`/compras/aprovacoes?pendentes=${pendentes}`).then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message)) }, [pendentes])
  useEffect(carregar, [carregar])
  const decidir = async (aprovar: boolean) => {
    if (!aprovar && !parecer.trim()) { setErro('Informe o motivo da reprovação'); return }
    if (!(await confirmar(aprovar ? 'Aprovar este nível?' : 'Reprovar a requisição?'))) return
    tentar(() => api(`/compras/requisicoes/${sel.id}/${aprovar ? 'aprovar' : 'reprovar'}`, { body: { observacao: parecer || null } }), setErro, () => { setParecer(''); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Aprovação da compra</h1>
        <label className="check"><input type="checkbox" checked={pendentes} onChange={e => setPendentes(e.target.checked)} /> Só pendentes</label></div>
      <p className="muted">Alçadas por valor em sequência; um nível pode exigir aprovação paralela (quórum de aprovadores distintos) e aceitar o substituto do aprovador ou a delegação vigente do workflow.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Título</th><th>Solicitante</th><th className="num">Valor total</th><th>Alçada aplicável</th><th>Quórum</th><th>Orçamento</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className={`clicavel${sel?.id === r.id ? ' selecionada' : ''}`} onClick={() => setSel(r)}>
          <td>{r.numero}</td><td>{r.titulo}</td><td>{nomeUsuario(r.solicitante_id)}</td><td className="num">{brl(r.valor_estimado)}</td><td>{r.alcada_aplicavel ?? '—'}</td>
          <td>{r.quorum ? `${r.votos_nivel}/${r.quorum}` : ''}</td><td>{r.orcamento.situacao.replace(/_/g, ' ')}</td><td><Situacao s={r.status} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nada a aprovar.</div>}</div>
      {sel && <>
        <h2>Requisição {sel.numero} · documento de origem: requisição de compra</h2>
        <p className="muted">{sel.orcamento.texto}{sel.fornecedor_homologado && <> · fornecedor da cotação: {sel.fornecedor_homologado}</>}</p>
        <div className="tabela"><table><thead><tr><th>Nível</th><th>Alçada</th><th>Decisão</th><th>Quando</th><th>Observação</th></tr></thead>
          <tbody>{sel.trilha.map((a: any) => <tr key={a.id}><td>{a.ordem}</td><td>{a.descricao}</td><td><Situacao s={a.decisao} /></td><td>{dataBR(a.data_hora)}</td><td>{a.observacao}</td></tr>)}</tbody></table></div>
        <h2>Decisões</h2>
        <div className="tabela"><table><thead><tr><th>Nível</th><th>Responsável</th><th>Substituindo</th><th>Data</th><th>Parecer</th><th>Decisão</th></tr></thead>
          <tbody>{sel.decisoes.map((v: any) => <tr key={v.id}><td>{v.ordem}</td><td>{nomeUsuario(v.usuario_id)}</td><td>{v.substituindo_id ? nomeUsuario(v.substituindo_id) : ''}</td><td>{dataBR(v.data_hora)}</td><td>{v.parecer}</td><td><Situacao s={v.decisao} /></td></tr>)}</tbody></table>
          {sel.decisoes.length === 0 && <div className="vazio">Sem decisões.</div>}</div>
        {sel.status === 'EM_APROVACAO' && pode('CMP_COTACOES', 'aprovar') && <>
          <div className="form"><label className="span4">Parecer / motivo (obrigatório na reprovação)<input maxLength={255} value={parecer} onChange={e => setParecer(e.target.value)} /></label></div>
          <div className="botoes"><button className="perigo" onClick={() => decidir(false)}>Reprovar</button><button className="primario" disabled={!sel.posso_decidir} onClick={() => decidir(true)}>Aprovar nível {sel.nivel_atual}</button></div>
        </>}
      </>}
    </>
  )
}

// ---- Acompanhamento de OCs (ERP-0046) ------------------------------------------------------

export function AcompanhamentoOcs() {
  const { pode } = useAuth()
  const { fornecedores, usuarios } = useCadastrosCompras()
  const [filtro, setFiltro] = useState({ status: '', fornecedor_id: '', atrasadas: false })
  const [lista, setLista] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [modal, setModal] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (filtro.status) qs.set('status', filtro.status)
    if (filtro.fornecedor_id) qs.set('fornecedor_id', filtro.fornecedor_id)
    if (filtro.atrasadas) qs.set('atrasadas', 'true')
    api<any[]>(`/compras/ordens?${qs}`).then(setLista).catch(e => setErro(e.message))
  }, [filtro])
  useEffect(carregar, [carregar])
  const abrir = (id: number) => api(`/compras/ordens/${id}`).then(setSel).catch(e => setErro(e.message))
  const enviar = (caminho: string, corpo: any, metodo?: string) => tentar(() => api(`/compras/ordens/${sel.id}/${caminho}`, { method: metodo, body: corpo }), setErro, r => { setModal(null); if (r) setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Acompanhamento de OCs</h1></div>
      <div className="filtros">
        <label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="">Todas</option>
          {['EMITIDA', 'CONFIRMADA', 'PARCIAL', 'RECEBIDA', 'ENCERRADA', 'RECUSADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></label>
        <label>Fornecedor<Selecao itens={fornecedores} value={filtro.fornecedor_id} vazio="Todos" rotulo={f => f.nome} onChange={v => setFiltro({ ...filtro, fornecedor_id: v })} /></label>
        <label className="check"><input type="checkbox" checked={filtro.atrasadas} onChange={e => setFiltro({ ...filtro, atrasadas: e.target.checked })} /> Só atrasadas</label>
      </div>
      {erro && !modal && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>OC</th><th>Fornecedor</th><th>Emissão</th><th>Confirmação</th><th>Prometida</th><th className="num">Pedida</th><th className="num">Recebida</th><th className="num">Faturada</th><th className="num">Saldo pendente</th><th className="num">Valor</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className={`clicavel${o.atrasada ? ' alerta' : ''}${sel?.id === o.id ? ' selecionada' : ''}`} onClick={() => abrir(o.id)}>
          <td>{o.numero}</td><td>{o.fornecedor}</td><td>{dataBR(o.data_emissao)}</td><td>{o.confirmacao}</td><td>{dataBR(o.data_prometida)}{o.atrasada && ' ⚠'}</td>
          <td className="num">{num(o.quantidade_pedida, 2)}</td><td className="num">{num(o.quantidade_recebida, 2)}</td><td className="num">{num(o.quantidade_faturada, 2)}</td>
          <td className="num">{num(o.saldo_pendente, 2)}</td><td className="num">{o.moeda !== 'BRL' && `${o.moeda} `}{brl(o.valor_total)}</td><td><Situacao s={o.status} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma OC.</div>}</div>
      {sel && <>
        <h2>OC {sel.numero} · {sel.fornecedor} · {sel.modalidade}{sel.moeda !== 'BRL' && ` · ${sel.moeda} câmbio ${num(sel.taxa_cambio, 4)}`}</h2>
        <div className="botoes">
          {sel.status === 'EMITIDA' && sel.confirmacao === 'PENDENTE' && pode('CMP_ORDENS', 'confirmar') && <button className="primario" onClick={() => setModal({ tipo: 'confirmar', confirmada: true, data_prometida: sel.data_prometida ?? hoje(), observacao: '' })}>Resposta do fornecedor</button>}
          {['EMITIDA', 'CONFIRMADA', 'PARCIAL'].includes(sel.status) && pode('CMP_ORDENS', 'alterar') && <>
            <button onClick={() => setModal({ tipo: 'followup', tipo_ocorrencia: 'CONTATO', ocorrencia: '', nova_previsao: '', escalonado_para: '' })}>Registrar follow-up</button>
            <button onClick={() => setModal({ tipo: 'custo', tipo_custo: 'FRETE', descricao: '', valor: '', criterio: 'VALOR', fornecedor_id: '', vencimento: '' })}>Custo adicional</button></>}
          {['EMITIDA', 'CONFIRMADA', 'PARCIAL'].includes(sel.status) && pode('CMP_ORDENS', 'encerrar') && <button className="perigo" onClick={async () => { const j = await pedirTexto('Justificativa do encerramento do saldo pendente:'); if (j) enviar('encerrar-saldo', { justificativa: j }) }}>Encerrar saldo</button>}
        </div>
        <h2>Entregas por item</h2>
        <div className="tabela"><table><thead><tr><th>Item</th><th>Descrição</th><th className="num">Pedida</th><th className="num">Recebida</th><th className="num">Aceita</th><th className="num">Rejeitada</th><th className="num">Faturada</th><th className="num">Devolvida</th><th className="num">Encerrada</th><th className="num">Saldo</th><th>Previsão</th><th className="num">Custo entrada</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.item}</td><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num">{num(i.quantidade_recebida, 2)}</td><td className="num">{num(i.quantidade_aceita, 2)}</td>
            <td className="num">{num(i.quantidade_rejeitada, 2)}</td><td className="num">{num(i.quantidade_faturada, 2)}</td><td className="num">{num(i.quantidade_devolvida, 2)}</td><td className="num">{num(i.quantidade_encerrada, 2)}</td>
            <td className="num">{num(i.saldo_pendente, 2)}</td><td>{dataBR(i.data_prevista)}</td><td className="num">{i.custo_entrada ? brl(i.custo_entrada.custo_unitario) : ''}</td></tr>)}</tbody></table></div>
        <h2>Entregas (recebimentos)</h2>
        <div className="tabela"><table><thead><tr><th>Documento</th><th>Data</th><th>NF</th><th className="num">Itens</th><th>Situação</th></tr></thead>
          <tbody>{sel.recebimentos.map((r: any) => <tr key={r.id}><td>{r.numero}</td><td>{dataBR(r.data_conferencia)}</td><td>{r.nota_fiscal}</td><td className="num">{r.itens.length}</td><td><Situacao s={r.status} /></td></tr>)}</tbody></table></div>
        <h2>Follow-up</h2>
        <div className="tabela"><table><thead><tr><th>Quando</th><th>Tipo</th><th>Ocorrência</th><th>Nova previsão</th><th>Escalonado para</th></tr></thead>
          <tbody>{sel.followups.map((f: any) => <tr key={f.id}><td>{dataBR(f.data_hora)}</td><td>{f.tipo}</td><td>{f.ocorrencia}</td><td>{dataBR(f.nova_previsao)}</td><td>{usuarios.find(u => u.id === f.escalonado_para)?.nome ?? ''}</td></tr>)}</tbody></table>
          {sel.followups.length === 0 && <div className="vazio">Sem follow-up.</div>}</div>
        {sel.custos.length > 0 && <><h2>Custos adicionais (rateados no custo de entrada)</h2>
          <div className="tabela"><table><thead><tr><th>Tipo</th><th>Descrição</th><th>Critério</th><th className="num">Valor</th><th>Título</th><th /></tr></thead>
            <tbody>{sel.custos.map((c: any) => <tr key={c.id}><td>{c.tipo}</td><td>{c.descricao}</td><td>{c.criterio}</td><td className="num">{brl(c.valor)}</td><td>{c.gerou_titulo ? 'gerado' : ''}</td>
              <td>{pode('CMP_ORDENS', 'alterar') && <button className="pequeno perigo" onClick={async () => (await confirmar('Remover o custo?')) && enviar(`custos/${c.id}`, undefined, 'DELETE')}>×</button>}</td></tr>)}</tbody></table></div></>}
        {sel.titulos.length > 0 && <p className="muted">Título gerado na emissão: {sel.titulos.map((t: any) => `${t.numero}/${t.parcela} ${brl(t.valor)} (${t.status})`).join('; ')}</p>}
      </>}
      {modal?.tipo === 'confirmar' && <Modal estreito titulo="Resposta do fornecedor" onFechar={() => setModal(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Confirmação<select value={modal.confirmada ? 'S' : 'N'} onChange={e => setModal({ ...modal, confirmada: e.target.value === 'S' })}><option value="S">Confirmou</option><option value="N">Recusou</option></select></label>
          {modal.confirmada && <label className="span4">Data prometida *<input type="date" value={modal.data_prometida} onChange={e => setModal({ ...modal, data_prometida: e.target.value })} /></label>}
          <label className="span4">Observação{!modal.confirmada && ' (motivo da recusa) *'}<input maxLength={300} value={modal.observacao} onChange={e => setModal({ ...modal, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setModal(null)}>Cancelar</button><button className="primario" onClick={() => enviar('confirmar', { confirmada: modal.confirmada, data_prometida: modal.confirmada ? modal.data_prometida : null, observacao: modal.observacao || null })}>Registrar</button></div>
      </Modal>}
      {modal?.tipo === 'followup' && <Modal estreito titulo="Follow-up" onFechar={() => setModal(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Tipo<select value={modal.tipo_ocorrencia} onChange={e => setModal({ ...modal, tipo_ocorrencia: e.target.value })}>{['CONTATO', 'REPROGRAMACAO', 'ATRASO', 'ESCALONAMENTO'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span4">Ocorrência *<textarea rows={2} value={modal.ocorrencia} onChange={e => setModal({ ...modal, ocorrencia: e.target.value })} /></label>
          <label className="span2">Nova previsão<input type="date" value={modal.nova_previsao} onChange={e => setModal({ ...modal, nova_previsao: e.target.value })} /></label>
          <label className="span2">Escalonar para<Selecao itens={usuarios} value={modal.escalonado_para} rotulo={u => u.nome} onChange={v => setModal({ ...modal, escalonado_para: v })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setModal(null)}>Cancelar</button><button className="primario" onClick={() => enviar('followups', { tipo: modal.tipo_ocorrencia, ocorrencia: modal.ocorrencia, nova_previsao: modal.nova_previsao || null, escalonado_para: n(modal.escalonado_para) })}>Registrar</button></div>
      </Modal>}
      {modal?.tipo === 'custo' && <Modal estreito titulo="Custo adicional (compra nacional ou internacional)" onFechar={() => setModal(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Tipo<select value={modal.tipo_custo} onChange={e => setModal({ ...modal, tipo_custo: e.target.value })}>{['FRETE', 'SEGURO', 'IMPOSTO_IMPORTACAO', 'DESPESA_ADUANEIRA', 'ARMAZENAGEM', 'OUTROS'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label className="span2">Rateio por<select value={modal.criterio} onChange={e => setModal({ ...modal, criterio: e.target.value })}><option value="VALOR">Valor</option><option value="QUANTIDADE">Quantidade</option></select></label>
          <label className="span3">Descrição *<input maxLength={120} value={modal.descricao} onChange={e => setModal({ ...modal, descricao: e.target.value })} /></label>
          <label className="span1">Valor (R$) *<input type="number" min={0} step="0.01" value={modal.valor} onChange={e => setModal({ ...modal, valor: e.target.value })} /></label>
          <label className="span2">Prestador (gera título)<Selecao itens={fornecedores} value={modal.fornecedor_id} rotulo={f => f.nome} onChange={v => setModal({ ...modal, fornecedor_id: v })} /></label>
          <label className="span2">Vencimento<input type="date" value={modal.vencimento} onChange={e => setModal({ ...modal, vencimento: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setModal(null)}>Cancelar</button><button className="primario" onClick={() => enviar('custos', { tipo: modal.tipo_custo, descricao: modal.descricao, valor: Number(modal.valor), criterio: modal.criterio, fornecedor_id: n(modal.fornecedor_id), vencimento: modal.vencimento || null })}>Lançar</button></div>
      </Modal>}
    </>
  )
}

// ---- Conferência de recebimento (ERP-0049) ---------------------------------------------------

export function Recebimentos() {
  const { pode } = useAuth()
  const { locais } = useCadastrosCompras()
  const [lista, setLista] = useState<any[]>([])
  const [status, setStatus] = useState('')
  const [ocs, setOcs] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [aba, setAba] = useState('id')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>(`/compras/recebimentos${status ? `?status=${status}` : ''}`).then(setLista).catch(e => setErro(e.message)) }, [status])
  useEffect(carregar, [carregar])
  const novo = () => { api<any[]>('/compras/ordens?abertas=true').then(setOcs).catch(() => undefined); setAba('id'); setForm({ ordem_id: '', local_id: '', nota_fiscal: '', chave_idempotencia: `REC-${Date.now()}`, data_conferencia: hoje(), motivo_avaria: '', observacao: '', itens: [] }) }
  const escolherOc = (id: string) => api(`/compras/ordens/${id}`).then((o: any) => setForm((f: any) => ({ ...f, ordem_id: id, local_id: o.local_id ?? '', itens: o.itens.filter((i: any) => i.saldo_pendente > 0).map((i: any) => ({ oc_item_id: i.id, item: i.item, descricao: i.descricao, qtd_oc: i.saldo_pendente, quantidade_enviada: i.saldo_pendente, quantidade_entregue: i.saldo_pendente, quantidade_aceita: i.saldo_pendente, lote: '', motivo_avaria: '' })) }))).catch(e => setErro(e.message))
  const editar = (r: any) => { setAba('id'); setForm({ id: r.id, ordem_id: r.ordem_id, local_id: r.local_id ?? '', nota_fiscal: r.nota_fiscal ?? '', chave_idempotencia: r.chave_idempotencia ?? '', data_conferencia: r.data_conferencia, motivo_avaria: r.motivo_avaria ?? '', observacao: r.observacao ?? '', itens: r.itens.map((i: any) => ({ ...i, qtd_oc: i.quantidade_oc, lote: i.lote ?? '', motivo_avaria: i.motivo_avaria ?? '' })) }) }
  const salvar = () => {
    const corpo = { ordem_id: Number(form.ordem_id), local_id: n(form.local_id), nota_fiscal: form.nota_fiscal || null, chave_idempotencia: form.id ? null : form.chave_idempotencia || null,
      data_conferencia: form.data_conferencia || null, motivo_avaria: form.motivo_avaria || null, observacao: form.observacao || null,
      itens: form.itens.filter((i: any) => Number(i.quantidade_entregue) > 0).map((i: any) => ({ oc_item_id: i.oc_item_id, quantidade_enviada: n(i.quantidade_enviada), quantidade_entregue: Number(i.quantidade_entregue), quantidade_aceita: Number(i.quantidade_aceita), lote: i.lote || null, motivo_avaria: i.motivo_avaria || null })) }
    tentar(() => form.id ? api(`/compras/recebimentos/${form.id}`, { method: 'PUT', body: corpo }) : api('/compras/recebimentos', { body: corpo }), setErro, () => { setForm(null); carregar() })
  }
  return (
    <>
      <div className="topo"><h1>Conferência de recebimento</h1>{pode('CMP_RECEBIMENTOS', 'incluir') && <button className="primario" onClick={novo}>Novo recebimento</button>}</div>
      <p className="muted">Pré-recebimento: contagem física por item, sem efeito no estoque. O aceite lança no estoque só o aceito, uma única vez, pelo custo da OC com IPI, câmbio, frete e custos adicionais rateados.</p>
      <div className="filtros"><label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['EM_CONFERENCIA', 'ACEITO', 'ESTORNADO'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>OC</th><th>Fornecedor</th><th>Data</th><th>NF</th><th>Itens (OC / recebida / aceita / divergência)</th><th>Situação</th><th /></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id}><td>{r.numero}</td><td>{r.ordem_numero}</td><td>{r.fornecedor}</td><td>{dataBR(r.data_conferencia)}</td><td>{r.nota_fiscal}</td>
          <td>{r.itens.map((i: any) => `${i.item}: ${num(i.quantidade_oc, 2)} / ${num(i.quantidade_entregue, 2)} / ${num(i.quantidade_aceita, 2)}${i.divergencia ? ` / ${num(i.divergencia, 2)}` : ''}`).join(' · ')}</td><td><Situacao s={r.status} /></td>
          <td className="acoes">
            {r.status === 'EM_CONFERENCIA' && pode('CMP_RECEBIMENTOS', 'incluir') && <button className="pequeno" onClick={() => editar(r)}>Editar</button>}
            {r.status === 'EM_CONFERENCIA' && pode('CMP_RECEBIMENTOS', 'aceitar') && <button className="pequeno primario" onClick={async () => (await confirmar('Aceitar e lançar no estoque?')) && tentar(() => api(`/compras/recebimentos/${r.id}/aceitar`, { method: 'POST' }), setErro, carregar)}>Aceitar</button>}
            {r.status !== 'ESTORNADO' && pode('CMP_RECEBIMENTOS', 'estornar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo do estorno:'); if (m) tentar(() => api(`/compras/recebimentos/${r.id}/estornar`, { body: { motivo: m } }), setErro, carregar) }}>Estornar</button>}
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhum recebimento.</div>}</div>
      {form && <Modal largo titulo={form.id ? 'Recebimento em conferência' : 'Novo recebimento'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <ProcedimentoVigente entidade="ORDEM_COMPRA" entidadeId={form.ordem_id} etapa="RECEBIMENTO" />
        <Abas ativa={aba} onTrocar={setAba} abas={[['id', 'Identificação'], ['fiscal', 'Fiscal'], ['proc', 'Avaria'], ['itens', 'Conferência dos itens']]} />
        {aba === 'id' && <div className="form">
          <label className="span2">OC *{form.id ? <input disabled value={form.ordem_id} /> : <Selecao itens={ocs.map(o => ({ ...o, rotulo: `${o.numero} · ${o.fornecedor}` }))} value={form.ordem_id} rotulo={o => o.rotulo} onChange={escolherOc} />}</label>
          <label className="span2">Almoxarifado *<Selecao itens={locais} value={form.local_id} rotulo={l => `${l.codigo} ${l.descricao}`} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label className="span4">Observação<input maxLength={500} value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>}
        {aba === 'fiscal' && <div className="form">
          <label className="span2">Nota fiscal<input maxLength={20} value={form.nota_fiscal} onChange={e => setForm({ ...form, nota_fiscal: e.target.value })} /></label>
          <label className="span2">Data da conferência<input type="date" value={form.data_conferencia} onChange={e => setForm({ ...form, data_conferencia: e.target.value })} /></label>
        </div>}
        {aba === 'proc' && <div className="form"><label className="span4">Motivo da avaria (geral)<input maxLength={255} value={form.motivo_avaria} onChange={e => setForm({ ...form, motivo_avaria: e.target.value })} /></label></div>}
        {aba === 'itens' && <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Saldo OC</th><th className="num">Enviada (NF)</th><th className="num">Recebida</th><th className="num">Aceita</th><th className="num">Rejeitada</th><th>Lote</th><th>Motivo avaria</th></tr></thead>
          <tbody>{form.itens.map((i: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}><td>{i.item} {i.descricao}</td><td className="num">{num(i.qtd_oc, 2)}</td>
              {['quantidade_enviada', 'quantidade_entregue', 'quantidade_aceita'].map(c => <td key={c} className="num"><input type="number" min={0} step="0.0001" style={{ width: 90, textAlign: 'right' }} value={i[c]} onChange={e => set(c, e.target.value)} /></td>)}
              <td className="num">{num(Number(i.quantidade_entregue || 0) - Number(i.quantidade_aceita || 0), 2)}</td>
              <td><input style={{ width: 80 }} value={i.lote} onChange={e => set('lote', e.target.value)} /></td><td><input value={i.motivo_avaria} onChange={e => set('motivo_avaria', e.target.value)} /></td></tr> })}</tbody></table></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar conferência</button></div>
      </Modal>}
    </>
  )
}

// ---- Notas do fornecedor (três vias) e divergências (ERP-0050) --------------------------------

export function NotasFornecedor() {
  const { pode } = useAuth()
  const { condicoes, naturezas } = useCadastrosCompras()
  const [lista, setLista] = useState<any[]>([])
  const [ocs, setOcs] = useState<any[]>([])
  const [xmls, setXmls] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [sel, setSel] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/notas').then(l => { setLista(l); setSel((s: any) => l.find(x => x.id === s?.id) ?? null) }).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const novo = () => {
    api<any[]>('/compras/ordens?status=PARCIAL,RECEBIDA,ENCERRADA,CONFIRMADA,EMITIDA').then(l => setOcs(l.filter(o => !o.titulo_na_emissao))).catch(() => undefined)
    api<any[]>('/fiscal/entradas-xml').then(x => setXmls(Array.isArray(x) ? x.filter((e: any) => e.estado !== 'ESCRITURADA') : [])).catch(() => undefined)
    setForm({ ordem_id: '', entrada_xml_id: '', numero: '', serie: '1', chave: '', emissao: hoje(), condicao_pagamento_id: '', natureza_id: '', valor_frete: 0, valor_total: '', itens: [] })
  }
  const escolherOc = (id: string) => api(`/compras/ordens/${id}`).then((o: any) => setForm((f: any) => ({ ...f, ordem_id: id, condicao_pagamento_id: o.condicao_pagamento_id ?? '', itens: o.itens.map((i: any) => ({ oc_item_id: i.id, item: i.item, descricao: i.descricao, aceita: i.quantidade_aceita - i.quantidade_faturada, quantidade: i.quantidade_aceita - i.quantidade_faturada, preco_unitario: i.preco_unitario, aliquota_ipi: i.aliquota_ipi, aliquota_icms: i.aliquota_icms })) })))
  const salvar = () => tentar(() => api('/compras/notas', { body: {
    ordem_id: Number(form.ordem_id), entrada_xml_id: n(form.entrada_xml_id), numero: n(form.numero), serie: form.serie, chave: form.chave || null, emissao: form.emissao || null,
    condicao_pagamento_id: n(form.condicao_pagamento_id), natureza_id: n(form.natureza_id), valor_frete: Number(form.valor_frete || 0), valor_total: n(form.valor_total),
    itens: form.entrada_xml_id ? [] : form.itens.filter((i: any) => Number(i.quantidade) > 0).map((i: any) => ({ oc_item_id: i.oc_item_id, quantidade: Number(i.quantidade), preco_unitario: Number(i.preco_unitario), aliquota_ipi: Number(i.aliquota_ipi || 0), aliquota_icms: Number(i.aliquota_icms || 0) })),
  } }), setErro, r => { setForm(null); carregar(); setSel(r) })
  const acao = (caminho: string, corpo?: any) => tentar(() => api(`/compras/notas/${sel.id}/${caminho}`, { body: corpo ?? {} }), setErro, r => { setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Notas do fornecedor — três vias</h1>{pode('CMP_NOTAS', 'incluir') && <button className="primario" onClick={novo}>Registrar nota</button>}</div>
      <p className="muted">Pedido × recebimento aceito × nota, por item: quantidade, preço (com a tolerância da categoria) e alíquotas de IPI e ICMS. Só a nota conferida vira título a pagar.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>NF</th><th>OC</th><th>Fornecedor</th><th>Emissão</th><th className="num">Produtos</th><th className="num">IPI</th><th className="num">Total</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(x => <tr key={x.id} className={`clicavel${sel?.id === x.id ? ' selecionada' : ''}`} onClick={() => setSel(x)}><td>{x.numero}/{x.serie}</td><td>{x.ordem_numero}</td><td>{x.fornecedor}</td><td>{dataBR(x.emissao)}</td>
          <td className="num">{brl(x.valor_produtos)}</td><td className="num">{brl(x.valor_ipi)}</td><td className="num">{brl(x.valor_total)}</td><td><Situacao s={x.status} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma nota.</div>}</div>
      {sel && <>
        <h2>NF {sel.numero}/{sel.serie} {sel.chave && <small className="muted">· {sel.chave}</small>}</h2>
        <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd. NF</th><th className="num">Aceita</th><th className="num">Preço NF</th><th className="num">Preço OC</th><th className="num">IPI %</th><th className="num">ICMS %</th><th className="num">Total</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.item} {i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num">{num(i.quantidade_aceita, 2)}</td><td className="num">{brl(i.preco_unitario)}</td><td className="num">{brl(i.preco_oc)}</td><td className="num">{num(i.aliquota_ipi)}</td><td className="num">{num(i.aliquota_icms)}</td><td className="num">{brl(i.valor_total)}</td></tr>)}</tbody></table></div>
        <h2>Ocorrências</h2>
        <div className="tabela"><table><thead><tr><th>Tipo</th><th>Campo</th><th className="num">Valor OC</th><th className="num">Valor NF</th><th>Tratamento proposto</th><th>Decisão</th></tr></thead>
          <tbody>{sel.divergencias.map((d: any) => <tr key={d.id}><td>{d.tipo}</td><td>{d.campo}</td><td className="num">{num(d.valor_oc, 4)}</td><td className="num">{num(d.valor_nf, 4)}</td><td>{d.tratamento_proposto}</td><td><Situacao s={d.status === 'ABERTA' ? 'ABERTA' : d.decisao} /> {d.observacao}</td></tr>)}</tbody></table>
          {sel.divergencias.length === 0 && <div className="vazio">Sem divergências.</div>}</div>
        <div className="botoes">
          {['EM_CONFERENCIA', 'DIVERGENTE', 'CONFERIDA'].includes(sel.status) && pode('CMP_NOTAS', 'incluir') && <button onClick={() => acao('reconferir')}>Reconferir</button>}
          {sel.status === 'CONFERIDA' && pode('CMP_NOTAS', 'liberar') && <button className="primario" onClick={async () => (await confirmar('Liberar a nota e gerar o título a pagar?')) && acao('liberar')}>Liberar (gera título)</button>}
          {sel.status !== 'CANCELADA' && pode('CMP_NOTAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar nota</button>}
        </div>
      </>}
      {form && <Modal largo titulo="Registrar nota do fornecedor" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">OC *<Selecao itens={ocs.map(o => ({ ...o, rotulo: `${o.numero} · ${o.fornecedor}` }))} value={form.ordem_id} rotulo={o => o.rotulo} onChange={escolherOc} /></label>
          <label className="span2">XML da fila de entradas (opcional)<Selecao itens={xmls} value={form.entrada_xml_id} vazio="Digitar a nota" rotulo={x => `NF ${x.numero} · ${x.emitente_nome}`} onChange={v => setForm({ ...form, entrada_xml_id: v })} /></label>
          {!form.entrada_xml_id && <>
            <label className="span1">Número *<input type="number" min={1} value={form.numero} onChange={e => setForm({ ...form, numero: e.target.value })} /></label>
            <label className="span1">Série<input maxLength={3} value={form.serie} onChange={e => setForm({ ...form, serie: e.target.value })} /></label>
            <label className="span2">Chave de acesso<input maxLength={44} value={form.chave} onChange={e => setForm({ ...form, chave: e.target.value })} /></label>
            <label className="span1">Emissão *<input type="date" value={form.emissao} onChange={e => setForm({ ...form, emissao: e.target.value })} /></label>
            <label className="span1">Frete<input type="number" min={0} step="0.01" value={form.valor_frete} onChange={e => setForm({ ...form, valor_frete: e.target.value })} /></label>
            <label className="span2">Total da nota (conferência)<input type="number" min={0} step="0.01" value={form.valor_total} onChange={e => setForm({ ...form, valor_total: e.target.value })} /></label></>}
          <label className="span2">Condição de pagamento<Selecao itens={condicoes} value={form.condicao_pagamento_id} rotulo={c => `${c.codigo} ${c.descricao}`} onChange={v => setForm({ ...form, condicao_pagamento_id: v })} /></label>
          <label className="span2">Natureza<Selecao itens={naturezas} value={form.natureza_id} rotulo={x => `${x.codigo} ${x.descricao}`} onChange={v => setForm({ ...form, natureza_id: v })} /></label>
        </div>
        {!form.entrada_xml_id && <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Aceita a faturar</th><th className="num">Qtd. NF</th><th className="num">Preço NF</th><th className="num">IPI %</th><th className="num">ICMS %</th></tr></thead>
          <tbody>{form.itens.map((i: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}><td>{i.item} {i.descricao}</td><td className="num">{num(i.aceita, 2)}</td>
              {['quantidade', 'preco_unitario', 'aliquota_ipi', 'aliquota_icms'].map(c => <td key={c} className="num"><input type="number" min={0} step="0.0001" style={{ width: 90, textAlign: 'right' }} value={i[c]} onChange={e => set(c, e.target.value)} /></td>)}</tr> })}</tbody></table></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Registrar e conferir</button></div>
      </Modal>}
    </>
  )
}

export function Divergencias() {
  const { pode } = useAuth()
  const [filtro, setFiltro] = useState({ status: 'ABERTA', tipo: '' })
  const [lista, setLista] = useState<any[]>([])
  const [dec, setDec] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => {
    const qs = new URLSearchParams(Object.entries(filtro).filter(([, v]) => v) as [string, string][])
    api<any[]>(`/compras/divergencias?${qs}`).then(setLista).catch(e => setErro(e.message))
  }, [filtro])
  useEffect(carregar, [carregar])
  return (
    <>
      <div className="topo"><h1>Gestão de divergências</h1></div>
      <div className="filtros">
        <label>Situação<select value={filtro.status} onChange={e => setFiltro({ ...filtro, status: e.target.value })}><option value="">Todas</option><option>ABERTA</option><option>RESOLVIDA</option></select></label>
        <label>Tipo<select value={filtro.tipo} onChange={e => setFiltro({ ...filtro, tipo: e.target.value })}><option value="">Todos</option>{['QUANTIDADE', 'PRECO', 'TRIBUTO', 'AVARIA'].map(t => <option key={t}>{t}</option>)}</select></label>
      </div>
      {erro && !dec && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>OC</th><th>Recebimento</th><th>NF</th><th>Fornecedor</th><th>Item</th><th>Tipo</th><th>Campo</th><th className="num">Qtd. pedida</th><th className="num">Qtd. entregue</th><th className="num">Valor OC</th><th className="num">Valor NF/contado</th><th className="num">Diferença</th><th>Tratamento proposto</th><th>Decisão</th><th /></tr></thead>
        <tbody>{lista.map(d => <tr key={d.id}><td>{d.ordem_numero}</td><td>{d.recebimento_numero ?? ''}</td><td>{d.nota_numero ?? ''}</td><td>{d.fornecedor}</td><td>{d.item} {d.descricao}</td><td>{d.tipo}</td><td>{d.campo}</td>
          <td className="num">{num(d.qtd_pedida, 2)}</td><td className="num">{num(d.qtd_entregue, 2)}</td><td className="num">{num(d.valor_oc, 4)}</td><td className="num">{num(d.valor_nf, 4)}</td><td className="num">{num(d.diferenca, 4)}</td>
          <td>{d.tratamento_proposto}</td><td>{d.status === 'ABERTA' ? <Situacao s="ABERTA" /> : <>{d.decisao} · {d.observacao}</>}</td>
          <td className="acoes">{d.status === 'ABERTA' && pode('CMP_NOTAS', 'decidir') && <>
            <button className="pequeno" onClick={async () => { const t = await pedirTexto('Tratamento proposto:', d.tratamento_proposto ?? ''); if (t) tentar(() => api(`/compras/divergencias/${d.id}`, { method: 'PUT', body: { tratamento_proposto: t } }), setErro, carregar) }}>Tratamento</button>
            <button className="pequeno primario" onClick={() => setDec({ id: d.id, decisao: 'ACEITAR', observacao: '' })}>Decidir</button></>}</td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma divergência.</div>}</div>
      {dec && <Modal estreito titulo="Decisão da divergência" onFechar={() => setDec(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Decisão<select value={dec.decisao} onChange={e => setDec({ ...dec, decisao: e.target.value })}><option value="ACEITAR">Aceitar</option><option value="RECUSAR">Recusar</option><option value="DEVOLVER">Devolver</option><option value="COBRAR_FORNECEDOR">Cobrar o fornecedor</option></select></label>
          <label className="span4">Justificativa *<textarea rows={2} value={dec.observacao} onChange={e => setDec({ ...dec, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setDec(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/compras/divergencias/${dec.id}/decidir`, { body: { decisao: dec.decisao, observacao: dec.observacao } }), setErro, () => { setDec(null); carregar() })}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ---- Devolução ao fornecedor (ERP-0051) ---------------------------------------------------------

export function Devolucoes() {
  const { pode } = useAuth()
  const { locais } = useCadastrosCompras()
  const [lista, setLista] = useState<any[]>([])
  const [recs, setRecs] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [aba, setAba] = useState('id')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/devolucoes').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const novo = () => { api<any[]>('/compras/recebimentos?status=ACEITO').then(setRecs).catch(() => undefined); setAba('id'); setForm({ recebimento_id: '', motivo: '', tratamento: 'CREDITO', local_id: '', itens: [] }) }
  const escolherRec = (id: string) => { const r = recs.find(x => String(x.id) === id); setForm((f: any) => ({ ...f, recebimento_id: id, local_id: r?.local_id ?? '', itens: (r?.itens ?? []).map((i: any) => ({ recebimento_item_id: i.id, descricao: i.descricao, aceita: i.quantidade_aceita, quantidade: '', lote: i.lote ?? '', motivo: '' })) })) }
  const acao = (d: any, caminho: string, corpo: any) => tentar(() => api(`/compras/devolucoes/${d.id}/${caminho}`, { body: corpo }), setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Devolução ao fornecedor</h1>{pode('CMP_DEVOLUCOES', 'incluir') && <button className="primario" onClick={novo}>Nova devolução</button>}</div>
      <p className="muted">Solicitada → inspecionada (por quem não solicitou) → autorizada pelo fornecedor (RMA) → expedida com a NF de retorno: sai do estoque pelo custo de entrada e gera crédito a receber ou volta ao saldo da OC para reposição.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Nº</th><th>Fornecedor</th><th>OC / Receb.</th><th>Motivo</th><th>Tratamento</th><th className="num">Crédito esperado</th><th>Autorização</th><th>NF retorno</th><th>Situação</th><th /></tr></thead>
        <tbody>{lista.map(d => <tr key={d.id}><td>{d.numero}</td><td>{d.fornecedor}</td><td>{d.ordem_numero} / {d.recebimento_numero}</td><td>{d.motivo}</td><td>{d.tratamento}</td><td className="num">{brl(d.credito_esperado)}</td>
          <td>{d.autorizacao_fornecedor}</td><td>{d.documento_fiscal_retorno}</td><td><Situacao s={d.status} /></td>
          <td className="acoes">
            {d.status === 'SOLICITADA' && pode('CMP_DEVOLUCOES', 'inspecionar') && <button className="pequeno primario" onClick={async () => { const r = await pedirTexto('Resultado da inspeção:'); if (r) acao(d, 'inspecionar', { procedente: await confirmar('A devolução procede?'), resultado: r }) }}>Inspecionar</button>}
            {d.status === 'INSPECIONADA' && pode('CMP_DEVOLUCOES', 'autorizar') && <button className="pequeno primario" onClick={async () => { const a = await pedirTexto('Número da autorização (RMA) do fornecedor:'); if (a) acao(d, 'autorizar', { autorizacao: a }) }}>Autorizar</button>}
            {d.status === 'AUTORIZADA' && pode('CMP_DEVOLUCOES', 'expedir') && <button className="pequeno primario" onClick={async () => { const nf = await pedirTexto('Documento fiscal de retorno (NF de devolução):'); if (nf) acao(d, 'expedir', { documento_fiscal_retorno: nf }) }}>Expedir</button>}
            {['SOLICITADA', 'INSPECIONADA', 'AUTORIZADA'].includes(d.status) && pode('CMP_DEVOLUCOES', 'cancelar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo do cancelamento:'); if (m) acao(d, 'cancelar', { motivo: m }) }}>Cancelar</button>}
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma devolução.</div>}</div>
      {form && <Modal largo titulo="Nova devolução" onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas ativa={aba} onTrocar={setAba} abas={[['id', 'Identificação'], ['itens', 'Itens da devolução']]} />
        {aba === 'id' && <div className="form">
          <label className="span2">Documento origem (recebimento) *<Selecao itens={recs.map(r => ({ ...r, rotulo: `${r.numero} · OC ${r.ordem_numero} · ${r.fornecedor}` }))} value={form.recebimento_id} rotulo={r => r.rotulo} onChange={escolherRec} /></label>
          <label className="span2">Local de saída<Selecao itens={locais} value={form.local_id} rotulo={l => `${l.codigo} ${l.descricao}`} onChange={v => setForm({ ...form, local_id: v })} /></label>
          <label className="span3">Motivo da devolução *<input maxLength={255} value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
          <label className="span1">Tratamento<select value={form.tratamento} onChange={e => setForm({ ...form, tratamento: e.target.value })}><option value="CREDITO">Crédito</option><option value="REPOSICAO">Reposição</option></select></label>
        </div>}
        {aba === 'itens' && <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Aceita</th><th className="num">Quantidade</th><th>Lote</th><th>Motivo</th></tr></thead>
          <tbody>{form.itens.map((i: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, itens: form.itens.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}><td>{i.descricao}</td><td className="num">{num(i.aceita, 2)}</td><td className="num"><input type="number" min={0} style={{ width: 90 }} value={i.quantidade} onChange={e => set('quantidade', e.target.value)} /></td>
              <td><input style={{ width: 80 }} value={i.lote} onChange={e => set('lote', e.target.value)} /></td><td><input value={i.motivo} onChange={e => set('motivo', e.target.value)} /></td></tr> })}</tbody></table></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api('/compras/devolucoes', { body: {
          recebimento_id: Number(form.recebimento_id), motivo: form.motivo, tratamento: form.tratamento, local_id: n(form.local_id),
          itens: form.itens.filter((i: any) => Number(i.quantidade) > 0).map((i: any) => ({ recebimento_item_id: i.recebimento_item_id, quantidade: Number(i.quantidade), lote: i.lote || null, motivo: i.motivo || null })) } }), setErro, () => { setForm(null); carregar() })}>Solicitar</button></div>
      </Modal>}
    </>
  )
}

// ---- Homologação de fornecedores (ERP-0052) ------------------------------------------------------

export function Homologacoes() {
  const { pode } = useAuth()
  const { fornecedores, categorias, nomeUsuario } = useCadastrosCompras()
  const [lista, setLista] = useState<any[]>([])
  const [form, setForm] = useState<any | null>(null)
  const [aba, setAba] = useState('id')
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/homologacoes').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const docsDaCategoria = (id: string, atuais: any[]) => {
    const cat = categorias.find(c => String(c.id) === id)
    const tipos = (cat?.documentos_exigidos ?? '').split(',').map((t: string) => t.trim().toUpperCase()).filter(Boolean)
    return [...tipos.map((t: string) => atuais.find(d => d.tipo === t) ?? { tipo: t, validade: '', arquivo_nome: '' }), ...atuais.filter(d => !tipos.includes(d.tipo))]
  }
  const salvar = () => {
    const corpo = { fornecedor_id: Number(form.fornecedor_id), categoria_id: Number(form.categoria_id), risco_compliance: form.risco_compliance, avaliacao_qualidade: n(form.avaliacao_qualidade),
      dados_bancarios_confirmados: form.dados_bancarios_confirmados, parecer: form.parecer || null, documentos: form.documentos.filter((d: any) => d.tipo).map((d: any) => ({ tipo: d.tipo, validade: d.validade || null, arquivo_nome: d.arquivo_nome || null })) }
    tentar(() => form.id ? api(`/compras/homologacoes/${form.id}`, { method: 'PUT', body: corpo }) : api('/compras/homologacoes', { body: corpo }), setErro, () => { setForm(null); carregar() })
  }
  const acao = (h: any, caminho: string, corpo: any) => tentar(() => api(`/compras/homologacoes/${h.id}/${caminho}`, { body: corpo }), setErro, carregar)
  return (
    <>
      <div className="topo"><h1>Homologação de fornecedores</h1>{pode('CMP_HOMOLOGACAO', 'incluir') && <button className="primario" onClick={() => { setAba('id'); setForm({ fornecedor_id: '', categoria_id: '', risco_compliance: 'MEDIO', avaliacao_qualidade: '', dados_bancarios_confirmados: false, parecer: '', documentos: [] }) }}>Nova homologação</button>}</div>
      <p className="muted">Por categoria de compra: documentação exigida válida, dados bancários confirmados e risco avaliado. Categoria que exige homologação só convida, contrata e compra de fornecedor aprovado e vigente.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Fornecedor</th><th>Categoria</th><th>Risco</th><th className="num">Qualidade</th><th>Bancos</th><th>Documentos</th><th>Validade</th><th>Aprovado por</th><th>Situação</th><th /></tr></thead>
        <tbody>{lista.map(h => <tr key={h.id}><td>{h.fornecedor}</td><td>{h.categoria}</td><td>{h.risco_compliance}</td><td className="num">{h.avaliacao_qualidade ?? '—'}</td><td>{h.dados_bancarios_confirmados ? 'Confirmados' : 'Pendentes'}</td>
          <td>{h.documentos.map((d: any) => `${d.tipo}: ${d.status.toLowerCase()}`).join(' · ')}</td><td>{dataBR(h.validade)}</td><td>{nomeUsuario(h.aprovado_por)}</td><td><Situacao s={h.status} /></td>
          <td className="acoes">
            {h.status === 'EM_ANALISE' && pode('CMP_HOMOLOGACAO', 'alterar') && <button className="pequeno" onClick={() => { setAba('id'); setForm({ ...h, avaliacao_qualidade: h.avaliacao_qualidade ?? '', parecer: h.parecer ?? '', documentos: h.documentos.map((d: any) => ({ ...d, validade: d.validade ?? '', arquivo_nome: d.arquivo_nome ?? '' })) }) }}>Editar</button>}
            {h.status === 'EM_ANALISE' && pode('CMP_HOMOLOGACAO', 'aprovar') && <><button className="pequeno primario" onClick={async () => { const p = await pedirTexto('Parecer (obrigatório para risco alto):', h.parecer ?? ''); if (p !== null) acao(h, 'aprovar', { parecer: p || null }) }}>Aprovar</button>
              <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo da reprovação:'); if (m) acao(h, 'situacao', { situacao: 'REPROVADA', motivo: m }) }}>Reprovar</button></>}
            {h.status === 'APROVADA' && pode('CMP_HOMOLOGACAO', 'aprovar') && <button className="pequeno perigo" onClick={async () => { const m = await pedirTexto('Motivo da suspensão:'); if (m) acao(h, 'situacao', { situacao: 'SUSPENSA', motivo: m }) }}>Suspender</button>}
            {['SUSPENSA', 'REPROVADA'].includes(h.status) && pode('CMP_HOMOLOGACAO', 'aprovar') && <button className="pequeno" onClick={async () => { const m = await pedirTexto('Motivo da reanálise:'); if (m) acao(h, 'situacao', { situacao: 'EM_ANALISE', motivo: m }) }}>Reanalisar</button>}
          </td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma homologação.</div>}</div>
      {form && <Modal largo titulo={form.id ? 'Homologação' : 'Nova homologação'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas ativa={aba} onTrocar={setAba} abas={[['id', 'Identificação'], ['docs', 'Documentos de conformidade']]} />
        {aba === 'id' && <div className="form">
          <label className="span2">Fornecedor *<Selecao itens={fornecedores} value={form.fornecedor_id} rotulo={f => f.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
          <label className="span2">Categoria de fornecimento *<Selecao itens={categorias} value={form.categoria_id} rotulo={c => c.nome} onChange={v => setForm({ ...form, categoria_id: v, documentos: docsDaCategoria(v, form.documentos) })} /></label>
          <label className="span1">Risco de compliance<select value={form.risco_compliance} onChange={e => setForm({ ...form, risco_compliance: e.target.value })}>{['BAIXO', 'MEDIO', 'ALTO'].map(r => <option key={r}>{r}</option>)}</select></label>
          <label className="span1">Avaliação de qualidade (0–100)<input type="number" min={0} max={100} value={form.avaliacao_qualidade} onChange={e => setForm({ ...form, avaliacao_qualidade: e.target.value })} /></label>
          <label className="check span2"><input type="checkbox" checked={form.dados_bancarios_confirmados} onChange={e => setForm({ ...form, dados_bancarios_confirmados: e.target.checked })} /> Dados bancários confirmados</label>
          <label className="span4">Parecer<textarea rows={2} value={form.parecer} onChange={e => setForm({ ...form, parecer: e.target.value })} /></label>
        </div>}
        {aba === 'docs' && <div className="tabela"><table><thead><tr><th>Tipo</th><th>Validade</th><th>Arquivo</th><th /></tr></thead>
          <tbody>{form.documentos.map((d: any, k: number) => { const set = (c: string, v: string) => setForm({ ...form, documentos: form.documentos.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={k}><td><input value={d.tipo} onChange={e => set('tipo', e.target.value.toUpperCase())} /></td><td><input type="date" value={d.validade} onChange={e => set('validade', e.target.value)} /></td>
              <td><input value={d.arquivo_nome} placeholder="nome do arquivo" onChange={e => set('arquivo_nome', e.target.value)} /></td><td><button className="pequeno perigo" onClick={() => setForm({ ...form, documentos: form.documentos.filter((_: any, j: number) => j !== k) })}>×</button></td></tr> })}</tbody></table>
          <button onClick={() => setForm({ ...form, documentos: [...form.documentos, { tipo: '', validade: '', arquivo_nome: '' }] })}>+ Documento</button></div>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- Avaliação de fornecedores (ERP-0053) ----------------------------------------------------------

const METRICAS: Record<string, string> = { PRAZO: 'Entrega no prazo', QUALIDADE: 'Qualidade (aceito ÷ entregue)', PRECO: 'Preço competitivo', REINCIDENCIA: 'Reincidências' }

export function AvaliacoesFornecedor() {
  const { pode } = useAuth()
  const { fornecedores } = useCadastrosCompras()
  const [lista, setLista] = useState<any[]>([])
  const [nova, setNova] = useState<any | null>(null)
  const [sel, setSel] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<any[]>('/compras/avaliacoes').then(setLista).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  const criar = () => tentar(() => api('/compras/avaliacoes', { body: { fornecedor_id: Number(nova.fornecedor_id), inicio: nova.inicio, fim: nova.fim } }), setErro, r => { setNova(null); setSel(r); carregar() })
  const salvar = (depois?: () => void) => tentar(() => api(`/compras/avaliacoes/${sel.id}`, { method: 'PUT', body: { plano_de_acao: sel.plano_de_acao || null, metricas: sel.metricas.map((m: any) => ({ metrica: m.metrica, peso: Number(m.peso), nota: n(m.nota), evidencia: m.evidencia || null })) } }), setErro, r => { setSel(r); carregar(); depois?.() })
  return (
    <>
      <div className="topo"><h1>Avaliação de fornecedores</h1>{pode('CMP_AVALIACAO', 'incluir') && <button className="primario" onClick={() => setNova({ fornecedor_id: '', inicio: hoje(-90), fim: hoje() })}>Nova avaliação</button>}</div>
      <p className="muted">Métricas apuradas no período: recebimentos aceitos até a data prometida, aceito ÷ entregue, divergências e preço frente às demais propostas nas RFQs. A conclusão grava a avaliação no cadastro do fornecedor e pode suspender as homologações.</p>
      {erro && !nova && <div className="erro">{erro}</div>}
      <div className="tabela"><table>
        <thead><tr><th>Fornecedor</th><th>Período</th><th className="num">No prazo %</th><th className="num">Qualidade %</th><th className="num">Reincidências</th><th className="num">Preço %</th><th className="num">Nota final</th><th>Homologação</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => setSel(a)}><td>{a.fornecedor}</td><td>{dataBR(a.inicio)} a {dataBR(a.fim)}</td>
          <td className="num">{a.entrega_no_prazo ?? '—'}</td><td className="num">{a.qualidade ?? '—'}</td><td className="num">{a.reincidencias}</td><td className="num">{a.preco_competitivo ?? '—'}</td>
          <td className="num"><strong>{num(a.nota_final)}</strong></td><td>{a.situacao_homologacao}</td><td><Situacao s={a.status} /></td></tr>)}</tbody>
      </table>{lista.length === 0 && <div className="vazio">Nenhuma avaliação.</div>}</div>
      {sel && <>
        <h2>{sel.fornecedor} · nota {num(sel.nota_final)} · {sel.situacao_homologacao}</h2>
        <div className="tabela"><table><thead><tr><th>Métrica</th><th className="num">Peso</th><th className="num">Nota (0–100)</th><th>Evidência</th></tr></thead>
          <tbody>{sel.metricas.map((m: any, k: number) => { const set = (c: string, v: string) => setSel({ ...sel, metricas: sel.metricas.map((x: any, j: number) => j === k ? { ...x, [c]: v } : x) })
            return <tr key={m.id}><td>{METRICAS[m.metrica]}</td>
              <td className="num">{sel.status === 'RASCUNHO' ? <input type="number" min={0} max={100} style={{ width: 70 }} value={m.peso} onChange={e => set('peso', e.target.value)} /> : m.peso}</td>
              <td className="num">{sel.status === 'RASCUNHO' ? <input type="number" min={0} max={100} style={{ width: 80 }} value={m.nota ?? ''} onChange={e => set('nota', e.target.value)} /> : (m.nota ?? '—')}</td>
              <td>{sel.status === 'RASCUNHO' ? <input value={m.evidencia ?? ''} onChange={e => set('evidencia', e.target.value)} /> : m.evidencia}</td></tr> })}</tbody></table></div>
        <div className="form"><label className="span4">Plano de ação (obrigatório com nota abaixo de 70)<textarea rows={2} disabled={sel.status !== 'RASCUNHO'} value={sel.plano_de_acao ?? ''} onChange={e => setSel({ ...sel, plano_de_acao: e.target.value })} /></label></div>
        {sel.status === 'RASCUNHO' && <div className="botoes">
          {pode('CMP_AVALIACAO', 'alterar') && <button onClick={() => salvar()}>Salvar</button>}
          {pode('CMP_AVALIACAO', 'concluir') && <button className="primario" onClick={async () => (await confirmar('Concluir a avaliação?')) && salvar(() => tentar(async () => api(`/compras/avaliacoes/${sel.id}/concluir`, { body: { aplicar_suspensao: sel.situacao_homologacao === 'SUSPENDER' && (await confirmar('Suspender as homologações do fornecedor?')) } }), setErro, r => { setSel(r); carregar() }))}>Concluir</button>}
        </div>}
      </>}
      {nova && <Modal estreito titulo="Nova avaliação" onFechar={() => setNova(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Fornecedor *<Selecao itens={fornecedores} value={nova.fornecedor_id} rotulo={f => f.nome} onChange={v => setNova({ ...nova, fornecedor_id: v })} /></label>
          <label className="span2">Início<input type="date" value={nova.inicio} onChange={e => setNova({ ...nova, inicio: e.target.value })} /></label>
          <label className="span2">Fim<input type="date" value={nova.fim} onChange={e => setNova({ ...nova, fim: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setNova(null)}>Cancelar</button><button className="primario" onClick={criar}>Apurar</button></div>
      </Modal>}
    </>
  )
}

// ---- Savings e resultados (ERP-0054) ----------------------------------------------------------------

export function Savings() {
  const { pode } = useAuth()
  const { nomeUsuario } = useCadastrosCompras()
  const [dados, setDados] = useState<any | null>(null)
  const [ocs, setOcs] = useState<any[]>([])
  const [sel, setSel] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api('/compras/savings').then((d: any) => { setDados(d); setSel((s: any) => d.savings.find((x: any) => x.id === s?.id) ?? null) }).catch(e => setErro(e.message)) }, [])
  useEffect(carregar, [carregar])
  useEffect(() => { api<any[]>('/compras/ordens?status=EMITIDA,CONFIRMADA,PARCIAL,RECEBIDA,ENCERRADA').then(setOcs).catch(() => undefined) }, [])
  const [oc, setOc] = useState('')
  return (
    <>
      <div className="topo"><h1>Savings e resultados</h1>
        {pode('CMP_SAVINGS', 'apurar') && <div className="botoes" style={{ marginTop: 0 }}><Selecao itens={ocs.map(o => ({ ...o, rotulo: `OC ${o.numero} · ${o.fornecedor}` }))} value={oc} vazio="OC para apurar" rotulo={o => o.rotulo} onChange={setOc} />
          <button className="primario" disabled={!oc} onClick={() => tentar(() => api('/compras/savings', { body: { ordem_id: Number(oc) } }), setErro, r => { setSel(r); carregar() })}>Apurar</button></div>}</div>
      <p className="muted">Referência: a 1ª proposta do fornecedor vencedor na RFQ (ou o valor estimado da requisição). Negociado = (referência − acordado) × quantidade; realizado = (referência − preço faturado) × faturado em notas liberadas. Validação por quem não emitiu a compra.</p>
      {erro && <div className="erro">{erro}</div>}
      {dados && <>
        <div className="cards"><Kpi rotulo="Saving negociado" valor={brl(dados.totais.negociado)} /><Kpi rotulo="Saving realizado" valor={brl(dados.totais.realizado)} /><Kpi rotulo="Realizado validado" valor={brl(dados.totais.validado)} /></div>
        <div className="tabela"><table>
          <thead><tr><th>OC</th><th>Fornecedor</th><th className="num">Histórico</th><th className="num">Referência</th><th className="num">Acordado</th><th className="num">Negociado</th><th className="num">Realizado</th><th>Validação</th><th>Situação</th></tr></thead>
          <tbody>{dados.savings.map((s: any) => <tr key={s.id} className={`clicavel${sel?.id === s.id ? ' selecionada' : ''}`} onClick={() => setSel(s)}><td>{s.ordem_numero}</td><td>{s.fornecedor}</td>
            <td className="num">{brl(s.valor_historico)}</td><td className="num">{brl(s.valor_referencia)}</td><td className="num">{brl(s.valor_acordado)}</td><td className="num">{brl(s.saving_negociado)}</td><td className="num">{brl(s.saving_realizado)}</td>
            <td>{s.validado_por ? `${nomeUsuario(s.validado_por)} ${dataBR(s.validado_em)}` : ''}</td><td><Situacao s={s.status} /></td></tr>)}</tbody>
        </table>{dados.savings.length === 0 && <div className="vazio">Nenhum saving apurado.</div>}</div>
      </>}
      {sel && <>
        <h2>OC {sel.ordem_numero}</h2>
        <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Quantidade</th><th className="num">Preço histórico</th><th className="num">Preço base</th><th className="num">Preço compra</th><th className="num">Economia</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.descricao}</td><td className="num">{num(i.quantidade, 2)}</td><td className="num">{i.preco_historico === null ? '—' : brl(i.preco_historico)}</td><td className="num">{brl(i.preco_referencia)}</td><td className="num">{brl(i.preco_compra)}</td><td className="num">{brl(i.economia)}</td></tr>)}</tbody></table></div>
        <div className="botoes">
          {sel.status !== 'VALIDADO' && pode('CMP_SAVINGS', 'apurar') && <button onClick={() => tentar(() => api(`/compras/savings/${sel.id}/reapurar`, { method: 'POST' }), setErro, r => { setSel(r); carregar() })}>Reapurar</button>}
          {sel.status === 'APURADO' && pode('CMP_SAVINGS', 'validar') && <>
            <button className="perigo" onClick={async () => { const m = await pedirTexto('Motivo da contestação:'); if (m) tentar(() => api(`/compras/savings/${sel.id}/validar`, { body: { aprovar: false, motivo: m } }), setErro, carregar) }}>Contestar</button>
            <button className="primario" onClick={async () => (await confirmar('Validar o saving?')) && tentar(() => api(`/compras/savings/${sel.id}/validar`, { body: { aprovar: true } }), setErro, carregar)}>Validar</button></>}
        </div>
      </>}
    </>
  )
}

// ---- Visão P2P única ------------------------------------------------------------------------------

export function VisaoP2P() {
  const { nomeFornecedor, nomeUsuario } = useCadastrosCompras()
  const [reqs, setReqs] = useState<any[]>([])
  const [id, setId] = useState('')
  const [dados, setDados] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api<any[]>('/compras/requisicoes?limit=500').then(setReqs).catch(e => setErro(e.message)) }, [])
  useEffect(() => { if (id) api(`/compras/p2p/${id}`).then(setDados).catch(e => setErro(e.message)) }, [id])
  return (
    <>
      <div className="topo"><h1>Visão P2P</h1></div>
      <div className="filtros"><label>Requisição<Selecao itens={reqs} value={id} vazio="Selecione" rotulo={r => `${r.numero} · ${r.titulo} (${r.status})`} onChange={setId} /></label></div>
      {erro && <div className="erro">{erro}</div>}
      {!id && <div className="card vazio orientacao">Escolha uma requisição acima para ver o caminho completo: cotação, pedido, recebimento, nota e pagamento.</div>}{/* claude-2: orientação enquanto nada foi escolhido */}
      {dados && <>
        <p className="muted">{dados.solicitacao && <>Portal: solicitação {dados.solicitacao.numero} ({dados.solicitacao.estado}) → </>}
          Requisição {dados.requisicao.numero} ({dados.requisicao.modalidade}, {dados.requisicao.status})
          {dados.consolidadas.length > 0 && <> · consolida {dados.consolidadas.map((c: any) => c.numero).join(', ')}</>}</p>
        <div className="cards">
          <Kpi rotulo="RFQs" valor={dados.rfqs.length} /><Kpi rotulo="OCs" valor={dados.ordens.length} /><Kpi rotulo="Recebimentos" valor={dados.recebimentos.length} />
          <Kpi rotulo="Notas" valor={dados.notas.length} /><Kpi rotulo="Divergências abertas" valor={dados.divergencias.filter((d: any) => d.status === 'ABERTA').length} alerta={dados.divergencias.some((d: any) => d.status === 'ABERTA')} />
          <Kpi rotulo="Pago" valor={brl(dados.pago)} /><Kpi rotulo="A pagar" valor={brl(dados.a_pagar)} />
        </div>
        <h2>Dimensões por item</h2>
        <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Solicitado</th><th className="num">Estoque</th><th className="num">Pedido</th><th className="num">Recebido</th><th className="num">Aceito</th><th className="num">Faturado</th><th className="num">Devolvido</th><th className="num">Encerrado</th><th className="num">Pendente</th></tr></thead>
          <tbody>{dados.dimensoes.map((d: any) => <tr key={d.item}><td>{d.item} {d.descricao}</td>{['solicitado', 'atendido_estoque', 'pedido', 'recebido', 'aceito', 'faturado', 'devolvido', 'encerrado', 'pendente'].map(k => <td key={k} className="num">{num(d[k], 2)}</td>)}</tr>)}</tbody></table></div>
        <h2>Documentos</h2>
        <div className="tabela"><table><thead><tr><th>Documento</th><th>Número</th><th>Detalhe</th><th>Situação</th></tr></thead>
          <tbody>
            {dados.rfqs.map((r: any) => <tr key={`r${r.id}`}><td>RFQ</td><td>{r.numero}</td><td>rodada {r.rodada} · {r.negociacoes} contraproposta(s) · economia {brl(r.economia)}</td><td><Situacao s={r.status} /></td></tr>)}
            {dados.ordens.map((o: any) => <tr key={`o${o.id}`}><td>OC</td><td>{o.numero}</td><td>{nomeFornecedor(o.fornecedor_id)} · {o.moeda} {brl(o.valor_total)} · prometida {dataBR(o.data_prometida)}{o.atrasada && ' (atrasada)'} · {o.followups} follow-up(s)</td><td><Situacao s={o.status} /></td></tr>)}
            {dados.recebimentos.map((r: any) => <tr key={`c${r.id}`}><td>Recebimento</td><td>{r.numero}</td><td>{dataBR(r.data)}</td><td><Situacao s={r.status} /></td></tr>)}
            {dados.notas.map((x: any) => <tr key={`n${x.id}`}><td>Nota</td><td>{x.numero}/{x.serie}</td><td>{brl(x.valor_total)}</td><td><Situacao s={x.status} /></td></tr>)}
            {dados.devolucoes.map((d: any) => <tr key={`d${d.id}`}><td>Devolução</td><td>{d.numero}</td><td>{d.tratamento} · {brl(d.credito)}</td><td><Situacao s={d.status} /></td></tr>)}
            {dados.titulos.map((t: any) => <tr key={`t${t.id}`}><td>Título {t.tipo.toLowerCase()} ({t.origem})</td><td>{t.numero}/{t.parcela}</td><td>vence {dataBR(t.vencimento)} · {brl(t.valor)} · saldo {brl(t.saldo)}</td><td><Situacao s={t.status} /></td></tr>)}
          </tbody></table></div>
        <h2>Linha do tempo</h2>
        <div className="tabela"><table><thead><tr><th>Quando</th><th>Documento</th><th>Ação</th><th>Descrição</th><th>Usuário</th></tr></thead>
          <tbody>{dados.eventos.map((e: any, i: number) => <tr key={i}><td>{e.data_hora?.replace('T', ' ').slice(0, 16)}</td><td>{e.documento} {e.documento_id}</td><td>{e.acao}</td><td>{e.descricao}</td><td>{nomeUsuario(e.usuario_id)}</td></tr>)}</tbody></table></div>
      </>}
    </>
  )
}
