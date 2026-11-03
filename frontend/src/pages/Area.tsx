// Visão geral de uma área: submódulos em blocos (bento), cada um com as telas que o perfil do usuário pode abrir.
import { Link, Navigate, useParams } from 'react-router-dom'
import { useNavegacao } from '../components/Casca'
import Icone from '../components/Icone'

export default function Area() {
  const { id } = useParams()
  const { areas, favoritos, alternarFavorito, recentes } = useNavegacao()
  const area = areas.find(a => a.id === id)
  if (!area) return <Navigate to="/" replace />
  const total = area.subs.reduce((s, sub) => s + sub.telas.length, 0)
  const rotasDaArea = new Set(area.subs.flatMap(s => s.telas.map(t => t[0])))
  const recentesDaArea = recentes.filter(r => rotasDaArea.has(r)).slice(0, 5)
  const nome = (rota: string) => area.subs.flatMap(s => s.telas).find(t => t[0] === rota)?.[1] ?? rota
  return (
    <>
      <div className="cabecalho-area">
        <Icone nome={area.icone} tamanho={28} />
        <div>
          <h1>{area.nome}</h1>
          <p>{area.resumo} <span className="contagem">· {total} tela{total > 1 ? 's' : ''} em {area.subs.length} submódulo{area.subs.length > 1 ? 's' : ''}</span></p>
        </div>
      </div>
      {recentesDaArea.length > 0 && (
        <div className="card" style={{ marginBottom: 14 }}>
          <div className="bloco-titulo">Usadas recentemente nesta área</div>
          <div className="chips">{recentesDaArea.map(r => <Link key={r} className="chip" to={r}>{nome(r)}</Link>)}</div>
        </div>
      )}
      <div className="bento">
        {area.subs.map((sub, i) => (
          <section key={sub.nome} className={`card area-cartao${area.subs.length % 3 === 1 && i === area.subs.length - 1 ? ' inteira' : ''}`}
            aria-labelledby={`sub-${i}`}>
            <h2 id={`sub-${i}`}>{sub.nome}</h2>
            <p>{sub.telas.length} tela{sub.telas.length > 1 ? 's' : ''}</p>
            <ul className="lista-links">
              {sub.telas.map(([rota, nomeTela]) => (
                <li key={rota} style={{ display: 'flex', alignItems: 'center' }}>
                  <Link to={rota} style={{ flex: 1 }}>{nomeTela}</Link>
                  <button className="favoritar" onClick={() => alternarFavorito(rota)} aria-pressed={favoritos.includes(rota)}
                    aria-label={`${favoritos.includes(rota) ? 'Tirar' : 'Pôr'} ${nomeTela} nos favoritos`}
                    title={favoritos.includes(rota) ? 'Tirar dos favoritos' : 'Adicionar aos favoritos'}>
                    <Icone nome="estrela" tamanho={15} cheio={favoritos.includes(rota)} />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  )
}
