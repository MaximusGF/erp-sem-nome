// Patrimônio e ativo imobilizado (claude-2) — Atlas ERP-0220 a ERP-0231
import { useEffect, useState } from 'react'
import { api, baixar, brl, dataBR, hoje, MESES, num } from '../api'
import { useAuth } from '../auth'
import Cadastro from '../components/Cadastro'
import Modal from '../components/Modal'
import { Abas, Eventos, Grade, Sel, Situacao, n, pedirMotivo, tentar, useCad, useLista } from './estoque_wms'
import { confirmar, pedirTexto } from '../components/Dialogo'

const qs = (f: Record<string, any>) => new URLSearchParams(Object.entries(f).filter(([, v]) => v !== '' && v !== null && v !== undefined).map(([k, v]) => [k, String(v)])).toString()
const rot = (s?: string | null) => (s ?? '').replace(/_/g, ' ')
const kpi = (r: string, v: any, alerta = false) => <div key={r} className={`card kpi${alerta ? ' alerta' : ''}`}><div className="rotulo">{r}</div><div className="valor">{v}</div></div>

function Opcoes({ valor, onChange, opcoes }: { valor: string; onChange: (v: string) => void; opcoes: string[] }) {
  return <select value={valor} onChange={e => onChange(e.target.value)}>{opcoes.map(o => <option key={o} value={o}>{rot(o)}</option>)}</select>
}

function Lista({ rotulo, valor, onChange, opcoes, vazio = 'Todas' }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: string[]; vazio?: string }) {
  return <label>{rotulo}<select value={valor} onChange={e => onChange(e.target.value)}><option value="">{vazio}</option>{opcoes.map(o => <option key={o} value={o}>{rot(o)}</option>)}</select></label>
}

function useApoio(status = 'ATIVO') {
  const [bens, setBens] = useState<any[]>([])
  const [grupos, setGrupos] = useState<any[]>([])
  const [centros, setCentros] = useState<any[]>([])
  const carregarBens = () => api(`/patrimonio/bens-resumo${status ? `?status=${status}` : ''}`).then(setBens).catch(() => undefined)
  useEffect(() => {
    carregarBens()
    api('/patrimonio/grupos').then(setGrupos).catch(() => undefined)
    api('/contabil/centros-custo').then(setCentros).catch(() => undefined)
  }, [])
  return { bens, grupos, centros, carregarBens, rotBem: (b: any) => `${b.plaqueta} - ${b.descricao}`, rotGrupo: (g: any) => `${g.codigo} - ${g.descricao}`, rotCc: (c: any) => `${c.codigo} - ${c.descricao}` }
}

// ---- ERP-0220 Painel patrimonial ------------------------------------------------------------------------------

export function PainelPatrimonio() {
  const [d, setD] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => { api('/patrimonio/painel').then(setD).catch(e => setErro(e.message)) }, [])
  return (
    <>
      <div className="topo"><h1>Painel patrimonial</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {d && <>
        <div className="cards">
          {kpi('Valor bruto total', brl(d.valor_bruto_total))}{kpi('Depreciação acumulada', brl(d.depreciacao_acumulada))}
          {kpi('Valor líquido', brl(d.valor_liquido))}{kpi('Valor residual', brl(d.valor_residual))}
          {kpi('Ativos em uso', d.ativos_em_uso)}{kpi('Bens ociosos', d.bens_ociosos, d.bens_ociosos > 0)}
          {kpi('Sem localização', d.bens_sem_localizacao, d.bens_sem_localizacao > 0)}{kpi('Sem seguro vigente', d.bens_sem_seguro)}
          {kpi('Divergências do último inventário', d.ultimo_inventario ? `${d.divergencias_inventario} (inv. ${d.ultimo_inventario})` : '—', d.divergencias_inventario > 0)}
        </div>
        <h2>Pendências</h2>
        <div className="cards">{Object.entries(d.pendencias).map(([k, v]) => kpi(k, String(v), Number(v) > 0))}</div>
        <h2>Valor por conta contábil</h2>
        <div className="tabela"><table><thead><tr><th>Data de corte</th><th>Conta</th><th className="num">Valor líquido</th><th className="num">Fim do mês anterior</th><th className="num">Variação</th></tr></thead>
          <tbody>{d.indicadores.map((i: any) => <tr key={i.conta}><td>{dataBR(i.data_corte)}</td><td>{i.conta}</td><td className="num">{brl(i.valor)}</td><td className="num">{brl(i.anterior)}</td><td className="num">{i.variacao === null ? '—' : `${num(i.variacao, 1)}%`}</td></tr>)}</tbody></table>
          {d.indicadores.length === 0 && <div className="vazio">Nenhum bem ativo.</div>}</div>
        <h2>Próximas manutenções (30 dias)</h2>
        <div className="tabela"><table><thead><tr><th>Nº</th><th>Bem</th><th>Tipo</th><th>Programada</th><th>Equipe</th></tr></thead>
          <tbody>{d.proximas_manutencoes.map((m: any) => <tr key={`${m.origem}-${m.id}`} className={m.atrasada ? 'alerta' : ''}><td>{m.numero}</td><td>{m.bem}</td><td>{rot(m.tipo)}</td><td>{dataBR(m.data_programada)}{m.atrasada && ' (atrasada)'}</td><td>{m.equipe}</td></tr>)}</tbody></table>
          {d.proximas_manutencoes.length === 0 && <div className="vazio">Nenhuma manutenção programada.</div>}</div>
        {d.seguros_vencendo.length > 0 && <><h2>Seguros a vencer</h2><div className="tabela"><table><thead><tr><th>Apólice</th><th>Seguradora</th><th>Fim da vigência</th></tr></thead>
          <tbody>{d.seguros_vencendo.map((s: any) => <tr key={s.apolice}><td>{s.apolice}</td><td>{s.seguradora}</td><td>{dataBR(s.fim_vigencia)}</td></tr>)}</tbody></table></div></>}
      </>}
    </>
  )
}

// ---- ERP-0221 Cadastro do bem (com ficha) ---------------------------------------------------------------------

function FichaBem({ id, onFechar }: { id: number; onFechar: () => void }) {
  const { pode } = useAuth()
  const [f, setF] = useState<any>(null)
  const [info, setInfo] = useState<any>(null)
  const [aba, setAba] = useState('geral')
  const [erro, setErro] = useState('')
  const carregar = () => api(`/patrimonio/bens/${id}/ficha`).then(r => { setF(r); setInfo({ ...r.info, responsavel: r.info.responsavel ?? '', numero_serie: r.info.numero_serie ?? '', observacao: r.info.observacao ?? '' }) }).catch(e => setErro(e.message))
  useEffect(() => { carregar() }, [id])
  if (!f) return <Modal titulo="Ficha do bem" onFechar={onFechar}>{erro ? <div className="erro">{erro}</div> : 'Carregando…'}</Modal>
  return (
    <Modal largo titulo={`Bem ${f.plaqueta} - ${f.descricao}`} onFechar={onFechar}>
      {erro && <div className="erro">{erro}</div>}
      <div className="cards">{kpi('Valor bruto', brl(f.valor_bruto))}{kpi('Depreciação acumulada', brl(f.depreciacao_acumulada))}{kpi('Valor contábil', brl(f.valor_contabil))}{kpi('Valor residual', brl(f.valor_residual))}</div>
      <Abas abas={[['geral', 'Identificação'], ['valor', 'Histórico de valor'], ['parc', 'Parcelas'], ['mov', 'Transferências, seguros e manutenções']]} ativa={aba} onTrocar={setAba} />
      {aba === 'geral' && <>
        <p className="muted">Grupo {f.grupo} · aquisição {dataBR(f.data_aquisicao)} · início da depreciação {dataBR(f.data_inicio_depreciacao)} · {f.fornecedor ?? 'sem fornecedor'}{f.numero_nota && ` · nota ${f.numero_nota}`} · {f.centro_custo ?? 'sem centro de custo'} · {f.localizacao ?? 'sem localização'} · <Situacao s={f.status} />{f.plano && ` · plano ${rot(f.plano.natureza).toLowerCase()} ${rot(f.plano.metodo).toLowerCase()} em ${f.plano.vida_util_meses} meses`}</p>
        <div className="form">
          <label className="span2">Responsável<input value={info.responsavel} onChange={e => setInfo({ ...info, responsavel: e.target.value })} /></label>
          <label>Situação de uso<Opcoes valor={info.situacao_uso} onChange={v => setInfo({ ...info, situacao_uso: v })} opcoes={['EM_USO', 'OCIOSO', 'EM_MANUTENCAO', 'CEDIDO']} /></label>
          <label>Número de série<input value={info.numero_serie} onChange={e => setInfo({ ...info, numero_serie: e.target.value })} /></label>
          <label className="span4">Observação<input value={info.observacao} onChange={e => setInfo({ ...info, observacao: e.target.value })} /></label>
        </div>
        {pode('PAT_BENS', 'alterar') && f.status === 'ATIVO' && <div className="botoes"><button className="primario" onClick={() => tentar(() => api(`/patrimonio/bens/${id}/info`, { method: 'PUT', body: { responsavel: info.responsavel || null, situacao_uso: info.situacao_uso, numero_serie: info.numero_serie || null, observacao: info.observacao || null } }), setErro, () => carregar())}>Salvar responsável e situação</button></div>}
      </>}
      {aba === 'valor' && <div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th className="num">Delta</th><th>Conta</th><th>Documento</th></tr></thead>
        <tbody>{f.historico_valor.map((h: any) => <tr key={h.id}><td>{dataBR(h.data)}</td><td>{rot(h.tipo)}</td><td className="num">{brl(h.delta)}</td><td>{h.conta}</td><td>{h.documento}</td></tr>)}</tbody></table>
        {f.historico_valor.length === 0 && <div className="vazio">Sem histórico (bem cadastrado direto, sem aquisição).</div>}</div>}
      {aba === 'parc' && <div className="tabela"><table><thead><tr><th>Competência</th><th className="num">Valor</th><th className="num">Acumulado</th><th>Situação</th><th>Lançamento</th></tr></thead>
        <tbody>{f.parcelas.map((p: any) => <tr key={p.competencia}><td>{p.competencia}</td><td className="num">{brl(p.valor)}</td><td className="num">{brl(p.acumulado)}</td><td>{rot(p.situacao)}</td><td>{p.lancamento_contabil}</td></tr>)}</tbody></table>
        {f.parcelas.length === 0 && <div className="vazio">Nenhuma parcela.</div>}</div>}
      {aba === 'mov' && <>
        <h2>Transferências</h2><div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Destino</th><th>Situação</th></tr></thead>
          <tbody>{f.transferencias.map((t: any) => <tr key={t.numero}><td>{t.numero}</td><td>{dataBR(t.data_efetiva)}</td><td>{t.destino}</td><td><Situacao s={t.status} /></td></tr>)}</tbody></table></div>
        <h2>Seguros</h2><div className="tabela"><table><thead><tr><th>Apólice</th><th>Seguradora</th><th>Risco</th><th className="num">Valor segurado</th><th>Fim</th><th>Situação</th></tr></thead>
          <tbody>{f.seguros.map((s: any) => <tr key={`${s.apolice}-${s.risco}`}><td>{s.apolice}</td><td>{s.seguradora}</td><td>{s.risco}</td><td className="num">{brl(s.valor_segurado)}</td><td>{dataBR(s.fim_vigencia)}</td><td><Situacao s={s.situacao} /></td></tr>)}</tbody></table></div>
        <h2>Manutenções</h2><div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>Programada</th><th>Equipe</th><th className="num">Custo</th><th>Situação</th></tr></thead>
          <tbody>{f.manutencoes.map((m: any) => <tr key={`${m.origem}-${m.id}`}><td>{m.numero}</td><td>{rot(m.tipo)}</td><td>{dataBR(m.data_programada)}</td><td>{m.equipe}</td><td className="num">{brl(m.custo)}</td><td><Situacao s={m.status} /></td></tr>)}</tbody></table></div>
      </>}
    </Modal>
  )
}

export function Bens() {
  const [baixando, setBaixando] = useState<any | null>(null)
  const [resultado, setResultado] = useState<any | null>(null)
  const [ficha, setFicha] = useState<number | null>(null)
  const [erro, setErro] = useState('')
  const [chave, setChave] = useState(0)
  const confirmarBaixa = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      setResultado(await api(`/patrimonio/bens/${baixando.id}/baixar`, { body: { data: baixando.data, valor_venda: Number(baixando.valor_venda || 0), motivo: baixando.motivo } }))
      setChave(k => k + 1)
    } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <Cadastro key={chave} titulo="Bens patrimoniais" endpoint="/patrimonio/bens" semBusca somenteLeitura={r => r.status === 'BAIXADO'}
        padrao={{ data_aquisicao: hoje(), valor_residual: 0 }}
        colunas={[{ key: 'plaqueta', label: 'Plaqueta' }, { key: 'descricao', label: 'Descrição' }, { key: 'grupo_id', label: 'Grupo' },
          { key: 'data_aquisicao', label: 'Aquisição', formato: dataBR }, { key: 'valor_aquisicao', label: 'Valor', num: true, formato: brl },
          { key: 'depreciacao_acumulada', label: 'Depr. acumulada', num: true, formato: brl },
          { key: 'valor_contabil', label: 'Valor contábil', num: true, formato: brl }, { key: 'status', label: 'Situação' }]}
        campos={[{ key: 'plaqueta', label: 'Plaqueta', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
          { key: 'grupo_id', label: 'Grupo', obrigatorio: true, fonte: { endpoint: '/patrimonio/grupos', rotulo: x => `${x.codigo} - ${x.descricao} (${x.taxa_anual}% a.a.)` } },
          { key: 'data_aquisicao', label: 'Aquisição', tipo: 'date', obrigatorio: true, span: 1 },
          { key: 'data_inicio_depreciacao', label: 'Início da depreciação', tipo: 'date', span: 1 },
          { key: 'valor_aquisicao', label: 'Valor de aquisição', tipo: 'number', obrigatorio: true, span: 1 },
          { key: 'valor_residual', label: 'Valor residual', tipo: 'number', span: 1 },
          { key: 'taxa_anual', label: 'Taxa anual % (vazio = do grupo)', tipo: 'number', span: 2 },
          { key: 'fornecedor_id', label: 'Fornecedor', fonte: { endpoint: '/cadastros/parceiros?eh_fornecedor=true', rotulo: x => x.nome } },
          { key: 'numero_nota', label: 'Nº da nota', span: 1 },
          { key: 'centro_custo_id', label: 'Centro de custo', span: 1, fonte: { endpoint: '/contabil/centros-custo', rotulo: x => `${x.codigo} - ${x.descricao}` } },
          { key: 'localizacao', label: 'Localização' }]}
        acoes={r => <>
          <button className="pequeno" onClick={() => setFicha(r.id)}>Ficha</button>
          {r.status === 'ATIVO' && <button className="pequeno" onClick={() => { setErro(''); setResultado(null); setBaixando({ id: r.id, plaqueta: r.plaqueta, data: hoje(), valor_venda: 0, motivo: '' }) }}>Baixa direta</button>}
        </>} />
      <p className="muted">Bens comprados entram pela tela Aquisição e incorporação; a baixa direta lança pelo valor contábil, sem aprovação. Baixas com documento fiscal e aprovação ficam em Baixa e alienação.</p>
      {ficha && <FichaBem id={ficha} onFechar={() => { setFicha(null); setChave(k => k + 1) }} />}
      {baixando && (
        <Modal estreito titulo={`Baixa do bem ${baixando.plaqueta}`} onFechar={() => setBaixando(null)}>
          {erro && <div className="erro">{erro}</div>}
          {resultado ? (
            <>
              <p>Valor contábil: <strong>{brl(resultado.valor_contabil)}</strong> · Depreciação acumulada: {brl(resultado.depreciacao_acumulada)}</p>
              <p>Resultado na alienação: <strong className={resultado.resultado < 0 ? 'debito' : 'credito'}>{brl(resultado.resultado)}</strong></p>
              <div className="botoes"><button onClick={() => setBaixando(null)}>Fechar</button></div>
            </>
          ) : (
            <form onSubmit={confirmarBaixa} className="form">
              <label className="span2">Data<input type="date" required value={baixando.data} onChange={e => setBaixando({ ...baixando, data: e.target.value })} /></label>
              <label className="span2">Valor de venda<input type="number" step="0.01" min="0" value={baixando.valor_venda} onChange={e => setBaixando({ ...baixando, valor_venda: e.target.value })} /></label>
              <label className="span4">Motivo<input required minLength={3} value={baixando.motivo} onChange={e => setBaixando({ ...baixando, motivo: e.target.value })} /></label>
              <div className="span4 botoes"><button type="button" onClick={() => setBaixando(null)}>Cancelar</button><button className="perigo">Confirmar baixa</button></div>
            </form>
          )}
        </Modal>
      )}
    </>
  )
}

// ---- ERP-0222 Aquisição e incorporação --------------------------------------------------------------------------

const TIPOS_CUSTO = ['MERCADORIA', 'FRETE', 'SEGURO', 'IMPOSTO_NAO_RECUPERAVEL', 'IMPOSTO_RECUPERAVEL', 'INSTALACAO', 'MAO_DE_OBRA', 'MATERIAL', 'SERVICO', 'OUTROS']
const novoCusto = () => ({ tipo: 'MERCADORIA', documento: '', data: '', valor: '', elegivel: true, observacao: '' })

export function AquisicoesPatrimonio() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ status: '', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/aquisicoes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [notas, setNotas] = useState<any[]>([])
  const [custo, setCusto] = useState<any>(null)
  const [aba, setAba] = useState('id')
  const abrir = (id: number) => api(`/patrimonio/aquisicoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any, depois?: () => void) => tentar(() => api(`/patrimonio/aquisicoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { depois?.(); setSel(r); carregar() })
  const novo = (tipo: string) => {
    if (tipo === 'NOTA') api('/patrimonio/notas-disponiveis').then(setNotas).catch(() => undefined)
    setAba('id')
    setForm({ tipo, descricao: '', plaqueta: '', quantidade: 1, grupo_id: '', fornecedor_id: '', pedido_compra: '', movimento_item_id: '', nota_fiscal: '', data_incorporacao: hoje(), data_inicio_depreciacao: '', valor_residual: 0, centro_custo_id: '', localizacao: '', responsavel: '', baixar_estoque: false, local_id: '', gerar_titulo: false, vencimento: '', observacao: '', custos: tipo === 'AVULSA' ? [novoCusto()] : [] })
  }
  const alterar = () => {
    if (sel.tipo === 'NOTA') api('/patrimonio/notas-disponiveis').then(r => setNotas([...r, { movimento_item_id: sel.movimento_item_id, nota_fiscal: sel.nota_fiscal, item: '', produto: '(item desta aquisição)', fornecedor: sel.fornecedor, custo_elegivel: sel.custo_aquisicao, custos: [] }])).catch(() => undefined)
    setAba('id')
    setForm({ ...sel, fornecedor_id: sel.fornecedor_id ?? '', movimento_item_id: sel.movimento_item_id ?? '', nota_fiscal: sel.nota_fiscal ?? '', pedido_compra: sel.pedido_compra ?? '', data_inicio_depreciacao: sel.data_inicio_depreciacao ?? '', centro_custo_id: sel.centro_custo_id ?? '', localizacao: sel.localizacao ?? '', responsavel: sel.responsavel ?? '', local_id: sel.local_id ?? '', vencimento: sel.vencimento ?? '', observacao: sel.observacao ?? '', custos: sel.custos.map((c: any) => ({ ...c, data: c.data ?? '', observacao: c.observacao ?? '' })) })
  }
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/aquisicoes/${form.id}` : '/patrimonio/aquisicoes', { method: form.id ? 'PUT' : 'POST', body: {
    tipo: form.tipo, descricao: form.descricao, plaqueta: form.plaqueta, quantidade: Number(form.quantidade), grupo_id: n(form.grupo_id), conta_patrimonial_id: null, fornecedor_id: n(form.fornecedor_id),
    pedido_compra: form.pedido_compra || null, movimento_item_id: n(form.movimento_item_id), nota_fiscal: form.nota_fiscal || null, data_incorporacao: form.data_incorporacao,
    data_inicio_depreciacao: form.data_inicio_depreciacao || null, valor_residual: Number(form.valor_residual || 0), centro_custo_id: n(form.centro_custo_id), localizacao: form.localizacao || null, responsavel: form.responsavel || null,
    baixar_estoque: form.baixar_estoque, local_id: n(form.local_id), gerar_titulo: form.gerar_titulo, vencimento: form.vencimento || null, observacao: form.observacao || null,
    custos: form.custos.map((c: any) => ({ tipo: c.tipo, documento: c.documento, data: c.data || null, valor: Number(c.valor), elegivel: c.elegivel, observacao: c.observacao || null })) } }),
    setErro, r => { setForm(null); setSel(r); carregar() })
  const nota = notas.find(x => String(x.movimento_item_id) === String(form?.movimento_item_id))
  return (
    <>
      <div className="topo"><h1>Aquisição e incorporação</h1>{pode('PAT_AQUISICOES', 'incluir') && <div className="botoes"><button className="primario" onClick={() => novo('NOTA')}>Pela nota de entrada</button><button onClick={() => novo('AVULSA')}>Avulsa</button><button onClick={() => novo('OBRA')}>Por obra</button></div>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'EM_ANDAMENTO', 'EM_APROVACAO', 'INCORPORADA', 'CANCELADA', 'ESTORNADA']} />
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['NOTA', 'AVULSA', 'OBRA']} vazio="Todos" /></div>
      <p className="muted">Custo de aquisição = soma dos custos elegíveis (mercadoria, frete, seguro, tributos não recuperáveis, instalação…); tributo recuperável fica fora. Pela nota, os custos vêm do item da NF de entrada concluída e o item pode sair do estoque. Na obra, cada custo vai a obras em andamento até a conclusão. A aprovação é de outro usuário e gera um bem por unidade (plaqueta-001, -002…).</p>
      {erro && !form && !custo && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Tipo</th><th>Descrição</th><th>Plaqueta</th><th className="num">Qtd.</th><th>Grupo</th><th>Fornecedor</th><th>Nota</th><th>Incorporação</th><th className="num">Custo</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => abrir(a.id)}><td>{a.numero}</td><td>{a.tipo}</td><td>{a.descricao}</td><td>{a.plaqueta}</td><td className="num">{a.quantidade}</td><td>{a.grupo}</td><td>{a.fornecedor}</td><td>{a.nota_fiscal}</td><td>{dataBR(a.data_incorporacao)}</td><td className="num">{brl(a.custo_aquisicao)}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma aquisição.</div>}</div>
      {sel && <>
        <h2>Aquisição {sel.numero} ({sel.tipo}) · {sel.descricao}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PAT_AQUISICOES', 'alterar') && <button onClick={alterar}>Alterar</button>}
          {sel.status === 'EM_ANDAMENTO' && pode('PAT_AQUISICOES', 'alterar') && <button onClick={() => setCusto(novoCusto())}>Lançar custo da obra</button>}
          {['RASCUNHO', 'EM_ANDAMENTO'].includes(sel.status) && pode('PAT_AQUISICOES', 'enviar') && <button className="primario" onClick={() => acao('enviar')}>Enviar para aprovação</button>}
          {sel.status === 'EM_APROVACAO' && pode('PAT_AQUISICOES', 'aprovar') && <button className="primario" onClick={() => acao('aprovar')}>Aprovar e incorporar</button>}
          {sel.status === 'EM_APROVACAO' && pode('PAT_AQUISICOES', 'rejeitar') && <button onClick={async () => { const m = await pedirMotivo('Motivo da rejeição:'); if (m) acao('rejeitar', { motivo: m }) }}>Rejeitar</button>}
          {['RASCUNHO', 'EM_ANDAMENTO', 'EM_APROVACAO'].includes(sel.status) && pode('PAT_AQUISICOES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.status === 'INCORPORADA' && pode('PAT_AQUISICOES', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) acao('estornar', { motivo: m }) }}>Estornar</button>}
        </div>
        <div className="cards">{kpi('Custo de aquisição', brl(sel.custo_aquisicao))}{kpi('Frete capitalizável', brl(sel.frete_capitalizavel))}{kpi('Tributos não recuperáveis', brl(sel.impostos_nao_recuperaveis))}{kpi('Fora do custo', brl(sel.custos_nao_elegiveis))}</div>
        <p className="muted">Conta patrimonial {sel.conta_patrimonial ?? '(grupo sem conta: não contabiliza)'} · plaquetas {sel.plaquetas.join(', ')} · solicitante {sel.solicitante}{sel.aprovador && ` · aprovador ${sel.aprovador}`}</p>
        <div className="tabela"><table><thead><tr><th>Tipo</th><th>Documento</th><th>Data</th><th className="num">Valor</th><th>Elegível</th><th>Na obra</th><th>Observação</th></tr></thead>
          <tbody>{sel.custos.map((c: any) => <tr key={c.id}><td>{rot(c.tipo)}</td><td>{c.documento}</td><td>{dataBR(c.data)}</td><td className="num">{brl(c.valor)}</td><td>{c.elegivel ? 'sim' : 'não'}</td><td>{c.lancado ? 'lançado' : ''}</td><td>{c.observacao}</td></tr>)}</tbody></table></div>
        {sel.bens.length > 0 && <><h2>Bens gerados</h2><div className="tabela"><table><thead><tr><th>Plaqueta</th><th className="num">Valor</th><th>Situação</th></tr></thead>
          <tbody>{sel.bens.map((b: any) => <tr key={b.id}><td>{b.plaqueta}</td><td className="num">{brl(b.valor_aquisicao)}</td><td><Situacao s={b.status} /></td></tr>)}</tbody></table></div></>}
        <Eventos eventos={sel.eventos} />
      </>}
      {custo && <Modal estreito titulo={`Custo da obra ${sel.numero}`} onFechar={() => setCusto(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Tipo<Opcoes valor={custo.tipo} onChange={v => setCusto({ ...custo, tipo: v })} opcoes={TIPOS_CUSTO} /></label>
          <label className="span2">Documento *<input value={custo.documento} onChange={e => setCusto({ ...custo, documento: e.target.value })} /></label>
          <label className="span2">Data<input type="date" value={custo.data} onChange={e => setCusto({ ...custo, data: e.target.value })} /></label>
          <label className="span2">Valor *<input type="number" step="0.01" value={custo.valor} onChange={e => setCusto({ ...custo, valor: e.target.value })} /></label>
          <label className="check span4"><input type="checkbox" checked={custo.elegivel} onChange={e => setCusto({ ...custo, elegivel: e.target.checked })} /> Capitalizável (elegível ao custo do bem)</label>
        </div>
        <div className="botoes"><button onClick={() => setCusto(null)}>Cancelar</button><button className="primario" onClick={() => acao('custos', { ...custo, data: custo.data || null, valor: Number(custo.valor), observacao: custo.observacao || null }, () => setCusto(null))}>Lançar</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Aquisição ${form.numero}` : `Nova aquisição (${form.tipo.toLowerCase()})`} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Abas abas={[['id', 'Bem e origem'], ['cont', 'Contabilização e uso'], ...(form.tipo !== 'OBRA' ? [['cus', 'Custos incorporados'] as [string, string]] : [])]} ativa={aba} onTrocar={setAba} />
        {aba === 'id' && <div className="form">
          {form.tipo === 'NOTA' && <label className="span4">Item da nota fiscal de entrada *<Sel itens={notas.map(x => ({ ...x, id: x.movimento_item_id }))} value={form.movimento_item_id} rotulo={x => `NF ${x.nota_fiscal} · item ${x.item} · ${x.produto ?? ''} · ${x.fornecedor ?? ''} · ${brl(x.custo_elegivel)}`} onChange={v => setForm({ ...form, movimento_item_id: v, custos: [] })} /></label>}
          {nota && nota.custos.length > 0 && <p className="span4 muted">Custos sugeridos: {nota.custos.map((c: any) => `${rot(c.tipo)} ${brl(c.valor)}${c.elegivel ? '' : ' (fora)'}`).join(' · ')} — proporcionais à quantidade incorporada.</p>}
          <label className="span2">Descrição *<input value={form.descricao} onChange={e => setForm({ ...form, descricao: e.target.value })} /></label>
          <label>Plaqueta *<input value={form.plaqueta} onChange={e => setForm({ ...form, plaqueta: e.target.value })} /></label>
          <label>Quantidade (bens)<input type="number" min={1} value={form.quantidade} onChange={e => setForm({ ...form, quantidade: e.target.value, ...(form.tipo === 'NOTA' ? { custos: [] } : {}) })} /></label>
          <label className="span2">Grupo patrimonial *<Sel itens={apoio.grupos} value={form.grupo_id} rotulo={apoio.rotGrupo} onChange={v => setForm({ ...form, grupo_id: v })} /></label>
          {form.tipo === 'AVULSA' && <><label className="span2">Fornecedor *<Sel itens={cad.parceiros} value={form.fornecedor_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, fornecedor_id: v })} /></label>
            <label>Documento fiscal *<input value={form.nota_fiscal} onChange={e => setForm({ ...form, nota_fiscal: e.target.value })} /></label></>}
          <label>Pedido de compra<input value={form.pedido_compra} onChange={e => setForm({ ...form, pedido_compra: e.target.value })} /></label>
          <label>Data de incorporação *<input type="date" value={form.data_incorporacao} onChange={e => setForm({ ...form, data_incorporacao: e.target.value })} /></label>
          <label>Início da depreciação<input type="date" value={form.data_inicio_depreciacao} onChange={e => setForm({ ...form, data_inicio_depreciacao: e.target.value })} /></label>
        </div>}
        {aba === 'cont' && <div className="form">
          <label>Valor residual (total)<input type="number" step="0.01" value={form.valor_residual} onChange={e => setForm({ ...form, valor_residual: e.target.value })} /></label>
          <label className="span2">Centro de custo<Sel itens={apoio.centros} value={form.centro_custo_id} rotulo={apoio.rotCc} onChange={v => setForm({ ...form, centro_custo_id: v })} /></label>
          <label>Localização<input value={form.localizacao} onChange={e => setForm({ ...form, localizacao: e.target.value })} /></label>
          <label className="span2">Responsável<input value={form.responsavel} onChange={e => setForm({ ...form, responsavel: e.target.value })} /></label>
          {form.tipo === 'NOTA' && <><label className="check"><input type="checkbox" checked={form.baixar_estoque} onChange={e => setForm({ ...form, baixar_estoque: e.target.checked })} /> Baixar do estoque</label>
            {form.baixar_estoque && <label>Local de estoque<Sel itens={cad.locais} value={form.local_id} rotulo={cad.rotLocal} vazio="(local da nota)" onChange={v => setForm({ ...form, local_id: v })} /></label>}</>}
          {form.tipo === 'AVULSA' && <><label className="check"><input type="checkbox" checked={form.gerar_titulo} onChange={e => setForm({ ...form, gerar_titulo: e.target.checked })} /> Gerar título a pagar</label>
            {form.gerar_titulo && <label>Vencimento<input type="date" value={form.vencimento} onChange={e => setForm({ ...form, vencimento: e.target.value })} /></label>}</>}
          <label className="span4">Observação<textarea rows={2} value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>}
        {aba === 'cus' && <>{form.tipo === 'NOTA' && <p className="muted">Sem linhas aqui, os custos são sugeridos pelo item da nota.</p>}
          <Grade cad={cad} linhas={form.custos} setLinhas={l => setForm({ ...form, custos: l })} nova={novoCusto()}
            colunas={[{ campo: 'tipo', rotulo: 'Tipo', opcoes: TIPOS_CUSTO }, { campo: 'documento', rotulo: 'Documento' }, { campo: 'data', rotulo: 'Data', tipo: 'data' }, { campo: 'valor', rotulo: 'Valor', tipo: 'numero' }, { campo: 'elegivel', rotulo: 'Elegível', tipo: 'check' }, { campo: 'observacao', rotulo: 'Observação' }]} /></>}
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0223 Plano de depreciação --------------------------------------------------------------------------

export function PlanosDepreciacao() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [natureza, setNatureza] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/planos${natureza ? `?natureza=${natureza}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [uso, setUso] = useState<any>(null)
  const abrir = (id: number) => api(`/patrimonio/planos/${id}`).then(setSel).catch(e => setErro(e.message))
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/planos/${form.id}` : '/patrimonio/planos', { method: form.id ? 'PUT' : 'POST', body: {
    bem_id: n(form.bem_id), natureza: form.natureza, metodo: form.metodo, data_inicio: form.data_inicio, vida_util_meses: Number(form.vida_util_meses), periodicidade: form.periodicidade,
    valor_residual: Number(form.valor_residual || 0), unidades_totais: form.metodo === 'UNIDADES' ? Number(form.unidades_totais) : null, conta_despesa_id: n(form.conta_despesa_id), conta_acumulada_id: n(form.conta_acumulada_id),
    livro_contabil: form.livro_contabil, observacao: form.observacao || null } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Plano de depreciação</h1>{pode('PAT_PLANOS', 'incluir') && <button className="primario" onClick={() => setForm({ bem_id: '', natureza: 'DEPRECIACAO', metodo: 'LINEAR', data_inicio: hoje(), vida_util_meses: 60, periodicidade: 'MENSAL', valor_residual: 0, unidades_totais: '', conta_despesa_id: '', conta_acumulada_id: '', livro_contabil: 'SOCIETARIO', observacao: '' })}>Novo plano</button>}</div>
      <div className="filtros"><Lista rotulo="Natureza" valor={natureza} onChange={setNatureza} opcoes={['DEPRECIACAO', 'AMORTIZACAO', 'EXAUSTAO']} /></div>
      <p className="muted">Sem plano, o bem deprecia pela taxa do grupo (linear). Com plano: linear pela vida útil restante, soma dos dígitos ou por unidades apontadas no mês (exaustão de jazida, uso de máquina). Periodicidade trimestral/anual lança no último mês do período. Depois do primeiro cálculo, vida útil e residual só mudam por ajuste (revisão prospectiva).</p>
      {erro && !form && !uso && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Bem</th><th>Natureza</th><th>Método</th><th>Início</th><th className="num">Vida útil</th><th>Periodicidade</th><th className="num">Base depreciável</th><th className="num">Acumulada</th><th>Livro</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(p => <tr key={p.id} className={`clicavel${sel?.id === p.id ? ' selecionada' : ''}`} onClick={() => abrir(p.id)}><td>{p.bem}</td><td>{rot(p.natureza)}</td><td>{rot(p.metodo)}</td><td>{dataBR(p.data_inicio)}</td><td className="num">{p.vida_util_meses} m</td><td>{rot(p.periodicidade)}</td><td className="num">{brl(p.base_depreciavel)}</td><td className="num">{brl(p.depreciacao_acumulada)}</td><td>{p.livro_contabil}</td><td><Situacao s={p.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum plano.</div>}</div>
      {sel && <>
        <h2>Plano de {sel.bem}</h2>
        <div className="botoes">
          {sel.status === 'ATIVO' && pode('PAT_PLANOS', 'alterar') && <button onClick={() => setForm({ ...sel, unidades_totais: sel.unidades_totais ?? '', conta_despesa_id: sel.conta_despesa_id ?? '', conta_acumulada_id: sel.conta_acumulada_id ?? '', observacao: sel.observacao ?? '' })}>Alterar</button>}
          {sel.status === 'ATIVO' && sel.metodo === 'UNIDADES' && pode('PAT_PLANOS', 'apontar') && <button onClick={() => setUso({ ano: Number(hoje().slice(0, 4)), mes: Number(hoje().slice(5, 7)), unidades: '' })}>Apontar unidades</button>}
          {sel.status === 'ATIVO' && pode('PAT_PLANOS', 'encerrar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do encerramento:'); if (m) tentar(() => api(`/patrimonio/planos/${sel.id}/encerrar`, { body: { motivo: m } }), setErro, r => { setSel(r); carregar() }) }}>Encerrar</button>}
        </div>
        <p className="muted">Contas: despesa {sel.conta_despesa ?? '(do grupo)'} · acumulada {sel.conta_acumulada ?? '(do grupo)'} · valor bruto {brl(sel.valor_bruto)} · residual {brl(sel.valor_residual)}{sel.unidades_totais && ` · ${num(sel.unidades_totais, 0)} unidades estimadas`}</p>
        {sel.apontamentos.length > 0 && <div className="tabela" style={{ maxWidth: 420 }}><table><thead><tr><th>Competência</th><th className="num">Unidades</th></tr></thead>
          <tbody>{sel.apontamentos.map((a: any) => <tr key={a.id}><td>{MESES[a.mes - 1]}/{a.ano}</td><td className="num">{num(a.unidades, 2)}</td></tr>)}</tbody></table></div>}
        <div className="tabela"><table><thead><tr><th>Competência</th><th className="num">Valor</th><th className="num">Acumulado</th><th>Situação</th><th>Lançamento contábil</th></tr></thead>
          <tbody>{sel.parcelas.map((p: any) => <tr key={p.competencia}><td>{p.competencia}</td><td className="num">{brl(p.valor)}</td><td className="num">{brl(p.acumulado)}</td><td>{rot(p.situacao)}</td><td>{p.lancamento_contabil}</td></tr>)}</tbody></table>
          {sel.parcelas.length === 0 && <div className="vazio">Sem parcelas (método por unidades depende dos apontamentos).</div>}</div>
      </>}
      {uso && <Modal estreito titulo="Apontamento de unidades" onFechar={() => setUso(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label>Mês<select value={uso.mes} onChange={e => setUso({ ...uso, mes: Number(e.target.value) })}>{MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
          <label>Ano<input type="number" value={uso.ano} onChange={e => setUso({ ...uso, ano: Number(e.target.value) })} /></label>
          <label className="span2">Unidades *<input type="number" step="any" value={uso.unidades} onChange={e => setUso({ ...uso, unidades: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setUso(null)}>Cancelar</button><button className="primario" onClick={() => tentar(() => api(`/patrimonio/planos/${sel.id}/apontamentos`, { body: { ...uso, unidades: Number(uso.unidades) } }), setErro, r => { setUso(null); setSel(r) })}>Apontar</button></div>
      </Modal>}
      {form && <Modal titulo={form.id ? 'Alterar plano' : 'Novo plano'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Ativo *<Sel itens={apoio.bens} value={form.bem_id} rotulo={apoio.rotBem} onChange={v => setForm({ ...form, bem_id: v })} /></label>
          <label>Natureza<Opcoes valor={form.natureza} onChange={v => setForm({ ...form, natureza: v })} opcoes={['DEPRECIACAO', 'AMORTIZACAO', 'EXAUSTAO']} /></label>
          <label>Método<Opcoes valor={form.metodo} onChange={v => setForm({ ...form, metodo: v })} opcoes={['LINEAR', 'SOMA_DIGITOS', 'UNIDADES']} /></label>
          <label>Data início *<input type="date" value={form.data_inicio} onChange={e => setForm({ ...form, data_inicio: e.target.value })} /></label>
          <label>Vida útil (meses) *<input type="number" min={1} value={form.vida_util_meses} onChange={e => setForm({ ...form, vida_util_meses: e.target.value })} /></label>
          <label>Periodicidade<Opcoes valor={form.periodicidade} onChange={v => setForm({ ...form, periodicidade: v })} opcoes={['MENSAL', 'TRIMESTRAL', 'ANUAL']} /></label>
          <label>Valor residual<input type="number" step="0.01" value={form.valor_residual} onChange={e => setForm({ ...form, valor_residual: e.target.value })} /></label>
          {form.metodo === 'UNIDADES' && <label>Unidades totais *<input type="number" step="any" value={form.unidades_totais} onChange={e => setForm({ ...form, unidades_totais: e.target.value })} /></label>}
          <label>Livro contábil<Opcoes valor={form.livro_contabil} onChange={v => setForm({ ...form, livro_contabil: v })} opcoes={['SOCIETARIO', 'FISCAL', 'GERENCIAL']} /></label>
          <label className="span2">Conta despesa<Sel itens={cad.contas} value={form.conta_despesa_id} rotulo={cad.rotConta} vazio="(do grupo)" onChange={v => setForm({ ...form, conta_despesa_id: v })} /></label>
          <label className="span2">Conta acumulada<Sel itens={cad.contas} value={form.conta_acumulada_id} rotulo={cad.rotConta} vazio="(do grupo)" onChange={v => setForm({ ...form, conta_acumulada_id: v })} /></label>
          <label className="span4">Observação<input value={form.observacao} onChange={e => setForm({ ...form, observacao: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0224 Cálculo e contabilização da depreciação ---------------------------------------------------------

export function Depreciacao() {
  const [calculos, setCalculos] = useState<any[]>([])
  const [comp, setComp] = useState({ ano: Number(hoje().slice(0, 4)), mes: Number(hoje().slice(5, 7)) })
  const [mapa, setMapa] = useState<any[]>([])
  const [erro, setErro] = useState('')
  const carregar = () => { api('/patrimonio/calculos').then(setCalculos); api(`/patrimonio/relatorios/depreciacao?ano=${comp.ano}`).then(setMapa).catch(() => setMapa([])) }
  useEffect(() => { carregar() }, [comp.ano])
  const calcular = async () => {
    setErro('')
    try { await api('/patrimonio/calculos', { body: comp }); carregar() } catch (e: any) { setErro(e.message) }
  }
  const estornar = async () => {
    if (!(await confirmar('Estornar o último cálculo de depreciação?'))) return
    try { await api('/patrimonio/calculos/estornar-ultimo', { method: 'POST' }); carregar() } catch (e: any) { setErro(e.message) }
  }
  return (
    <>
      <div className="topo"><h1>Cálculo de depreciação</h1></div>
      <p className="muted">Calculado em sequência mês a mês: pelo plano do bem (depreciação, amortização ou exaustão) ou, sem plano, linear pela taxa do grupo com pro rata no primeiro mês. Lança despesa × acumulada por conta e centro de custo.</p>
      {erro && <div className="erro">{erro}</div>}
      <div className="filtros">
        <label>Mês<select value={comp.mes} onChange={e => setComp({ ...comp, mes: Number(e.target.value) })}>
          {MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
        <label>Ano<input type="number" style={{ width: 90 }} value={comp.ano} onChange={e => setComp({ ...comp, ano: Number(e.target.value) })} /></label>
        <button className="primario" onClick={calcular}>Calcular</button>
        {calculos.length > 0 && <button className="perigo" onClick={estornar}>Estornar último</button>}
      </div>
      <div className="tabela" style={{ maxWidth: 520 }}><table>
        <thead><tr><th>Competência</th><th className="num">Depreciação</th></tr></thead>
        <tbody>{calculos.map(c => <tr key={c.id}><td>{MESES[c.mes - 1]}/{c.ano}</td><td className="num">{brl(c.valor_total)}</td></tr>)}</tbody>
      </table>{calculos.length === 0 && <div className="vazio">Nenhum cálculo.</div>}</div>
      {mapa.length > 0 && <><h2>Bens calculados em {comp.ano}</h2><div className="tabela"><table><thead><tr><th>Bem</th>{MESES.map(m => <th key={m} className="num">{m}</th>)}<th className="num">Total</th></tr></thead>
        <tbody>{mapa.map(l => <tr key={l.bem}><td>{l.bem}</td>{l.meses.map((v: number, i: number) => <td key={i} className="num">{v ? num(v, 2) : ''}</td>)}<td className="num">{brl(l.total)}</td></tr>)}</tbody></table></div></>}
    </>
  )
}

// ---- ERP-0225 Transferência patrimonial ---------------------------------------------------------------------

export function TransferenciasPatrimonio() {
  const { pode, me } = useAuth()
  const apoio = useApoio()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/transferencias${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/patrimonio/transferencias/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/patrimonio/transferencias/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar(); apoio.carregarBens() })
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/transferencias/${form.id}` : '/patrimonio/transferencias', { method: form.id ? 'PUT' : 'POST', body: {
    bens: form.bens.map(Number), data_efetiva: form.data_efetiva, filial_destino_id: n(form.filial_destino_id), local_destino: form.local_destino || null, responsavel_destino: form.responsavel_destino || null,
    centro_custo_destino_id: n(form.centro_custo_destino_id), termo_transferencia: form.termo_transferencia || null, motivo: form.motivo } }), setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Transferência patrimonial</h1>{pode('PAT_TRANSFERENCIAS', 'incluir') && <button className="primario" onClick={() => setForm({ bens: [], data_efetiva: hoje(), filial_destino_id: '', local_destino: '', responsavel_destino: '', centro_custo_destino_id: '', termo_transferencia: '', motivo: '' })}>Nova transferência</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RASCUNHO', 'ENVIADA', 'EFETIVADA', 'RECUSADA', 'CANCELADA']} /></div>
      <p className="muted">Muda filial, local, centro de custo e/ou responsável. O envio registra o aceite da origem; a efetivação, o aceite do destino (outro usuário), com assinatura SHA-256 do termo.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Data efetiva</th><th className="num">Bens</th><th>Origem</th><th>Destino</th><th>Motivo</th><th>Solicitante</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(t => <tr key={t.id} className={`clicavel${sel?.id === t.id ? ' selecionada' : ''}`} onClick={() => abrir(t.id)}><td>{t.numero}</td><td>{dataBR(t.data_efetiva)}</td><td className="num">{t.itens.length}</td><td>{[t.local_origem, t.responsavel_origem].filter(Boolean).join(', ')}</td><td>{t.destino}</td><td>{t.motivo}</td><td>{t.solicitante}</td><td><Situacao s={t.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma transferência.</div>}</div>
      {sel && <>
        <h2>Transferência {sel.numero} → {sel.destino}{sel.motivo_recusa && ` · ${sel.motivo_recusa}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PAT_TRANSFERENCIAS', 'alterar') && <button onClick={() => setForm({ ...sel, bens: sel.itens.map((i: any) => String(i.bem_id)), filial_destino_id: sel.filial_destino_id ?? '', local_destino: sel.local_destino ?? '', responsavel_destino: sel.responsavel_destino ?? '', centro_custo_destino_id: sel.centro_custo_destino_id ?? '', termo_transferencia: sel.termo_transferencia ?? '' })}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PAT_TRANSFERENCIAS', 'enviar') && <button className="primario" onClick={() => acao('enviar')}>Enviar (aceite da origem)</button>}
          {sel.status === 'ENVIADA' && pode('PAT_TRANSFERENCIAS', 'aceitar') && <button className="primario" onClick={() => acao('aceitar')}>Aceitar e efetivar</button>}
          {sel.status === 'ENVIADA' && pode('PAT_TRANSFERENCIAS', 'recusar') && <button onClick={async () => { const m = await pedirMotivo('Motivo da recusa:'); if (m) acao('recusar', { motivo: m }) }}>Recusar</button>}
          {['RASCUNHO', 'ENVIADA'].includes(sel.status) && pode('PAT_TRANSFERENCIAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        {sel.termo_transferencia && <p className="muted">Termo: {sel.termo_transferencia}</p>}
        <div className="tabela"><table><thead><tr><th>Bem</th><th>Local anterior</th><th>Centro de custo anterior</th><th>Responsável anterior</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id}><td>{i.bem}</td><td>{i.localizacao_anterior}</td><td>{i.centro_custo_anterior}</td><td>{i.responsavel_anterior}</td></tr>)}</tbody></table></div>
        {sel.aceites.length > 0 && <><h2>Aceites</h2><div className="tabela"><table><thead><tr><th>Papel</th><th>Decisão</th><th>Origem</th><th>Destino</th><th>Quem</th><th>Data</th><th>Assinatura</th></tr></thead>
          <tbody>{sel.aceites.map((a: any) => <tr key={a.id}><td>{a.papel}</td><td><Situacao s={a.decisao === 'ACEITE' ? 'ACEITA' : 'RECUSADA'} /></td><td>{a.origem}</td><td>{a.destino}</td><td>{a.nome}</td><td>{dataBR(a.data)} {String(a.data).slice(11, 16)}</td><td><code>{a.assinatura.slice(0, 16)}…</code></td></tr>)}</tbody></table></div></>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal titulo={form.id ? `Transferência ${form.numero}` : 'Nova transferência'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Bens * (Ctrl para vários)<select multiple size={6} value={form.bens} onChange={e => setForm({ ...form, bens: Array.from(e.target.selectedOptions).map(o => o.value) })}>{apoio.bens.map(b => <option key={b.id} value={String(b.id)}>{apoio.rotBem(b)} · {b.localizacao ?? 'sem local'} · {b.responsavel ?? 'sem responsável'}</option>)}</select></label>
          <label>Data efetiva *<input type="date" value={form.data_efetiva} onChange={e => setForm({ ...form, data_efetiva: e.target.value })} /></label>
          <label>Filial destino<Sel itens={me.filiais} value={form.filial_destino_id} rotulo={f => `${f.codigo} - ${f.nome}`} vazio="(mesma)" onChange={v => setForm({ ...form, filial_destino_id: v })} /></label>
          <label>Local destino<input value={form.local_destino} onChange={e => setForm({ ...form, local_destino: e.target.value })} /></label>
          <label>Responsável destino<input value={form.responsavel_destino} onChange={e => setForm({ ...form, responsavel_destino: e.target.value })} /></label>
          <label className="span2">Centro de custo destino<Sel itens={apoio.centros} value={form.centro_custo_destino_id} rotulo={apoio.rotCc} vazio="(mesmo)" onChange={v => setForm({ ...form, centro_custo_destino_id: v })} /></label>
          <label className="span2">Motivo *<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
          <label className="span4">Termo de transferência<textarea rows={3} value={form.termo_transferencia} onChange={e => setForm({ ...form, termo_transferencia: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0226 Inventário patrimonial ------------------------------------------------------------------------

export function InventariosPatrimonio() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/inventarios${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [coletas, setColetas] = useState<any[] | null>(null)
  const abrir = (id: number) => api(`/patrimonio/inventarios/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any, depois?: () => void) => tentar(() => api(`/patrimonio/inventarios/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/inventarios/${form.id}` : '/patrimonio/inventarios', { method: form.id ? 'PUT' : 'POST', body: {
    campanha: form.campanha, data_corte: form.data_corte, metodo_coleta: form.metodo_coleta, equipe_conferente: form.equipe_conferente, localizacao_filtro: form.localizacao_filtro || null, centro_custo_id: n(form.centro_custo_id) } }),
    setErro, r => { setForm(null); setSel(r); carregar() })
  const novaColeta = { tombo: '', local_fisico: '', avariado: false, responsavel: '', evidencia: '', observacao: '' }
  return (
    <>
      <div className="topo"><h1>Inventário patrimonial</h1>{pode('PAT_INVENTARIO', 'incluir') && <button className="primario" onClick={() => setForm({ campanha: '', data_corte: hoje(), metodo_coleta: 'PLAQUETA', equipe_conferente: '', localizacao_filtro: '', centro_custo_id: '' })}>Nova campanha</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['ABERTO', 'EM_CONTAGEM', 'CONCLUIDO', 'CANCELADO']} /></div>
      <p className="muted">O início da contagem lista os bens ativos do escopo (local e centro de custo). Cada coleta confere tombo e local físico: localizado, local divergente, não cadastrado ou avariado (exige evidência). Na conclusão, os pendentes viram não localizados e as localizações divergentes podem ser aplicadas ao cadastro.</p>
      {erro && !form && !coletas && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Campanha</th><th>Data de corte</th><th>Método</th><th>Equipe</th><th>Escopo</th><th className="num">Esperados</th><th className="num">Localizados</th><th className="num">Divergências</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(i => <tr key={i.id} className={`clicavel${sel?.id === i.id ? ' selecionada' : ''}`} onClick={() => abrir(i.id)}><td>{i.numero}</td><td>{i.campanha}</td><td>{dataBR(i.data_corte)}</td><td>{rot(i.metodo_coleta)}</td><td>{i.equipe_conferente}</td><td>{[i.localizacao_filtro, i.centro_custo].filter(Boolean).join(' · ') || 'filial toda'}</td><td className="num">{i.bens_esperados}</td><td className="num">{i.bens_localizados}</td><td className="num">{i.divergencias}</td><td><Situacao s={i.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum inventário.</div>}</div>
      {sel && <>
        <h2>Inventário {sel.numero} · {sel.campanha}{sel.aplicou_localizacao && ' · localizações aplicadas'}</h2>
        <div className="botoes">
          {sel.status === 'ABERTO' && pode('PAT_INVENTARIO', 'alterar') && <button onClick={() => setForm({ ...sel, localizacao_filtro: sel.localizacao_filtro ?? '', centro_custo_id: sel.centro_custo_id ?? '' })}>Alterar</button>}
          {sel.status === 'ABERTO' && pode('PAT_INVENTARIO', 'contar') && <button className="primario" onClick={() => acao('iniciar')}>Iniciar contagem</button>}
          {sel.status === 'EM_CONTAGEM' && pode('PAT_INVENTARIO', 'contar') && <button className="primario" onClick={() => setColetas([{ ...novaColeta }])}>Registrar coletas</button>}
          {sel.status === 'EM_CONTAGEM' && pode('PAT_INVENTARIO', 'concluir') && <><button onClick={() => acao('concluir', { aplicar_localizacao: false })}>Concluir</button><button onClick={() => acao('concluir', { aplicar_localizacao: true })}>Concluir e aplicar localizações</button></>}
          {['ABERTO', 'EM_CONTAGEM'].includes(sel.status) && pode('PAT_INVENTARIO', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        {Object.keys(sel.por_situacao).length > 0 && <div className="cards">{Object.entries(sel.por_situacao).map(([k, v]) => kpi(rot(k), String(v), !['LOCALIZADO', 'PENDENTE'].includes(k)))}</div>}
        <div className="tabela"><table><thead><tr><th>Tombo</th><th>Descrição</th><th>Local esperado</th><th>Local físico</th><th>Responsável</th><th>Situação</th><th>Evidência</th><th>Observação</th></tr></thead>
          <tbody>{sel.itens.map((i: any) => <tr key={i.id} className={['LOCAL_DIVERGENTE', 'NAO_LOCALIZADO', 'NAO_CADASTRADO', 'AVARIADO'].includes(i.situacao) ? 'alerta' : ''}><td>{i.tombo}</td><td>{i.descricao}</td><td>{i.local_esperado}</td><td>{i.local_fisico}</td><td>{i.responsavel}</td><td><Situacao s={i.situacao} /></td><td>{i.evidencia}</td><td>{i.observacao}</td></tr>)}</tbody></table>
          {sel.itens.length === 0 && <div className="vazio">Inicie a contagem para listar os bens esperados.</div>}</div>
        <Eventos eventos={sel.eventos} />
      </>}
      {coletas && <Modal largo titulo={`Coletas do inventário ${sel.numero}`} onFechar={() => setColetas(null)}>
        {erro && <div className="erro">{erro}</div>}
        <Grade cad={cad} linhas={coletas} setLinhas={setColetas} nova={{ ...novaColeta }}
          colunas={[{ campo: 'tombo', rotulo: 'Tombo' }, { campo: 'local_fisico', rotulo: 'Local físico' }, { campo: 'responsavel', rotulo: 'Responsável' }, { campo: 'avariado', rotulo: 'Avariado', tipo: 'check' }, { campo: 'evidencia', rotulo: 'Evidência (foto/laudo)' }, { campo: 'observacao', rotulo: 'Observação' }]} />
        <div className="botoes"><button onClick={() => setColetas(null)}>Cancelar</button><button className="primario" onClick={() => acao('coletas', { coletas: coletas.filter(c => c.tombo.trim()).map(c => ({ ...c, responsavel: c.responsavel || null, evidencia: c.evidencia || null, observacao: c.observacao || null })) }, () => setColetas(null))}>Registrar</button></div>
      </Modal>}
      {form && <Modal titulo={form.id ? `Inventário ${form.numero}` : 'Nova campanha de inventário'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Campanha *<input value={form.campanha} onChange={e => setForm({ ...form, campanha: e.target.value })} /></label>
          <label>Data de corte *<input type="date" value={form.data_corte} onChange={e => setForm({ ...form, data_corte: e.target.value })} /></label>
          <label>Método de coleta<Opcoes valor={form.metodo_coleta} onChange={v => setForm({ ...form, metodo_coleta: v })} opcoes={['PLAQUETA', 'CODIGO_BARRAS', 'QRCODE', 'RFID', 'MANUAL']} /></label>
          <label className="span2">Equipe conferente *<input value={form.equipe_conferente} onChange={e => setForm({ ...form, equipe_conferente: e.target.value })} /></label>
          <label>Localização (contém)<input value={form.localizacao_filtro} onChange={e => setForm({ ...form, localizacao_filtro: e.target.value })} /></label>
          <label>Centro de custo<Sel itens={apoio.centros} value={form.centro_custo_id} rotulo={apoio.rotCc} vazio="(todos)" onChange={v => setForm({ ...form, centro_custo_id: v })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0227 Ajustes e reavaliações --------------------------------------------------------------------------

const TIPOS_AJUSTE = ['BENFEITORIA', 'REAVALIACAO', 'IMPAIRMENT', 'REVERSAO_IMPAIRMENT', 'REVISAO_VIDA_UTIL', 'REVISAO_RESIDUAL']
const comValor = (t: string) => ['BENFEITORIA', 'REAVALIACAO', 'IMPAIRMENT', 'REVERSAO_IMPAIRMENT'].includes(t)

export function AjustesPatrimonio() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ status: '', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/ajustes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/patrimonio/ajustes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/patrimonio/ajustes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar(); apoio.carregarBens() })
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/ajustes/${form.id}` : '/patrimonio/ajustes', { method: form.id ? 'PUT' : 'POST', body: {
    bem_id: n(form.bem_id), tipo_alteracao: form.tipo_alteracao, data_vigencia: form.data_vigencia, laudo: form.laudo || null, justificativa: form.justificativa,
    valor_proposto: comValor(form.tipo_alteracao) ? n(form.valor_proposto) : null, nova_vida_util_meses: ['REVISAO_VIDA_UTIL', 'BENFEITORIA', 'REAVALIACAO'].includes(form.tipo_alteracao) ? n(form.nova_vida_util_meses) : null,
    novo_valor_residual: ['REVISAO_RESIDUAL', 'REAVALIACAO'].includes(form.tipo_alteracao) ? n(form.novo_valor_residual) : null, conta_contrapartida_id: n(form.conta_contrapartida_id) } }),
    setErro, r => { setForm(null); setSel(r); carregar() })
  const bem = apoio.bens.find(b => String(b.id) === String(form?.bem_id))
  return (
    <>
      <div className="topo"><h1>Ajustes e reavaliações</h1>{pode('PAT_AJUSTES', 'incluir') && <button className="primario" onClick={() => setForm({ bem_id: '', tipo_alteracao: 'REAVALIACAO', data_vigencia: hoje(), laudo: '', justificativa: '', valor_proposto: '', nova_vida_util_meses: '', novo_valor_residual: '', conta_contrapartida_id: '' })}>Novo ajuste</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['RASCUNHO', 'EM_APROVACAO', 'APROVADO', 'REJEITADO', 'CANCELADO']} />
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={TIPOS_AJUSTE} vazio="Todos" /></div>
      <p className="muted">O valor proposto é o novo valor contábil líquido. Benfeitoria e reavaliação positiva aumentam o ativo (contrapartida da aquisição / reserva de reavaliação); redução ao valor recuperável lança perda e a reversão não passa das perdas registradas. Reavaliação e redução exigem laudo. Revisões de vida útil e residual valem do mês seguinte ao último cálculo. A aprovação é da controladoria (outro usuário).</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Bem</th><th>Tipo</th><th>Vigência</th><th className="num">Valor anterior</th><th className="num">Proposto</th><th className="num">Delta</th><th>Origem</th><th>Solicitante</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(a => <tr key={a.id} className={`clicavel${sel?.id === a.id ? ' selecionada' : ''}`} onClick={() => abrir(a.id)}><td>{a.numero}</td><td>{a.bem}</td><td>{rot(a.tipo_alteracao)}</td><td>{dataBR(a.data_vigencia)}</td><td className="num">{brl(a.valor_anterior)}</td><td className="num">{brl(a.valor_proposto)}</td><td className="num">{brl(a.delta)}</td><td>{a.origem === 'MANUTENCAO' ? 'manutenção' : 'manual'}</td><td>{a.solicitante}</td><td><Situacao s={a.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhum ajuste.</div>}</div>
      {sel && <>
        <h2>Ajuste {sel.numero} · {rot(sel.tipo_alteracao)} · {sel.bem}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PAT_AJUSTES', 'alterar') && <button onClick={() => setForm({ ...sel, laudo: sel.laudo ?? '', valor_proposto: sel.valor_proposto ?? '', nova_vida_util_meses: sel.nova_vida_util_meses ?? '', novo_valor_residual: sel.novo_valor_residual ?? '', conta_contrapartida_id: sel.conta_contrapartida_id ?? '' })}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PAT_AJUSTES', 'enviar') && <button className="primario" onClick={() => acao('enviar')}>Enviar à controladoria</button>}
          {sel.status === 'EM_APROVACAO' && pode('PAT_AJUSTES', 'aprovar') && <button className="primario" onClick={() => acao('aprovar')}>Aprovar</button>}
          {sel.status === 'EM_APROVACAO' && pode('PAT_AJUSTES', 'rejeitar') && <button onClick={async () => { const m = await pedirMotivo('Motivo da rejeição:'); if (m) acao('rejeitar', { motivo: m }) }}>Rejeitar</button>}
          {['RASCUNHO', 'EM_APROVACAO'].includes(sel.status) && pode('PAT_AJUSTES', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">Justificativa: {sel.justificativa}{sel.laudo && ` · laudo ${sel.laudo}`}{sel.nova_vida_util_meses && ` · nova vida útil ${sel.nova_vida_util_meses} meses`}{sel.novo_valor_residual !== null && ` · novo residual ${brl(sel.novo_valor_residual)}`}{sel.aprovador && ` · aprovado por ${sel.aprovador}`}</p>
        <h2>Histórico de valor do bem</h2>
        <div className="tabela"><table><thead><tr><th>Data</th><th>Tipo</th><th className="num">Delta</th><th>Conta</th><th>Documento</th></tr></thead>
          <tbody>{sel.historicos_valor.map((h: any) => <tr key={h.id}><td>{dataBR(h.data)}</td><td>{rot(h.tipo)}</td><td className="num">{brl(h.delta)}</td><td>{h.conta}</td><td>{h.documento}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal titulo={form.id ? `Ajuste ${form.numero}` : 'Novo ajuste'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Ativo *<Sel itens={apoio.bens} value={form.bem_id} rotulo={apoio.rotBem} onChange={v => setForm({ ...form, bem_id: v })} /></label>
          {bem && <p className="span4 muted">Valor bruto {brl(bem.valor_bruto)} · depreciação {brl(bem.depreciacao_acumulada)} · valor contábil {brl(bem.valor_contabil)} · residual {brl(bem.valor_residual)}</p>}
          <label className="span2">Tipo de alteração<Opcoes valor={form.tipo_alteracao} onChange={v => setForm({ ...form, tipo_alteracao: v })} opcoes={TIPOS_AJUSTE} /></label>
          <label>Data de vigência *<input type="date" value={form.data_vigencia} onChange={e => setForm({ ...form, data_vigencia: e.target.value })} /></label>
          {comValor(form.tipo_alteracao) && <label>Valor proposto *<input type="number" step="0.01" value={form.valor_proposto} onChange={e => setForm({ ...form, valor_proposto: e.target.value })} /></label>}
          {['REVISAO_VIDA_UTIL', 'BENFEITORIA', 'REAVALIACAO'].includes(form.tipo_alteracao) && <label>Nova vida útil (meses)<input type="number" value={form.nova_vida_util_meses} onChange={e => setForm({ ...form, nova_vida_util_meses: e.target.value })} /></label>}
          {['REVISAO_RESIDUAL', 'REAVALIACAO'].includes(form.tipo_alteracao) && <label>Novo valor residual<input type="number" step="0.01" value={form.novo_valor_residual} onChange={e => setForm({ ...form, novo_valor_residual: e.target.value })} /></label>}
          <label className="span2">Laudo<input value={form.laudo} onChange={e => setForm({ ...form, laudo: e.target.value })} /></label>
          {comValor(form.tipo_alteracao) && <label className="span2">Contrapartida<Sel itens={cad.contas} value={form.conta_contrapartida_id} rotulo={cad.rotConta} vazio="(dos parâmetros)" onChange={v => setForm({ ...form, conta_contrapartida_id: v })} /></label>}
          <label className="span4">Justificativa *<textarea rows={3} value={form.justificativa} onChange={e => setForm({ ...form, justificativa: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0228 Baixa e alienação ----------------------------------------------------------------------------------

export function BaixasPatrimonio() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [status, setStatus] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/baixas${status ? `?status=${status}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/patrimonio/baixas/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/patrimonio/baixas/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar(); apoio.carregarBens() })
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/baixas/${form.id}` : '/patrimonio/baixas', { method: form.id ? 'PUT' : 'POST', body: {
    bem_id: n(form.bem_id), tipo_baixa: form.tipo_baixa, data_baixa: form.data_baixa, comprador_id: ['VENDA', 'DOACAO', 'SINISTRO'].includes(form.tipo_baixa) ? n(form.comprador_id) : null,
    preco_venda: ['VENDA', 'SINISTRO'].includes(form.tipo_baixa) ? Number(form.preco_venda || 0) : 0, documento_fiscal: ['VENDA', 'SINISTRO'].includes(form.tipo_baixa) ? form.documento_fiscal || null : null,
    movimento_id: n(form.movimento_id), gerar_titulo: ['VENDA', 'SINISTRO'].includes(form.tipo_baixa) && form.gerar_titulo, vencimento: form.vencimento || null, motivo: form.motivo } }), setErro, r => { setForm(null); setSel(r); carregar() })
  const bem = apoio.bens.find(b => String(b.id) === String(form?.bem_id))
  return (
    <>
      <div className="topo"><h1>Baixa e alienação de ativo</h1>{pode('PAT_BAIXAS', 'incluir') && <button className="primario" onClick={() => setForm({ bem_id: '', tipo_baixa: 'VENDA', data_baixa: hoje(), comprador_id: '', preco_venda: '', documento_fiscal: '', movimento_id: '', gerar_titulo: true, vencimento: hoje(30), motivo: '' })}>Nova baixa</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={status} onChange={setStatus} opcoes={['RASCUNHO', 'EM_APROVACAO', 'BAIXADA', 'CANCELADA', 'ESTORNADA']} /></div>
      <p className="muted">A baixa tira o custo e a depreciação acumulada; o valor contábil líquido vai a custo de baixa. Venda exige comprador, documento fiscal e a nota de venda ou o título a receber (receita de alienação); sinistro pode ter indenização. Aprovação por outro usuário; o estorno devolve o bem e cancela o título.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Bem</th><th>Tipo</th><th>Data</th><th>Comprador</th><th className="num">Valor contábil</th><th className="num">Preço</th><th className="num">Resultado</th><th>Documento</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(b => <tr key={b.id} className={`clicavel${sel?.id === b.id ? ' selecionada' : ''}`} onClick={() => abrir(b.id)}><td>{b.numero}</td><td>{b.bem}</td><td>{rot(b.tipo_baixa)}</td><td>{dataBR(b.data_baixa)}</td><td>{b.comprador}</td><td className="num">{brl(b.valor_contabil_liquido)}</td><td className="num">{brl(b.preco_venda)}</td><td className={`num ${b.resultado < 0 ? 'debito' : 'credito'}`}>{brl(b.resultado)}</td><td>{b.documento_fiscal}</td><td><Situacao s={b.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma baixa.</div>}</div>
      {sel && <>
        <h2>Baixa {sel.numero} · {rot(sel.tipo_baixa)} · {sel.bem}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PAT_BAIXAS', 'alterar') && <button onClick={() => setForm({ ...sel, comprador_id: sel.comprador_id ?? '', documento_fiscal: sel.documento_fiscal ?? '', movimento_id: sel.movimento_id ?? '', vencimento: sel.vencimento ?? '' })}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PAT_BAIXAS', 'enviar') && <button className="primario" onClick={() => acao('enviar')}>Enviar para aprovação</button>}
          {sel.status === 'EM_APROVACAO' && pode('PAT_BAIXAS', 'aprovar') && <button className="primario" onClick={() => acao('aprovar')}>Aprovar e baixar</button>}
          {sel.status === 'EM_APROVACAO' && pode('PAT_BAIXAS', 'rejeitar') && <button onClick={async () => { const m = await pedirMotivo('Motivo da rejeição:'); if (m) acao('rejeitar', { motivo: m }) }}>Rejeitar</button>}
          {['RASCUNHO', 'EM_APROVACAO'].includes(sel.status) && pode('PAT_BAIXAS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
          {sel.status === 'BAIXADA' && pode('PAT_BAIXAS', 'estornar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do estorno:'); if (m) acao('estornar', { motivo: m }) }}>Estornar</button>}
        </div>
        <div className="cards">{kpi('Valor contábil líquido', brl(sel.valor_contabil_liquido))}{kpi('Depreciação acumulada', brl(sel.depreciacao_acumulada))}{kpi('Preço / indenização', brl(sel.preco_venda))}{kpi('Resultado', brl(sel.resultado), sel.resultado < 0)}</div>
        <p className="muted">{sel.tratamento_contabil} · motivo: {sel.motivo}{sel.aprovador && ` · aprovado por ${sel.aprovador}`}{sel.titulo_id && ` · título a receber #${sel.titulo_id}`}</p>
        {sel.contabilizacoes.length > 0 && <div className="tabela"><table><thead><tr><th>Lote</th><th>Data</th><th>Conta</th><th className="num">Débito</th><th className="num">Crédito</th><th>Histórico</th></tr></thead>
          <tbody>{sel.contabilizacoes.map((c: any, i: number) => <tr key={i}><td>{c.lote}</td><td>{dataBR(c.data)}</td><td>{c.conta}</td><td className="num">{Number(c.debito) ? brl(c.debito) : ''}</td><td className="num">{Number(c.credito) ? brl(c.credito) : ''}</td><td>{c.historico}{c.estornado && ' (estornado)'}</td></tr>)}</tbody></table></div>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal titulo={form.id ? `Baixa ${form.numero}` : 'Nova baixa'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span4">Ativo *<Sel itens={apoio.bens} value={form.bem_id} rotulo={apoio.rotBem} onChange={v => setForm({ ...form, bem_id: v })} /></label>
          {bem && <p className="span4 muted">Valor contábil {brl(bem.valor_contabil)} (bruto {brl(bem.valor_bruto)} − depreciação {brl(bem.depreciacao_acumulada)})</p>}
          <label>Tipo de baixa<Opcoes valor={form.tipo_baixa} onChange={v => setForm({ ...form, tipo_baixa: v })} opcoes={['VENDA', 'DOACAO', 'SINISTRO', 'FURTO', 'PERDA', 'OBSOLESCENCIA', 'SUCATA']} /></label>
          <label>Data da baixa *<input type="date" value={form.data_baixa} onChange={e => setForm({ ...form, data_baixa: e.target.value })} /></label>
          {['VENDA', 'DOACAO', 'SINISTRO'].includes(form.tipo_baixa) && <label className="span2">{form.tipo_baixa === 'SINISTRO' ? 'Seguradora' : 'Comprador/donatário'}<Sel itens={cad.parceiros} value={form.comprador_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, comprador_id: v })} /></label>}
          {['VENDA', 'SINISTRO'].includes(form.tipo_baixa) && <><label>{form.tipo_baixa === 'VENDA' ? 'Preço de venda' : 'Indenização'}<input type="number" step="0.01" value={form.preco_venda} onChange={e => setForm({ ...form, preco_venda: e.target.value })} /></label>
            <label>Documento fiscal<input value={form.documento_fiscal} onChange={e => setForm({ ...form, documento_fiscal: e.target.value })} /></label>
            <label className="check"><input type="checkbox" checked={form.gerar_titulo} onChange={e => setForm({ ...form, gerar_titulo: e.target.checked })} /> Gerar título a receber</label>
            {form.gerar_titulo && <label>Vencimento<input type="date" value={form.vencimento} onChange={e => setForm({ ...form, vencimento: e.target.value })} /></label>}</>}
          <label className="span4">Motivo *<input value={form.motivo} onChange={e => setForm({ ...form, motivo: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0229 Manutenção do patrimônio ----------------------------------------------------------------------------

const novoServico = () => ({ tarefa: '', responsavel: '', prazo: '' })

export function ManutencoesPatrimonio() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [filtro, setFiltro] = useState({ status: '', tipo: '' })
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/manutencoes?${qs(filtro)}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const [execucao, setExecucao] = useState<any>(null)
  const [conclusao, setConclusao] = useState<any>(null)
  const abrir = (id: number) => api(`/patrimonio/manutencoes/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any, depois?: () => void) => tentar(() => api(`/patrimonio/manutencoes/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { depois?.(); setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/manutencoes/${form.id}` : '/patrimonio/manutencoes', { method: form.id ? 'PUT' : 'POST', body: {
    bem_id: n(form.bem_id), tipo: form.tipo, periodicidade: form.tipo === 'CORRETIVA' ? 'NENHUMA' : form.periodicidade, equipe: form.equipe, data_programada: form.data_programada, pecas_previstas: form.pecas_previstas || null,
    custo_estimado: Number(form.custo_estimado || 0), servicos: form.servicos.filter((s: any) => s.tarefa.trim()).map((s: any) => ({ tarefa: s.tarefa, responsavel: s.responsavel, prazo: s.prazo || null })) } }),
    setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Manutenção do patrimônio</h1>{pode('PAT_MANUTENCAO', 'incluir') && <button className="primario" onClick={() => setForm({ bem_id: '', tipo: 'PREVENTIVA', periodicidade: 'SEMESTRAL', equipe: '', data_programada: hoje(7), pecas_previstas: '', custo_estimado: 0, servicos: [novoServico()] })}>Programar manutenção</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={filtro.status} onChange={v => setFiltro({ ...filtro, status: v })} opcoes={['PROGRAMADA', 'EM_EXECUCAO', 'CONCLUIDA', 'CANCELADA']} />
        <Lista rotulo="Tipo" valor={filtro.tipo} onChange={v => setFiltro({ ...filtro, tipo: v })} opcoes={['PREVENTIVA', 'CORRETIVA']} vazio="Todos" /></div>
      <p className="muted">Na execução o bem fica em manutenção. A conclusão exige todos os serviços com resultado; a preventiva programa a próxima pela periodicidade. A parte do custo que é melhoria (aumenta vida útil ou capacidade) vira benfeitoria para aprovação da controladoria.</p>
      {erro && !form && !execucao && !conclusao && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Nº</th><th>Bem</th><th>Tipo</th><th>Periodicidade</th><th>Programada</th><th>Equipe</th><th className="num">Estimado</th><th className="num">Real</th><th>Próxima</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(m => <tr key={m.id} className={`clicavel${sel?.id === m.id ? ' selecionada' : ''}${m.atrasada ? ' alerta' : ''}`} onClick={() => abrir(m.id)}><td>{m.numero}</td><td>{m.bem}</td><td>{rot(m.tipo)}</td><td>{rot(m.periodicidade)}</td><td>{dataBR(m.data_programada)}{m.atrasada && ' (atrasada)'}</td><td>{m.equipe}</td><td className="num">{brl(m.custo_estimado)}</td><td className="num">{brl(m.custo_real)}</td><td>{dataBR(m.proxima_execucao)}</td><td><Situacao s={m.status} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma manutenção.</div>}</div>
      {sel && <>
        <h2>Manutenção {sel.numero} · {rot(sel.tipo)} · {sel.bem}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {sel.status === 'PROGRAMADA' && pode('PAT_MANUTENCAO', 'alterar') && <button onClick={() => setForm({ ...sel, pecas_previstas: sel.pecas_previstas ?? '', servicos: sel.servicos.map((s: any) => ({ tarefa: s.tarefa, responsavel: s.responsavel, prazo: s.prazo ?? '' })) })}>Alterar</button>}
          {sel.status === 'PROGRAMADA' && pode('PAT_MANUTENCAO', 'executar') && <button className="primario" onClick={() => acao('iniciar')}>Iniciar execução</button>}
          {sel.status === 'EM_EXECUCAO' && pode('PAT_MANUTENCAO', 'executar') && <><button onClick={() => setExecucao(Object.fromEntries(sel.servicos.map((s: any) => [s.id, { status: s.status, observacao: s.observacao ?? '' }])))}>Registrar serviços</button>
            <button className="primario" onClick={() => setConclusao({ data_conclusao: hoje(), custo_real: sel.custo_estimado, resultado: '', valor_capitalizar: 0 })}>Concluir</button></>}
          {['PROGRAMADA', 'EM_EXECUCAO'].includes(sel.status) && pode('PAT_MANUTENCAO', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">Equipe {sel.equipe}{sel.pecas_previstas && ` · peças: ${sel.pecas_previstas}`}{sel.resultado && ` · resultado: ${sel.resultado}`}{sel.concluida_em && ` · concluída em ${dataBR(sel.concluida_em)}`}{sel.ajuste && ` · benfeitoria ${brl(sel.valor_capitalizar)} no ajuste ${sel.ajuste.numero} (${rot(sel.ajuste.status).toLowerCase()})`}</p>
        <div className="tabela"><table><thead><tr><th>Tarefa</th><th>Responsável</th><th>Prazo</th><th>Situação</th><th>Observação</th></tr></thead>
          <tbody>{sel.servicos.map((s: any) => <tr key={s.id}><td>{s.tarefa}</td><td>{s.responsavel}</td><td>{dataBR(s.prazo)}</td><td><Situacao s={s.status} /></td><td>{s.observacao}</td></tr>)}</tbody></table></div>
        <Eventos eventos={sel.eventos} />
      </>}
      {execucao && <Modal titulo={`Serviços da manutenção ${sel.numero}`} onFechar={() => setExecucao(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="tabela"><table><thead><tr><th>Tarefa</th><th>Situação</th><th>Observação</th></tr></thead>
          <tbody>{sel.servicos.map((s: any) => <tr key={s.id}><td>{s.tarefa}</td><td><Opcoes valor={execucao[s.id].status} onChange={v => setExecucao({ ...execucao, [s.id]: { ...execucao[s.id], status: v } })} opcoes={['PENDENTE', 'CONCLUIDO', 'CANCELADO']} /></td>
            <td><input value={execucao[s.id].observacao} onChange={e => setExecucao({ ...execucao, [s.id]: { ...execucao[s.id], observacao: e.target.value } })} /></td></tr>)}</tbody></table></div>
        <div className="botoes"><button onClick={() => setExecucao(null)}>Cancelar</button><button className="primario" onClick={() => acao('servicos', { servicos: Object.entries(execucao).map(([id, v]: any) => ({ id: Number(id), status: v.status, observacao: v.observacao || null })) }, () => setExecucao(null))}>Registrar</button></div>
      </Modal>}
      {conclusao && <Modal estreito titulo={`Concluir manutenção ${sel.numero}`} onFechar={() => setConclusao(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Data de conclusão<input type="date" value={conclusao.data_conclusao} onChange={e => setConclusao({ ...conclusao, data_conclusao: e.target.value })} /></label>
          <label className="span2">Custo real<input type="number" step="0.01" value={conclusao.custo_real} onChange={e => setConclusao({ ...conclusao, custo_real: e.target.value })} /></label>
          <label className="span4">Parte capitalizável (melhoria)<input type="number" step="0.01" value={conclusao.valor_capitalizar} onChange={e => setConclusao({ ...conclusao, valor_capitalizar: e.target.value })} /></label>
          <label className="span4">Resultado *<textarea rows={3} value={conclusao.resultado} onChange={e => setConclusao({ ...conclusao, resultado: e.target.value })} /></label>
        </div>
        <div className="botoes"><button onClick={() => setConclusao(null)}>Cancelar</button><button className="primario" onClick={() => acao('concluir', { ...conclusao, custo_real: Number(conclusao.custo_real || 0), valor_capitalizar: Number(conclusao.valor_capitalizar || 0) }, () => setConclusao(null))}>Concluir</button></div>
      </Modal>}
      {form && <Modal largo titulo={form.id ? `Manutenção ${form.numero}` : 'Programar manutenção'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label className="span2">Ativo *<Sel itens={apoio.bens} value={form.bem_id} rotulo={apoio.rotBem} onChange={v => setForm({ ...form, bem_id: v })} /></label>
          <label>Tipo<Opcoes valor={form.tipo} onChange={v => setForm({ ...form, tipo: v, periodicidade: v === 'PREVENTIVA' && form.periodicidade === 'NENHUMA' ? 'SEMESTRAL' : form.periodicidade })} opcoes={['PREVENTIVA', 'CORRETIVA']} /></label>
          {form.tipo === 'PREVENTIVA' && <label>Periodicidade<Opcoes valor={form.periodicidade} onChange={v => setForm({ ...form, periodicidade: v })} opcoes={['MENSAL', 'BIMESTRAL', 'TRIMESTRAL', 'SEMESTRAL', 'ANUAL']} /></label>}
          <label className="span2">Equipe *<input value={form.equipe} onChange={e => setForm({ ...form, equipe: e.target.value })} /></label>
          <label>Data programada *<input type="date" value={form.data_programada} onChange={e => setForm({ ...form, data_programada: e.target.value })} /></label>
          <label>Custo estimado<input type="number" step="0.01" value={form.custo_estimado} onChange={e => setForm({ ...form, custo_estimado: e.target.value })} /></label>
          <label className="span4">Peças previstas<input value={form.pecas_previstas} onChange={e => setForm({ ...form, pecas_previstas: e.target.value })} /></label>
        </div>
        <h2>Serviços</h2>
        <Grade cad={cad} linhas={form.servicos} setLinhas={l => setForm({ ...form, servicos: l })} nova={novoServico()}
          colunas={[{ campo: 'tarefa', rotulo: 'Tarefa' }, { campo: 'responsavel', rotulo: 'Responsável' }, { campo: 'prazo', rotulo: 'Prazo', tipo: 'data' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0230 Seguros patrimoniais ------------------------------------------------------------------------------

const RISCOS = ['INCENDIO', 'ROUBO', 'DANOS_ELETRICOS', 'COLISAO', 'RESPONSABILIDADE_CIVIL', 'ALAGAMENTO', 'OUTROS']
const novaCobertura = () => ({ bem_id: '', valor_segurado: '', risco: 'INCENDIO', franquia: 0 })

export function SegurosPatrimonio() {
  const { pode } = useAuth()
  const cad = useCad()
  const apoio = useApoio()
  const [situacao, setSituacao] = useState('')
  const { lista, carregar, erro, setErro } = useLista(`/patrimonio/seguros${situacao ? `?situacao=${situacao}` : ''}`)
  const [sel, setSel] = useState<any>(null)
  const [form, setForm] = useState<any>(null)
  const abrir = (id: number) => api(`/patrimonio/seguros/${id}`).then(setSel).catch(e => setErro(e.message))
  const acao = (caminho: string, body?: any) => tentar(() => api(`/patrimonio/seguros/${sel.id}/${caminho}`, { body: body ?? {} }), setErro, r => { setSel(r); carregar() })
  const salvar = () => tentar(() => api(form.id ? `/patrimonio/seguros/${form.id}` : '/patrimonio/seguros', { method: form.id ? 'PUT' : 'POST', body: {
    apolice: form.apolice, seguradora: form.seguradora, seguradora_id: n(form.seguradora_id), inicio_vigencia: form.inicio_vigencia, fim_vigencia: form.fim_vigencia, franquia: Number(form.franquia || 0),
    premio_total: Number(form.premio_total), parcelas: Number(form.parcelas || 1), cobertura: form.cobertura, beneficiario: form.beneficiario || null, gerar_titulos: form.gerar_titulos, primeiro_vencimento: form.primeiro_vencimento || null,
    coberturas: form.coberturas.filter((c: any) => c.bem_id).map((c: any) => ({ bem_id: Number(c.bem_id), valor_segurado: Number(c.valor_segurado), risco: c.risco, franquia: Number(c.franquia || 0) })) } }),
    setErro, r => { setForm(null); setSel(r); carregar() })
  return (
    <>
      <div className="topo"><h1>Seguros patrimoniais</h1>{pode('PAT_SEGUROS', 'incluir') && <button className="primario" onClick={() => setForm({ apolice: '', seguradora: '', seguradora_id: '', inicio_vigencia: hoje(), fim_vigencia: hoje(365), franquia: 0, premio_total: '', parcelas: 1, cobertura: '', beneficiario: '', gerar_titulos: false, primeiro_vencimento: hoje(30), coberturas: [novaCobertura()] })}>Nova apólice</button>}</div>
      <div className="filtros"><Lista rotulo="Situação" valor={situacao} onChange={setSituacao} opcoes={['RASCUNHO', 'VIGENTE', 'VENCIDA', 'RENOVADA', 'CANCELADA']} /></div>
      <p className="muted">Coberturas por bem e risco; um bem não pode ter o mesmo risco em duas apólices vigentes no mesmo período. Na ativação o prêmio vira títulos a pagar à seguradora (parcelas de 30 em 30 dias). A renovação copia as coberturas dos bens ainda ativos.</p>
      {erro && !form && <div className="erro">{erro}</div>}
      <div className="tabela"><table><thead><tr><th>Apólice</th><th>Seguradora</th><th>Início</th><th>Fim</th><th className="num">Bens</th><th className="num">Valor segurado</th><th className="num">Prêmio</th><th className="num">Franquia</th><th>Cobertura</th><th>Situação</th></tr></thead>
        <tbody>{lista.map(s => <tr key={s.id} className={`clicavel${sel?.id === s.id ? ' selecionada' : ''}`} onClick={() => abrir(s.id)}><td>{s.apolice}</td><td>{s.seguradora}</td><td>{dataBR(s.inicio_vigencia)}</td><td>{dataBR(s.fim_vigencia)}</td><td className="num">{s.coberturas.length}</td><td className="num">{brl(s.valor_segurado_total)}</td><td className="num">{brl(s.premio_total)}</td><td className="num">{brl(s.franquia)}</td><td>{s.cobertura}</td><td><Situacao s={s.situacao} /></td></tr>)}</tbody></table>
        {lista.length === 0 && <div className="vazio">Nenhuma apólice.</div>}</div>
      {sel && <>
        <h2>Apólice {sel.apolice} · {sel.seguradora}{sel.motivo && ` · ${sel.motivo}`}</h2>
        <div className="botoes">
          {sel.status === 'RASCUNHO' && pode('PAT_SEGUROS', 'alterar') && <button onClick={() => setForm({ ...sel, seguradora_id: sel.seguradora_id ?? '', beneficiario: sel.beneficiario ?? '', primeiro_vencimento: sel.primeiro_vencimento ?? '', coberturas: sel.coberturas.map((c: any) => ({ bem_id: String(c.bem_id), valor_segurado: c.valor_segurado, risco: c.risco, franquia: c.franquia })) })}>Alterar</button>}
          {sel.status === 'RASCUNHO' && pode('PAT_SEGUROS', 'ativar') && <button className="primario" onClick={() => acao('ativar')}>Ativar</button>}
          {sel.status === 'VIGENTE' && pode('PAT_SEGUROS', 'renovar') && <button onClick={async () => { const a = await pedirTexto('Número da nova apólice:'); if (a && a.trim()) acao('renovar', { apolice: a.trim() }) }}>Renovar</button>}
          {['RASCUNHO', 'VIGENTE'].includes(sel.status) && pode('PAT_SEGUROS', 'cancelar') && <button className="perigo" onClick={async () => { const m = await pedirMotivo('Motivo do cancelamento:'); if (m) acao('cancelar', { motivo: m }) }}>Cancelar</button>}
        </div>
        <p className="muted">{sel.cobertura}{sel.beneficiario && ` · beneficiário ${sel.beneficiario}`} · {sel.parcelas} parcela(s){sel.apolice_anterior_id && ' · renovação'}</p>
        <div className="tabela"><table><thead><tr><th>Bem</th><th>Risco</th><th className="num">Valor segurado</th><th className="num">Franquia</th></tr></thead>
          <tbody>{sel.coberturas.map((c: any) => <tr key={c.id}><td>{c.bem}</td><td>{rot(c.risco)}</td><td className="num">{brl(c.valor_segurado)}</td><td className="num">{brl(c.franquia)}</td></tr>)}</tbody></table></div>
        {sel.titulos.length > 0 && <><h2>Prêmio no financeiro</h2><div className="tabela"><table><thead><tr><th>Parcela</th><th>Vencimento</th><th className="num">Valor</th><th>Situação</th></tr></thead>
          <tbody>{sel.titulos.map((t: any) => <tr key={t.id}><td>{t.parcela}</td><td>{dataBR(t.vencimento)}</td><td className="num">{brl(t.valor)}</td><td><Situacao s={t.status} /></td></tr>)}</tbody></table></div></>}
        <Eventos eventos={sel.eventos} />
      </>}
      {form && <Modal largo titulo={form.id ? `Apólice ${form.apolice}` : 'Nova apólice'} onFechar={() => setForm(null)}>
        {erro && <div className="erro">{erro}</div>}
        <div className="form">
          <label>Apólice *<input value={form.apolice} onChange={e => setForm({ ...form, apolice: e.target.value })} /></label>
          <label>Seguradora *<input value={form.seguradora} onChange={e => setForm({ ...form, seguradora: e.target.value })} /></label>
          <label className="span2">Seguradora cadastrada<Sel itens={cad.parceiros} value={form.seguradora_id} rotulo={p => p.nome} onChange={v => setForm({ ...form, seguradora_id: v })} /></label>
          <label>Início vigência *<input type="date" value={form.inicio_vigencia} onChange={e => setForm({ ...form, inicio_vigencia: e.target.value })} /></label>
          <label>Fim vigência *<input type="date" value={form.fim_vigencia} onChange={e => setForm({ ...form, fim_vigencia: e.target.value })} /></label>
          <label>Prêmio total *<input type="number" step="0.01" value={form.premio_total} onChange={e => setForm({ ...form, premio_total: e.target.value })} /></label>
          <label>Franquia<input type="number" step="0.01" value={form.franquia} onChange={e => setForm({ ...form, franquia: e.target.value })} /></label>
          <label className="span2">Cobertura *<input value={form.cobertura} onChange={e => setForm({ ...form, cobertura: e.target.value })} /></label>
          <label className="span2">Beneficiário<input value={form.beneficiario} onChange={e => setForm({ ...form, beneficiario: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.gerar_titulos} onChange={e => setForm({ ...form, gerar_titulos: e.target.checked })} /> Gerar títulos do prêmio</label>
          {form.gerar_titulos && <><label>Parcelas<input type="number" min={1} max={12} value={form.parcelas} onChange={e => setForm({ ...form, parcelas: e.target.value })} /></label>
            <label>1º vencimento<input type="date" value={form.primeiro_vencimento} onChange={e => setForm({ ...form, primeiro_vencimento: e.target.value })} /></label></>}
        </div>
        <h2>Coberturas</h2>
        <Grade cad={cad} linhas={form.coberturas} setLinhas={l => setForm({ ...form, coberturas: l })} nova={novaCobertura()}
          colunas={[{ campo: 'bem_id', rotulo: 'Bem', itens: apoio.bens, rotulo_item: apoio.rotBem }, { campo: 'risco', rotulo: 'Risco', opcoes: RISCOS }, { campo: 'valor_segurado', rotulo: 'Valor segurado', tipo: 'numero' }, { campo: 'franquia', rotulo: 'Franquia', tipo: 'numero' }]} />
        <div className="botoes"><button onClick={() => setForm(null)}>Cancelar</button><button className="primario" onClick={salvar}>Salvar</button></div>
      </Modal>}
    </>
  )
}

// ---- ERP-0231 Relatórios patrimoniais ------------------------------------------------------------------------------

export function RelatoriosPatrimonio() {
  const apoio = useApoio('')
  const [aba, setAba] = useState('pos')
  const [f, setF] = useState({ data_corte: hoje(), grupo_id: '', inicio: hoje().slice(0, 8) + '01', fim: hoje() })
  const [pos, setPos] = useState<any>(null)
  const [contas, setContas] = useState<any[]>([])
  const [mov, setMov] = useState<any>(null)
  const [erro, setErro] = useState('')
  useEffect(() => {
    setErro('')
    if (aba === 'pos') api(`/patrimonio/relatorios/posicao?${qs({ data_corte: f.data_corte, grupo_id: f.grupo_id })}`).then(setPos).catch(e => setErro(e.message))
    if (aba === 'ctb') api(`/patrimonio/relatorios/contas?data_corte=${f.data_corte}`).then(setContas).catch(e => setErro(e.message))
    if (aba === 'mov') api(`/patrimonio/relatorios/movimentacao?inicio=${f.inicio}&fim=${f.fim}`).then(setMov).catch(e => setErro(e.message))
  }, [aba, f])
  return (
    <>
      <div className="topo"><h1>Relatórios patrimoniais</h1></div>
      <Abas abas={[['pos', 'Posição na data de corte'], ['ctb', 'Conciliação com a contabilidade'], ['mov', 'Movimentação do período']]} ativa={aba} onTrocar={setAba} />
      <div className="filtros">
        {aba !== 'mov' && <label>Data de corte<input type="date" value={f.data_corte} onChange={e => setF({ ...f, data_corte: e.target.value })} /></label>}
        {aba === 'pos' && <><label>Categoria (grupo)<Sel itens={apoio.grupos} value={f.grupo_id} rotulo={apoio.rotGrupo} vazio="Todos" onChange={v => setF({ ...f, grupo_id: v })} /></label>
          <button onClick={() => tentar(() => baixar(`/patrimonio/relatorios/posicao?${qs({ data_corte: f.data_corte, grupo_id: f.grupo_id, formato: 'csv' })}`), setErro)}>Exportar CSV</button></>}
        {aba === 'mov' && <><label>De<input type="date" value={f.inicio} onChange={e => setF({ ...f, inicio: e.target.value })} /></label><label>Até<input type="date" value={f.fim} onChange={e => setF({ ...f, fim: e.target.value })} /></label></>}
      </div>
      {erro && <div className="erro">{erro}</div>}
      {aba === 'pos' && pos && <>
        <div className="cards">{kpi('Valor original', brl(pos.totais.valor_original))}{kpi('Depreciação', brl(pos.totais.depreciacao))}{kpi('Valor líquido', brl(pos.totais.valor_liquido))}{kpi('Bens sem localização', pos.bens_sem_localizacao.length, pos.bens_sem_localizacao.length > 0)}</div>
        <h2>Por conta contábil</h2>
        <div className="tabela"><table><thead><tr><th>Conta</th><th className="num">Bens</th><th className="num">Valor original</th><th className="num">Depreciação</th><th className="num">Valor líquido</th></tr></thead>
          <tbody>{pos.por_conta.map((c: any) => <tr key={c.conta}><td>{c.conta}</td><td className="num">{c.bens}</td><td className="num">{brl(c.valor_original)}</td><td className="num">{brl(c.depreciacao)}</td><td className="num">{brl(c.valor_liquido)}</td></tr>)}</tbody></table></div>
        <h2>Detalhamento</h2>
        <div className="tabela"><table><thead><tr><th>Plaqueta</th><th>Descrição</th><th>Grupo</th><th>Localização</th><th>Aquisição</th><th>Responsável</th><th className="num">Original</th><th className="num">Depreciação</th><th className="num">Líquido</th></tr></thead>
          <tbody>{pos.bens.map((b: any) => <tr key={b.bem_id} className={b.localizacao ? '' : 'alerta'}><td>{b.plaqueta}</td><td>{b.descricao}</td><td>{b.grupo}</td><td>{b.localizacao ?? '(sem localização)'}</td><td>{dataBR(b.data_aquisicao)}</td><td>{b.responsavel}</td><td className="num">{brl(b.valor_original)}</td><td className="num">{brl(b.depreciacao)}</td><td className="num">{brl(b.valor_liquido)}</td></tr>)}</tbody></table>
          {pos.bens.length === 0 && <div className="vazio">Nenhum bem na data de corte.</div>}</div>
      </>}
      {aba === 'ctb' && <div className="tabela"><table><thead><tr><th>Conta</th><th className="num">Saldo patrimonial</th><th className="num">Saldo contábil</th><th className="num">Diferença</th><th>Histórico</th></tr></thead>
        <tbody>{contas.map(c => <tr key={c.conta} className={Number(c.diferenca) ? 'alerta' : ''}><td>{c.conta}</td><td className="num">{brl(c.saldo)}</td><td className="num">{c.saldo_contabil === null ? '—' : brl(c.saldo_contabil)}</td><td className="num">{c.diferenca === null ? '—' : brl(c.diferenca)}</td><td>{c.historico}</td></tr>)}</tbody></table>
        {contas.length === 0 && <div className="vazio">Nenhum bem na data de corte.</div>}</div>}
      {aba === 'mov' && mov && <>
        <div className="cards">{kpi('Depreciação no período', brl(mov.depreciacao_periodo))}{kpi('Aquisições', mov.aquisicoes.length)}{kpi('Baixas', mov.baixas.length)}{kpi('Ajustes', mov.ajustes.length)}{kpi('Transferências', mov.transferencias.length)}</div>
        <h2>Aquisições</h2><div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Tipo</th><th>Descrição</th><th className="num">Valor</th></tr></thead>
          <tbody>{mov.aquisicoes.map((a: any) => <tr key={a.numero}><td>{a.numero}</td><td>{dataBR(a.data)}</td><td>{a.tipo}</td><td>{a.descricao}</td><td className="num">{brl(a.valor)}</td></tr>)}</tbody></table></div>
        <h2>Baixas</h2><div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Tipo</th><th className="num">Valor contábil</th><th className="num">Resultado</th></tr></thead>
          <tbody>{mov.baixas.map((b: any) => <tr key={b.numero}><td>{b.numero}</td><td>{dataBR(b.data)}</td><td>{rot(b.tipo)}</td><td className="num">{brl(b.valor_contabil)}</td><td className="num">{brl(b.resultado)}</td></tr>)}</tbody></table></div>
        <h2>Ajustes</h2><div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th>Tipo</th><th className="num">Delta</th></tr></thead>
          <tbody>{mov.ajustes.map((a: any) => <tr key={a.numero}><td>{a.numero}</td><td>{dataBR(a.data)}</td><td>{rot(a.tipo)}</td><td className="num">{brl(a.delta)}</td></tr>)}</tbody></table></div>
        <h2>Transferências</h2><div className="tabela"><table><thead><tr><th>Nº</th><th>Data</th><th className="num">Bens</th><th>Destino</th></tr></thead>
          <tbody>{mov.transferencias.map((t: any) => <tr key={t.numero}><td>{t.numero}</td><td>{dataBR(t.data)}</td><td className="num">{t.bens}</td><td>{t.destino}</td></tr>)}</tbody></table></div>
      </>}
    </>
  )
}

// ---- Parâmetros e importação de bens ------------------------------------------------------------------------------

export function ParametrosPatrimonio() {
  const { pode } = useAuth()
  const cad = useCad()
  const [p, setP] = useState<any>(null)
  const [erro, setErro] = useState('')
  const [imp, setImp] = useState({ arquivo: 'bens.csv', conteudo: '', simular: true })
  const [historico, setHistorico] = useState<any[]>([])
  const [resultado, setResultado] = useState<any>(null)
  const carregarHist = () => api('/patrimonio/importacoes').then(setHistorico).catch(() => undefined)
  useEffect(() => { api('/patrimonio/parametros').then(setP).catch(e => setErro(e.message)); carregarHist() }, [])
  const conta = (campo: string, rotulo: string) => <label className="span2">{rotulo}<Sel itens={cad.contas} value={p[campo]} rotulo={cad.rotConta} vazio="(não configurada)" onChange={v => setP({ ...p, [campo]: n(v) })} /></label>
  return (
    <>
      <div className="topo"><h1>Parâmetros e importação do patrimônio</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {p && <div className="card"><div className="form">
        {conta('conta_contrapartida_aquisicao_id', 'Contrapartida da aquisição (bens a incorporar)')}{conta('conta_obras_andamento_id', 'Obras em andamento')}
        {conta('conta_reserva_reavaliacao_id', 'Reserva de reavaliação')}{conta('conta_perda_valor_id', 'Perda por redução ao valor recuperável')}
        {conta('conta_receita_alienacao_id', 'Receita na alienação')}
        <label>Alerta de seguro (dias)<input type="number" value={p.dias_alerta_seguro} onChange={e => setP({ ...p, dias_alerta_seguro: e.target.value })} /></label>
        <label className="check span2"><input type="checkbox" checked={p.exige_segregacao} onChange={e => setP({ ...p, exige_segregacao: e.target.checked })} /> Aprovação por usuário diferente do solicitante</label>
      </div>{pode('PAT_PARAMETROS', 'alterar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/patrimonio/parametros', { method: 'PUT', body: {
        conta_contrapartida_aquisicao_id: p.conta_contrapartida_aquisicao_id, conta_obras_andamento_id: p.conta_obras_andamento_id, conta_reserva_reavaliacao_id: p.conta_reserva_reavaliacao_id,
        conta_perda_valor_id: p.conta_perda_valor_id, conta_receita_alienacao_id: p.conta_receita_alienacao_id, dias_alerta_seguro: Number(p.dias_alerta_seguro), exige_segregacao: p.exige_segregacao } }), setErro, setP)}>Salvar parâmetros</button></div>}</div>}
      {pode('PAT_IMPORTACAO', 'consultar') && <>
        <h2>Importação de bens</h2>
        <p className="muted">CSV com cabeçalho (separador ; ou ,): plaqueta, descricao, grupo (código), data_aquisicao, valor_aquisicao e opcionais (início da depreciação, residual, taxa, fornecedor_cpf_cnpj, nota, centro_custo, localização, responsável, nº de série, depreciacao_acumulada e data_corte do sistema anterior). Cada linha passa pela validação do cadastro; a simulação desfaz tudo. A carga não contabiliza (o saldo vem do balanço de abertura).</p>
        <div className="card"><div className="form">
          <label className="span2">Arquivo<input value={imp.arquivo} onChange={e => setImp({ ...imp, arquivo: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={imp.simular} onChange={e => setImp({ ...imp, simular: e.target.checked })} /> Só simular</label>
          <div className="botoes"><button type="button" onClick={() => tentar(() => baixar('/patrimonio/importacoes/modelo'), setErro)}>Baixar modelo</button></div>
          <label className="span4">Conteúdo CSV<textarea rows={6} value={imp.conteudo} onChange={e => setImp({ ...imp, conteudo: e.target.value })} /></label>
        </div>{pode('PAT_IMPORTACAO', 'executar') && <div className="botoes"><button className="primario" onClick={() => tentar(() => api('/patrimonio/importacoes', { body: imp }), setErro, r => { setResultado(r); carregarHist() })}>{imp.simular ? 'Simular' : 'Importar'}</button></div>}</div>
        {resultado && <div className="tabela"><table><thead><tr><th>Linha</th><th>Plaqueta</th><th>Situação</th><th>Erro</th></tr></thead>
          <tbody>{resultado.resultado.map((r: any) => <tr key={r.linha} className={r.erro ? 'alerta' : ''}><td>{r.linha}</td><td>{r.chave}</td><td><Situacao s={r.situacao} /></td><td>{r.erro}</td></tr>)}</tbody></table></div>}
        <div className="tabela"><table><thead><tr><th>Quando</th><th>Arquivo</th><th>Simulação</th><th className="num">Linhas</th><th className="num">Criadas</th><th className="num">Rejeitadas</th><th>Usuário</th></tr></thead>
          <tbody>{historico.map(h => <tr key={h.id}><td>{dataBR(h.data_hora)} {String(h.data_hora).slice(11, 16)}</td><td>{h.arquivo}</td><td>{h.simulacao ? 'sim' : ''}</td><td className="num">{h.linhas}</td><td className="num">{h.criadas}</td><td className="num">{h.rejeitadas}</td><td>{h.usuario}</td></tr>)}</tbody></table></div>
      </>}
    </>
  )
}
