// claude-2 — Studio: catálogo 3D da empresa (versões imutáveis, licenças, importação de .glb com prévia de medidas,
// miniaturas e prévia 3D). Ver o catálogo não dá acesso a nenhum projeto.
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, getColigada, getFilial, getToken } from '../api'
import Modal from '../components/Modal'
import { EditorCena, type No } from './studio_cena'

const S = '/studio'
const NIVEIS: Record<string, string> = {
  ESTATICO: 'Estático', CONFIGURAVEL: 'Configurável', ARTICULADO: 'Articulado', PARAMETRICO: 'Paramétrico', FABRICACAO_VALIDADA: 'Fabricação validada',
}
const STATUS: Record<string, string> = { RASCUNHO: 'Rascunho', PUBLICADA: 'Publicada', RETIRADA: 'Retirada' }
const fmt = (n: number) => Math.round(n).toLocaleString('pt-BR')

function cabecalhos() {
  const h: Record<string, string> = { Authorization: `Bearer ${getToken()}` }
  const col = getColigada(), fil = getFilial()
  if (col) h['X-Coligada-Id'] = col
  if (fil) h['X-Filial-Id'] = fil
  return h
}
export async function baixarArquivoCatalogo(versaoId: number) {
  const r = await fetch(`/api${S}/catalogo/versoes/${versaoId}/arquivo`, { headers: cabecalhos() })
  if (!r.ok) throw new Error('Arquivo do modelo indisponível')
  return r.arrayBuffer()
}

function Miniatura({ v }: { v: any }) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    if (!v?.tem_miniatura) { setUrl(null); return }
    let viva = true, u = ''
    fetch(`/api${S}/catalogo/versoes/${v.id}/miniatura`, { headers: cabecalhos() }).then(r => r.ok ? r.blob() : null).then(b => {
      if (b && viva) { u = URL.createObjectURL(b); setUrl(u) }
    }).catch(() => undefined)
    return () => { viva = false; if (u) URL.revokeObjectURL(u) }
  }, [v?.id, v?.tem_miniatura])
  return url ? <img className="stu-mini" src={url} alt="" /> : <div className="stu-mini vazia">{v?.modelo_base?.startsWith('generico') ? 'Genérico' : '3D'}</div>
}

/** Prévia 3D de uma versão (e gerador da miniatura): monta uma cena com um objeto só. */
function Previa({ v, aoMiniatura }: { v: any; aoMiniatura?: (png: Blob) => void }) {
  const host = useRef<HTMLDivElement>(null)
  const ed = useRef<EditorCena | null>(null)
  useEffect(() => {
    if (!host.current) return
    const e = new EditorCena(host.current); ed.current = e
    e.obterArquivoCatalogo = baixarArquivoCatalogo
    e.editavel = false
    const [w, d, h] = v.dimensoes_mm
    const no: No = { chave: 'previa', pai: null, tipo: 'OBJETO', nome: 'Prévia', ordem: 0, posicao_mm: [0, 0, 0], rotacao_q: [0, 0, 0, 1], dimensoes_mm: [w, d, h],
      modelo: v.modelo_ref, produto_id: null, propriedades: {}, materiais: {}, componentes: {}, visivel: true, bloqueado: false,
      definicao: { categoria: '', juntas: {}, sockets: {}, luzes: {}, variantes: {}, politica: v.politica, comportamentos: [], ...({ modelo_base: v.modelo_base, versao_id: v.id } as any) } }
    e.aoCarregarModelo = () => e.enquadrar()
    e.montar([no]); e.enquadrar()
    const ro = new ResizeObserver(() => e.ajustar()); ro.observe(host.current)
    return () => { ro.disconnect(); e.destruir(); ed.current = null }
  }, [v.id, v.modelo_ref])  // eslint-disable-line react-hooks/exhaustive-deps
  const gerar = async () => {
    const url = ed.current?.imagem(480, 360)
    if (!url || !aoMiniatura) return
    aoMiniatura(await (await fetch(url)).blob())
  }
  return <div className="stu-previa">
    <div ref={host} className="stu-previa-palco" />
    {aoMiniatura && <button className="pequeno" onClick={gerar}>Usar esta vista como miniatura</button>}
  </div>
}

export default function CatalogoStudio() {
  const [lista, setLista] = useState<any[]>([])
  const [busca, setBusca] = useState('')
  const [nivel, setNivel] = useState('')
  const [categoria, setCategoria] = useState('')
  const [erro, setErro] = useState('')
  const [aberto, setAberto] = useState<any | null>(null)
  const [importar, setImportar] = useState(false)
  const [licencas, setLicencas] = useState(false)
  const carregar = useCallback(() => {
    const q = new URLSearchParams()
    if (busca.trim()) q.set('busca', busca.trim())
    if (nivel) q.set('nivel', nivel)
    if (categoria) q.set('categoria', categoria)
    api<any[]>(`${S}/catalogo?${q}`).then(l => { setLista(l); setErro('') }).catch(e => setErro(e.message))
  }, [busca, nivel, categoria])
  useEffect(() => { const t = setTimeout(carregar, 250); return () => clearTimeout(t) }, [carregar])
  const categorias = [...new Set(lista.map(x => x.categoria.split('/')[0]))].sort()
  const abrir = (id: number) => api<any>(`${S}/catalogo/${id}`).then(setAberto).catch(e => setErro(e.message))
  return <>
    <div className="topo"><h1>Catálogo 3D <span className="status EM_APROVACAO">fase de testes</span></h1>
      <div className="botoes"><button onClick={() => setLicencas(true)}>Licenças</button><button className="primario" onClick={() => setImportar(true)}>Importar modelo (.glb)</button></div></div>
    <p className="muted">Modelos da empresa para os projetos. Cada publicação vira uma versão que não muda mais: os projetos continuam na versão que usaram até alguém trocar de propósito. Sem licença que permita uso comercial, o modelo não é publicado.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="filtros">
      <label>Buscar<input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Nome, categoria, SKU" /></label>
      <label>Categoria<select value={categoria} onChange={e => setCategoria(e.target.value)}><option value="">Todas</option>{categorias.map(c => <option key={c}>{c}</option>)}</select></label>
      <label>Nível<select value={nivel} onChange={e => setNivel(e.target.value)}><option value="">Todos</option>{Object.entries(NIVEIS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
    </div>
    <div className="stu-catalogo">
      {lista.map(x => { const v = x.publicada ?? x.rascunho; return <button key={x.id} className="card stu-item" onClick={() => abrir(x.id)}>
        <Miniatura v={v} />
        <b>{x.nome}</b>
        <span className="muted">{x.categoria} · {v && v.dimensoes_mm.map(fmt).join(' × ')} mm</span>
        <span className="stu-selos"><span className="status">{NIVEIS[v?.nivel] ?? v?.nivel}</span>{!x.publicada && <span className="status EM_APROVACAO">rascunho</span>}
          {x.publicada && <span className="muted">v{x.publicada.versao}</span>}</span>
      </button> })}
    </div>
    {!lista.length && <div className="vazio">Nada encontrado.</div>}
    {aberto && <DetalheItem item={aberto} aoMudar={it => { setAberto(it); carregar() }} aoFechar={() => setAberto(null)} />}
    {importar && <Importar aoFechar={() => setImportar(false)} aoImportar={it => { setImportar(false); setAberto(it); carregar() }} />}
    {licencas && <Licencas aoFechar={() => setLicencas(false)} />}
  </>
}

function DetalheItem({ item, aoMudar, aoFechar }: { item: any; aoMudar: (it: any) => void; aoFechar: () => void }) {
  const [erro, setErro] = useState('')
  const [lics, setLics] = useState<any[]>([])
  useEffect(() => { api<any[]>(`${S}/licencas`).then(setLics).catch(() => setLics([])) }, [])
  const rasc = item.versoes.find((v: any) => v.status === 'RASCUNHO')
  const vista = rasc ?? item.versoes.find((v: any) => v.status === 'PUBLICADA') ?? item.versoes[0]
  const fazer = (p: Promise<any>) => p.then(it => { aoMudar(it); setErro('') }).catch(e => setErro(e.message))
  const editar = (corpo: any) => fazer(api(`${S}/catalogo/versoes/${rasc.id}`, { method: 'PUT', body: corpo }))
  const miniatura = (png: Blob) => { const fd = new FormData(); fd.append('imagem', png, 'miniatura.jpg'); fazer(api(`${S}/catalogo/versoes/${vista.id}/miniatura`, { form: fd })) }
  return <Modal titulo={item.nome} onFechar={aoFechar}>
    {erro && <div className="erro">{erro}</div>}
    <div className="stu-detalhe">
      <Previa key={vista.id} v={vista} aoMiniatura={miniatura} />
      <div className="stu-detalhe-dados">
        <p className="muted">{item.categoria}{item.fabricante && ` · ${item.fabricante}`}{item.sku && ` · SKU ${item.sku}`}</p>
        {rasc && <>
          <h4>Rascunho da versão {rasc.versao}</h4>
          {rasc.medidas_origem && <fieldset className="stu-unidade"><legend>Em que unidade o arquivo foi feito?</legend>
            {(['m', 'cm', 'mm'] as const).map(u => <label key={u} className="stu-check"><input type="radio" name="un" checked={rasc.unidade_origem === u} onChange={() => editar({ unidade_origem: u })} />
              {u === 'm' ? 'Metros' : u === 'cm' ? 'Centímetros' : 'Milímetros'} → {(rasc.relatorio?.previa_mm?.[u] ?? []).map(fmt).join(' × ')} mm
              {rasc.relatorio?.unidade_sugerida === u && <small className="muted"> (sugerida)</small>}</label>)}
          </fieldset>}
          {rasc.relatorio && <p className="muted">{rasc.relatorio.malhas} malha(s), {rasc.relatorio.vertices.toLocaleString('pt-BR')} vértices · {rasc.relatorio.monobloco ? 'uma peça só: entra como estático (não abre portas)' : `${rasc.relatorio.pecas_com_nome} peças com nome: materiais por peça`}</p>}
          <label className="stu-campo">Licença<select value={rasc.licenca?.id ?? ''} onChange={e => e.target.value && editar({ licenca_id: +e.target.value })}>
            <option value="">— escolha —</option>{lics.map(l => <option key={l.id} value={l.id}>{l.nome}{l.uso_comercial ? '' : ' (sem uso comercial)'}</option>)}</select></label>
          <label className="stu-campo">Fonte (endereço)<input defaultValue={rasc.fonte_url ?? ''} key={`f${rasc.id}`} onBlur={e => e.target.value !== (rasc.fonte_url ?? '') && editar({ fonte_url: e.target.value })} /></label>
          <label className="stu-campo">Autor<input defaultValue={rasc.autor ?? ''} key={`a${rasc.id}`} onBlur={e => e.target.value !== (rasc.autor ?? '') && editar({ autor: e.target.value })} /></label>
          <label className="stu-campo">Medidas<select value={rasc.politica} onChange={e => editar({ politica: e.target.value })}>
            <option value="FIXO">Fixas (produto do fabricante)</option><option value="UNIFORME">Por igual (decoração)</option><option value="PARAMETRICO">Livres (genérico)</option></select></label>
          <div className="botoes"><button className="primario" onClick={() => fazer(api(`${S}/catalogo/versoes/${rasc.id}/publicar`, { method: 'POST' }))}>Publicar versão {rasc.versao}</button></div>
        </>}
        {!rasc && <div className="botoes"><button onClick={() => fazer(api(`${S}/catalogo/${item.id}/nova-versao`, { method: 'POST' }))}>Nova versão</button></div>}
        <h4>Versões</h4>
        <div className="tabela"><table><thead><tr><th>Versão</th><th>Situação</th><th>Medidas (mm)</th><th>Nível</th><th>Licença</th><th></th></tr></thead><tbody>
          {item.versoes.map((v: any) => <tr key={v.id}><td>{v.versao}</td><td>{STATUS[v.status]}</td><td>{v.dimensoes_mm.map(fmt).join(' × ')}</td>
            <td>{NIVEIS[v.nivel] ?? v.nivel}</td><td>{v.licenca?.nome ?? '—'}</td>
            <td>{v.status === 'PUBLICADA' && <button className="pequeno" onClick={() => fazer(api(`${S}/catalogo/versoes/${v.id}/retirar`, { method: 'POST' }))}>Retirar</button>}</td></tr>)}
        </tbody></table></div>
      </div>
    </div>
    <div className="botoes"><button onClick={aoFechar}>Fechar</button></div>
  </Modal>
}

function Importar({ aoFechar, aoImportar }: { aoFechar: () => void; aoImportar: (it: any) => void }) {
  const [arq, setArq] = useState<File | null>(null)
  const [f, setF] = useState({ nome: '', categoria: 'Outros', origem: 'IMPORTADA', fonte_url: '', autor: '', fabricante: '' })
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)
  const enviar = async () => {
    if (!arq) return
    setEnviando(true)
    try {
      const fd = new FormData(); fd.append('arquivo', arq)
      Object.entries(f).forEach(([k, v]) => fd.append(k, v))
      aoImportar(await api(`${S}/catalogo/importar`, { form: fd }))
    } catch (e: any) { setErro(e.message) } finally { setEnviando(false) }
  }
  return <Modal titulo="Importar modelo 3D (.glb)" onFechar={aoFechar} estreito>
    <p className="muted">O arquivo é conferido (sem links externos, até 40 MB). As medidas são lidas e você confirma a unidade antes de publicar. Peça única entra como estática.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="form">
      <label className="span4">Arquivo .glb<input type="file" accept=".glb,model/gltf-binary" onChange={e => { const a = e.target.files?.[0] ?? null; setArq(a); if (a && !f.nome) setF({ ...f, nome: a.name.replace(/\.glb$/i, '') }) }} /></label>
      <label className="span4">Nome<input value={f.nome} maxLength={150} onChange={e => setF({ ...f, nome: e.target.value })} /></label>
      <label className="span2">Categoria<input value={f.categoria} maxLength={120} onChange={e => setF({ ...f, categoria: e.target.value })} placeholder="Ex.: Sala/Estofados" /></label>
      <label className="span2">Origem<select value={f.origem} onChange={e => setF({ ...f, origem: e.target.value })}><option value="IMPORTADA">Biblioteca externa</option><option value="FABRICANTE">Fabricante</option><option value="PROPRIA">Produção própria</option></select></label>
      <label className="span2">Fonte (endereço)<input value={f.fonte_url} maxLength={300} onChange={e => setF({ ...f, fonte_url: e.target.value })} /></label>
      <label className="span2">Autor / fabricante<input value={f.autor} maxLength={120} onChange={e => setF({ ...f, autor: e.target.value })} /></label>
    </div>
    <div className="botoes"><button onClick={aoFechar}>Cancelar</button><button className="primario" disabled={!arq || f.nome.trim().length < 2 || enviando} onClick={enviar}>{enviando ? 'Conferindo…' : 'Importar'}</button></div>
  </Modal>
}

function Licencas({ aoFechar }: { aoFechar: () => void }) {
  const [lista, setLista] = useState<any[]>([])
  const [f, setF] = useState({ nome: '', url: '', uso_comercial: false, redistribuicao: false, atribuicao_obrigatoria: false, texto_atribuicao: '' })
  const [erro, setErro] = useState('')
  const carregar = () => api<any[]>(`${S}/licencas`).then(setLista).catch(e => setErro(e.message))
  useEffect(() => { carregar() }, [])
  return <Modal titulo="Licenças de modelos" onFechar={aoFechar}>
    <p className="muted">Registre a licença de cada fonte (ex.: CC0 da Poly Haven, termos do fabricante). Só licenças com uso comercial permitem publicar.</p>
    {erro && <div className="erro">{erro}</div>}
    <div className="tabela"><table><thead><tr><th>Licença</th><th>Uso comercial</th><th>Redistribuição</th><th>Atribuição</th></tr></thead><tbody>
      {lista.map(l => <tr key={l.id}><td>{l.url ? <a href={l.url} target="_blank" rel="noreferrer">{l.nome}</a> : l.nome}</td><td>{l.uso_comercial ? 'sim' : 'não'}</td>
        <td>{l.redistribuicao ? 'sim' : 'não'}</td><td>{l.atribuicao_obrigatoria ? (l.texto_atribuicao || 'obrigatória') : '—'}</td></tr>)}
    </tbody></table></div>
    <h4>Nova licença</h4>
    <div className="form">
      <label className="span2">Nome<input value={f.nome} maxLength={120} onChange={e => setF({ ...f, nome: e.target.value })} placeholder="Ex.: CC0 1.0" /></label>
      <label className="span2">Endereço dos termos<input value={f.url} maxLength={300} onChange={e => setF({ ...f, url: e.target.value })} /></label>
      <label className="span4 stu-check"><input type="checkbox" checked={f.uso_comercial} onChange={e => setF({ ...f, uso_comercial: e.target.checked })} /> Permite uso comercial</label>
      <label className="span4 stu-check"><input type="checkbox" checked={f.redistribuicao} onChange={e => setF({ ...f, redistribuicao: e.target.checked })} /> Permite redistribuir</label>
      <label className="span4 stu-check"><input type="checkbox" checked={f.atribuicao_obrigatoria} onChange={e => setF({ ...f, atribuicao_obrigatoria: e.target.checked })} /> Exige atribuição</label>
      {f.atribuicao_obrigatoria && <label className="span4">Texto de atribuição<input value={f.texto_atribuicao} maxLength={300} onChange={e => setF({ ...f, texto_atribuicao: e.target.value })} /></label>}
    </div>
    <div className="botoes"><button onClick={aoFechar}>Fechar</button>
      <button className="primario" disabled={f.nome.trim().length < 2} onClick={() => api(`${S}/licencas`, { body: f }).then(() => { setF({ ...f, nome: '', url: '' }); carregar() }).catch(e => setErro(e.message))}>Registrar</button></div>
  </Modal>
}
