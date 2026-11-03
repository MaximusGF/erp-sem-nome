// Busca rápida de telas (Ctrl+K ou "/"): procura por nome da tela, submódulo e área, sem acento e em qualquer ordem.
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Area, Local, normalizar } from '../navegacao'
import Icone from './Icone'

type Opcao = { chave: string; rotulo: string; contexto: string; destino: string; icone: string; grupo: string }

export default function BuscaRapida({ telas, areas, favoritos, recentes, onFechar }: {
  telas: Local[]; areas: Area[]; favoritos: string[]; recentes: string[]; onFechar: () => void
}) {
  const navigate = useNavigate()
  const [texto, setTexto] = useState('')
  const [ativo, setAtivo] = useState(0)
  const campo = useRef<HTMLInputElement>(null)
  const lista = useRef<HTMLUListElement>(null)
  const id = useId()

  const indice = useMemo(() => telas.map(l => ({ l, nome: normalizar(l.tela[1]), resto: normalizar(`${l.sub.nome} ${l.area.nome} ${l.tela[0]}`) })), [telas])
  const porRota = useMemo(() => new Map(telas.map(l => [l.tela[0], l])), [telas])
  const opcao = (l: Local, grupo: string): Opcao => ({ chave: `${grupo}${l.tela[0]}`, rotulo: l.tela[1], contexto: `${l.area.nome} › ${l.sub.nome}`,
    destino: l.tela[0], icone: l.area.icone, grupo })

  const opcoes: Opcao[] = useMemo(() => {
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
      .slice(0, 60)
      .map(({ l }) => opcao(l, 'Telas'))
  }, [texto, indice, favoritos, recentes, areas, porRota])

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
      <div className="busca-painel" role="dialog" aria-modal="true" aria-label="Buscar tela">
        <div className="busca-campo">
          <Icone nome="busca" tamanho={20} />
          <input ref={campo} value={texto} onChange={e => setTexto(e.target.value)} onKeyDown={tecla} placeholder="Buscar tela, área ou assunto…"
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
        {opcoes.length === 0 && <div className="busca-vazia">Nenhuma tela encontrada para “{texto}”. Tente outra palavra (ex.: “pagar”, “nota”, “férias”).</div>}
        <div className="busca-rodape"><span><kbd>↑</kbd> <kbd>↓</kbd> navegar</span><span><kbd>Enter</kbd> abrir</span><span><kbd>Esc</kbd> fechar</span>
          <span>{telas.length} telas disponíveis para o seu perfil</span></div>
      </div>
    </div>
  )
}
