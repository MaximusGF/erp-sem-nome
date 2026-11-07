// Portal de fornecedores (Atlas ERP-0055 a ERP-0062) — acesso externo com login próprio
import { useCallback, useEffect, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { brl, dataBR, hoje, num } from '../api'
import Modal from '../components/Modal'
import { arquivoBase64, criarApi, LoginPortal, MolduraPortal, Situacao, tentar, tokenPortal } from './portal_externo'
import { pedirTexto } from '../components/Dialogo'

const { api, baixar } = criarApi('fornecedor')
const B = '/portal-fornecedor'
const ITENS: [string, string][] = [[B, 'Início'], [`${B}/rfqs`, 'RFQs recebidas'], [`${B}/pedidos`, 'Pedidos recebidos'],
  [`${B}/notas`, 'Documentos e NF-e'], [`${B}/ocorrencias`, 'Ocorrências'], [`${B}/nao-conformidades`, 'Não conformidades'], [`${B}/indicadores`, 'Indicadores'], [`${B}/pagamentos`, 'Pagamentos'], [`${B}/cadastro`, 'Cadastro']]

function useCarregar<T>(caminho: string, inicial: T): [T, () => void, string, (m: string) => void] {
  const [dados, setDados] = useState<T>(inicial)
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<T>(caminho).then(setDados).catch(e => setErro(e.message)) }, [caminho])
  useEffect(carregar, [carregar])
  return [dados, carregar, erro, setErro]
}

function Painel() {
  const [d, , erro] = useCarregar<any>('/painel', null)
  if (erro) return <div className="erro">{erro}</div>
  if (!d) return <div className="carregando">Carregando…</div>
  return (
    <>
      <div className="topo"><h1>{d.fornecedor}</h1><span className="muted">Empresa contratante: {d.empresa}</span></div>
      <div className="cards">
        <div className="card kpi"><span>RFQs a responder</span><strong>{d.rfqs_a_responder}</strong></div>
        <div className="card kpi"><span>OCs a confirmar</span><strong>{d.ocs_a_confirmar}</strong></div>
        <div className="card kpi"><span>OCs em aberto</span><strong>{d.ocs_em_aberto}</strong></div>
        <div className="card kpi"><span>A receber</span><strong>{brl(d.a_receber)}</strong>{d.proximo_pagamento && <small>próximo em {dataBR(d.proximo_pagamento)}</small>}</div>
      </div>
      {d.ocorrencias_abertas && <div className="aviso">Há ocorrências de fornecimento em aberto.</div>}
    </>
  )
}

// ---- RFQs e proposta (ERP-0056, ERP-0057) ---------------------------------------------------------
function Rfqs() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/rfqs', [])
  const [det, setDet] = useState<any | null>(null)
  const [prop, setProp] = useState<any | null>(null)
  const [pergunta, setPergunta] = useState('')
  const abrir = (id: number) => tentar(async () => setDet(await api(`/rfqs/${id}`)), setErro)
  const novaProposta = () => setProp({ forma_pagamento: 'Boleto', prazo_entrega_dias: 7, valor_frete: 0, validade: hoje(30), moeda: det.moeda, desconto_percentual: 0, condicoes_garantia: '', observacao: '',
    itens: det.itens_solicitados.map((i: any) => ({ requisicao_item_id: i.requisicao_item_id, rotulo: `${i.sku ?? ''} ${i.especificacao} (${num(i.qtd, 0)} ${i.unidade})`, preco_unitario: '', aliquota_ipi: 0, aliquota_icms: 0 })) })
  const enviar = () => tentar(async () => {
    setDet(await api(`/rfqs/${det.id}/proposta`, { body: { ...prop, condicoes_garantia: prop.condicoes_garantia || null, observacao: prop.observacao || null,
      itens: prop.itens.map((i: any) => ({ requisicao_item_id: i.requisicao_item_id, preco_unitario: Number(i.preco_unitario), aliquota_ipi: Number(i.aliquota_ipi), aliquota_icms: Number(i.aliquota_icms) })) } }))
    setProp(null)
  }, setErro, recarregar)
  return (
    <>
      <div className="topo"><h1>RFQs recebidas</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Convite</th><th>Recebido</th><th>Prazo</th><th>Rodada</th><th>RFQ</th><th>Resposta</th><th className="num">Minha proposta</th></tr></thead>
        <tbody>{lista.map(r => <tr key={r.id} className="clicavel" onClick={() => abrir(r.id)}><td>{r.convite_cotacao}</td><td>{dataBR(r.data_recebimento)}</td><td>{dataBR(r.prazo_resposta)}</td><td>{r.rodada}</td>
          <td><Situacao s={r.status_rfq} /></td><td><Situacao s={r.status_resposta} /></td><td className="num">{r.minha_proposta ? brl(r.minha_proposta.valor_total) : '—'}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum convite de cotação.</div>}</div>
      {det && !prop && <Modal titulo={`RFQ ${det.convite_cotacao}`} largo onFechar={() => setDet(null)}>
        <p>Prazo de resposta {dataBR(det.prazo_resposta)} · moeda {det.moeda} · <Situacao s={det.status_resposta} /></p>
        <p><strong>Especificação:</strong> {det.especificacao_tecnica}</p>
        {det.termos_de_fornecimento && <p><strong>Termos de fornecimento:</strong> {det.termos_de_fornecimento}</p>}
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Especificação</th><th className="num">Qtd</th><th>Unidade</th></tr></thead>
          <tbody>{det.itens_solicitados.map((i: any) => <tr key={i.requisicao_item_id}><td>{i.sku ?? '—'}</td><td>{i.especificacao}</td><td className="num">{num(i.qtd, 0)}</td><td>{i.unidade}</td></tr>)}</tbody></table></div>
        <h3>Esclarecimentos</h3>
        {det.esclarecimentos.map((m: any) => <p key={m.id}><strong>{m.autor === 'EMPRESA' ? 'Empresa' : m.autor_nome}:</strong> {m.conteudo} <span className="muted">{dataBR(m.data)}</span></p>)}
        <div className="form"><label className="span3">Pergunta<input value={pergunta} onChange={e => setPergunta(e.target.value)} /></label>
          <div className="botoes"><button onClick={() => tentar(async () => { await api(`/rfqs/${det.id}/esclarecimentos`, { body: { conteudo: pergunta } }); setPergunta(''); abrir(det.id) }, setErro)}>Perguntar</button></div></div>
        <div className="botoes">
          {det.pode_responder && <button className="primario" onClick={novaProposta}>Enviar proposta</button>}
          {det.pode_responder && <button className="perigo" onClick={async () => { const motivo = await pedirTexto('Motivo do declínio'); if (motivo) tentar(async () => setDet(await api(`/rfqs/${det.id}/declinar`, { body: { motivo } })), setErro, recarregar) }}>Declinar</button>}
        </div>
      </Modal>}
      {prop && <Modal titulo={`Proposta para a RFQ ${det.convite_cotacao}`} largo onFechar={() => setProp(null)}>
        <div className="form">
          <label>Forma de pagamento<input value={prop.forma_pagamento} onChange={e => setProp({ ...prop, forma_pagamento: e.target.value })} /></label>
          <label>Prazo de entrega (dias)<input type="number" value={prop.prazo_entrega_dias} onChange={e => setProp({ ...prop, prazo_entrega_dias: Number(e.target.value) })} /></label>
          <label>Validade da cotação<input type="date" value={prop.validade} onChange={e => setProp({ ...prop, validade: e.target.value })} /></label>
          <label>Frete<input type="number" value={prop.valor_frete} onChange={e => setProp({ ...prop, valor_frete: Number(e.target.value) })} /></label>
          <label>Desconto (%)<input type="number" value={prop.desconto_percentual} onChange={e => setProp({ ...prop, desconto_percentual: Number(e.target.value) })} /></label>
          <label className="span3">Garantia<input value={prop.condicoes_garantia} onChange={e => setProp({ ...prop, condicoes_garantia: e.target.value })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th>Produto</th><th className="num">Valor unitário</th><th className="num">IPI %</th><th className="num">ICMS %</th></tr></thead>
          <tbody>{prop.itens.map((i: any, n: number) => <tr key={i.requisicao_item_id}><td>{i.rotulo}</td>
            {(['preco_unitario', 'aliquota_ipi', 'aliquota_icms'] as const).map(k => <td key={k} className="num"><input type="number" style={{ width: 100 }} value={i[k]} onChange={e => setProp({ ...prop, itens: prop.itens.map((x: any, m: number) => m === n ? { ...x, [k]: e.target.value } : x) })} /></td>)}</tr>)}</tbody></table></div>
        <div className="botoes"><button className="primario" onClick={enviar}>Enviar proposta</button></div>
      </Modal>}
    </>
  )
}

// ---- pedidos recebidos e confirmação de entrega (ERP-0058, ERP-0059) --------------------------------
function Pedidos() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/pedidos', [])
  const [det, setDet] = useState<any | null>(null)
  const [conf, setConf] = useState<any | null>(null)
  const [aviso, setAviso] = useState<any | null>(null)
  const abrir = (id: number) => tentar(async () => setDet(await api(`/pedidos/${id}`)), setErro)
  const enviarAviso = () => tentar(async () => {
    await api(`/pedidos/${det.id}/embarques`, { body: { ...aviso, chave_cte: aviso.chave_cte || null, chave_nfe: aviso.chave_nfe || null, numero_rastreio: aviso.numero_rastreio || null,
      itens_volume: aviso.itens_volume.filter((v: any) => v.identificador).map((v: any) => ({ ...v, peso: Number(v.peso) })) } })
    setAviso(null); abrir(det.id)
  }, setErro, recarregar)
  return (
    <>
      <div className="topo"><h1>Pedidos recebidos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>OC</th><th>Emissão</th><th className="num">Valor</th><th>Entrega prevista</th><th>Situação</th><th>Confirmação</th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className="clicavel" onClick={() => abrir(o.id)}><td>{o.numero_oc}</td><td>{dataBR(o.data_emissao)}</td><td className="num">{brl(o.valor_total)}</td>
          <td>{dataBR(o.data_entrega_prevista)}</td><td><Situacao s={o.status} /></td><td><Situacao s={o.status_confirmacao} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum pedido.</div>}</div>
      {det && !conf && !aviso && <Modal titulo={`OC ${det.numero_oc}`} largo onFechar={() => setDet(null)}>
        <p>Local de entrega: {det.local_entrega}</p>
        <div className="tabela"><table><thead><tr><th>SKU</th><th>Descrição</th><th className="num">Quantidade</th><th className="num">Preço</th><th>Entrega prometida</th><th className="num">Pendente</th></tr></thead>
          <tbody>{det.itens_contratados.map((i: any) => <tr key={i.id}><td>{i.sku ?? '—'}</td><td>{i.descricao}</td><td className="num">{num(i.quantidade, 0)} {i.unidade}</td><td className="num">{brl(i.preco)}</td><td>{dataBR(i.entrega_prometida)}</td><td className="num">{num(i.pendente, 0)}</td></tr>)}</tbody></table></div>
        <h3>Avisos de embarque</h3>
        {det.avisos_embarque.map((a: any) => <p key={a.id}>{dataBR(a.data_expedicao)} → {dataBR(a.previsao_chegada)} · {a.transportadora} · {a.volumes} vol. · {num(a.peso_bruto)} kg {a.numero_rastreio && `· ${a.numero_rastreio}`}</p>)}
        {det.avisos_embarque.length === 0 && <p className="muted">Nenhum aviso enviado.</p>}
        <div className="botoes">
          {det.pode_confirmar && <button className="primario" onClick={() => setConf({ confirmada: true, data_prometida: det.data_entrega_prevista ?? hoje(7), responsavel: '', observacao: '' })}>Confirmar ou recusar</button>}
          {det.pode_avisar_embarque && <button className="primario" onClick={() => setAviso({ data_expedicao: hoje(), previsao_chegada: hoje(3), transportadora: '', chave_cte: '', volumes: 1, peso_bruto: 0, numero_rastreio: '', chave_nfe: '', itens_volume: [{ identificador: 'V1', peso: '', dimensoes: '', conteudo: '' }] })}>Avisar embarque</button>}
        </div>
      </Modal>}
      {conf && <Modal titulo={`Resposta à OC ${det.numero_oc}`} onFechar={() => setConf(null)}>
        <div className="form">
          <label>Resposta<select value={conf.confirmada ? 's' : 'n'} onChange={e => setConf({ ...conf, confirmada: e.target.value === 's' })}><option value="s">Confirmar</option><option value="n">Recusar</option></select></label>
          {conf.confirmada && <label>Data prometida<input type="date" value={conf.data_prometida} onChange={e => setConf({ ...conf, data_prometida: e.target.value })} /></label>}
          <label>Responsável<input value={conf.responsavel} onChange={e => setConf({ ...conf, responsavel: e.target.value })} /></label>
          <label className="span4">{conf.confirmada ? 'Observação' : 'Motivo da recusa'}<input value={conf.observacao} onChange={e => setConf({ ...conf, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => { setDet(await api(`/pedidos/${det.id}/confirmar`, { body: { ...conf, data_prometida: conf.confirmada ? conf.data_prometida : null, responsavel: conf.responsavel || null, observacao: conf.observacao || null } })); setConf(null) }, setErro, recarregar)}>Enviar</button></div>
      </Modal>}
      {aviso && <Modal titulo={`Confirmar entrega da OC ${det.numero_oc}`} largo onFechar={() => setAviso(null)}>
        <div className="form">
          <label>Data de expedição<input type="date" value={aviso.data_expedicao} onChange={e => setAviso({ ...aviso, data_expedicao: e.target.value })} /></label>
          <label>Previsão de chegada<input type="date" value={aviso.previsao_chegada} onChange={e => setAviso({ ...aviso, previsao_chegada: e.target.value })} /></label>
          <label className="span2">Transportadora<input value={aviso.transportadora} onChange={e => setAviso({ ...aviso, transportadora: e.target.value })} /></label>
          <label className="span2">Chave do CT-e<input value={aviso.chave_cte} onChange={e => setAviso({ ...aviso, chave_cte: e.target.value })} /></label>
          <label>Volumes<input type="number" value={aviso.volumes} onChange={e => setAviso({ ...aviso, volumes: Number(e.target.value) })} /></label>
          <label>Peso bruto (kg)<input type="number" value={aviso.peso_bruto} onChange={e => setAviso({ ...aviso, peso_bruto: Number(e.target.value) })} /></label>
          <label>Rastreio<input value={aviso.numero_rastreio} onChange={e => setAviso({ ...aviso, numero_rastreio: e.target.value })} /></label>
          <label className="span3">Chave da NF-e<input value={aviso.chave_nfe} onChange={e => setAviso({ ...aviso, chave_nfe: e.target.value })} /></label>
        </div>
        <div className="tabela"><table><thead><tr><th>ID</th><th>Peso</th><th>Dimensões</th><th>Conteúdo</th></tr></thead>
          <tbody>{aviso.itens_volume.map((v: any, n: number) => <tr key={n}>{(['identificador', 'peso', 'dimensoes', 'conteudo'] as const).map(k => <td key={k}><input value={v[k]} onChange={e => setAviso({ ...aviso, itens_volume: aviso.itens_volume.map((x: any, m: number) => m === n ? { ...x, [k]: e.target.value } : x) })} /></td>)}</tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setAviso({ ...aviso, itens_volume: [...aviso.itens_volume, { identificador: `V${aviso.itens_volume.length + 1}`, peso: '', dimensoes: '', conteudo: '' }] })}>+ Volume</button>
          <button className="primario" onClick={enviarAviso}>Enviar aviso</button></div>
      </Modal>}
    </>
  )
}

// ---- documentos e NF-e (ERP-0060) ---------------------------------------------------------------
function Notas() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/notas', [])
  const [ocs] = useCarregar<any[]>('/pedidos', [])
  const [nova, setNova] = useState<any | null>(null)
  const [oc, setOc] = useState<any | null>(null)
  const escolherOc = (id: number) => tentar(async () => {
    const d = await api(`/pedidos/${id}`)
    setOc(d)
    setNova({ ...nova, ordem_id: id, itens: d.itens_contratados.map((i: any) => ({ oc_item_id: i.id, rotulo: i.descricao, quantidade: i.pendente, preco_unitario: i.preco, aliquota_ipi: i.aliquota_ipi, aliquota_icms: 0 })) })
  }, setErro)
  const enviar = async () => {
    const xml = nova.xmlArquivo ? await nova.xmlArquivo.text() : null
    const danfe = nova.danfeArquivo ? await arquivoBase64(nova.danfeArquivo) : null
    tentar(() => api('/notas', { body: { ordem_id: nova.ordem_id, numero: Number(nova.numero), serie: nova.serie, chave: nova.chave, emissao: nova.emissao, valor_frete: Number(nova.valor_frete), valor_total: Number(nova.valor_total),
      xml, danfe_nome: nova.danfeArquivo?.name ?? null, danfe_base64: danfe,
      itens: nova.itens.map((i: any) => ({ oc_item_id: i.oc_item_id, quantidade: Number(i.quantidade), preco_unitario: Number(i.preco_unitario), aliquota_ipi: Number(i.aliquota_ipi), aliquota_icms: Number(i.aliquota_icms) })) } }),
    setErro, () => { setNova(null); setOc(null); recarregar() })
  }
  return (
    <>
      <div className="topo"><h1>Documentos e NF-e</h1><button className="primario" onClick={() => setNova({ ordem_id: null, numero: '', serie: '1', chave: '', emissao: hoje(), valor_frete: 0, valor_total: '', itens: [] })}>Enviar NF-e</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Número</th><th>Chave</th><th>Emissão</th><th>OC</th><th className="num">Valor</th><th>Integração</th><th /></tr></thead>
        <tbody>{lista.map(n => <tr key={n.id}><td>{n.numero}/{n.serie}</td><td className="muted">{n.chave_nf_e}</td><td>{dataBR(n.data_emissao)}</td><td>{n.oc_referenciada}</td><td className="num">{brl(n.valor_total)}</td><td><Situacao s={n.status_integracao} /></td>
          <td className="botoes" style={{ marginTop: 0 }}>{n.tem_xml && <button className="pequeno" onClick={() => tentar(() => baixar(`/notas/${n.id}/xml`, `${n.chave_nf_e}.xml`), setErro)}>XML</button>}
            {n.tem_danfe && <button className="pequeno" onClick={() => tentar(() => baixar(`/notas/${n.id}/danfe`, `danfe-${n.numero}.pdf`), setErro)}>DANFE</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma nota enviada.</div>}</div>
      {nova && <Modal titulo="Enviar NF-e" largo onFechar={() => { setNova(null); setOc(null) }}>
        <div className="form">
          <label className="span2">OC referenciada<select value={nova.ordem_id ?? ''} onChange={e => escolherOc(Number(e.target.value))}><option value="">Selecione…</option>{ocs.filter(o => o.status !== 'CANCELADA').map(o => <option key={o.id} value={o.id}>OC {o.numero_oc} — {brl(o.valor_total)}</option>)}</select></label>
          <label>Número<input value={nova.numero} onChange={e => setNova({ ...nova, numero: e.target.value })} /></label>
          <label>Série<input value={nova.serie} onChange={e => setNova({ ...nova, serie: e.target.value })} /></label>
          <label className="span3">Chave NF-e<input value={nova.chave} onChange={e => setNova({ ...nova, chave: e.target.value })} /></label>
          <label>Data de emissão<input type="date" value={nova.emissao} onChange={e => setNova({ ...nova, emissao: e.target.value })} /></label>
          <label>Frete<input type="number" value={nova.valor_frete} onChange={e => setNova({ ...nova, valor_frete: e.target.value })} /></label>
          <label>Valor total<input type="number" value={nova.valor_total} onChange={e => setNova({ ...nova, valor_total: e.target.value })} /></label>
          <label>XML<input type="file" accept=".xml" onChange={e => setNova({ ...nova, xmlArquivo: e.target.files?.[0] })} /></label>
          <label>DANFE (PDF)<input type="file" accept=".pdf" onChange={e => setNova({ ...nova, danfeArquivo: e.target.files?.[0] })} /></label>
        </div>
        {oc && <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd</th><th className="num">Valor unit.</th><th className="num">IPI %</th><th className="num">ICMS %</th></tr></thead>
          <tbody>{nova.itens.map((i: any, n: number) => <tr key={i.oc_item_id}><td>{i.rotulo}</td>
            {(['quantidade', 'preco_unitario', 'aliquota_ipi', 'aliquota_icms'] as const).map(k => <td key={k} className="num"><input type="number" style={{ width: 90 }} value={i[k]} onChange={e => setNova({ ...nova, itens: nova.itens.map((x: any, m: number) => m === n ? { ...x, [k]: e.target.value } : x) })} /></td>)}</tr>)}</tbody></table></div>}
        <div className="botoes"><button className="primario" onClick={enviar}>Enviar</button></div>
      </Modal>}
    </>
  )
}

// ---- ocorrências (ERP-0061) ---------------------------------------------------------------------
function Ocorrencias() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/ocorrencias', [])
  const [ocs] = useCarregar<any[]>('/pedidos', [])
  const [nova, setNova] = useState<any | null>(null)
  const [det, setDet] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  return (
    <>
      <div className="topo"><h1>Ocorrências de fornecimento</h1><button className="primario" onClick={() => setNova({ ordem_id: '', tipo: 'ATRASO', descricao: '', data_ocorrencia: hoje(), proposta_solucao: '', responsavel_resolucao: '', prazo: '', fotos: '' })}>Nova ocorrência</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Pedido</th><th>Tipo</th><th>Descrição</th><th>Data</th><th>Prazo</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(o => <tr key={o.id} className="clicavel" onClick={() => setDet(o)}><td>{o.id}</td><td>{o.pedido}</td><td>{o.tipo_ocorrencia}</td><td>{o.descricao}</td><td>{dataBR(o.data_ocorrencia)}</td><td>{dataBR(o.prazo)}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma ocorrência.</div>}</div>
      {det && <Modal titulo={`Ocorrência ${det.id} — OC ${det.pedido}`} onFechar={() => setDet(null)}>
        <p>{det.descricao}</p>{det.solucao && <p><strong>Solução:</strong> {det.solucao}</p>}
        {det.mensagens.map((m: any) => <p key={m.id}><strong>{m.autor === 'EMPRESA' ? 'Empresa' : m.autor_nome}:</strong> {m.conteudo} <span className="muted">{dataBR(m.data)}</span></p>)}
        {det.status !== 'RESOLVIDA' && <div className="form"><label className="span3">Mensagem<input value={msg} onChange={e => setMsg(e.target.value)} /></label>
          <div className="botoes"><button onClick={() => tentar(async () => { setDet(await api(`/ocorrencias/${det.id}/mensagens`, { body: { conteudo: msg } })); setMsg('') }, setErro, recarregar)}>Enviar</button></div></div>}
      </Modal>}
      {nova && <Modal titulo="Nova ocorrência" onFechar={() => setNova(null)}>
        <div className="form">
          <label>Pedido<select value={nova.ordem_id} onChange={e => setNova({ ...nova, ordem_id: e.target.value })}><option value="">Selecione…</option>{ocs.map(o => <option key={o.id} value={o.id}>OC {o.numero_oc}</option>)}</select></label>
          <label>Tipo<select value={nova.tipo} onChange={e => setNova({ ...nova, tipo: e.target.value })}>{['ATRASO', 'FALTA', 'AVARIA', 'QUALIDADE', 'DOCUMENTO', 'OUTRO'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Data<input type="date" value={nova.data_ocorrencia} onChange={e => setNova({ ...nova, data_ocorrencia: e.target.value })} /></label>
          <label>Prazo (nova data)<input type="date" value={nova.prazo} onChange={e => setNova({ ...nova, prazo: e.target.value })} /></label>
          <label className="span4">Descrição<textarea value={nova.descricao} onChange={e => setNova({ ...nova, descricao: e.target.value })} /></label>
          <label className="span2">Proposta de solução<input value={nova.proposta_solucao} onChange={e => setNova({ ...nova, proposta_solucao: e.target.value })} /></label>
          <label className="span2">Responsável<input value={nova.responsavel_resolucao} onChange={e => setNova({ ...nova, responsavel_resolucao: e.target.value })} /></label>
          <label className="span4">Fotos (uma URL por linha)<textarea value={nova.fotos} onChange={e => setNova({ ...nova, fotos: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/ocorrencias', { body: { ...nova, ordem_id: Number(nova.ordem_id), prazo: nova.prazo || null, proposta_solucao: nova.proposta_solucao || null,
          responsavel_resolucao: nova.responsavel_resolucao || null, fotos: nova.fotos.split('\n').filter(Boolean) } }), setErro, () => { setNova(null); recarregar() })}>Registrar</button></div>
      </Modal>}
    </>
  )
}

// ---- pagamentos (ERP-0062) ------------------------------------------------------------------------
function Pagamentos() {
  const [lista, , erro] = useCarregar<any[]>('/pagamentos', [])
  return (
    <>
      <div className="topo"><h1>Consulta de pagamentos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Título</th><th>Nota</th><th>OC</th><th>Vencimento</th><th>Previsão</th><th className="num">Aprovado</th><th className="num">Pago</th><th>Situação</th><th>Aviso</th><th>Comprovante</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={p.aviso_de_bloqueio ? 'alerta' : ''}><td>{p.titulo_a_pagar}</td><td>{p.nota_vinculada ?? '—'}</td><td>{p.oc ?? '—'}</td><td>{dataBR(p.vencimento)}</td><td>{dataBR(p.data_prevista)}</td>
          <td className="num">{brl(p.valor_aprovado)}</td><td className="num">{brl(p.valor_pago)}</td><td><Situacao s={p.status_financeiro} /></td><td>{p.aviso_de_bloqueio ?? '—'}</td>
          <td>{p.comprovante_liberado.map((b: any) => `${dataBR(b.data)} ${brl(b.valor)}${b.documento ? ` (${b.documento})` : ''}`).join(' · ') || '—'}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum título a pagar.</div>}</div>
    </>
  )
}

// ---- cadastro e onboarding (ERP-0055) ---------------------------------------------------------
function Cadastro() {
  const [c, recarregar, erro, setErro] = useCarregar<any>('/cadastro', null)
  const [f, setF] = useState<any | null>(null)
  const [alt, setAlt] = useState<any | null>(null)
  const [doc, setDoc] = useState<any | null>(null)
  useEffect(() => { if (c) setF({ email_principal: c.email_principal ?? '', telefone: c.telefone ?? '', segmento_atuacao: c.segmento_atuacao ?? '', representante: c.representante ?? '', contato_autorizado: c.contato_autorizado ?? '', sem_conflito_interesse: c.sem_conflito_interesse ?? true, declaracao_conflito: c.declaracao_conflito ?? '', aceito_nda: false }) }, [c])
  if (!c || !f) return erro ? <div className="erro">{erro}</div> : <div className="carregando">Carregando…</div>
  const enviarDoc = async () => {
    if (!doc.arquivo) { setErro('Escolha o arquivo'); return }
    const conteudo = await arquivoBase64(doc.arquivo)
    tentar(() => api('/documentos', { body: { tipo: doc.tipo, numero: doc.numero || null, emissao: doc.emissao || null, validade: doc.validade || null, arquivo_nome: doc.arquivo.name, arquivo_tipo: doc.arquivo.type || null, conteudo_base64: conteudo } }), setErro, () => { setDoc(null); recarregar() })
  }
  return (
    <>
      <div className="topo"><h1>Cadastro e onboarding</h1><span>Homologação: <Situacao s={c.contexto.situacao_homologacao} /></span></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="form">
        <label>CNPJ<input readOnly value={c.cnpj} /></label>
        <label className="span2">Razão social<input readOnly value={c.razao_social} /></label>
        <label>Inscrição estadual<input readOnly value={c.inscricao_estadual ?? ''} /></label>
        <label className="span2">E-mail principal<input value={f.email_principal} onChange={e => setF({ ...f, email_principal: e.target.value })} /></label>
        <label>Telefone<input value={f.telefone} onChange={e => setF({ ...f, telefone: e.target.value })} /></label>
        <label>Segmento de atuação<input value={f.segmento_atuacao} onChange={e => setF({ ...f, segmento_atuacao: e.target.value })} /></label>
        <label className="span2">Representante<input value={f.representante} onChange={e => setF({ ...f, representante: e.target.value })} /></label>
        <label className="span2">Contato autorizado<input value={f.contato_autorizado} onChange={e => setF({ ...f, contato_autorizado: e.target.value })} /></label>
        <label className="check span2"><input type="checkbox" checked={f.sem_conflito_interesse} onChange={e => setF({ ...f, sem_conflito_interesse: e.target.checked })} /> Declaro não haver conflito de interesse</label>
        {!f.sem_conflito_interesse && <label className="span4">Declaração de conflito<textarea value={f.declaracao_conflito} onChange={e => setF({ ...f, declaracao_conflito: e.target.value })} /></label>}
        <label className="check span2"><input type="checkbox" checked={!!c.nda_aceito_em || f.aceito_nda} disabled={!!c.nda_aceito_em} onChange={e => setF({ ...f, aceito_nda: e.target.checked })} /> Aceito o acordo de confidencialidade{c.nda_aceito_em ? ` (${dataBR(c.nda_aceito_em)})` : ''}</label>
      </div>
      <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/cadastro', { method: 'PUT', body: { ...f, email_principal: f.email_principal || null } }), setErro, recarregar)}>Salvar</button>
        <button disabled={!!c.alteracao_pendente} onClick={() => setAlt({ nome: c.razao_social, inscricao_estadual: c.inscricao_estadual ?? '', banco: '', agencia: '', conta: '', chave_pix: '', justificativa: '' })}>{c.alteracao_pendente ? 'Alteração em análise' : 'Alterar razão, IE ou dados bancários'}</button></div>
      <p>Dados bancários: {c.dados_bancarios.banco ? `banco ${c.dados_bancarios.banco} · ag. ${c.dados_bancarios.agencia} · conta ${c.dados_bancarios.conta}` : 'não informados'}{c.dados_bancarios.chave_pix ? ` · Pix ${c.dados_bancarios.chave_pix}` : ''}</p>
      <div className="topo"><h3>Certidões e documentos</h3><button className="pequeno" onClick={() => setDoc({ tipo: 'CND_FEDERAL', numero: '', emissao: hoje(), validade: '', arquivo: null })}>Enviar documento</button></div>
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>Número</th><th>Emissão</th><th>Validade</th><th>Situação</th></tr></thead>
        <tbody>{c.certidoes.map((d: any) => <tr key={`c${d.id}`}><td>{d.tipo}</td><td>{d.numero ?? '—'}</td><td>{dataBR(d.emissao)}</td><td>{dataBR(d.validade)}</td><td><Situacao s={d.situacao} /></td></tr>)}
          {c.documentos_enviados.filter((d: any) => d.status !== 'APROVADO').map((d: any) => <tr key={`e${d.id}`}><td>{d.tipo} ({d.arquivo})</td><td>{d.numero ?? '—'}</td><td>{dataBR(d.data_emissao)}</td><td>{dataBR(d.validade)}</td><td><Situacao s={d.status} />{d.motivo ? ` ${d.motivo}` : ''}</td></tr>)}</tbody></table>
        {c.certidoes.length + c.documentos_enviados.length === 0 && <div className="vazio">Nenhum documento.</div>}</div>
      {alt && <Modal titulo="Alteração cadastral (passa por análise)" onFechar={() => setAlt(null)}>
        <div className="form">
          {(['nome', 'inscricao_estadual', 'banco', 'agencia', 'conta', 'chave_pix', 'justificativa'] as const).map(k => <label key={k} className={k === 'nome' || k === 'justificativa' ? 'span2' : ''}>{k.replace('_', ' ')}<input value={alt[k]} onChange={e => setAlt({ ...alt, [k]: e.target.value })} /></label>)}
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/cadastro/alteracoes', { body: Object.fromEntries(Object.entries(alt).map(([k, v]) => [k, v || null])) }), setErro, () => { setAlt(null); recarregar() })}>Enviar</button></div>
      </Modal>}
      {doc && <Modal titulo="Enviar documento" onFechar={() => setDoc(null)}>
        <div className="form">
          <label>Tipo<select value={doc.tipo} onChange={e => setDoc({ ...doc, tipo: e.target.value })}>{['CND_FEDERAL', 'FGTS', 'TRABALHISTA', 'ESTADUAL', 'MUNICIPAL', 'CONTRATO_SOCIAL', 'ALVARA', 'OUTRO'].map(t => <option key={t}>{t}</option>)}</select></label>
          <label>Número<input value={doc.numero} onChange={e => setDoc({ ...doc, numero: e.target.value })} /></label>
          <label>Data de emissão<input type="date" value={doc.emissao} onChange={e => setDoc({ ...doc, emissao: e.target.value })} /></label>
          <label>Validade<input type="date" value={doc.validade} onChange={e => setDoc({ ...doc, validade: e.target.value })} /></label>
          <label className="span4">Arquivo<input type="file" onChange={e => setDoc({ ...doc, arquivo: e.target.files?.[0] ?? null })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={enviarDoc}>Enviar</button></div>
      </Modal>}
    </>
  )
}

function Protegido({ children }: { children: React.ReactNode }) {
  if (!tokenPortal('fornecedor')) return <Navigate to={`${B}/login`} replace />
  return <MolduraPortal portal="fornecedor" itens={ITENS}>{children}</MolduraPortal>
}

/** Rotas do portal de fornecedores: montado em `/portal-fornecedor/*`, fora do layout interno. */
function NaoConformidades() {
  const [lista, recarregar, erro, setErro] = useCarregar<any[]>('/nao-conformidades', [])
  const [acao, setAcao] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Não conformidades de fornecimento</h1></div>
      <p className="muted">Conteste com evidência ou informe a correção pedida. Mudança de preço ou quantidade não é feita aqui: exige novo pedido ou aditivo.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Pedido</th><th>Tipo</th><th>Descrição</th><th>Decisão / correção exigida</th><th>Situação</th><th></th></tr></thead>
        <tbody>{lista.map(n => <tr key={n.id}><td>{n.id}</td><td>{n.ordem_id}</td><td>{n.tipo}</td><td>{n.descricao}{n.resposta_contestacao && <div className="muted">Resposta: {n.resposta_contestacao}</div>}</td>
          <td>{n.decisao_mercadoria ?? '—'}{n.correcao_exigida && <div className="muted">{n.correcao_exigida} até {dataBR(n.prazo_correcao)}</div>}</td><td><Situacao s={n.estado} /></td>
          <td>{['ABERTA', 'AGUARDANDO_CORRECAO'].includes(n.estado) && <button className="pequeno" onClick={() => setAcao({ n, tipo: 'contestar', texto: '' })}>Contestar</button>}
            {n.estado === 'AGUARDANDO_CORRECAO' && <button className="pequeno primario" onClick={() => setAcao({ n, tipo: 'informar-correcao', texto: '' })}>Informar correção</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma não conformidade.</div>}</div>
      {acao && <Modal titulo={acao.tipo === 'contestar' ? 'Contestar' : 'Informar correção'} onFechar={() => setAcao(null)}>
        <div className="form"><label className="span4">Texto (15+ caracteres)<textarea rows={3} value={acao.texto} onChange={e => setAcao({ ...acao, texto: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/nao-conformidades/${acao.n.id}/${acao.tipo}`, { body: { versao: acao.n.versao, texto: acao.texto } }), setErro, () => { setAcao(null); recarregar() })}>Enviar</button></div>
      </Modal>}
    </>
  )
}

function Indicadores() {
  const [d, , erro] = useCarregar<any>('/indicadores', null)
  if (erro) return <div className="erro">{erro}</div>
  if (!d) return <div className="carregando">Carregando…</div>
  return (
    <>
      <div className="topo"><h1>Meus indicadores</h1></div>
      <p className="muted">{d.observacao} Não conformidades em aberto: {d.nao_conformidades_abertas}.</p>
      {d.scorecards.length === 0 && <div className="vazio">Nenhum scorecard publicado ainda.</div>}
      {d.scorecards.map((s: any, i: number) => <div key={i} className="card" style={{ marginBottom: 12 }}>
        <strong>{dataBR(s.periodo_inicio)} a {dataBR(s.periodo_fim)}</strong> — {s.nota != null ? `nota ${num(s.nota, 2)}` : 'sem base para nota'}
        <table><thead><tr><th>Indicador</th><th>Como é calculado</th><th className="num">Peso</th><th className="num">Resultado</th></tr></thead>
          <tbody>{s.metricas.map((m: any) => <tr key={m.indicador}><td>{m.indicador}</td><td className="muted">{m.formula}</td><td className="num">{m.peso}</td><td className="num">{m.sem_base ? 'sem base' : num(m.resultado, 2)}</td></tr>)}</tbody></table>
      </div>)}
    </>
  )
}

export default function PortalFornecedor() {
  return (
    <Routes>
      <Route path="login" element={<LoginPortal portal="fornecedor" />} />
      <Route path="ativar" element={<LoginPortal portal="fornecedor" ativar />} />
      <Route path="" element={<Protegido><Painel /></Protegido>} />
      <Route path="rfqs" element={<Protegido><Rfqs /></Protegido>} />
      <Route path="pedidos" element={<Protegido><Pedidos /></Protegido>} />
      <Route path="notas" element={<Protegido><Notas /></Protegido>} />
      <Route path="ocorrencias" element={<Protegido><Ocorrencias /></Protegido>} />
      <Route path="nao-conformidades" element={<Protegido><NaoConformidades /></Protegido>} />
      <Route path="indicadores" element={<Protegido><Indicadores /></Protegido>} />
      <Route path="pagamentos" element={<Protegido><Pagamentos /></Protegido>} />
      <Route path="cadastro" element={<Protegido><Cadastro /></Protegido>} />
      <Route path="*" element={<Navigate to={B} replace />} />
    </Routes>
  )
}
