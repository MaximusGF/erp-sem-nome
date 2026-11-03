import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, baixar, brl, dataBR, hoje, num } from '../api'
import Modal from '../components/Modal'
import { confirmar as confirmarDialogo } from '../components/Dialogo'
import { Carregando, useTelaPai } from '../components/Casca'
import { type Etapa, LinhaEtapas, ProximaAcao } from '../components/Fluxo'
import { rotuloStatus } from './movimentos_rotulos'
import { useProtecao } from '../protecao'
import { rotuloCodigo } from '../rotulos'

type Item = { produto_id: string; quantidade: string; preco_unitario: string; desconto_percentual: string; impostos?: any }
const itemVazio: Item = { produto_id: '', quantidade: '1', preco_unitario: '', desconto_percentual: '0' }
const arred = (v: number) => Math.round(v * 100) / 100

// ---- apresentação do fluxo (as regras continuam no backend: aprovar, concluir, atender, encerrar, devolver) ----

/** Pedido (tem tipo de destino) avança por atendimento; documento com efeitos avança até a conclusão. */
function etapasDoTipo(tipo: any, temEfeitos: boolean): Etapa[] {
  const inicio: Etapa[] = [{ nome: 'Digitação', estados: ['ABERTO'] }]
  if (tipo.exige_aprovacao) inicio.push({ nome: 'Aprovação', estados: ['APROVADO'] })
  if (tipo.tipo_destino_id) return [...inicio,
    { nome: tipo.classe === 'COMPRA' ? 'Recebimento' : 'Faturamento', estados: ['ATENDIDO_PARCIAL'] },
    { nome: 'Atendido', estados: ['ATENDIDO', 'ENCERRADO'] }]
  return temEfeitos ? [...inicio, { nome: 'Concluído', estados: ['CONCLUIDO'] }] : inicio
}

const emLista = (partes: string[]) =>
  partes.length > 1 ? `${partes.slice(0, -1).join(', ')} e ${partes[partes.length - 1]}` : partes[0] ?? ''

/** O que a conclusão gera, conforme a parametrização do tipo. */
function efeitosDoTipo(tipo: any): string {
  const estoque: Record<string, string> = {
    ENTRADA: 'a entrada no estoque', SAIDA: 'a saída do estoque', TRANSFERENCIA: 'a transferência entre os locais' }
  const partes: string[] = []
  if (estoque[tipo.efeito_estoque]) partes.push(estoque[tipo.efeito_estoque])
  if (tipo.devolucao) partes.push('o abatimento nos títulos do documento de origem')
  else if (tipo.efeito_financeiro === 'RECEBER') partes.push('os títulos a receber')
  else if (tipo.efeito_financeiro === 'PAGAR') partes.push('os títulos a pagar')
  partes.push('a contabilização')
  if (tipo.emite_nfe) partes.push('a NF-e')
  return emLista(partes)
}

function proximoPasso(status: string, tipo: any, temEfeitos: boolean, podeDevolver: boolean): string {
  if (status === 'CANCELADO') return 'Documento cancelado — sem próxima ação.'
  if (status === 'ENCERRADO') return 'Saldo do pedido encerrado — sem próxima ação.'
  if (status === 'ATENDIDO') return 'Pedido totalmente atendido. Os documentos gerados a partir dele estão listados abaixo.'
  if (status === 'CONCLUIDO') return `Documento concluído.${podeDevolver ? ' Se a mercadoria voltar, registre a devolução.' : ''}`
  if (tipo.tipo_destino_id) {
    const compra = tipo.classe === 'COMPRA'
    if (status === 'ABERTO' && tipo.exige_aprovacao)
      return `Revise itens e condições e aprove o pedido. Depois de aprovado, ele pode ser ${compra ? 'recebido' : 'faturado'} de uma vez ou em partes.`
    const parcial = status === 'ATENDIDO_PARCIAL' ? 'Parte do pedido já foi atendida. ' : ''
    const reabrir = status === 'APROVADO' ? ' Para alterar o pedido, reabra-o.' : ''
    return compra
      ? `${parcial}Registre a nota do fornecedor (todo o saldo ou parte dele) ou encerre o saldo que não será recebido.${reabrir}`
      : `${parcial}Fature o saldo (todo ou em partes) ou encerre o saldo que não será atendido.${reabrir}`
  }
  if (!temEfeitos) return status === 'ABERTO' && tipo.exige_aprovacao ? 'Revise e aprove o documento.'
    : 'Este tipo de documento não gera estoque, financeiro nem nota: basta manter os dados salvos.'
  if (status === 'ABERTO' && tipo.exige_aprovacao) return `Revise e aprove o documento. Depois de aprovado, conclua para gerar ${efeitosDoTipo(tipo)}.`
  return `Revise e conclua: a conclusão gera ${efeitosDoTipo(tipo)}.${status === 'APROVADO' ? ' Para alterar, reabra o documento.' : ''}`
}

export default function MovimentoForm() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const novo = id === 'novo'

  const [tipos, setTipos] = useState<any[]>([])
  const [listas, setListas] = useState<Record<string, any[]>>({})
  const [mov, setMov] = useState<any>({ tipo_id: params.get('tipo') ?? '', data_emissao: hoje(), valor_frete: '0',
    valor_seguro: '0', valor_outras: '0', modalidade_frete: '9', status: 'ABERTO' })
  const [itens, setItens] = useState<Item[]>([{ ...itemVazio }])
  const [salvo, setSalvo] = useState<any | null>(null)
  const [titulos, setTitulos] = useState<any[]>([])
  const [derivados, setDerivados] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')
  const [dialogo, setDialogo] = useState<null | 'faturar' | 'devolver' | 'cancelar'>(null)
  const [alterado, setAlterado] = useState(false)
  const [verImpostos, setVerImpostos] = useState(false)

  const tipo = useMemo(() => tipos.find(t => String(t.id) === String(mov.tipo_id)), [tipos, mov.tipo_id])

  useEffect(() => {
    Promise.all([
      api('/movimentos/tipos'), api('/cadastros/parceiros?ativo=true'), api('/cadastros/produtos?ativo=true'),
      api('/cadastros/condicoes-pagamento?ativo=true'), api('/cadastros/vendedores?ativo=true'),
      api('/cadastros/naturezas?ativo=true'), api('/movimentos/tabelas-preco'), api('/estoque/locais'),
    ]).then(([t, parceiros, produtos, condicoes, vendedores, naturezas, tabelas, locais]) => {
      setTipos(t)
      setListas({ parceiros, produtos, condicoes, vendedores, naturezas, tabelas, locais })
    }).catch(e => setErro(e.message))
  }, [])

  const aplicar = (m: any) => {
    setSalvo(m)
    setAlterado(false)
    const texto = (v: any) => (v == null ? '' : String(v))
    setMov({ ...m, ...Object.fromEntries(['valor_frete', 'valor_seguro', 'valor_outras', 'modalidade_frete', 'parceiro_id', 'vendedor_id',
      'condicao_pagamento_id', 'tabela_preco_id', 'natureza_id', 'local_id', 'local_destino_id', 'numero', 'serie'].map(k => [k, texto(m[k])])) })
    setItens(m.itens.map((i: any) => ({ produto_id: String(i.produto_id), quantidade: String(i.quantidade),
      preco_unitario: String(i.preco_unitario), desconto_percentual: String(i.desconto_percentual) })))
    api(`/movimentos/${m.id}/titulos`).then(setTitulos)
    api(`/movimentos/${m.id}/derivados`).then(setDerivados)
  }
  const recarregar = () => api(`/movimentos/${id}`).then(aplicar).catch(e => setErro(e.message))
  useEffect(() => { if (!novo) recarregar() }, [id])  // eslint-disable-line react-hooks/exhaustive-deps

  const editavel = mov.status === 'ABERTO' && !(tipo?.devolucao)
  useProtecao(editavel && alterado)  // sair da tela, fechar ou recarregar a aba com alteração não salva pede confirmação
  const set = (k: string, v: any) => { setAlterado(true); setMov((p: any) => ({ ...p, [k]: v })) }
  const setItem = (n: number, k: keyof Item, v: string) => {
    setAlterado(true)
    setItens(its => its.map((it, i) => (i === n ? { ...it, [k]: v } : it)))
  }
  const mudarItens = (f: (its: Item[]) => Item[]) => { setAlterado(true); setItens(f) }

  const escolherProduto = async (n: number, produtoId: string) => {
    setItem(n, 'produto_id', produtoId)
    if (!produtoId || !mov.tipo_id) return
    const qs = new URLSearchParams({ tipo_id: String(mov.tipo_id), produto_id: produtoId })
    if (mov.tabela_preco_id) qs.set('tabela_id', String(mov.tabela_preco_id))
    const { preco } = await api(`/movimentos/preco?${qs}`)
    setItem(n, 'preco_unitario', String(preco))
  }

  const totalItem = (it: Item) => {
    const bruto = arred(Number(it.quantidade || 0) * Number(it.preco_unitario || 0))
    return bruto - arred(bruto * Number(it.desconto_percentual || 0) / 100)
  }

  const parceiros = (listas.parceiros ?? []).filter(p =>
    tipo?.tipo_parceiro === 'CLIENTE' ? p.eh_cliente : tipo?.tipo_parceiro === 'FORNECEDOR' ? p.eh_fornecedor : false)

  const salvar = async () => {
    setErro(''); setAviso('')
    const n = (v: any) => (v === '' || v == null ? null : Number(v))
    const corpo = {
      tipo_id: Number(mov.tipo_id), data_emissao: mov.data_emissao, data_entrada_saida: mov.data_entrada_saida || null,
      parceiro_id: n(mov.parceiro_id), vendedor_id: n(mov.vendedor_id), condicao_pagamento_id: n(mov.condicao_pagamento_id),
      tabela_preco_id: n(mov.tabela_preco_id), natureza_id: n(mov.natureza_id), local_id: n(mov.local_id),
      local_destino_id: n(mov.local_destino_id), numero: n(mov.numero), serie: mov.serie || null, chave_acesso: mov.chave_acesso || null,
      valor_frete: Number(mov.valor_frete || 0), valor_seguro: Number(mov.valor_seguro || 0), valor_outras: Number(mov.valor_outras || 0),
      modalidade_frete: Number(mov.modalidade_frete), observacao: mov.observacao || null,
      itens: itens.filter(i => i.produto_id).map(i => ({
        produto_id: Number(i.produto_id), quantidade: Number(i.quantidade),
        preco_unitario: i.preco_unitario === '' ? null : Number(i.preco_unitario),
        desconto_percentual: Number(i.desconto_percentual || 0), impostos: i.impostos ?? null,
      })),
    }
    try {
      const r = novo ? await api('/movimentos', { body: corpo }) : await api(`/movimentos/${id}`, { method: 'PUT', body: corpo })
      setAviso('Documento salvo.')
      if (novo) navigate(`/movimentos/${r.id}`, { replace: true })
      else aplicar(r)
    } catch (e: any) { setErro(e.message) }
  }

  const acao = async (nome: string, corpo?: unknown, confirmar?: string) => {
    if (confirmar && !(await confirmarDialogo(confirmar))) return
    setErro(''); setAviso('')
    try {
      const r = await api(`/movimentos/${id}/${nome}`, { method: 'POST', body: corpo })
      setDialogo(null)
      if (r.id !== Number(id)) {
        setAviso(`Documento ${r.tipo_descricao} ${r.numero ?? ''} gerado.`)
        recarregar()
      } else aplicar(r)
    } catch (e: any) { setErro(e.message) }
  }

  const excluir = async () => {
    if (!(await confirmarDialogo('Excluir este documento em aberto?'))) return
    try { await api(`/movimentos/${id}`, { method: 'DELETE' }); navigate(-1) } catch (e: any) { setErro(e.message) }
  }

  const opcoes = (lista: any[] | undefined, rotulo: (x: any) => string) =>
    (lista ?? []).map(x => <option key={x.id} value={x.id}>{rotulo(x)}</option>)
  const temEfeitos = tipo && (tipo.efeito_estoque !== 'NENHUM' || tipo.efeito_financeiro !== 'NENHUM' || tipo.efeito_fiscal !== 'NENHUM')
  const status = mov.status as string
  const ehPedido = !!tipo?.tipo_destino_id
  const podeDevolver = !novo && status === 'CONCLUIDO' && !tipo?.devolucao && !!temEfeitos && tipo?.tipo_parceiro !== 'NENHUM'
  const etapas = tipo ? etapasDoTipo(tipo, !!temEfeitos) : []
  const outrasDespesas: [string, string][] = [['frete', mov.valor_frete], ['seguro', mov.valor_seguro], ['outras', mov.valor_outras]]
  const despesasInformadas = outrasDespesas.filter(([, v]) => Number(v || 0) > 0)
  const voltar = tipo?.classe === 'COMPRA' ? '/compras' : tipo?.classe === 'ESTOQUE' ? '/estoque/movimentos' : '/vendas'
  useTelaPai(tipo ? voltar : null)

  if (!novo && !salvo) return (
    <>
      <div className="topo"><h1>Documento</h1><Link to={voltar}>← Voltar</Link></div>
      {erro ? <div className="erro">{erro}</div> : <Carregando />}
    </>
  )

  return (
    <>
      <div className="topo">
        <h1>
          {novo ? `Novo: ${tipo?.descricao ?? 'documento'}` : `${salvo?.tipo_descricao ?? ''} ${salvo?.numero ?? '(sem número)'}`}{' '}
          {!novo && <span className={`status ${status}`}>{rotuloStatus(status)}</span>}
        </h1>
        <Link to={voltar}>← Voltar</Link>
      </div>
      {erro && <div className="erro" role="alert">{erro}</div>}
      {aviso && <div className="ok" role="status">{aviso}</div>}
      {salvo?.motivo_cancelamento && <div className="erro">Cancelado: {salvo.motivo_cancelamento}</div>}

      {salvo && (
        <div className="resumo-documento">
          <div><span className="rotulo">Tipo</span>{salvo.tipo_codigo} · {salvo.tipo_descricao}</div>
          {salvo.parceiro_nome && <div><span className="rotulo">{tipo?.tipo_parceiro === 'FORNECEDOR' ? 'Fornecedor' : 'Cliente'}</span>{salvo.parceiro_nome}</div>}
          <div><span className="rotulo">Emissão</span>{dataBR(salvo.data_emissao)}</div>
          <div><span className="rotulo">Itens</span>{salvo.itens.length}</div>
          <div><span className="rotulo">Total</span><strong>{brl(salvo.valor_total)}</strong></div>
          {salvo.movimento_origem_id && (
            <div><span className="rotulo">Gerado a partir de</span><Link to={`/movimentos/${salvo.movimento_origem_id}`}>documento de origem</Link></div>
          )}
          {salvo.chave_acesso && <div><span className="rotulo">Chave de acesso</span><code style={{ wordBreak: 'break-all' }}>{salvo.chave_acesso}</code></div>}
        </div>
      )}

      {!novo && tipo && etapas.length > 1 && (
        <LinhaEtapas etapas={etapas} estado={status} encerrado={status === 'CANCELADO'} rotulo={rotuloStatus(status)}
          titulo="Etapas do documento" />
      )}

      {!novo && tipo && (
        <ProximaAcao texto={proximoPasso(status, tipo, !!temEfeitos, podeDevolver)}
          avisos={editavel && alterado ? ['Há alterações não salvas. Salve antes de aprovar, concluir ou faturar: essas ações usam a versão salva.'] : undefined}>
          {status === 'ABERTO' && tipo.exige_aprovacao && <button className="primario" onClick={() => acao('aprovar')}>Aprovar</button>}
          {temEfeitos && status === (tipo.exige_aprovacao ? 'APROVADO' : 'ABERTO') && (
            <button className="primario" onClick={() => acao('concluir', undefined, 'Concluir o documento? Serão gerados estoque, financeiro, contabilidade e NF-e conforme o tipo.')}>Concluir</button>
          )}
          {ehPedido && ['ABERTO', 'APROVADO', 'ATENDIDO_PARCIAL'].includes(status) && (
            <>
              {/* antes da aprovação o backend recusa o faturamento ("Pedido precisa ser aprovado"): o botão só aparece quando pode ser usado */}
              {!(status === 'ABERTO' && tipo.exige_aprovacao) && (
                <button className="primario" onClick={() => setDialogo('faturar')}>{tipo.classe === 'COMPRA' ? 'Receber nota' : 'Faturar'}</button>
              )}
              <button onClick={() => acao('encerrar', undefined, 'Encerrar o saldo pendente do pedido?')}>Encerrar saldo</button>
            </>
          )}
          {podeDevolver && <button onClick={() => setDialogo('devolver')}>Devolver</button>}
          {status === 'APROVADO' && <button onClick={() => acao('reabrir')}>Reabrir</button>}
          {salvo?.chave_acesso && tipo.emite_nfe && (
            <button onClick={() => baixar(`/movimentos/${id}/xml`, { nome: `${salvo.chave_acesso}-nfe.xml` })}>Baixar XML</button>
          )}
        </ProximaAcao>
      )}

      <fieldset disabled={!editavel} className="sem-borda">
        <div className="card form">
          <div className="grupo-form">Documento</div>
          <label className="span2">Tipo de movimento *
            <select value={mov.tipo_id} disabled={!novo} onChange={e => set('tipo_id', e.target.value)}>
              <option value="" />{opcoes(tipos.filter(t => t.ativo && !t.devolucao), t => `${t.codigo} - ${t.descricao}`)}
            </select>
          </label>
          <label className="span1">Emissão<input type="date" value={mov.data_emissao} onChange={e => set('data_emissao', e.target.value)} /></label>
          <label className="span1">Entrada/saída<input type="date" value={mov.data_entrada_saida ?? ''} onChange={e => set('data_entrada_saida', e.target.value)} /></label>
          {!tipo && <p className="muted span4" style={{ margin: 0 }}>Escolha o tipo de movimento: os demais campos aparecem conforme o tipo.</p>}
          {tipo && tipo.tipo_parceiro !== 'NENHUM' && (
            <label className="span2">{tipo.tipo_parceiro === 'CLIENTE' ? 'Cliente' : 'Fornecedor'} *
              <select value={mov.parceiro_id ?? ''} onChange={e => set('parceiro_id', e.target.value)}>
                <option value="" />{opcoes(parceiros, p => `${p.nome} (${p.uf})`)}
              </select>
            </label>
          )}
          {tipo?.documento_terceiro && (
            <>
              <label className="span1">Nº da nota *<input value={mov.numero ?? ''} onChange={e => set('numero', e.target.value)} /></label>
              <label className="span1">Série *<input value={mov.serie ?? ''} onChange={e => set('serie', e.target.value)} /></label>
              <label className="span2">Chave de acesso *<input value={mov.chave_acesso ?? ''} maxLength={44} onChange={e => set('chave_acesso', e.target.value)} /></label>
            </>
          )}
          <label className="span4">Observação<input value={mov.observacao ?? ''} onChange={e => set('observacao', e.target.value)} /></label>

          {tipo && tipo.classe !== 'ESTOQUE' && (
            <>
              <div className="grupo-form">Condições comerciais</div>
              <label className="span1">Condição de pagamento
                <select value={mov.condicao_pagamento_id ?? ''} onChange={e => set('condicao_pagamento_id', e.target.value)}>
                  <option value="" />{opcoes(listas.condicoes, c => `${c.codigo} - ${c.descricao}`)}
                </select>
              </label>
              <label className="span1">Natureza financeira
                <select value={mov.natureza_id ?? ''} onChange={e => set('natureza_id', e.target.value)}>
                  <option value="" />{opcoes(listas.naturezas, n => `${n.codigo} - ${n.descricao}`)}
                </select>
              </label>
              {tipo.classe === 'VENDA' && (
                <>
                  <label className="span1">Vendedor
                    <select value={mov.vendedor_id ?? ''} onChange={e => set('vendedor_id', e.target.value)}>
                      <option value="" />{opcoes(listas.vendedores, v => v.nome)}
                    </select>
                  </label>
                  <label className="span1">Tabela de preço
                    <select value={mov.tabela_preco_id ?? ''} onChange={e => set('tabela_preco_id', e.target.value)}>
                      <option value="" />{opcoes(listas.tabelas?.filter(t => t.ativa), t => `${t.codigo} - ${t.descricao}`)}
                    </select>
                  </label>
                </>
              )}
            </>
          )}

          <div className="grupo-form">Estoque</div>
          <label className="span1">Local de estoque
            <select value={mov.local_id ?? ''} onChange={e => set('local_id', e.target.value)}>
              <option value="" />{opcoes(listas.locais, l => `${l.codigo} - ${l.descricao}`)}
            </select>
          </label>
          {tipo?.efeito_estoque === 'TRANSFERENCIA' && (
            <label className="span1">Local de destino *
              <select value={mov.local_destino_id ?? ''} onChange={e => set('local_destino_id', e.target.value)}>
                <option value="" />{opcoes(listas.locais, l => `${l.codigo} - ${l.descricao}`)}
              </select>
            </label>
          )}
        </div>

        {tipo && tipo.classe !== 'ESTOQUE' && (
          <details className="secao" open={despesasInformadas.length > 0 || String(mov.modalidade_frete) !== '9' || undefined}>
            <summary>Frete, seguro e outras despesas
              <small className="muted" style={{ fontWeight: 400 }}>
                {despesasInformadas.length ? despesasInformadas.map(([r, v]) => `${r} ${brl(Number(v))}`).join(' · ') : 'nenhuma informada'}
              </small>
            </summary>
            <div className="form">
              <label className="span1">Frete<input type="number" step="0.01" min="0" value={mov.valor_frete} onChange={e => set('valor_frete', e.target.value)} /></label>
              <label className="span1">Seguro<input type="number" step="0.01" min="0" value={mov.valor_seguro} onChange={e => set('valor_seguro', e.target.value)} /></label>
              <label className="span1">Outras despesas<input type="number" step="0.01" min="0" value={mov.valor_outras} onChange={e => set('valor_outras', e.target.value)} /></label>
              <label className="span1">Modalidade do frete
                <select value={mov.modalidade_frete} onChange={e => set('modalidade_frete', e.target.value)}>
                  <option value="9">9 - Sem frete</option><option value="0">0 - Por conta do emitente</option>
                  <option value="1">1 - Por conta do destinatário</option><option value="2">2 - Terceiros</option>
                </select>
              </label>
            </div>
          </details>
        )}
      </fieldset>

      <div className="topo" style={{ marginTop: 20, marginBottom: 8 }}>
        <h2 style={{ margin: 0 }}>Itens <small className="muted">({itens.filter(i => i.produto_id).length})</small></h2>
        {salvo && (
          <button className="pequeno" aria-pressed={verImpostos} onClick={() => setVerImpostos(v => !v)}>
            {verImpostos ? 'Ocultar impostos por item' : 'Mostrar impostos por item'}
          </button>
        )}
      </div>
      <fieldset disabled={!editavel} className="sem-borda">
        <div className="tabela">
          <table>
            <thead>
              <tr><th>#</th><th>Produto</th><th className="num">Qtde</th><th className="num">Preço/custo</th><th className="num">Desc. %</th>
                <th className="num">Total</th>
                {salvo && verImpostos && <><th>CFOP</th><th>CST</th><th className="num">ICMS</th><th className="num">ST</th><th className="num">PIS+COFINS</th></>}
                {salvo && <th className="num">Atendido</th>}<th><span className="sr-only">Ações</span></th></tr>
            </thead>
            <tbody>
              {itens.map((it, n) => {
                const s = salvo?.itens?.[n]
                return (
                  <tr key={n}>
                    <td>{n + 1}</td>
                    <td>
                      <select aria-label={`Produto do item ${n + 1}`} value={it.produto_id} onChange={e => escolherProduto(n, e.target.value)} style={{ minWidth: 220 }}>
                        <option value="" />{opcoes(listas.produtos, p => `${p.codigo} - ${p.descricao}`)}
                      </select>
                    </td>
                    <td className="num"><input aria-label={`Quantidade do item ${n + 1}`} type="number" step="any" min="0" style={{ width: 90 }} value={it.quantidade} onChange={e => setItem(n, 'quantidade', e.target.value)} /></td>
                    <td className="num"><input aria-label={`Preço do item ${n + 1}`} type="number" step="any" min="0" style={{ width: 100 }} value={it.preco_unitario} onChange={e => setItem(n, 'preco_unitario', e.target.value)} /></td>
                    <td className="num"><input aria-label={`Desconto % do item ${n + 1}`} type="number" step="0.01" min="0" max="99.99" style={{ width: 70 }} value={it.desconto_percentual} onChange={e => setItem(n, 'desconto_percentual', e.target.value)} /></td>
                    <td className="num">{brl(s ? s.valor_total : totalItem(it))}</td>
                    {salvo && verImpostos && <>
                      <td>{s?.cfop}</td><td>{s?.cst_icms}</td><td className="num">{s && brl(s.valor_icms)}</td>
                      <td className="num">{s && brl(s.valor_icms_st)}</td><td className="num">{s && brl(s.valor_pis + s.valor_cofins)}</td>
                    </>}
                    {salvo && <td className="num">{s && num(s.quantidade_atendida || s.quantidade_devolvida, 2)}</td>}
                    <td className="acoes">{editavel && itens.length > 1 && (
                      <button className="pequeno perigo" aria-label={`Remover item ${n + 1}`} title="Remover item"
                        onClick={() => mudarItens(its => its.filter((_, i) => i !== n))}>×</button>
                    )}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        {editavel && <button style={{ marginTop: 8 }} onClick={() => mudarItens(its => [...its, { ...itemVazio }])}>+ Adicionar item</button>}
      </fieldset>

      {salvo && (
        <div className="totais">
          {[['Produtos', salvo.valor_produtos], ['Desconto', salvo.valor_desconto], ['Frete', salvo.valor_frete], ['BC ICMS', salvo.bc_icms],
            ['ICMS', salvo.valor_icms], ['ICMS-ST', salvo.valor_icms_st], ['IPI', salvo.valor_ipi], ['PIS', salvo.valor_pis],
            ['COFINS', salvo.valor_cofins], ['DIFAL', salvo.valor_difal], ['CBS/IBS (inform.)', salvo.valor_cbs + salvo.valor_ibs],
            ['Total', salvo.valor_total]].filter(([, v]) => v).map(([r, v]) => (
            <div key={r as string}><div className="rotulo">{r}</div><div className="valor">{brl(v as number)}</div></div>
          ))}
        </div>
      )}

      {(editavel || (!novo && status !== 'CANCELADO')) && (
        <div className={editavel ? 'botoes barra-salvar' : 'botoes'}>
          <div className="esquerda">
            {!novo && status === 'ABERTO' && !salvo?.data_conclusao && <button className="perigo" onClick={excluir}>Excluir</button>}
            {!novo && status !== 'CANCELADO' && <button className="perigo" onClick={() => setDialogo('cancelar')}>Cancelar documento</button>}
          </div>
          {editavel && alterado && !novo && <span className="muted">Alterações não salvas</span>}
          {editavel && <button className={novo || alterado ? 'primario' : ''} onClick={salvar}>Salvar</button>}
        </div>
      )}

      {titulos.length > 0 && (
        <>
          <h2 style={{ marginTop: 24 }}>Títulos gerados <small className="muted">({titulos.length})</small></h2>
          <div className="tabela"><table>
            <thead><tr><th>Título</th><th>Tipo</th><th>Vencimento</th><th>Status</th><th className="num">Valor</th><th className="num">Saldo</th></tr></thead>
            <tbody>{titulos.map(t => (
              <tr key={t.id}><td>{t.prefixo}{t.numero}/{t.parcela}</td><td>{t.tipo}</td><td>{dataBR(t.vencimento)}</td>
                <td><span className={`status ${t.status}`}>{rotuloCodigo(t.status)}</span></td><td className="num">{brl(t.valor)}</td><td className="num">{brl(t.saldo)}</td></tr>
            ))}</tbody>
          </table></div>
        </>
      )}
      {derivados.length > 0 && (
        <>
          <h2 style={{ marginTop: 24 }}>Documentos gerados a partir deste <small className="muted">({derivados.length})</small></h2>
          <div className="tabela"><table>
            <thead><tr><th>Documento</th><th>Número</th><th>Emissão</th><th>Status</th><th className="num">Total</th></tr></thead>
            <tbody>{derivados.map(d => (
              <tr key={d.id} className="clicavel" onClick={() => navigate(`/movimentos/${d.id}`)}>
                <td>{d.tipo_descricao}</td><td>{d.numero}</td><td>{dataBR(d.data_emissao)}</td>
                <td><span className={`status ${d.status}`}>{rotuloStatus(d.status)}</span></td><td className="num">{brl(d.valor_total)}</td></tr>
            ))}</tbody>
          </table></div>
        </>
      )}

      {(dialogo === 'faturar' || dialogo === 'devolver') && salvo && (
        <DialogoQuantidades titulo={dialogo === 'faturar' ? (tipo?.classe === 'COMPRA' ? 'Receber nota do fornecedor' : 'Faturar pedido') : 'Devolução'}
          itens={salvo.itens} devolucao={dialogo === 'devolver'} terceiro={dialogo === 'faturar' && tipo?.classe === 'COMPRA'}
          onFechar={() => setDialogo(null)} onConfirmar={corpo => acao(dialogo, corpo)} />
      )}
      {dialogo === 'cancelar' && (
        <DialogoCancelar onFechar={() => setDialogo(null)} onConfirmar={motivo => acao('cancelar', { motivo })} />
      )}
    </>
  )
}

function DialogoQuantidades({ titulo, itens, devolucao, terceiro, onFechar, onConfirmar }: {
  titulo: string; itens: any[]; devolucao: boolean; terceiro: boolean; onFechar: () => void; onConfirmar: (corpo: any) => void
}) {
  const saldo = (i: any) => (devolucao ? i.quantidade - i.quantidade_devolvida : i.quantidade - i.quantidade_atendida)
  const [qtds, setQtds] = useState<Record<number, string>>(Object.fromEntries(itens.map(i => [i.id, String(saldo(i))])))
  const [dados, setDados] = useState({ data: hoje(), numero: '', serie: '1', chave_acesso: '', data_emissao: hoje() })
  const confirmar = () => onConfirmar({
    data: dados.data,
    itens: itens.filter(i => Number(qtds[i.id]) > 0).map(i => ({ item_id: i.id, quantidade: Number(qtds[i.id]) })),
    ...(terceiro ? { numero: Number(dados.numero), serie: dados.serie, chave_acesso: dados.chave_acesso, data_emissao: dados.data_emissao } : {}),
  })
  return (
    <Modal titulo={titulo} onFechar={onFechar}>
      <div className="form" style={{ marginBottom: 12 }}>
        <label className="span1">Data<input type="date" value={dados.data} onChange={e => setDados({ ...dados, data: e.target.value })} /></label>
        {terceiro && <>
          <label className="span1">Emissão da nota<input type="date" value={dados.data_emissao} onChange={e => setDados({ ...dados, data_emissao: e.target.value })} /></label>
          <label className="span1">Nº da nota<input value={dados.numero} onChange={e => setDados({ ...dados, numero: e.target.value })} /></label>
          <label className="span1">Série<input value={dados.serie} onChange={e => setDados({ ...dados, serie: e.target.value })} /></label>
          <label className="span4">Chave de acesso<input value={dados.chave_acesso} maxLength={44} onChange={e => setDados({ ...dados, chave_acesso: e.target.value })} /></label>
        </>}
      </div>
      <div className="tabela"><table>
        <thead><tr><th>Item</th><th className="num">Saldo</th><th className="num">Quantidade</th></tr></thead>
        <tbody>{itens.map(i => (
          <tr key={i.id}><td>{i.produto_codigo} - {i.produto_descricao}</td><td className="num">{num(saldo(i), 2)}</td>
            <td className="num"><input type="number" step="any" min="0" max={saldo(i)} style={{ width: 100 }} value={qtds[i.id]}
              onChange={e => setQtds({ ...qtds, [i.id]: e.target.value })} /></td></tr>
        ))}</tbody>
      </table></div>
      <div className="botoes"><button onClick={onFechar}>Fechar</button><button className="primario" onClick={confirmar}>Confirmar</button></div>
    </Modal>
  )
}

function DialogoCancelar({ onFechar, onConfirmar }: { onFechar: () => void; onConfirmar: (motivo: string) => void }) {
  const [motivo, setMotivo] = useState('')
  return (
    <Modal estreito titulo="Cancelar documento" onFechar={onFechar}>
      <p className="muted">Estorna estoque, títulos e contabilidade. NF-e só pode ser cancelada em até 24 horas.</p>
      <label className="campo">Justificativa (15 a 255 caracteres)
        <textarea rows={3} value={motivo} maxLength={255} onChange={e => setMotivo(e.target.value)} />
      </label>
      <div className="botoes"><button onClick={onFechar}>Voltar</button>
        <button className="perigo" disabled={motivo.trim().length < 15} onClick={() => onConfirmar(motivo.trim())}>Cancelar documento</button></div>
    </Modal>
  )
}
