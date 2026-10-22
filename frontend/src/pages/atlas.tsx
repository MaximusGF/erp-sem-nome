import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, baixar, num } from '../api'
import Modal from '../components/Modal'

// ---- tipos do catálogo ------------------------------------------------------------

type Campo = {
  id: string; tela_id: string; campo: string; campo_api_sugerido: string
  aba: string; subformulario: string; controle: string; sql_sugerido: string
  obrigatoriedade: string; condicao: string; validacao: string
  entidade: string; chave_relacao: string; efeito: string
  nivel_evidencia: string; fonte_contextual: string
  dominio?: string; tela?: string
}

type TelaResumo = {
  id: string; dominio: string; tela: string; campos: number; abas: number; subformularios: number
  obrigatorios: number; condicionais: number; calculados: number; entidades: string[]
  situacao: string; rota: string; observacao: string
  anotado: boolean; responsavel?: string | null; prioridade?: number | null
}

type TelaDetalhe = TelaResumo & {
  abas: { aba: string; subformulario: string; campos: Campo[] }[]
  distribuicao: Record<string, Record<string, number>>
  fontes: string[]
}

type Dominio = { dominio: string; telas: number; campos: number; implementado: number; parcial: number; nao_iniciado: number }

type Resumo = {
  versao: string; origem: string; telas: number; campos: number; dominios: number
  subformularios: number; abas: number; relacoes: number; anotacoes: number
  cobertura: Record<string, number>
  obrigatoriedade: Record<string, number>; controle: Record<string, number>
  sql_sugerido: Record<string, number>; nivel_evidencia: Record<string, number>
  referencias: Record<string, Record<string, number>>
}

const SITUACAO_ROTULO: Record<string, string> = {
  implementado: 'Implementado', parcial: 'Parcial', nao_iniciado: 'Não iniciado', descartado: 'Descartado',
}
const SITUACAO_CLASSE: Record<string, string> = {
  implementado: 'FATURADO', parcial: 'APROVADO', nao_iniciado: 'ABERTO', descartado: 'CANCELADO',
}

const Situacao = ({ s }: { s: string }) =>
  <span className={`status ${SITUACAO_CLASSE[s] ?? ''}`}>{SITUACAO_ROTULO[s] ?? s}</span>

/** Marcação de obrigatoriedade do contrato, no padrão de formulário (asterisco = exigido). */
function marca(obrigatoriedade: string): string {
  if (obrigatoriedade === 'Obrigatório') return ' *'
  if (obrigatoriedade === 'Obrigatório se aplicável') return ' *(contexto)'
  if (obrigatoriedade === 'Condicional') return ' (cond.)'
  if (obrigatoriedade === 'Calculado/automático') return ' (calc.)'
  return ''
}

/** Controle do contrato → tipo de campo que a tela real usaria. */
function controleHtml(c: Campo) {
  const comum = { disabled: true, placeholder: c.campo_api_sugerido }
  if (c.controle === 'Calendário/data-hora') return <input type="date" {...comum} />
  if (c.controle === 'Número/moeda') return <input type="number" {...comum} />
  if (c.controle === 'Caixa de seleção') return <input type="checkbox" disabled />
  if (c.controle === 'Texto multilinha') return <textarea rows={2} {...comum} />
  if (c.controle === 'Upload/Arquivo') return <input type="file" disabled />
  if (c.controle === 'Lista controlada' || c.controle === 'Busca/seleção relacional')
    return <select disabled><option>{c.entidade === 'Atributo do documento' ? '—' : c.entidade}</option></select>
  return <input {...comum} />
}

// ---- Atlas: telas ----------------------------------------------------------------

export function AtlasTelas() {
  const [resumo, setResumo] = useState<Resumo | null>(null)
  const [dominios, setDominios] = useState<Dominio[]>([])
  const [dominio, setDominio] = useState('')
  const [situacao, setSituacao] = useState('')
  const [busca, setBusca] = useState('')
  const [telas, setTelas] = useState<TelaResumo[]>([])
  const [abrindo, setAbrindo] = useState<string | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => {
    api<Resumo>('/atlas/resumo').then(setResumo).catch(e => setErro(e.message))
    api<Dominio[]>('/atlas/dominios').then(setDominios).catch(e => setErro(e.message))
  }, [])

  const carregar = useCallback(() => {
    const qs = new URLSearchParams()
    if (dominio) qs.set('dominio', dominio)
    if (situacao) qs.set('situacao', situacao)
    if (busca.trim()) qs.set('q', busca.trim())
    api<TelaResumo[]>(`/atlas/telas?${qs}`).then(setTelas).catch(e => setErro(e.message))
  }, [dominio, situacao, busca])

  useEffect(() => { carregar() }, [carregar])

  const exportar = (formato: string) => {
    const qs = new URLSearchParams({ formato })
    if (dominio) qs.set('dominio', dominio)
    baixar(`/atlas/exportar?${qs}`).catch(e => setErro(e.message))
  }

  return (
    <>
      <div className="topo">
        <h1>Atlas do ERP — telas e campos</h1>
        <div className="botoes" style={{ marginTop: 0 }}>
          <button onClick={() => exportar('xlsx')}>Excel</button>
          <button onClick={() => exportar('csv')}>CSV</button>
        </div>
      </div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        Catálogo funcional de referência: {resumo ? num(resumo.telas, 0) : '—'} telas, {resumo ? num(resumo.campos, 0) : '—'} ocorrências
        de campo, {resumo ? num(resumo.subformularios, 0) : '—'} subformulários e {resumo ? num(resumo.relacoes, 0) : '—'} campos
        ligados a outra entidade. Especificação proposta — confrontar com o ERP de referência e com a legislação antes de implementar.
      </p>

      {resumo && (
        <div className="cards">
          <div className="card kpi"><div className="rotulo">Telas no catálogo</div><div className="valor">{num(resumo.telas, 0)}</div></div>
          <div className="card kpi fechado"><div className="rotulo">Implementadas</div><div className="valor">{num(resumo.cobertura.implementado ?? 0, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Parciais</div><div className="valor">{num(resumo.cobertura.parcial ?? 0, 0)}</div></div>
          <div className="card kpi alerta"><div className="rotulo">Não iniciadas</div><div className="valor">{num(resumo.cobertura.nao_iniciado ?? 0, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Campos obrigatórios</div><div className="valor">{num(resumo.obrigatoriedade['Obrigatório'] ?? 0, 0)}</div></div>
          <div className="card kpi"><div className="rotulo">Campos condicionais</div><div className="valor">{num(resumo.obrigatoriedade['Condicional'] ?? 0, 0)}</div></div>
        </div>
      )}

      <div className="filtros">
        <label>Domínio
          <select value={dominio} onChange={e => setDominio(e.target.value)} style={{ minWidth: 280 }}>
            <option value="">Todos os {dominios.length} domínios</option>
            {dominios.map(d => <option key={d.dominio} value={d.dominio}>{d.dominio} ({d.telas})</option>)}
          </select>
        </label>
        <label>Situação
          <select value={situacao} onChange={e => setSituacao(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(SITUACAO_ROTULO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label>Buscar tela ou campo
          <input value={busca} onChange={e => setBusca(e.target.value)} placeholder="remessa, estorno, NF-e…" style={{ minWidth: 220 }} />
        </label>
      </div>

      <div className="tabela">
        <table>
          <thead>
            <tr>
              <th>ID</th><th>Domínio</th><th>Tela</th><th className="num">Campos</th><th className="num">Abas</th>
              <th className="num">Grades</th><th className="num">Obrig.</th><th className="num">Cond.</th>
              <th>Situação</th><th>No sistema</th><th>Responsável</th>
            </tr>
          </thead>
          <tbody>
            {telas.map(t => (
              <tr key={t.id} className="clicavel" onClick={() => setAbrindo(t.id)}>
                <td>{t.id}</td><td>{t.dominio}</td>
                <td>{t.tela}{t.anotado ? ' •' : ''}</td>
                <td className="num">{t.campos}</td><td className="num">{t.abas}</td><td className="num">{t.subformularios}</td>
                <td className="num">{t.obrigatorios}</td><td className="num">{t.condicionais}</td>
                <td><Situacao s={t.situacao} /></td>
                <td>{t.rota || '—'}</td>
                <td>{t.responsavel || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {telas.length === 0 && <div className="vazio">Nenhuma tela com esses filtros.</div>}
      </div>

      {abrindo && <DetalheTela telaId={abrindo} fechar={() => setAbrindo(null)} aoSalvar={carregar} />}
    </>
  )
}

// ---- detalhe de uma tela ---------------------------------------------------------

function DetalheTela({ telaId, fechar, aoSalvar }: { telaId: string; fechar: () => void; aoSalvar: () => void }) {
  const [tela, setTela] = useState<TelaDetalhe | null>(null)
  const [aba, setAba] = useState(0)
  const [campo, setCampo] = useState<Campo | null>(null)
  const [erro, setErro] = useState('')
  const [anotacao, setAnotacao] = useState<{ situacao: string; responsavel: string; prioridade: string; observacao: string }>(
    { situacao: '', responsavel: '', prioridade: '', observacao: '' })

  const carregar = useCallback(() => {
    api<TelaDetalhe>(`/atlas/telas/${telaId}`).then(t => {
      setTela(t)
      setAnotacao({
        situacao: t.anotado ? t.situacao : '', responsavel: t.responsavel ?? '',
        prioridade: t.prioridade ? String(t.prioridade) : '', observacao: t.anotado ? (t.observacao ?? '') : '',
      })
    }).catch(e => setErro(e.message))
  }, [telaId])

  useEffect(() => { carregar() }, [carregar])

  const salvar = async () => {
    try {
      setErro('')
      await api(`/atlas/telas/${telaId}/anotacao`, { method: 'PUT', body: {
        situacao: anotacao.situacao || null,
        responsavel: anotacao.responsavel || null,
        prioridade: anotacao.prioridade ? Number(anotacao.prioridade) : null,
        observacao: anotacao.observacao || null,
      } })
      carregar()
      aoSalvar()
    } catch (e: any) { setErro(e.message) }
  }

  if (!tela) return <Modal titulo={telaId} onFechar={fechar} largo><div className="carregando">Carregando…</div></Modal>

  const atual = tela.abas[Math.min(aba, tela.abas.length - 1)]
  const grade = atual.aba.startsWith('08') || !!atual.subformulario

  return (
    <Modal titulo={`${tela.id} — ${tela.tela}`} onFechar={fechar} largo>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        {tela.dominio} · {tela.campos} campos em {tela.abas.length} abas · {tela.subformularios} grades ·{' '}
        <Situacao s={tela.situacao} />{tela.rota && <> no sistema: <code>{tela.rota}</code></>}
        {tela.observacao && <> — {tela.observacao}</>}
      </p>

      <div className="chips" style={{ marginBottom: 10 }}>
        {tela.abas.map((a, i) => (
          <button key={a.aba} className={`chip${i === Math.min(aba, tela.abas.length - 1) ? ' on' : ''}`}
            onClick={() => { setAba(i); setCampo(null) }}>{a.aba} ({a.campos.length})</button>
        ))}
      </div>

      {grade ? (
        <div className="tabela">
          <table>
            <thead><tr><th>Coluna</th><th>Campo de API</th><th>Controle</th><th>Obrigatoriedade</th><th>Entidade</th></tr></thead>
            <tbody>
              {atual.campos.map(c => (
                <tr key={c.id} className="clicavel" onClick={() => setCampo(c)}>
                  <td>{c.campo}{marca(c.obrigatoriedade)}</td><td><code>{c.campo_api_sugerido}</code></td>
                  <td>{c.controle}</td><td>{c.obrigatoriedade}</td>
                  <td>{c.entidade === 'Atributo do documento' ? '—' : c.entidade}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="form">
          {atual.campos.map(c => (
            <label key={c.id} className="span2" onClick={e => { e.preventDefault(); setCampo(c) }}>
              {c.campo}{marca(c.obrigatoriedade)}
              {controleHtml(c)}
            </label>
          ))}
        </div>
      )}

      {campo && <DetalheCampo campo={campo} />}

      <h2 style={{ marginTop: 20 }}>Decisão da equipe sobre esta tela</h2>
      <div className="form">
        <label className="span1">Situação
          <select value={anotacao.situacao} onChange={e => setAnotacao({ ...anotacao, situacao: e.target.value })}>
            <option value="">Usar a estimada ({SITUACAO_ROTULO[tela.situacao]})</option>
            {Object.entries(SITUACAO_ROTULO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label className="span1">Responsável
          <input value={anotacao.responsavel} onChange={e => setAnotacao({ ...anotacao, responsavel: e.target.value })} />
        </label>
        <label className="span1">Prioridade
          <input type="number" min={1} value={anotacao.prioridade}
            onChange={e => setAnotacao({ ...anotacao, prioridade: e.target.value })} />
        </label>
        <label className="span1">Fontes do contrato
          <span className="muted">{tela.fontes.length} referência(s)</span>
        </label>
        <label className="span4">Observação
          <textarea rows={2} value={anotacao.observacao}
            onChange={e => setAnotacao({ ...anotacao, observacao: e.target.value })} />
        </label>
      </div>
      <div className="botoes">
        <button onClick={() => baixar(`/atlas/exportar?formato=xlsx&tela_id=${tela.id}`).catch(e => setErro(e.message))}>
          Exportar contrato
        </button>
        <button className="primario" onClick={salvar}>Salvar decisão</button>
        <button onClick={fechar}>Fechar</button>
      </div>
    </Modal>
  )
}

function DetalheCampo({ campo }: { campo: Campo }) {
  const linhas: [string, string][] = [
    ['Identificador', campo.id],
    ['Aba / subformulário', `${campo.aba}${campo.subformulario ? ` · ${campo.subformulario}` : ''}`],
    ['Campo de API', campo.campo_api_sugerido],
    ['Controle', campo.controle],
    ['Tipo SQL sugerido', campo.sql_sugerido],
    ['Obrigatoriedade', campo.obrigatoriedade],
    ['Condição', campo.condicao],
    ['Validação', campo.validacao],
    ['Entidade', campo.entidade],
    ['Chave de relação', campo.chave_relacao],
    ['Efeito', campo.efeito],
    ['Nível de evidência', campo.nivel_evidencia],
  ]
  return (
    <div className="card" style={{ marginTop: 12 }}>
      <strong>{campo.campo}</strong>
      <div className="tabela" style={{ marginTop: 8 }}>
        <table>
          <tbody>
            {linhas.map(([r, v]) => (
              <tr key={r}><th style={{ width: 180 }}>{r}</th><td style={{ whiteSpace: 'normal' }}>{v || '—'}</td></tr>
            ))}
            {campo.fonte_contextual && (
              <tr><th>Fonte</th><td style={{ whiteSpace: 'normal' }}><code>{campo.fonte_contextual}</code></td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ---- Atlas: contrato de campos ---------------------------------------------------

export function AtlasCampos() {
  const [resumo, setResumo] = useState<Resumo | null>(null)
  const [dominios, setDominios] = useState<Dominio[]>([])
  const [entidades, setEntidades] = useState<{ entidade: string; campos: number; telas: number }[]>([])
  const [f, setF] = useState({ q: '', dominio: '', obrigatoriedade: '', controle: '', entidade: '' })
  const [res, setRes] = useState<{ total: number; campos: Campo[] } | null>(null)
  const [erro, setErro] = useState('')

  useEffect(() => {
    api<Resumo>('/atlas/resumo').then(setResumo).catch(e => setErro(e.message))
    api<Dominio[]>('/atlas/dominios').then(setDominios).catch(() => undefined)
    api<any[]>('/atlas/entidades').then(setEntidades).catch(() => undefined)
  }, [])

  const buscar = useCallback(() => {
    const qs = new URLSearchParams({ limite: '300' })
    Object.entries(f).forEach(([k, v]) => { if (v.trim()) qs.set(k, v.trim()) })
    api<{ total: number; campos: Campo[] }>(`/atlas/campos?${qs}`).then(setRes).catch(e => setErro(e.message))
  }, [f])

  useEffect(() => { buscar() }, [buscar])

  return (
    <>
      <div className="topo"><h1>Contrato de campos</h1></div>
      {erro && <div className="erro">{erro}</div>}
      <p className="muted">
        As 18 colunas de especificação por ocorrência de campo: controle, tipo SQL sugerido, obrigatoriedade, condição,
        validação, entidade relacionada, chave de relação, efeito, nível de evidência e fonte.
        Campos repetidos em telas diferentes devem reutilizar a mesma entidade e as mesmas regras.
      </p>

      <div className="filtros">
        <label>Campo
          <input value={f.q} onChange={e => setF({ ...f, q: e.target.value })} placeholder="vencimento, nosso_numero…" />
        </label>
        <label>Domínio
          <select value={f.dominio} onChange={e => setF({ ...f, dominio: e.target.value })} style={{ minWidth: 220 }}>
            <option value="">Todos</option>
            {dominios.map(d => <option key={d.dominio} value={d.dominio}>{d.dominio}</option>)}
          </select>
        </label>
        <label>Obrigatoriedade
          <select value={f.obrigatoriedade} onChange={e => setF({ ...f, obrigatoriedade: e.target.value })}>
            <option value="">Todas</option>
            {Object.keys(resumo?.obrigatoriedade ?? {}).map(o => <option key={o} value={o}>{o}</option>)}
          </select>
        </label>
        <label>Controle
          <select value={f.controle} onChange={e => setF({ ...f, controle: e.target.value })}>
            <option value="">Todos</option>
            {Object.keys(resumo?.controle ?? {}).map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <label>Entidade
          <select value={f.entidade} onChange={e => setF({ ...f, entidade: e.target.value })}>
            <option value="">Todas</option>
            {entidades.map(e => <option key={e.entidade} value={e.entidade}>{e.entidade} ({e.campos})</option>)}
          </select>
        </label>
      </div>

      {res && <p className="muted">{num(res.total, 0)} campos encontrados{res.total > res.campos.length && ` — mostrando os ${res.campos.length} primeiros`}.</p>}

      <div className="tabela">
        <table>
          <thead>
            <tr><th>Tela</th><th>Aba</th><th>Campo</th><th>Campo de API</th><th>Controle</th><th>SQL</th>
              <th>Obrigatoriedade</th><th>Entidade</th></tr>
          </thead>
          <tbody>
            {(res?.campos ?? []).map(c => (
              <tr key={c.id}>
                <td title={c.dominio}>{c.tela}</td><td>{c.aba}</td>
                <td>{c.campo}{marca(c.obrigatoriedade)}</td><td><code>{c.campo_api_sugerido}</code></td>
                <td>{c.controle}</td><td>{c.sql_sugerido}</td><td>{c.obrigatoriedade}</td>
                <td>{c.entidade === 'Atributo do documento' ? '—' : c.entidade}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {res && res.campos.length === 0 && <div className="vazio">Nenhum campo com esses filtros.</div>}
      </div>
    </>
  )
}

// ---- Atlas: regras, conexões e integrações ---------------------------------------

type Tabela = { titulo: string; nota?: string; colunas: [string, string][]; linhas: any[]; lista?: string }
type ItemCobertura = { chave: string; situacao: string; lane: string; rota: string; observacao: string }
type Totais = { total: number; implementado: number; parcial: number; nao_iniciado: number }
type CoberturaCadernos = {
  totais: Totais; por_lane: Record<string, Totais>; por_caderno: Record<string, Totais>
  listas: Record<string, Record<string, ItemCobertura[]>>
}

const LANES: Record<string, string> = { A: 'A · Claude', B: 'B · Codex', C: 'C · Codex', D: 'D · Codex' }

/** Monta as tabelas de um caderno de referência para exibição genérica. */
function tabelas(nome: string, dados: any): Tabela[] {
  const T = (titulo: string, colunas: [string, string][], linhas: any[], nota?: string, lista?: string): Tabela =>
    ({ titulo, colunas, linhas: linhas ?? [], nota, lista })
  if (nome === 'regras') return [
    T('Matriz de regras (entidade · estado · ação · efeito)',
      [['modulo', 'Módulo'], ['entidade', 'Entidade'], ['estado', 'Estado'], ['acao', 'Ação'],
        ['condicoes', 'Condições e validações'], ['efeito', 'Efeito / próximo estado']], dados.transicoes, dados.aviso,
      'transicoes'),
    T('Regras que só aparecem nos subprocessos', [['situacao', 'Situação encontrada'], ['regra', 'Regra a especificar']], dados.situacoes,
      undefined, 'situacoes'),
    T('Matriz de operações por entidade', [['operacao', 'Operação'], ['investigar', 'O que investigar']], dados.operacoes),
    T('Importação financeira externa: casos', [['condicao', 'Condição'], ['comportamento', 'Comportamento esperado']], dados.casos_importacao_externa,
      undefined, 'casos_importacao_externa'),
    T('Estrutura definitiva de uma regra', [['campo', 'Campo'], ['finalidade', 'Finalidade']], dados.contrato_regra),
    T('Registro de engenharia reversa funcional', [['campo', 'Campo'], ['registrar', 'O que registrar']], dados.registro_engenharia_reversa),
  ]
  if (nome === 'conexoes') return [
    T('Conexões entre setores', [['origem', 'Origem'], ['destino', 'Destino'], ['informacao', 'Informação transmitida'],
      ['retorno', 'Retorno esperado']], dados.conexoes, undefined, 'conexoes'),
    T('Da necessidade ao pagamento', [['ordem', '#'], ['ator', 'Ator'], ['acao', 'Ação']], dados.fluxo_necessidade_ao_pagamento),
    T('Camadas da arquitetura', [['camada', '#'], ['nome', 'Camada'], ['conteudo', 'Conteúdo']], dados.camadas),
    T('Ordem de implementação', [['fase', 'Fase'], ['componentes', 'Componentes']], dados.fases_implementacao),
    T('ERPs de referência', [['erp', 'ERP'], ['uso', 'Uso na modelagem'], ['prioridade', 'Prioridade']], dados.referencias_erp),
  ]
  if (nome === 'importacoes') return [
    T('Catálogo de importações', [['area', 'Área'], ['importar', 'O que importar'], ['formatos', 'Formatos e origens']], dados.catalogo,
      undefined, 'catalogo'),
    T('Subprocessos do assistente', [['ordem', '#'], ['etapa', 'Etapa'], ['descricao', 'Descrição']], dados.etapas_assistente,
      undefined, 'etapas_assistente'),
    T('Abas da tela de importação', [['aba', 'Aba'], ['funcoes', 'Funções']], dados.abas_tela, undefined, 'abas_tela'),
    T('Importação de usuários: campos', [['grupo', 'Grupo'], ['informacoes', 'Informações']], dados.importacao_usuarios?.campos,
      dados.importacao_usuarios?.protocolos),
    T('Lançamento financeiro: arquivo de exemplo', [['campo', 'Campo'], ['exemplo', 'Exemplo']],
      dados.importacao_lancamentos_financeiros?.exemplo_arquivo),
    T('Tipos de carga', [['tipo', 'Tipo'], ['definicao', 'Definição']], dados.tipos_de_carga, dados.cuidado_migracao),
  ]
  if (nome === 'bancario') return [
    T('Formas de conexão com instituições financeiras', [['modelo', 'Modelo'], ['funcionamento', 'Como funciona'],
      ['uso', 'Melhor utilização']], dados.modelos_conexao, dados.regra_inegociavel, 'modelos_conexao'),
    T('Estados bancários a diferenciar', [['ordem', '#'], ['estado', 'Estado'], ['significado', 'Significado']], dados.estados),
    T('Fluxo de automação com autorização', [['ordem', '#'], ['passo', 'Passo']], dados.fluxo_automacao, dados.politica_recomendada),
    T('Submódulos bancários', [['submodulo', 'Submódulo'], ['funcionalidades', 'Funcionalidades']], dados.submodulos,
      undefined, 'submodulos'),
    T('Ações da central de pagamentos', [['acao', 'Ação']],
      (dados.acoes_central_pagamentos ?? []).map((a: string) => ({ acao: a })), undefined, 'acoes_central_pagamentos'),
  ]
  if (nome === 'integracoes') return [
    T('Submódulos de integração', [['submodulo', 'Submódulo'], ['funcionalidades', 'Funcionalidades']], dados.submodulos,
      undefined, 'submodulos'),
    T('Rotas da API financeira', [['metodo', 'Método'], ['rota', 'Rota'], ['finalidade', 'Finalidade']], dados.rotas_financeiras,
      undefined, 'rotas_financeiras'),
    T('Fluxo de recepção de um lançamento externo', [['ordem', '#'], ['etapa', 'Etapa']], dados.fluxo_recepcao),
    T('Regras fundamentais', [['regra', 'Regra'], ['detalhe', 'Detalhe']], dados.regras_fundamentais,
      undefined, 'regras_fundamentais'),
  ]
  if (nome === 'submodulos') return [
    T('Inventário de submódulos, processos e operações',
      [['dominio', 'Domínio'], ['area', 'Área'], ['submodulo', 'Submódulo'], ['processos', 'Processos e operações internas']],
      dados.itens, undefined, 'itens'),
  ]
  if (nome === 'telas_padrao') return [
    T('Padrão de especificação de tela', [['camada', 'Camada'], ['documentar', 'O que documentar']], dados.padrao_especificacao),
    T('Tipos de tela a estudar', [['tipo', 'Tipo'], ['uso', 'Uso'], ['recursos', 'Recursos']], dados.tipos_de_tela,
      undefined, 'tipos_de_tela'),
    T('Abas de um documento financeiro', [['aba', 'Aba'], ['conteudo', 'Conteúdo']], dados.abas_documento_financeiro,
      dados.acoes_por_estado, 'abas_documento_financeiro'),
    T('Obrigatoriedade na tela de pagamento', [['campo', 'Campo'], ['obrigatoriedade', 'Obrigatoriedade'], ['origem', 'De onde vem']],
      dados.obrigatoriedade_exemplo_pagamento),
    T('Portal do solicitante: abas e campos', [['aba', 'Aba'], ['campos', 'Campos e funcionalidades']], dados.portal_solicitante?.abas),
    T('O que acontece ao enviar a solicitação', [['etapa', 'Etapa'], ['automatico', 'Operação automática'],
      ['intervencao', 'Possível intervenção']], dados.portal_solicitante?.etapas_envio),
    T('Timeline do solicitante', [['estado', 'Estado visível'], ['informacao', 'Informação importante']], dados.portal_solicitante?.timeline),
    T('Workflow de compras', [['ordem', '#'], ['etapa', 'Etapa']], dados.central_compras?.workflow,
      dados.central_compras?.excecoes_do_fluxo),
    T('Requisição de compra: conexão dos campos', [['campo', 'Campo'], ['obrigatoriedade', 'Obrigatoriedade'],
      ['conexao', 'Conexão e consequência']], dados.requisicao_conexoes_campos),
    T('Níveis de análise', [['nivel', '#'], ['nome', 'Nível'], ['exemplo', 'Exemplo']], dados.niveis_analise, dados.nota_navegacao),
    T('Navegação do Financeiro', [['grupo', 'Grupo'], ['itens', 'Itens']],
      (dados.navegacao_financeiro ?? []).map((g: any) => ({ ...g, itens: g.itens.join(' · ') }))),
  ]
  return []
}

const CADERNOS: [string, string][] = [
  ['regras', 'Matriz de regras'], ['conexoes', 'Conexões entre setores'], ['submodulos', 'Submódulos'],
  ['importacoes', 'Importações'], ['bancario', 'Integração bancária'], ['integracoes', 'APIs e integrações'],
  ['telas_padrao', 'Padrões de tela'],
]

function Progresso({ rotulo, t }: { rotulo: string; t: Totais }) {
  const pct = t.total ? Math.round((t.implementado + t.parcial / 2) * 100 / t.total) : 0
  return (
    <div className="card kpi">
      <div className="rotulo">{rotulo}</div>
      <div className="valor">{pct}%</div>
      <div className="muted" style={{ fontSize: 12 }}>
        {t.implementado} feitos · {t.parcial} parciais · {t.nao_iniciado} faltam (de {t.total})
      </div>
    </div>
  )
}

function CelulasCobertura({ item }: { item?: ItemCobertura }) {
  if (!item) return <><td /><td /><td /></>
  return (
    <>
      <td><Situacao s={item.situacao} /></td>
      <td>{LANES[item.lane] ?? item.lane}</td>
      <td style={{ whiteSpace: 'normal' }} className="muted">
        {item.rota && <code>{item.rota}</code>}{item.rota && item.observacao && ' — '}{item.observacao}
      </td>
    </>
  )
}

export function AtlasRegras() {
  const [nome, setNome] = useState('regras')
  const [dados, setDados] = useState<any | null>(null)
  const [cobertura, setCobertura] = useState<CoberturaCadernos | null>(null)
  const [filtroSituacao, setFiltroSituacao] = useState('')
  const [filtroLane, setFiltroLane] = useState('')
  const [erro, setErro] = useState('')

  useEffect(() => {
    api<CoberturaCadernos>('/atlas/referencias/cobertura').then(setCobertura).catch(e => setErro(e.message))
  }, [])

  useEffect(() => {
    setDados(null)
    api(`/atlas/referencias/${nome}`).then(setDados).catch(e => setErro(e.message))
  }, [nome])

  const blocos = useMemo(() => (dados ? tabelas(nome, dados) : []), [nome, dados])
  const itensDe = (lista?: string) => (lista ? cobertura?.listas[nome]?.[lista] : undefined)
  const visivel = (item?: ItemCobertura) =>
    !item || ((!filtroSituacao || item.situacao === filtroSituacao) && (!filtroLane || item.lane === filtroLane))

  return (
    <>
      <div className="topo"><h1>Regras, conexões e integrações</h1></div>
      {erro && <div className="erro">{erro}</div>}
      {cobertura && (
        <div className="cards">
          <Progresso rotulo="Todos os cadernos" t={cobertura.totais} />
          {Object.entries(cobertura.por_lane).map(([lane, t]) => (
            <Progresso key={lane} rotulo={`Lane ${LANES[lane] ?? lane}`} t={t} />
          ))}
        </div>
      )}
      <div className="chips" style={{ marginBottom: 12 }}>
        {CADERNOS.map(([k, r]) => {
          const t = cobertura?.por_caderno[k]
          return (
            <button key={k} className={`chip${nome === k ? ' on' : ''}`} onClick={() => setNome(k)}>
              {r}{t && <span className="muted"> · {t.implementado}/{t.total}</span>}
            </button>
          )
        })}
      </div>
      <div className="filtros">
        <label>Situação
          <select value={filtroSituacao} onChange={e => setFiltroSituacao(e.target.value)}>
            <option value="">Todas</option>
            <option value="implementado">Implementado</option>
            <option value="parcial">Parcial</option>
            <option value="nao_iniciado">Não iniciado</option>
          </select>
        </label>
        <label>Lane
          <select value={filtroLane} onChange={e => setFiltroLane(e.target.value)}>
            <option value="">Todas</option>
            {Object.entries(LANES).map(([k, r]) => <option key={k} value={k}>{r}</option>)}
          </select>
        </label>
      </div>
      {!dados && <div className="carregando">Carregando…</div>}
      {blocos.map(b => {
        const itens = itensDe(b.lista)
        const linhas = b.linhas.map((linha, i) => ({ linha, item: itens?.[i] })).filter(({ item }) => visivel(item))
        if (itens && linhas.length === 0) return null
        return (
          <div key={b.titulo} style={{ marginBottom: 20 }}>
            <h2>{b.titulo} <span className="muted">({linhas.length})</span></h2>
            {b.nota && <div className="aviso">{b.nota}</div>}
            <div className="tabela">
              <table>
                <thead>
                  <tr>
                    {b.colunas.map(([, r]) => <th key={r}>{r}</th>)}
                    {itens && <><th>No sistema</th><th>Lane</th><th>Rota / o que falta</th></>}
                  </tr>
                </thead>
                <tbody>
                  {linhas.map(({ linha, item }, i) => (
                    <tr key={item?.chave ?? i}>
                      {b.colunas.map(([k]) => (
                        <td key={k} style={{ whiteSpace: 'normal' }}>{String(linha[k] ?? '—')}</td>
                      ))}
                      {itens && <CelulasCobertura item={item} />}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      })}
      {dados?.invariantes && (
        <div className="card">
          <strong>Invariantes — condições que nunca podem ser violadas</strong>
          <ul>{dados.invariantes.map((inv: string, i: number) => {
            const item = cobertura?.listas.regras?.invariantes?.[i]
            return <li key={inv}>{inv} {item && <Situacao s={item.situacao} />}</li>
          })}</ul>
        </div>
      )}
      {dados?.analises_profundas?.map((a: any) => (
        <div className="card" key={a.titulo} style={{ marginTop: 12 }}>
          <strong>{a.titulo}</strong>
          <p className="muted">{a.entidade} · estado inicial: {a.estado_inicial} · ação: {a.acao}</p>
          <ol>{a.validacoes.map((v: string) => <li key={v}>{v}</li>)}</ol>
          <p><strong>Efeitos:</strong> {a.efeitos}</p>
          <p><strong>Auditoria:</strong> {a.auditoria}</p>
          <p className="muted">{a.observacao}</p>
        </div>
      ))}
      {dados?.contrato_exemplo && (
        <div style={{ marginTop: 12 }}>
          <h2>Contrato JSON de exemplo (criar título a pagar)</h2>
          <pre className="sql">{JSON.stringify(dados.contrato_exemplo, null, 2)}</pre>
          <ul className="muted">{(dados.contrato_observacoes ?? []).map((o: string) => <li key={o}>{o}</li>)}</ul>
        </div>
      )}
      {dados?.arquitetura && (
        <div className="card" style={{ marginTop: 12 }}>
          <strong>Arquitetura técnica recomendada</strong>
          <ol>{dados.arquitetura.camadas.map((c: string) => <li key={c}>{c}</li>)}</ol>
          <ul className="muted">{dados.arquitetura.padroes.map((p: string) => <li key={p}>{p}</li>)}</ul>
        </div>
      )}
    </>
  )
}
