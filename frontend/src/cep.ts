// Consulta de CEP: devolve o endereço e o código IBGE do município para preencher o formulário. Quem consulta o ViaCEP
// (reserva: BrasilAPI) é o servidor do ERP, em /api/publico/cep: a política de segurança do site não deixa o navegador
// falar com outros domínios. Se o serviço não responder ou o CEP não existir, nada muda e a pessoa digita.
export type EnderecoCep = { logradouro: string; bairro: string; cidade: string; uf: string; codigo_ibge: string; complemento: string }

const consultas = new Map<string, Promise<EnderecoCep | null>>()

export function buscarCep(cep: unknown): Promise<EnderecoCep | null> {
  const d = String(cep ?? '').replace(/\D/g, '')
  if (d.length !== 8) return Promise.resolve(null)
  if (!consultas.has(d)) {
    consultas.set(d, fetch(`/api/publico/cep/${d}`)
      .then(r => {
        if (r.status === 404) return null
        if (!r.ok) throw new Error('CEP indisponível')  // 503/429: não guarda, tenta de novo depois
        return r.json()
      })
      .then(j => (!j ? null : {
        logradouro: j.logradouro ?? '', bairro: j.bairro ?? '', cidade: j.cidade ?? '', uf: j.uf ?? '',
        codigo_ibge: j.codigo_ibge ?? '', complemento: j.complemento ?? '',
      }))
      .catch(() => { consultas.delete(d); return null }))  // sem rede: tenta de novo na próxima vez
  }
  return consultas.get(d)!
}

/** Campos a gravar a partir do CEP: o CEP manda em logradouro, bairro, cidade, UF e IBGE; complemento só se vazio. */
export function enderecoDoCep(e: EnderecoCep, atual: Record<string, any>): Record<string, any> {
  return {
    ...(e.logradouro ? { logradouro: e.logradouro } : {}), ...(e.bairro ? { bairro: e.bairro } : {}),
    cidade: e.cidade, uf: e.uf, codigo_ibge: e.codigo_ibge,
    ...(!atual.complemento && e.complemento ? { complemento: e.complemento } : {}),
  }
}
