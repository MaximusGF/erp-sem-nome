// Retaguarda dos portais externos (cliente e fornecedor): contas, autocadastro, alterações, e-commerce e filas
import { useCallback, useEffect, useState } from 'react'
import { api, baixar, brl, dataBR, num } from '../api'
import Modal from '../components/Modal'
import { confirmar, pedirTexto } from '../components/Dialogo'
import { rotuloCodigo } from '../rotulos'

const B = '/portais'
async function tentar(f: () => Promise<unknown>, setErro: (m: string) => void, depois?: () => void) {
  try { setErro(''); await f(); depois?.() } catch (e: any) { setErro(e.message) }
}
const Situacao = ({ s }: { s?: string | null }) => s
  ? <span className={`status ${['ATIVO', 'APROVADO', 'APROVADA', 'RESPONDIDA', 'RESOLVIDA'].includes(s) ? 'FATURADO' : ['BLOQUEADO', 'RECUSADA', 'RECUSADO', 'REJEITADO', 'CANCELADA', 'REVISAO'].includes(s) ? 'CANCELADO' : 'ABERTO'}`}>{rotuloCodigo(s)}</span>
  : <span className="muted">—</span>

function useLista<T = any>(caminho: string): [T[], () => void, string, (m: string) => void] {
  const [d, setD] = useState<T[]>([])
  const [erro, setErro] = useState('')
  const carregar = useCallback(() => { api<T[]>(caminho).then(setD).catch(e => setErro(e.message)) }, [caminho])
  useEffect(carregar, [carregar])
  return [d, carregar, erro, setErro]
}

function Convite({ c, onFechar }: { c: any; onFechar: () => void }) {
  const link = `${window.location.origin}${c.convite.link}`
  return (
    <Modal titulo="Convite de acesso gerado" onFechar={onFechar}>
      <p>Envie o link a <strong>{c.email}</strong>. Ele vale até {dataBR(c.convite.expira)} e é mostrado só agora (o sistema guarda apenas o hash).</p>
      <label className="span4">Link de ativação<input readOnly value={link} onFocus={e => e.target.select()} /></label>
      <div className="botoes"><button className="primario" onClick={() => navigator.clipboard?.writeText(link)}>Copiar link</button></div>
    </Modal>
  )
}

// ---- contas externas -------------------------------------------------------------------------
export function Contas() {
  const [tipo, setTipo] = useState('')
  const [lista, recarregar, erro, setErro] = useLista(`${B}/contas${tipo ? `?tipo=${tipo}` : ''}`)
  const [parceiros] = useLista('/cadastros/parceiros')
  const [filiais] = useLista('/filiais')
  const [nova, setNova] = useState<any | null>(null)
  const [convite, setConvite] = useState<any | null>(null)
  const acao = (id: number, qual: string, body?: unknown) => tentar(async () => { const r = await api(`${B}/contas/${id}/${qual}`, { method: 'POST', body }); if (r.convite) setConvite(r) }, setErro, recarregar)
  const elegiveis = parceiros.filter((p: any) => (nova?.tipo === 'FORNECEDOR' ? p.eh_fornecedor : p.eh_cliente) && p.ativo)
  return (
    <>
      <div className="topo"><h1>Contas dos portais</h1><button className="primario" onClick={() => setNova({ tipo: 'CLIENTE', parceiro_id: '', filial_id: filiais[0]?.id ?? '', nome: '', email: '' })}>Convidar</button></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={tipo} onChange={e => setTipo(e.target.value)}><option value="">Clientes e fornecedores</option><option value="CLIENTE">Clientes</option><option value="FORNECEDOR">Fornecedores</option></select></div>
      <div className="tabela"><table><thead><tr><th>Tipo</th><th>Parceiro</th><th>Usuário</th><th>E-mail</th><th>Situação</th><th>Último acesso</th><th /></tr></thead>
        <tbody>{lista.map((c: any) => <tr key={c.id}><td>{c.tipo}</td><td>{c.parceiro}</td><td>{c.nome}</td><td>{c.email}</td><td><Situacao s={c.status} />{c.motivo_bloqueio ? ` ${c.motivo_bloqueio}` : ''}</td><td>{dataBR(c.ultimo_acesso)}</td>
          <td className="botoes" style={{ marginTop: 0 }}>
            {c.status === 'BLOQUEADO' ? <button className="pequeno" onClick={() => acao(c.id, 'desbloquear')}>Desbloquear</button>
              : <button className="pequeno perigo" onClick={async () => { const motivo = await pedirTexto('Motivo do bloqueio'); if (motivo) acao(c.id, 'bloquear', { motivo }) }}>Bloquear</button>}
            {c.status !== 'BLOQUEADO' && <button className="pequeno" onClick={async () => (await confirmar('Apagar a senha e gerar novo convite?')) && acao(c.id, 'redefinir')}>Redefinir acesso</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma conta.</div>}</div>
      {nova && <Modal titulo="Convidar para o portal" onFechar={() => setNova(null)}>
        <div className="form">
          <label>Portal<select value={nova.tipo} onChange={e => setNova({ ...nova, tipo: e.target.value, parceiro_id: '' })}><option value="CLIENTE">Cliente</option><option value="FORNECEDOR">Fornecedor</option></select></label>
          <label className="span3">Parceiro<select value={nova.parceiro_id} onChange={e => setNova({ ...nova, parceiro_id: e.target.value })}><option value="">Selecione…</option>{elegiveis.map((p: any) => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></label>
          <label>Filial de atendimento<select value={nova.filial_id} onChange={e => setNova({ ...nova, filial_id: e.target.value })}>{filiais.map((f: any) => <option key={f.id} value={f.id}>{f.codigo} - {f.nome_fantasia ?? f.razao_social}</option>)}</select></label>
          <label>Nome do usuário<input value={nova.nome} onChange={e => setNova({ ...nova, nome: e.target.value })} /></label>
          <label className="span2">E-mail<input value={nova.email} onChange={e => setNova({ ...nova, email: e.target.value })} /></label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(async () => { setConvite(await api(`${B}/contas`, { body: { ...nova, parceiro_id: Number(nova.parceiro_id), filial_id: Number(nova.filial_id) } })); setNova(null) }, setErro, recarregar)}>Gerar convite</button></div>
      </Modal>}
      {convite && <Convite c={convite} onFechar={() => setConvite(null)} />}
    </>
  )
}

// ---- autocadastro e alterações cadastrais ------------------------------------------------------
export function Cadastros() {
  const [pre, recPre, erro, setErro] = useLista(`${B}/pre-cadastros`)
  const [alts, recAlt] = useLista(`${B}/alteracoes-cadastro`)
  const [convite, setConvite] = useState<any | null>(null)
  const decidirPre = async (id: number, aprovar: boolean) => {
    const motivo = aprovar ? null : await pedirTexto('Motivo da recusa')
    if (!aprovar && !motivo) return
    tentar(async () => { const r = await api(`${B}/pre-cadastros/${id}/decidir`, { body: { aprovar, motivo } }); if (r.conta) setConvite(r.conta) }, setErro, recPre)
  }
  const decidirAlt = async (id: number, aprovar: boolean) => {
    const motivo = aprovar ? null : await pedirTexto('Motivo da recusa')
    if (!aprovar && !motivo) return
    tentar(() => api(`${B}/alteracoes-cadastro/${id}/decidir`, { body: { aprovar, motivo } }), setErro, recAlt)
  }
  return (
    <>
      <div className="topo"><h1>Autocadastro e alterações cadastrais</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <h3>Clientes que se cadastraram no portal</h3>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Nome</th><th>CPF/CNPJ</th><th>E-mail</th><th>Cidade/UF</th><th>Marketing</th><th /></tr></thead>
        <tbody>{pre.map((p: any) => <tr key={p.id}><td>{dataBR(p.criado_em)}</td><td>{p.nome}</td><td>{p.cpf_cnpj}</td><td>{p.email}</td><td>{p.cidade}/{p.uf}</td><td>{p.consentimento_marketing ? 'sim' : 'não'}</td>
          <td className="botoes" style={{ marginTop: 0 }}><button className="pequeno primario" onClick={() => decidirPre(p.id, true)}>Aprovar</button><button className="pequeno perigo" onClick={() => decidirPre(p.id, false)}>Recusar</button></td></tr>)}</tbody></table>
        {pre.length === 0 && <div className="vazio">Nenhum cadastro aguardando.</div>}</div>
      <h3>Alterações pedidas pelos parceiros</h3>
      <div className="tabela"><table><thead><tr><th>Data</th><th>Portal</th><th>Conta</th><th>Alterações</th><th>Justificativa</th><th /></tr></thead>
        <tbody>{alts.map((a: any) => <tr key={a.id}><td>{dataBR(a.criado_em)}</td><td>{a.tipo}</td><td>{a.conta}</td><td>{Object.entries(a.dados).map(([k, v]) => `${k}: ${v}`).join(' · ')}</td><td>{a.justificativa ?? '—'}</td>
          <td className="botoes" style={{ marginTop: 0 }}><button className="pequeno primario" onClick={() => decidirAlt(a.id, true)}>Aprovar</button><button className="pequeno perigo" onClick={() => decidirAlt(a.id, false)}>Recusar</button></td></tr>)}</tbody></table>
        {alts.length === 0 && <div className="vazio">Nenhuma alteração aguardando.</div>}</div>
      {convite && <Convite c={convite} onFechar={() => setConvite(null)} />}
    </>
  )
}

// ---- configuração do e-commerce, cupons e pedidos do portal --------------------------------------
export function Ecommerce() {
  const [cfg, setCfg] = useState<any | null>(null)
  const [erro, setErro] = useState('')
  const [cupons, recCupons] = useLista(`${B}/cupons`)
  const [pedidos] = useLista(`${B}/pedidos`)
  const [filiais] = useLista('/filiais')
  const [tipos] = useLista('/movimentos/tipos')
  const [tabelas] = useLista('/movimentos/tabelas-preco')
  const [condicoes] = useLista('/cadastros/condicoes-pagamento')
  const [convenios] = useLista('/cobranca/convenios')
  const [cupom, setCupom] = useState<any | null>(null)
  useEffect(() => { api(`${B}/config`).then(setCfg).catch(e => setErro(e.message)) }, [])
  const salvar = () => tentar(async () => setCfg(await api(`${B}/config`, { method: 'PUT', body: { ...cfg, coligada_id: undefined } })), setErro)
  const sel = (k: string, itens: any[], rot: (i: any) => string) => (
    <select value={cfg[k] ?? ''} onChange={e => setCfg({ ...cfg, [k]: e.target.value ? Number(e.target.value) : null })}><option value="">—</option>{itens.map(i => <option key={i.id} value={i.id}>{rot(i)}</option>)}</select>)
  return (
    <>
      <div className="topo"><h1>E-commerce: configuração, cupons e pedidos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {cfg && <>
        <div className="form">
          <label>Filial que atende<select value={cfg.filial_id} onChange={e => setCfg({ ...cfg, filial_id: Number(e.target.value) })}>{filiais.map((f: any) => <option key={f.id} value={f.id}>{f.codigo} - {f.nome_fantasia ?? f.razao_social}</option>)}</select></label>
          <label>Tipo do pedido{sel('tipo_pedido_id', tipos.filter((t: any) => t.classe === 'VENDA' && t.tipo_destino_id), t => `${t.codigo} ${t.descricao}`)}</label>
          <label>Tabela de preço padrão{sel('tabela_preco_id', tabelas, t => t.descricao)}</label>
          <label>Convênio (2ª via){sel('convenio_id', convenios, c => c.descricao)}</label>
          <label>Pedido mínimo<input type="number" value={cfg.valor_minimo_pedido} onChange={e => setCfg({ ...cfg, valor_minimo_pedido: Number(e.target.value) })} /></label>
          <label>Prazo com estoque (dias)<input type="number" value={cfg.prazo_entrega_dias} onChange={e => setCfg({ ...cfg, prazo_entrega_dias: Number(e.target.value) })} /></label>
          <label>Prazo sem estoque (dias)<input type="number" value={cfg.prazo_sem_estoque_dias} onChange={e => setCfg({ ...cfg, prazo_sem_estoque_dias: Number(e.target.value) })} /></label>
          <label>Prazo de devolução (dias)<input type="number" value={cfg.dias_devolucao} onChange={e => setCfg({ ...cfg, dias_devolucao: Number(e.target.value) })} /></label>
          <label className="span4">Condições aceitas no checkout (vazio = todas)<select multiple value={cfg.condicoes.map(String)} onChange={e => setCfg({ ...cfg, condicoes: Array.from(e.target.selectedOptions).map(o => Number(o.value)) })}>{condicoes.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
          <label className="check"><input type="checkbox" checked={cfg.aceita_autocadastro} onChange={e => setCfg({ ...cfg, aceita_autocadastro: e.target.checked })} /> Aceita autocadastro</label>
        </div>
        <div className="botoes"><button className="primario" onClick={salvar}>Salvar configuração</button></div>
      </>}
      <div className="topo"><h3>Cupons</h3><button className="pequeno" onClick={() => setCupom({ codigo: '', descricao: '', percentual: 5, valor_minimo: 0, validade_inicio: '', validade_fim: '', ativo: true })}>Novo cupom</button></div>
      <div className="tabela"><table><thead><tr><th>Código</th><th>Descrição</th><th className="num">%</th><th className="num">Mínimo</th><th>Validade</th><th>Ativo</th></tr></thead>
        <tbody>{cupons.map((c: any) => <tr key={c.id} className="clicavel" onClick={() => setCupom({ ...c, descricao: c.descricao ?? '', validade_inicio: c.validade_inicio ?? '', validade_fim: c.validade_fim ?? '' })}><td>{c.codigo}</td><td>{c.descricao}</td><td className="num">{num(c.percentual)}</td><td className="num">{brl(c.valor_minimo)}</td><td>{dataBR(c.validade_inicio)} – {dataBR(c.validade_fim)}</td><td>{c.ativo ? 'sim' : 'não'}</td></tr>)}</tbody></table></div>
      <h3>Pedidos feitos no portal</h3>
      <div className="tabela"><table><thead><tr><th>Pedido</th><th>Data</th><th>Cliente</th><th>Conta</th><th className="num">Valor</th><th>Pagamento</th><th>Antifraude</th><th>Situação</th></tr></thead>
        <tbody>{pedidos.map((p: any) => <tr key={p.id}><td>{p.pedido}</td><td>{dataBR(p.data)}</td><td>{p.cliente}</td><td>{p.conta}</td><td className="num">{brl(p.valor)}</td><td>{p.forma_pagamento}</td>
          <td title={p.antifraude_motivos ?? ''}><Situacao s={p.antifraude} /></td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
        {pedidos.length === 0 && <div className="vazio">Nenhum pedido do portal.</div>}</div>
      {cupom && <Modal titulo={cupom.id ? `Cupom ${cupom.codigo}` : 'Novo cupom'} onFechar={() => setCupom(null)}>
        <div className="form">
          <label>Código<input value={cupom.codigo} onChange={e => setCupom({ ...cupom, codigo: e.target.value })} /></label>
          <label className="span3">Descrição<input value={cupom.descricao} onChange={e => setCupom({ ...cupom, descricao: e.target.value })} /></label>
          <label>Desconto %<input type="number" value={cupom.percentual} onChange={e => setCupom({ ...cupom, percentual: Number(e.target.value) })} /></label>
          <label>Compra mínima<input type="number" value={cupom.valor_minimo} onChange={e => setCupom({ ...cupom, valor_minimo: Number(e.target.value) })} /></label>
          <label>Início<input type="date" value={cupom.validade_inicio} onChange={e => setCupom({ ...cupom, validade_inicio: e.target.value })} /></label>
          <label>Fim<input type="date" value={cupom.validade_fim} onChange={e => setCupom({ ...cupom, validade_fim: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={cupom.ativo} onChange={e => setCupom({ ...cupom, ativo: e.target.checked })} /> Ativo</label>
        </div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(cupom.id ? `${B}/cupons/${cupom.id}` : `${B}/cupons`, { method: cupom.id ? 'PUT' : 'POST', body: {
          codigo: cupom.codigo, descricao: cupom.descricao || null, percentual: cupom.percentual, valor_minimo: cupom.valor_minimo,
          validade_inicio: cupom.validade_inicio || null, validade_fim: cupom.validade_fim || null, ativo: cupom.ativo } }), setErro, () => { setCupom(null); recCupons() })}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- gateway de cartão e pagamentos do checkout (ERP-0296) -----------------------------------------
export function PagamentosPortal() {
  const [dados, setDados] = useState<any | null>(null)
  const [g, setG] = useState<any>({ provedor: 'MERCADO_PAGO', ambiente: 'SANDBOX', base_url: '', chave_publica: '', access_token: '', segredo_webhook: '', conta_bancaria_id: '', parcelas_maximas: 12, ativo: true })
  const [erro, setErro] = useState('')
  const [filtro, setFiltro] = useState('')
  const [lista, recarregar] = useLista(`${B}/pagamentos${filtro ? `?status=${filtro}` : ''}`)
  const [contas] = useLista('/financeiro/contas')
  const aplicar = (r: any) => {
    setDados(r)
    if (r.gateway) setG({ ...r.gateway, base_url: r.gateway.base_url ?? '', chave_publica: r.gateway.chave_publica ?? '', access_token: '', segredo_webhook: '' })
  }
  useEffect(() => { api(`${B}/gateway`).then(aplicar).catch(e => setErro(e.message)) }, [])
  const salvar = () => tentar(async () => aplicar(await api(`${B}/gateway`, { method: 'PUT', body: {
    provedor: g.provedor, ambiente: g.ambiente, base_url: g.base_url || null, chave_publica: g.chave_publica || null,
    access_token: g.access_token || null, segredo_webhook: g.segredo_webhook || null,
    conta_bancaria_id: Number(g.conta_bancaria_id), parcelas_maximas: Number(g.parcelas_maximas), ativo: g.ativo } })), setErro)
  const sincronizar = (id: number) => tentar(() => api(`${B}/pagamentos/${id}/sincronizar`, { body: {} }), setErro, recarregar)
  const meios = dados?.meios
  return (
    <>
      <div className="topo"><h1>Pagamentos do checkout</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {meios && <p className="muted">No checkout hoje: Pix {meios.pix_imediato ? 'na hora (convênio com chave Pix)' : 'depois do faturamento'} · boleto {meios.boleto_imediato ? 'à vista na hora' : 'depois do faturamento'} · cartão {meios.cartao ? `pelo ${meios.cartao_provedor}` : 'oculto (sem gateway)'}.</p>}
      <h3>Gateway de cartão</h3>
      <div className="form">
        <label>Provedor<select value={g.provedor} onChange={e => setG({ ...g, provedor: e.target.value })}><option value="MERCADO_PAGO">Mercado Pago</option><option value="ASAAS">Asaas</option></select></label>
        <label>Ambiente<select value={g.ambiente} onChange={e => setG({ ...g, ambiente: e.target.value })}><option value="SANDBOX">Sandbox</option><option value="PRODUCAO">Produção</option></select></label>
        <label className="span2">URL base da API<input value={g.base_url} onChange={e => setG({ ...g, base_url: e.target.value })} placeholder={g.provedor === 'ASAAS' ? 'https://api-sandbox.asaas.com/v3' : 'https://api.mercadopago.com'} /></label>
        <label className="span2">Access token / chave de API<input type="password" value={g.access_token} onChange={e => setG({ ...g, access_token: e.target.value })} placeholder={dados?.gateway?.segredos_cadastrados?.includes('access_token') ? 'cadastrado (vazio mantém)' : ''} /></label>
        <label className="span2">Segredo do webhook<input type="password" value={g.segredo_webhook} onChange={e => setG({ ...g, segredo_webhook: e.target.value })} placeholder={dados?.gateway?.segredos_cadastrados?.includes('segredo_webhook') ? 'cadastrado (vazio mantém)' : ''} /></label>
        <label className="span2">Chave pública (tokenização no navegador)<input value={g.chave_publica} onChange={e => setG({ ...g, chave_publica: e.target.value })} /></label>
        <label>Conta de liquidação<select value={g.conta_bancaria_id ?? ''} onChange={e => setG({ ...g, conta_bancaria_id: e.target.value })}><option value="">Selecione…</option>{contas.map((c: any) => <option key={c.id} value={c.id}>{c.descricao}</option>)}</select></label>
        <label>Parcelas máximas<input type="number" min={1} max={12} value={g.parcelas_maximas} onChange={e => setG({ ...g, parcelas_maximas: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={g.ativo} onChange={e => setG({ ...g, ativo: e.target.checked })} /> Ativo</label>
        {dados?.gateway && <label className="span4">URL do webhook (cadastre no gateway)<input readOnly value={`${window.location.origin}${dados.gateway.webhook}`} onFocus={e => e.target.select()} /></label>}
      </div>
      <div className="botoes"><button className="primario" onClick={salvar}>Salvar gateway</button></div>
      <div className="filtros"><label>Situação<select value={filtro} onChange={e => setFiltro(e.target.value)}><option value="">Todas</option>{['PENDENTE', 'CONFIRMADO', 'RECUSADO', 'CANCELADO', 'ESTORNADO'].map(s => <option key={s}>{s}</option>)}</select></label></div>
      <div className="tabela"><table><thead><tr><th>Pedido</th><th>Cliente</th><th>Forma</th><th className="num">Valor</th><th>Situação</th><th>Confirmado</th><th className="num">Compensado na NF</th><th>Detalhe</th><th /></tr></thead>
        <tbody>{lista.map((p: any) => <tr key={p.id}><td>{p.pedido}</td><td>{p.cliente}</td><td>{p.forma}{p.parcelas > 1 ? ` ${p.parcelas}x` : ''}</td><td className="num">{brl(p.valor)}</td>
          <td><Situacao s={p.status === 'CONFIRMADO' ? 'APROVADO' : p.status} /></td><td>{dataBR(p.confirmado_em)}</td><td className="num">{brl(p.valor_compensado)}</td>
          <td className="muted">{p.cartao ? `${p.cartao.bandeira ?? ''} final ${p.cartao.final ?? '—'} · ${p.cartao.status_gateway ?? ''}` : p.linha_digitavel ?? (p.pix_copia_cola ? 'Pix copia e cola' : '')}{p.mensagem ? ` · ${p.mensagem}` : ''}</td>
          <td>{['PENDENTE', 'CONFIRMADO'].includes(p.status) && <button className="pequeno" onClick={() => sincronizar(p.id)}>Conferir e compensar</button>}</td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum pagamento no checkout.</div>}</div>
    </>
  )
}

// ---- devoluções e avaliações do portal do cliente -------------------------------------------------
export function DevolucoesPortal() {
  const [status, setStatus] = useState('SOLICITADA')
  const [lista, recarregar, erro, setErro] = useLista(`${B}/devolucoes${status ? `?status=${status}` : ''}`)
  const [insp, setInsp] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Devoluções do portal</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros"><select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['SOLICITADA', 'APROVADA', 'APROVADA_PARCIAL', 'RECUSADA', 'CANCELADA'].map(s => <option key={s}>{s}</option>)}</select></div>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Cliente</th><th>NF</th><th>Itens</th><th>Condição</th><th>Reembolso</th><th>Situação</th></tr></thead>
        <tbody>{lista.map((d: any) => <tr key={d.id} className={d.status === 'SOLICITADA' ? 'clicavel' : ''} onClick={() => d.status === 'SOLICITADA' && setInsp({ d, parecer: '', itens: d.itens.map((i: any) => ({ item_id: i.id, aprovado: true, resultado_inspecao: '', quantidade: i.qtd })) })}>
          <td>{d.id}</td><td>{dataBR(d.criado_em)}</td><td>{d.cliente}</td><td>{d.nota}</td><td>{d.itens.map((i: any) => `${i.sku} × ${num(i.qtd, 0)}`).join('; ')}</td><td>{d.condicao_produto}</td><td>{d.forma_reembolso}</td><td><Situacao s={d.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma devolução.</div>}</div>
      {insp && <Modal titulo={`Inspeção da devolução ${insp.d.id}`} largo onFechar={() => setInsp(null)}>
        <p>{insp.d.motivo}</p>{insp.d.fotos.map((f: string) => <a key={f} href={f} target="_blank" rel="noreferrer">{f} </a>)}
        <div className="tabela"><table><thead><tr><th>Item</th><th className="num">Qtd</th><th>Aprovar</th><th>Resultado da inspeção</th></tr></thead>
          <tbody>{insp.itens.map((i: any, n: number) => <tr key={i.item_id}><td>{insp.d.itens[n].sku} {insp.d.itens[n].descricao}</td>
            <td className="num"><input type="number" style={{ width: 80 }} value={i.quantidade} onChange={e => setInsp({ ...insp, itens: insp.itens.map((x: any, m: number) => m === n ? { ...x, quantidade: Number(e.target.value) } : x) })} /></td>
            <td><input type="checkbox" checked={i.aprovado} onChange={e => setInsp({ ...insp, itens: insp.itens.map((x: any, m: number) => m === n ? { ...x, aprovado: e.target.checked } : x) })} /></td>
            <td><input value={i.resultado_inspecao} onChange={e => setInsp({ ...insp, itens: insp.itens.map((x: any, m: number) => m === n ? { ...x, resultado_inspecao: e.target.value } : x) })} /></td></tr>)}</tbody></table></div>
        <div className="form"><label className="span4">Parecer<input value={insp.parecer} onChange={e => setInsp({ ...insp, parecer: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={async () => (await confirmar('Itens aprovados geram a devolução de venda (estoque e fiscal). Confirmar?')) && tentar(() => api(`${B}/devolucoes/${insp.d.id}/decidir`, { body: { itens: insp.itens, parecer: insp.parecer } }), setErro, () => { setInsp(null); recarregar() })}>Registrar decisão</button></div>
      </Modal>}
    </>
  )
}

export function AvaliacoesPortal() {
  const [lista, recarregar, erro, setErro] = useLista(`${B}/avaliacoes`)
  const [resp, setResp] = useState<any | null>(null)
  return (
    <>
      <div className="topo"><h1>Avaliações dos clientes</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Data</th><th>Cliente</th><th>Referência</th><th>Nota</th><th>Comentário</th><th>Categoria</th><th>Contato</th><th>Chamado</th><th>Situação</th></tr></thead>
        <tbody>{lista.map((a: any) => <tr key={a.id} className="clicavel" onClick={() => setResp({ a, mensagem: '' })}><td>{dataBR(a.criado_em)}</td><td>{a.cliente}</td><td>{a.movimento_id ? `Pedido ${a.movimento_id}` : `Chamado ${a.chamado_id}`}</td>
          <td>{'★'.repeat(a.nota)}</td><td>{a.comentario ?? '—'}</td><td>{a.categoria_problema ?? '—'}</td><td>{a.contato_preferido}</td><td>{a.chamado_gerado_id ?? '—'}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma avaliação.</div>}</div>
      {resp && <Modal titulo="Responder avaliação" onFechar={() => setResp(null)}>
        {resp.a.respostas.map((r: any, i: number) => <p key={i}><strong>{r.responsavel}:</strong> {r.mensagem}</p>)}
        <div className="form"><label className="span4">Resposta<textarea value={resp.mensagem} onChange={e => setResp({ ...resp, mensagem: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${B}/avaliacoes/${resp.a.id}/responder`, { body: { mensagem: resp.mensagem } }), setErro, () => { setResp(null); recarregar() })}>Enviar</button></div>
      </Modal>}
    </>
  )
}

// ---- fornecedores: documentos, esclarecimentos e ocorrências -----------------------------------------
export function FornecedoresPortal() {
  const F = `${B}/fornecedores`
  const [docs, recDocs, erro, setErro] = useLista(`${F}/documentos`)
  const [msgs, recMsgs] = useLista(`${F}/mensagens`)
  const [ocos, recOcos] = useLista(`${F}/ocorrencias`)
  const [resposta, setResposta] = useState<any | null>(null)
  const [oco, setOco] = useState<any | null>(null)
  const decidir = async (id: number, aprovar: boolean) => {
    const motivo = aprovar ? null : await pedirTexto('Motivo da rejeição')
    if (!aprovar && !motivo) return
    tentar(() => api(`${F}/documentos/${id}/decidir`, { body: { aprovar, motivo } }), setErro, recDocs)
  }
  return (
    <>
      <div className="topo"><h1>Portal de fornecedores — retaguarda</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <h3>Documentos enviados para validação</h3>
      <div className="tabela"><table><thead><tr><th>Fornecedor</th><th>Tipo</th><th>Número</th><th>Emissão</th><th>Validade</th><th>Arquivo</th><th /></tr></thead>
        <tbody>{docs.map((d: any) => <tr key={d.id}><td>{d.fornecedor}</td><td>{d.tipo}</td><td>{d.numero ?? '—'}</td><td>{dataBR(d.data_emissao)}</td><td>{dataBR(d.validade)}</td>
          <td><button className="pequeno" onClick={() => tentar(() => baixar(`${F}/documentos/${d.id}/arquivo`), setErro)}>{d.arquivo}</button></td>
          <td className="botoes" style={{ marginTop: 0 }}><button className="pequeno primario" onClick={() => decidir(d.id, true)}>Aprovar</button><button className="pequeno perigo" onClick={() => decidir(d.id, false)}>Rejeitar</button></td></tr>)}</tbody></table>
        {docs.length === 0 && <div className="vazio">Nenhum documento pendente.</div>}</div>
      <h3>Esclarecimentos de RFQ</h3>
      <div className="tabela"><table><thead><tr><th>RFQ</th><th>Fornecedor</th><th>Última mensagem</th><th>Data</th><th /></tr></thead>
        <tbody>{msgs.map((m: any) => <tr key={`${m.rfq_id}-${m.parceiro_id}`} className={m.aguardando_resposta ? 'alerta' : ''}><td>{m.rfq_id}</td><td>{m.fornecedor}</td><td>{m.ultima}</td><td>{dataBR(m.data)}</td>
          <td><button className="pequeno" onClick={() => setResposta({ ...m, conteudo: '' })}>Responder</button></td></tr>)}</tbody></table>
        {msgs.length === 0 && <div className="vazio">Nenhum esclarecimento.</div>}</div>
      <h3>Ocorrências de fornecimento</h3>
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Fornecedor</th><th>OC</th><th>Tipo</th><th>Descrição</th><th>Prazo</th><th>Situação</th></tr></thead>
        <tbody>{ocos.map((o: any) => <tr key={o.id} className="clicavel" onClick={() => setOco({ o, conteudo: '', solucao: '' })}><td>{o.id}</td><td>{o.fornecedor}</td><td>{o.pedido}</td><td>{o.tipo_ocorrencia}</td><td>{o.descricao}</td><td>{dataBR(o.prazo)}</td><td><Situacao s={o.status} /></td></tr>)}</tbody></table>
        {ocos.length === 0 && <div className="vazio">Nenhuma ocorrência.</div>}</div>
      {resposta && <Modal titulo={`Esclarecimento — RFQ ${resposta.rfq_id}`} onFechar={() => setResposta(null)}>
        {resposta.mensagens.map((m: any) => <p key={m.id}><strong>{m.autor_nome}:</strong> {m.conteudo}</p>)}
        <div className="form"><label className="span4">Resposta<textarea value={resposta.conteudo} onChange={e => setResposta({ ...resposta, conteudo: e.target.value })} /></label></div>
        <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`${F}/rfqs/${resposta.rfq_id}/esclarecimentos`, { body: { parceiro_id: resposta.parceiro_id, conteudo: resposta.conteudo } }), setErro, () => { setResposta(null); recMsgs() })}>Enviar</button></div>
      </Modal>}
      {oco && <Modal titulo={`Ocorrência ${oco.o.id} — ${oco.o.fornecedor}`} onFechar={() => setOco(null)}>
        <p>{oco.o.descricao}</p>{oco.o.proposta_solucao && <p><strong>Proposta:</strong> {oco.o.proposta_solucao}</p>}
        {oco.o.mensagens.map((m: any) => <p key={m.id}><strong>{m.autor_nome}:</strong> {m.conteudo}</p>)}
        {oco.o.status !== 'RESOLVIDA' && <>
          <div className="form"><label className="span4">Mensagem ao fornecedor<input value={oco.conteudo} onChange={e => setOco({ ...oco, conteudo: e.target.value })} /></label>
            <label className="span4">Solução (para resolver)<input value={oco.solucao} onChange={e => setOco({ ...oco, solucao: e.target.value })} /></label></div>
          <div className="botoes"><button onClick={() => tentar(() => api(`${F}/ocorrencias/${oco.o.id}/mensagens`, { body: { conteudo: oco.conteudo } }), setErro, () => { setOco(null); recOcos() })}>Enviar mensagem</button>
            <button className="primario" onClick={() => tentar(() => api(`${F}/ocorrencias/${oco.o.id}/resolver`, { body: { solucao: oco.solucao } }), setErro, () => { setOco(null); recOcos() })}>Resolver</button></div>
        </>}
      </Modal>}
    </>
  )
}
