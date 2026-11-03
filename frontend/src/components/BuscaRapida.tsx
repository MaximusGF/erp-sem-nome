// Busca universal (Ctrl+K ou "/"): telas por nome, submódulo e área (sem acento, em qualquer ordem) e, a partir de 3
// letras, registros — clientes e fornecedores, produtos e pedidos/notas — só dos cadastros que o perfil pode consultar.
// O backend aplica de novo a permissão e o escopo por registro; aqui só se decide o que perguntar.
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, brl, dataBR } from '../api'
import { useAuth } from '../auth'
import { Area, Local, normalizar } from '../navegacao'
import Icone from './Icone'

type Opcao = { chave: string; rotulo: string; contexto: string; destino: string; icone: string; grupo: string }

const documento = (v?: string | null) => {
  const d = (v ?? '').replace(/\D/g, '')
  if (d.length === 14) return d.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5')
  if (d.length === 11) return d.replace(/^(\d{3})(\d{3})(\d{3})(\d{2})$/, '$1.$2.$3-$4')
  return v ?? ''
}

export default function BuscaRapida({ telas, areas, favoritos, recentes, onFechar }: {
  telas: Local[]; areas: Area[]; favoritos: string[]; recentes: string[]; onFechar: () => void
}) {
  const navigate = useNavigate()
  const { pode } = useAuth()
  const [texto, setTexto] = useState('')
  const [ativo, setAtivo] = useState(0)
  const [registros, setRegistros] = useState<Opcao[]>([])
  const [buscando, setBuscando] = useState(false)
  const campo = useRef<HTMLInputElement>(null)
  const lista = useRef<HTMLUListElement>(null)
  const id = useId()

  const indice = useMemo(() => telas.map(l => ({ l, nome: normalizar(l.tela[1]), resto: normalizar(`${l.sub.nome} ${l.area.nome} ${l.tela[0]}`) })), [telas])
  const porRota = useMemo(() => new Map(telas.map(l => [l.tela[0], l])), [telas])
  const opcao = (l: Local, grupo: string): Opcao => ({ chave: `${grupo}${l.tela[0]}`, rotulo: l.tela[1], contexto: `${l.area.nome} › ${l.sub.nome}`,
    destino: l.tela[0], icone: l.area.icone, grupo })

  // só depende das permissões (não da identidade da função `pode`), para o efeito de busca não rodar à toa
  const permissoes = ['CAD_PARCEIROS', 'CAD_PRODUTOS', 'MOV_VENDA', 'MOV_COMPRA', 'MOV_ESTOQUE'].map(r => (pode(r) ? 1 : 0)).join('')
  const fontes = useMemo(() => [
    pode('CAD_PARCEIROS') && {
      grupo: 'Clientes e fornecedores', caminho: (q: string) => `/cadastros/parceiros?q=${q}&limit=5`,
      opcao: (p: any): Opcao => ({ chave: `parceiro${p.id}`, rotulo: p.nome, icone: 'cadastros', grupo: 'Clientes e fornecedores',
        contexto: [p.eh_cliente && 'Cliente', p.eh_fornecedor && 'Fornecedor', documento(p.cpf_cnpj), p.cidade && `${p.cidade}/${p.uf}`].filter(Boolean).join(' · '),
        destino: `/cadastros/parceiros?q=${encodeURIComponent(p.cpf_cnpj || p.nome)}` }),
    },
    pode('CAD_PRODUTOS') && {
      grupo: 'Produtos', caminho: (q: string) => `/cadastros/produtos?q=${q}&limit=5`,
      opcao: (p: any): Opcao => ({ chave: `produto${p.id}`, rotulo: `${p.codigo} — ${p.descricao}`, icone: 'estoque', grupo: 'Produtos',
        contexto: [p.unidade, p.ncm && `NCM ${p.ncm}`, p.preco_venda ? brl(p.preco_venda) : ''].filter(Boolean).join(' · '),
        destino: `/cadastros/produtos?q=${encodeURIComponent(p.codigo)}` }),
    },
    (pode('MOV_VENDA') || pode('MOV_COMPRA') || pode('MOV_ESTOQUE')) && {
      grupo: 'Pedidos e notas', caminho: (q: string) => `/movimentos?q=${q}&limit=5`,
      opcao: (m: any): Opcao => ({ chave: `mov${m.id}`, rotulo: `${m.tipo_descricao} ${m.numero ?? '(sem número)'}`, icone: 'comercial', grupo: 'Pedidos e notas',
        contexto: [m.parceiro_nome, dataBR(m.data_emissao), brl(m.valor_total)].filter(Boolean).join(' · '), destino: `/movimentos/${m.id}` }),
    },
  ].filter(Boolean) as { grupo: string; caminho: (q: string) => string; opcao: (x: any) => Opcao }[], [permissoes])  // eslint-disable-line react-hooks/exhaustive-deps

  // registros: a partir de 3 letras, 250 ms depois de parar de digitar; resposta velha é descartada
  useEffect(() => {
    const termo = texto.trim()
    if (termo.length < 3 || !fontes.length) { setRegistros([]); setBuscando(false); return }
    let valido = true
    setBuscando(true)
    const t = window.setTimeout(() => {
      Promise.all(fontes.map(f => api<any[]>(f.caminho(encodeURIComponent(termo))).then(xs => xs.slice(0, 5).map(f.opcao)).catch(() => [])))
        .then(grupos => { if (valido) { setRegistros(grupos.flat()); setBuscando(false) } })
    }, 250)
    return () => { valido = false; window.clearTimeout(t) }
  }, [texto, fontes])

  const opcoesTelas: Opcao[] = useMemo(() => {
    const q = normalizar(texto.trim())
    if (!q) {
      const fav = favoritos.map(r => porRota.get(r)).filter(Boolean).map(l => opcao(l!, 'Favoritos'))
      const rec = recentes.filter(r => !favoritos.includes(r)).map(r => porRota.get(r)).filter(Boolean).map(l => opcao(l!, 'Recentes'))
      const ars = areas.map(a => ({ chave: `area${a.id}`, rotulo: a.nome, contexto: 'Visão geral da área', destino: `/area/${a.id}`, icone: a.icone, grupo: 'Áreas' }))
      return [...fav, ...rec, ...ars]
    }
    const palavras = q.split(/\s+/)
    return indice
      .map(({ l, nome, resto }) => {
        let pontos = 0
        for (const p of palavras) {
          if (nome.startsWith(p)) pontos += 4
          else if (nome.includes(p)) pontos += 3
          else if (resto.includes(p)) pontos += 1
          else return null
        }
        return { l, pontos }
      })
      .filter((x): x is { l: Local; pontos: number } => x !== null)
      .sort((a, b) => b.pontos - a.pontos || a.l.tela[1].localeCompare(b.l.tela[1], 'pt-BR'))
      .slice(0, registros.length ? 25 : 60)
      .map(({ l }) => opcao(l, 'Telas'))
  }, [texto, indice, favoritos, recentes, areas, porRota, registros.length])
  const opcoes = useMemo(() => [...opcoesTelas, ...registros], [opcoesTelas, registros])

  useEffect(() => { campo.current?.focus() }, [])
  useEffect(() => { setAtivo(0) }, [texto])
  useEffect(() => { lista.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' }) }, [ativo])

  const ir = (o: Opcao | undefined) => { if (!o) return; onFechar(); navigate(o.destino) }
  const tecla = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setAtivo(a => Math.min(a + 1, opcoes.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setAtivo(a => Math.max(a - 1, 0)) }
    else if (e.key === 'Enter') { e.preventDefault(); ir(opcoes[ativo]) }
    else if (e.key === 'Escape') { e.preventDefault(); onFechar() }
  }

  let grupoAnterior = ''
  return (
    <div className="busca-rapida" onMouseDown={e => { if (e.target === e.currentTarget) onFechar() }}>
      <div className="busca-painel" role="dialog" aria-modal="true" aria-label="Busca universal">
        <div className="busca-campo">
          <Icone nome="busca" tamanho={20} />
          <input ref={campo} value={texto} onChange={e => setTexto(e.target.value)} onKeyDown={tecla}
            placeholder="Buscar tela, cliente, produto, pedido ou nota…" aria-label="Buscar telas e registros"
            role="combobox" aria-expanded="true" aria-controls={`${id}-lista`} aria-autocomplete="list"
            aria-activedescendant={opcoes[ativo] ? `${id}-${ativo}` : undefined} />
          <kbd>Esc</kbd>
        </div>
        <ul ref={lista} id={`${id}-lista`} className="busca-resultados" role="listbox" aria-label="Resultados">
          {opcoes.map((o, i) => {
            const cabecalho = o.grupo !== grupoAnterior ? <li className="busca-grupo" role="presentation" key={`g-${o.grupo}`}>{o.grupo}</li> : null
            grupoAnterior = o.grupo
            return [cabecalho,
              <li key={o.chave} id={`${id}-${i}`} role="option" aria-selected={i === ativo} onMouseEnter={() => setAtivo(i)} onClick={() => ir(o)}>
                <Icone nome={o.icone} />
                <span>{o.rotulo}</span>
                <span className="contexto">{o.contexto}</span>
              </li>]
          })}
        </ul>
        {buscando && <div className="busca-vazia" role="status">Procurando registros…</div>}
        {!buscando && opcoes.length === 0 && <div className="busca-vazia">Nada encontrado para “{texto}”. Tente outra palavra (ex.: “pagar”, “nota”, “férias”), um CNPJ ou um código de produto.</div>}
        <div className="busca-rodape"><span><kbd>↑</kbd> <kbd>↓</kbd> navegar</span><span><kbd>Enter</kbd> abrir</span><span><kbd>Esc</kbd> fechar</span>
          <span>{telas.length} telas{fontes.length ? ` · também busca ${fontes.map(f => f.grupo.toLowerCase()).join(', ')}` : ''}</span></div>
      </div>
    </div>
  )
}
