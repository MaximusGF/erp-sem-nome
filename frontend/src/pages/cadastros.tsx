import Cadastro, { type Campo, type Opcao } from '../components/Cadastro'
import { useEffect, useState } from 'react'
import { api, brl, dataBR, documento, num } from '../api'
import { useAuth } from '../auth'
import { useUfDaEmpresa } from '../empresa'
import { buscarCep, enderecoDoCep } from '../cep'

const simNao = (v: boolean) => (v ? 'Sim' : 'Não')
const op = (...pares: [string | number, string][]): Opcao[] => pares.map(([value, label]) => ({ value: String(value), label }))
const UFS = op(...'AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO'.split(' ').map(u => [u, u] as [string, string]))
const codDesc = (x: any) => `${x.codigo} - ${x.descricao}`
const fonte = (endpoint: string, rotulo = codDesc) => ({ endpoint, rotulo })
const contaAnalitica = fonte('/contabil/contas?analiticas=true')

function simples(titulo: string, endpoint: string, extra: Campo[] = []) {
  return () => (
    <Cadastro titulo={titulo} endpoint={endpoint} padrao={{}}
      colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }]}
      campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 },
        { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 }, ...extra]} />
  )
}

export const GruposEstoque = simples('Grupos de estoque', '/cadastros/grupos-estoque')
export const GruposParceiro = simples('Grupos de clientes e fornecedores', '/cadastros/grupos-parceiro')
export const Regioes = simples('Regiões', '/cadastros/regioes')
export const CentrosCusto = simples('Centros de custo', '/contabil/centros-custo',
  [{ key: 'ativo', label: 'Ativo', tipo: 'checkbox' }])
export const Departamentos = simples('Departamentos', '/folha/departamentos',
  [{ key: 'centro_custo_id', label: 'Centro de custo', fonte: fonte('/contabil/centros-custo') }])

export function Parceiros() {
  const uf = useUfDaEmpresa()  // UF sugerida = a da empresa (antes era SP fixo, mesmo para empresa de outro estado)
  return (
  <Cadastro titulo="Clientes e fornecedores" endpoint="/cadastros/parceiros"
    aoMudar={(campo, valor, f) => (campo === 'cep' ? buscarCep(valor).then(e => (e ? enderecoDoCep(e, f) : undefined)) : undefined)}
    padrao={{ tipo_pessoa: 'J', contribuinte_icms: '9', consumidor_final: true, eh_cliente: true, uf, limite_credito: 0,
      dias_tolerancia_atraso: 0, ativo: true }}
    colunas={[
      { key: 'nome', label: 'Nome / Razão social' }, { key: 'cpf_cnpj', label: 'CPF/CNPJ', formato: documento },
      { key: 'cidade', label: 'Cidade', formato: (v, r) => (v ? `${v}/${r.uf}` : r.uf) },
      { key: 'contribuinte_icms', label: 'Contribuinte' }, { key: 'eh_cliente', label: 'Cliente', formato: simNao },
      { key: 'eh_fornecedor', label: 'Fornecedor', formato: simNao },
      { key: 'limite_credito', label: 'Limite', num: true, formato: brl }, { key: 'ativo', label: 'Ativo', formato: simNao },
    ]}
    campos={[
      { key: 'tipo_pessoa', label: 'Pessoa', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['J', 'Jurídica'], ['F', 'Física']), grupo: 'Identificação' },
      { key: 'cpf_cnpj', label: 'CPF / CNPJ', obrigatorio: true, span: 1, grupo: 'Identificação' },
      { key: 'nome', label: 'Nome / Razão social', obrigatorio: true, grupo: 'Identificação' },
      { key: 'nome_fantasia', label: 'Nome fantasia', grupo: 'Identificação' },
      { key: 'eh_cliente', label: 'Cliente', tipo: 'checkbox', span: 1, grupo: 'Identificação' },
      { key: 'eh_fornecedor', label: 'Fornecedor', tipo: 'checkbox', span: 1, grupo: 'Identificação' },
      { key: 'ativo', label: 'Ativo', tipo: 'checkbox', span: 1, grupo: 'Identificação' },
      { key: 'contribuinte_icms', label: 'Indicador IE (NF-e)', tipo: 'select', numerico: true, obrigatorio: true, grupo: 'Fiscal',
        opcoes: op([1, '1 - Contribuinte ICMS'], [2, '2 - Contribuinte isento'], [9, '9 - Não contribuinte']) },
      { key: 'inscricao_estadual', label: 'Inscrição estadual', span: 1, grupo: 'Fiscal' },
      { key: 'consumidor_final', label: 'Consumidor final', tipo: 'checkbox', span: 1, grupo: 'Fiscal' },
      { key: 'email', label: 'E-mail', grupo: 'Contato' }, { key: 'telefone', label: 'Telefone', grupo: 'Contato' },
      { key: 'cep', label: 'CEP', span: 1, grupo: 'Endereço' }, { key: 'logradouro', label: 'Logradouro', span: 3, grupo: 'Endereço' },
      { key: 'numero', label: 'Número', span: 1, grupo: 'Endereço' }, { key: 'complemento', label: 'Complemento', span: 1, grupo: 'Endereço' },
      { key: 'bairro', label: 'Bairro', grupo: 'Endereço' }, { key: 'cidade', label: 'Cidade', grupo: 'Endereço' },
      { key: 'uf', label: 'UF', tipo: 'select', obrigatorio: true, span: 1, opcoes: UFS, grupo: 'Endereço' },
      { key: 'codigo_ibge', label: 'Cód. IBGE município', span: 1, grupo: 'Endereço' },
      { key: 'grupo_id', label: 'Grupo', fonte: fonte('/cadastros/grupos-parceiro'), grupo: 'Comercial e crédito' },
      { key: 'regiao_id', label: 'Região', fonte: fonte('/cadastros/regioes'), grupo: 'Comercial e crédito' },
      { key: 'limite_credito', label: 'Limite de crédito (0 = sem limite)', tipo: 'number', grupo: 'Comercial e crédito' },
      { key: 'dias_tolerancia_atraso', label: 'Bloquear se atraso > (dias, 0 = não)', tipo: 'number', grupo: 'Comercial e crédito' },
      { key: 'bloqueado', label: 'Bloqueado para venda a prazo', tipo: 'checkbox', span: 2, grupo: 'Comercial e crédito' },
    ]} />
  )
}

export const Produtos = () => (
  <Cadastro titulo="Produtos" endpoint="/cadastros/produtos"
    padrao={{ tipo: 'PRODUTO', unidade: 'UN', origem: '0', preco_venda: 0, custo: 0, controla_estoque: true, ativo: true }}
    colunas={[
      { key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'unidade', label: 'Un.' },
      { key: 'ncm', label: 'NCM' }, { key: 'grupo_id', label: 'Grupo' },
      { key: 'custo', label: 'Último custo', num: true, formato: v => num(v, 4) },
      { key: 'preco_venda', label: 'Preço de venda', num: true, formato: brl }, { key: 'ativo', label: 'Ativo', formato: simNao },
    ]}
    campos={[
      { key: 'codigo', label: 'Código', obrigatorio: true, span: 1, grupo: 'Identificação' },
      { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3, grupo: 'Identificação' },
      { key: 'tipo', label: 'Tipo', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['PRODUTO', 'Produto'], ['SERVICO', 'Serviço']), grupo: 'Identificação' },
      { key: 'unidade', label: 'Unidade', obrigatorio: true, span: 1, grupo: 'Identificação' },
      { key: 'grupo_id', label: 'Grupo de estoque', fonte: fonte('/cadastros/grupos-estoque'), grupo: 'Identificação' },
      { key: 'gtin', label: 'GTIN / EAN', grupo: 'Identificação' },
      { key: 'ativo', label: 'Ativo', tipo: 'checkbox', span: 1, grupo: 'Identificação' },
      { key: 'ncm', label: 'NCM', span: 1, grupo: 'Fiscal' }, { key: 'cest', label: 'CEST', span: 1, grupo: 'Fiscal' },
      { key: 'origem', label: 'Origem (CST A)', tipo: 'select', numerico: true, grupo: 'Fiscal', opcoes: op([0, '0 - Nacional'], [1, '1 - Estrangeira (importação direta)'],
        [2, '2 - Estrangeira (mercado interno)'], [3, '3 - Nacional, importação > 40%'], [4, '4 - Nacional, PPB'],
        [5, '5 - Nacional, importação ≤ 40%'], [6, '6 - Estrangeira sem similar (CAMEX)'], [7, '7 - Estrangeira int. sem similar'],
        [8, '8 - Nacional, importação > 70%']) },
      { key: 'custo', label: 'Último custo', tipo: 'number', span: 1, grupo: 'Preço e estoque' },
      { key: 'preco_venda', label: 'Preço de venda', tipo: 'number', span: 1, grupo: 'Preço e estoque' },
      { key: 'estoque_minimo', label: 'Estoque mínimo', tipo: 'number', span: 1, grupo: 'Preço e estoque' },
      { key: 'controla_estoque', label: 'Controla estoque', tipo: 'checkbox', span: 1, grupo: 'Preço e estoque' },
      { key: 'peso_liquido', label: 'Peso líquido (kg)', tipo: 'number', span: 1, grupo: 'Peso (NF-e e frete)' },
      { key: 'peso_bruto', label: 'Peso bruto (kg)', tipo: 'number', span: 1, grupo: 'Peso (NF-e e frete)' },
    ]} />
)

export const ProdutoFornecedor = () => (
  <Cadastro titulo="Produto x fornecedor (importação de XML)" endpoint="/cadastros/produtos-fornecedor" padrao={{ fator_conversao: 1 }}
    colunas={[{ key: 'parceiro_id', label: 'Fornecedor' }, { key: 'codigo_fornecedor', label: 'Código no fornecedor' },
      { key: 'produto_id', label: 'Produto' }, { key: 'fator_conversao', label: 'Fator', num: true }]}
    campos={[
      { key: 'parceiro_id', label: 'Fornecedor', obrigatorio: true, fonte: { endpoint: '/cadastros/parceiros?eh_fornecedor=true', rotulo: x => x.nome } },
      { key: 'codigo_fornecedor', label: 'Código do produto no fornecedor', obrigatorio: true },
      { key: 'produto_id', label: 'Produto', obrigatorio: true, fonte: fonte('/cadastros/produtos', x => `${x.codigo} - ${x.descricao}`) },
      { key: 'fator_conversao', label: 'Fator de conversão (qtd fornecedor x fator = nossa qtd)', tipo: 'number', obrigatorio: true },
    ]} />
)

export const Vendedores = () => (
  <Cadastro titulo="Vendedores" endpoint="/cadastros/vendedores" padrao={{ comissao_percentual: 0, desconto_maximo: 100, ativo: true }}
    colunas={[{ key: 'nome', label: 'Nome' }, { key: 'email', label: 'E-mail' }, { key: 'comissao_percentual', label: 'Comissão %', num: true },
      { key: 'desconto_maximo', label: 'Desconto máx. %', num: true }, { key: 'ativo', label: 'Ativo', formato: simNao }]}
    campos={[{ key: 'nome', label: 'Nome', obrigatorio: true }, { key: 'email', label: 'E-mail' },
      { key: 'comissao_percentual', label: 'Comissão %', tipo: 'number', span: 1 }, { key: 'desconto_maximo', label: 'Desconto máximo %', tipo: 'number', span: 1 },
      { key: 'ativo', label: 'Ativo', tipo: 'checkbox' }]} />
)

export const Condicoes = () => (
  <Cadastro titulo="Condições de pagamento" endpoint="/cadastros/condicoes-pagamento" padrao={{ dias: '0', meio_pagamento: '15', ativo: true }}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'dias', label: 'Dias das parcelas' },
      { key: 'meio_pagamento', label: 'Meio' }, { key: 'ativo', label: 'Ativo', formato: simNao }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'dias', label: 'Dias das parcelas (ex.: 0 ou 30,60,90)', obrigatorio: true },
      { key: 'meio_pagamento', label: 'Meio de pagamento (NF-e)', tipo: 'select', obrigatorio: true, opcoes: op(['01', '01 - Dinheiro'],
        ['02', '02 - Cheque'], ['03', '03 - Cartão de crédito'], ['04', '04 - Cartão de débito'], ['05', '05 - Crédito loja'],
        ['10', '10 - Vale alimentação'], ['15', '15 - Boleto'], ['16', '16 - Depósito'], ['17', '17 - PIX'],
        ['18', '18 - Transferência'], ['90', '90 - Sem pagamento'], ['99', '99 - Outros']) },
      { key: 'ativo', label: 'Ativo', tipo: 'checkbox' }]} />
)

export const Naturezas = () => (
  <Cadastro titulo="Naturezas financeiras" endpoint="/cadastros/naturezas" padrao={{ tipo: 'RECEITA', ativo: true }}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'tipo', label: 'Tipo' },
      { key: 'conta_contabil_id', label: 'Conta contábil' }, { key: 'ativo', label: 'Ativo', formato: simNao }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'tipo', label: 'Tipo', tipo: 'select', obrigatorio: true, opcoes: op(['RECEITA', 'Receita'], ['DESPESA', 'Despesa']) },
      { key: 'conta_contabil_id', label: 'Conta contábil (provisão de títulos manuais)', fonte: contaAnalitica },
      { key: 'ativo', label: 'Ativo', tipo: 'checkbox' }]} />
)

export const Locais = () => (
  <Cadastro titulo="Locais de estoque" endpoint="/estoque/locais" padrao={{ ativo: true }} semBusca
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'ativo', label: 'Ativo', formato: simNao }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'ativo', label: 'Ativo', tipo: 'checkbox' }]} />
)

export const ContasBancarias = () => (
  <Cadastro titulo="Contas e caixas" endpoint="/financeiro/contas" padrao={{ tipo: 'CONTA_CORRENTE', saldo_inicial: 0, ativa: true }} semBusca
    colunas={[{ key: 'descricao', label: 'Descrição' }, { key: 'tipo', label: 'Tipo' }, { key: 'codigo_banco', label: 'Banco' },
      { key: 'agencia', label: 'Agência' }, { key: 'conta', label: 'Conta' },
      { key: 'saldo', label: 'Saldo atual', num: true, formato: brl },
      { key: 'saldo_nao_compensado', label: 'Não compensado', num: true, formato: brl }, { key: 'ativa', label: 'Ativa', formato: simNao }]}
    campos={[{ key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'tipo', label: 'Tipo', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['CAIXA', 'Caixa'], ['CONTA_CORRENTE', 'Conta corrente'], ['APLICACAO', 'Aplicação']) },
      { key: 'codigo_banco', label: 'Banco (3 dígitos)', span: 1 }, { key: 'agencia', label: 'Agência', span: 1 }, { key: 'conta', label: 'Conta' },
      { key: 'saldo_inicial', label: 'Saldo inicial', tipo: 'number', span: 1 },
      { key: 'data_saldo_inicial', label: 'Data do saldo inicial', tipo: 'date', span: 1 },
      { key: 'conta_contabil_id', label: 'Conta contábil', fonte: contaAnalitica },
      { key: 'filial_id', label: 'Filial (vazio = todas)', fonte: fonte('/filiais', x => `${x.codigo} - ${x.razao_social}`) },
      { key: 'ativa', label: 'Ativa', tipo: 'checkbox' }]} />
)

// A filial é um estabelecimento da coligada: mesma raiz do CNPJ (8 primeiros dígitos) e mesma razão social. Ao escolher a
// coligada, a tela já preenche isso — o CNPJ inteiro quando o da coligada (a matriz, /0001) ainda não é de nenhuma filial,
// senão só a raiz para completar com o número do estabelecimento. A validação continua no backend.
export function Filiais() {
  const { me } = useAuth()
  const uf = useUfDaEmpresa()
  const [coligadas, setColigadas] = useState<any[]>([])
  const [filiais, setFiliais] = useState<any[]>([])
  const [salvaEm, setSalvaEm] = useState('')  // filial nova gravada em outra coligada: avisa onde ela está
  // /filiais grava sempre na empresa selecionada no topo (ignora a coligada do formulário); filial de outra coligada vai
  // pela rota própria do backend, que grava na coligada escolhida (só administrador)
  const outraColigada = (f: Record<string, any>) => f.coligada_id && String(f.coligada_id) !== String(me.coligada.id)
  const enderecoCriacao = (f: Record<string, any>) => (outraColigada(f) && me.usuario.admin ? `/coligadas/${f.coligada_id}/filiais` : '/filiais')
  const aoSalvar = (salvo: any, novo: boolean) => {
    const c = coligadas.find(x => x.id === salvo?.coligada_id)
    setSalvaEm(novo && salvo && salvo.coligada_id !== me.coligada.id ? `Filial ${salvo.codigo} — ${salvo.razao_social} salva na coligada “${c?.razao_social ?? salvo.coligada_id}”. `
      + 'Ela aparece nesta lista quando você seleciona essa empresa no topo.' : '')
  }
  useEffect(() => {
    api('/coligadas').then(setColigadas).catch(() => undefined)
    api('/filiais').then(setFiliais).catch(() => undefined)
  }, [])
  const digitos = (v: any) => String(v ?? '').replace(/\D/g, '')
  const aoMudar = (campo: string, valor: any, f: Record<string, any>) => {
    if (campo === 'cep') return buscarCep(valor).then(e => (e ? enderecoDoCep(e, f) : undefined))
    if (campo !== 'coligada_id' || !valor) return undefined
    const c = coligadas.find(x => String(x.id) === String(valor))
    if (!c?.cnpj) return undefined
    const cnpjColigada = digitos(c.cnpj)
    const raiz = cnpjColigada.slice(0, 8)
    const patch: Record<string, any> = {}
    if (digitos(f.cnpj).slice(0, 8) !== raiz) {
      const matrizEmUso = filiais.some(x => x.id !== f.id && digitos(x.cnpj) === cnpjColigada)
      patch.cnpj = matrizEmUso ? raiz : cnpjColigada
    }
    // regime tributário (CRT) e de PIS/COFINS são da empresa (mesma raiz de CNPJ): copia de uma filial que ela já tenha
    const irma = filiais.find(x => x.id !== f.id && String(x.coligada_id) === String(c.id))
    if (irma) Object.assign(patch, { crt: String(irma.crt), regime_pis_cofins: irma.regime_pis_cofins })
    // razão social vazia ou ainda a de outra coligada acompanha a coligada escolhida
    if (!f.razao_social || coligadas.some(x => x.razao_social === f.razao_social)) patch.razao_social = c.razao_social
    if (!f.nome_fantasia || coligadas.some(x => x.nome_fantasia && x.nome_fantasia === f.nome_fantasia)) patch.nome_fantasia = c.nome_fantasia ?? f.nome_fantasia
    return patch
  }
  // a lista é da empresa selecionada no topo: filial salva em outra coligada não aparece aqui até trocar a empresa
  const aviso = salvaEm ? <span role="status">{salvaEm}</span>
    : coligadas.length > 1
      ? <>A lista mostra as filiais de <strong>{me.coligada.nome}</strong>, a empresa selecionada no topo. Uma filial cadastrada em outra
        coligada fica salva e aparece aqui quando você troca a empresa no seletor do topo.</>
      : undefined
  // antes de enviar: a raiz do CNPJ digitado é a da coligada? (a mesma regra do backend, mas dizendo qual raiz é qual)
  const fmt = (d: string) => d.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5')
  const fmtRaiz = (d: string) => d.slice(0, 8).replace(/^(\d{2})(\d{3})(\d{3})$/, '$1.$2.$3')
  const validar = (f: Record<string, any>) => {
    const c = coligadas.find(x => String(x.id) === String(f.coligada_id))
    const original = f.id ? filiais.find(x => x.id === f.id) : null
    if (original && String(original.coligada_id) !== String(f.coligada_id))
      return 'Uma filial já cadastrada não muda de coligada (o CNPJ dela é dessa empresa). Volte a coligada original ou cadastre uma filial nova na outra coligada.'
    if (!f.id && outraColigada(f) && !me.usuario.admin)
      return `Para cadastrar filial da coligada “${c?.razao_social ?? f.coligada_id}”, selecione essa empresa no seletor do topo e abra o cadastro de novo.`
    const cnpj = digitos(f.cnpj)
    if (!c?.cnpj || cnpj.length < 8 || cnpj.slice(0, 8) === digitos(c.cnpj).slice(0, 8)) return null
    return `O CNPJ ${cnpj.length === 14 ? fmt(cnpj) : cnpj} começa com ${fmtRaiz(cnpj)}, mas a coligada “${c.razao_social}” foi cadastrada com o CNPJ ` +
      `${fmt(digitos(c.cnpj))} (raiz ${fmtRaiz(digitos(c.cnpj))}).\n\nFilial é um estabelecimento da mesma empresa, então os 8 primeiros dígitos ` +
      `precisam ser iguais. Se o CNPJ da filial está certo, ela é de outra empresa: cadastre-a na coligada dessa empresa, ou corrija o CNPJ ` +
      `da coligada em Administração do sistema → Coligadas.`
  }
  return <CadastroFiliais aoMudar={aoMudar} aviso={aviso} uf={uf} validar={validar} enderecoCriacao={enderecoCriacao} aoSalvar={aoSalvar} />
}

const CadastroFiliais = ({ aoMudar, aviso, uf, validar, enderecoCriacao, aoSalvar }: {
  aoMudar: (campo: string, valor: any, f: Record<string, any>) => Record<string, any> | Promise<Record<string, any> | undefined> | undefined
  aviso?: React.ReactNode; uf: string; validar: (f: Record<string, any>) => string | null
  enderecoCriacao: (f: Record<string, any>) => string; aoSalvar: (salvo: any, novo: boolean) => void
}) => (
  <Cadastro titulo="Filiais" endpoint="/filiais" aoMudar={aoMudar} aviso={aviso} validar={validar} enderecoCriacao={enderecoCriacao} aoSalvar={aoSalvar}
    padrao={{ crt: '3', regime_pis_cofins: 'CUMULATIVO', uf, ambiente_nfe: '2', ativa: true }}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'razao_social', label: 'Razão social' }, { key: 'cnpj', label: 'CNPJ', formato: documento },
      { key: 'uf', label: 'UF' }, { key: 'crt', label: 'CRT' }, { key: 'ativa', label: 'Ativa', formato: simNao }]}
    campos={[{ key: 'coligada_id', label: 'Coligada', obrigatorio: true, span: 2, fonte: fonte('/coligadas', x => `${x.codigo} - ${x.razao_social}`) },
      { key: 'ambiente_nfe', label: 'Ambiente NF-e', tipo: 'select', numerico: true, span: 2, opcoes: op([2, 'Homologação (teste)'], [1, 'Produção']) },
      { key: 'codigo', label: 'Código', obrigatorio: true, span: 1 },
      { key: 'cnpj', label: 'CNPJ', obrigatorio: true, span: 1, ajuda: 'Vem da coligada: os 8 primeiros dígitos são da empresa; complete com o estabelecimento (/0001 é a matriz) e o dígito.' },
      { key: 'razao_social', label: 'Razão social', obrigatorio: true }, { key: 'nome_fantasia', label: 'Nome fantasia' },
      { key: 'inscricao_estadual', label: 'Inscrição estadual', span: 1 }, { key: 'inscricao_municipal', label: 'Inscrição municipal', span: 1 },
      { key: 'crt', label: 'Regime (CRT)', tipo: 'select', numerico: true, obrigatorio: true,
        opcoes: op([1, '1 - Simples Nacional'], [2, '2 - Simples (excesso sublimite)'], [3, '3 - Regime normal']) },
      { key: 'regime_pis_cofins', label: 'PIS/COFINS', tipo: 'select', obrigatorio: true,
        opcoes: op(['CUMULATIVO', 'Cumulativo (Lucro Presumido)'], ['NAO_CUMULATIVO', 'Não cumulativo (Lucro Real)']) },
      { key: 'contribuinte_ipi', label: 'Contribuinte de IPI (indústria/equiparada)', tipo: 'checkbox', span: 2 },
      { key: 'cep', label: 'CEP', span: 1 }, { key: 'logradouro', label: 'Logradouro', span: 3 }, { key: 'numero', label: 'Número', span: 1 },
      { key: 'bairro', label: 'Bairro', span: 1 }, { key: 'cidade', label: 'Cidade', obrigatorio: true },
      { key: 'uf', label: 'UF', tipo: 'select', obrigatorio: true, span: 1, opcoes: UFS },
      { key: 'codigo_ibge', label: 'Cód. IBGE', obrigatorio: true, span: 1 },
      { key: 'telefone', label: 'Telefone' }, { key: 'email', label: 'E-mail' }, { key: 'ativa', label: 'Ativa', tipo: 'checkbox' }]} />
)

const CAMPOS_TIPO: Campo[] = [
  { key: 'codigo', label: 'Código (ex.: 2.2.01)', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
  { key: 'classe', label: 'Classe', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['COMPRA', 'Compra'], ['VENDA', 'Venda'], ['ESTOQUE', 'Estoque']) },
  { key: 'tipo_parceiro', label: 'Parceiro', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['CLIENTE', 'Cliente'], ['FORNECEDOR', 'Fornecedor'], ['NENHUM', 'Nenhum']) },
  { key: 'efeito_estoque', label: 'Estoque', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['NENHUM', 'Nenhum'], ['ENTRADA', 'Entrada'], ['SAIDA', 'Saída'], ['TRANSFERENCIA', 'Transferência']) },
  { key: 'efeito_financeiro', label: 'Financeiro', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['NENHUM', 'Nenhum'], ['RECEBER', 'A receber'], ['PAGAR', 'A pagar']) },
  { key: 'efeito_fiscal', label: 'Fiscal (livros)', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['NENHUM', 'Nenhum'], ['ENTRADA', 'Entrada'], ['SAIDA', 'Saída']) },
  { key: 'modelo', label: 'Modelo', tipo: 'select', span: 1, opcoes: op(['55', '55 - NF-e'], ['65', '65 - NFC-e']) },
  { key: 'serie', label: 'Série', span: 1 },
  { key: 'usa_preco', label: 'Preço sugerido', tipo: 'select', span: 1, opcoes: op(['VENDA', 'Preço de venda'], ['CUSTO', 'Último custo']) },
  { key: 'emite_nfe', label: 'Emite NF-e', tipo: 'checkbox', span: 1 },
  { key: 'documento_terceiro', label: 'Nota de terceiro', tipo: 'checkbox', span: 1 },
  { key: 'calcula_impostos', label: 'Calcula impostos', tipo: 'checkbox', span: 1 },
  { key: 'exige_aprovacao', label: 'Exige aprovação', tipo: 'checkbox', span: 1 },
  { key: 'verifica_credito', label: 'Analisa crédito', tipo: 'checkbox', span: 1 },
  { key: 'permite_estoque_negativo', label: 'Permite estoque negativo', tipo: 'checkbox', span: 1 },
  { key: 'devolucao', label: 'É devolução', tipo: 'checkbox', span: 1 }, { key: 'ativo', label: 'Ativo', tipo: 'checkbox', span: 1 },
  { key: 'tipo_destino_id', label: 'Faturar para (tipo destino)', fonte: fonte('/movimentos/tipos') },
  { key: 'tipo_origem_devolucao_id', label: 'Devolução de (tipo origem)', fonte: fonte('/movimentos/tipos') },
  { key: 'cfop_interno', label: 'CFOP interno (devoluções)', span: 1 }, { key: 'cfop_interestadual', label: 'CFOP interestadual', span: 1 },
  { key: 'natureza_operacao', label: 'Natureza da operação (NF-e)' },
  { key: 'natureza_id', label: 'Natureza financeira padrão', fonte: fonte('/cadastros/naturezas') },
]

export const TiposMovimento = () => (
  <Cadastro titulo="Tipos de movimento" endpoint="/movimentos/tipos" semBusca
    padrao={{ classe: 'VENDA', tipo_parceiro: 'CLIENTE', efeito_estoque: 'NENHUM', efeito_financeiro: 'NENHUM', efeito_fiscal: 'NENHUM',
      modelo: '55', serie: '1', usa_preco: 'VENDA', ativo: true }}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'classe', label: 'Classe' },
      { key: 'efeito_estoque', label: 'Estoque' }, { key: 'efeito_financeiro', label: 'Financeiro' }, { key: 'efeito_fiscal', label: 'Fiscal' },
      { key: 'emite_nfe', label: 'NF-e', formato: simNao }, { key: 'tipo_destino_id', label: 'Fatura para' }]}
    campos={CAMPOS_TIPO} />
)

export const RegrasFiscais = () => (
  <Cadastro titulo="Regras de tributação" endpoint="/fiscal/regras"
    padrao={{ operacao: 'SAIDA', prioridade: 0, red_bc_icms: 0, mva_st: 0, red_bc_st: 0, aliq_ipi: 0, ajusta_mva: true,
      credita_icms: true, credita_pis_cofins: true, p_cred_sn: 0, ativo: true }}
    colunas={[{ key: 'descricao', label: 'Descrição' }, { key: 'operacao', label: 'Operação' }, { key: 'ncm_prefixo', label: 'NCM' },
      { key: 'uf_destino', label: 'UF' }, { key: 'cfop_interno', label: 'CFOP int.' }, { key: 'cfop_interestadual', label: 'CFOP inter.' },
      { key: 'cst_icms', label: 'CST/CSOSN' }, { key: 'prioridade', label: 'Prior.', num: true }, { key: 'ativo', label: 'Ativa', formato: simNao }]}
    campos={[
      { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'operacao', label: 'Operação', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['SAIDA', 'Saída'], ['ENTRADA', 'Entrada']) },
      { key: 'tipo_movimento_id', label: 'Filtro: tipo de movimento', fonte: fonte('/movimentos/tipos') },
      { key: 'ncm_prefixo', label: 'Filtro: NCM (prefixo)', span: 1 },
      { key: 'uf_destino', label: 'Filtro: UF destino', tipo: 'select', span: 1, opcoes: UFS },
      { key: 'grupo_estoque_id', label: 'Filtro: grupo de estoque', fonte: fonte('/cadastros/grupos-estoque') },
      { key: 'contribuinte', label: 'Filtro: destinatário', tipo: 'select', numerico: true, span: 1, opcoes: op([1, 'Contribuinte'], [2, 'Isento'], [9, 'Não contribuinte']) },
      { key: 'prioridade', label: 'Prioridade', tipo: 'number', span: 1 },
      { key: 'cfop_interno', label: 'CFOP interno', obrigatorio: true, span: 1 }, { key: 'cfop_interestadual', label: 'CFOP interestadual', obrigatorio: true, span: 1 },
      { key: 'cst_icms', label: 'CST (2 díg.) ou CSOSN (3 díg.)', obrigatorio: true, span: 1 },
      { key: 'aliq_icms', label: 'Alíq. ICMS (vazio = automática)', tipo: 'number', span: 1 },
      { key: 'red_bc_icms', label: 'Redução BC ICMS %', tipo: 'number', span: 1 },
      { key: 'mva_st', label: 'MVA ST %', tipo: 'number', span: 1 }, { key: 'aliq_icms_st', label: 'Alíq. ICMS-ST', tipo: 'number', span: 1 },
      { key: 'red_bc_st', label: 'Redução BC ST %', tipo: 'number', span: 1 },
      { key: 'cst_ipi', label: 'CST IPI', span: 1 }, { key: 'aliq_ipi', label: 'Alíq. IPI', tipo: 'number', span: 1 },
      { key: 'cst_pis', label: 'CST PIS', span: 1 }, { key: 'aliq_pis', label: 'Alíq. PIS (vazio = regime)', tipo: 'number', span: 1 },
      { key: 'cst_cofins', label: 'CST COFINS', span: 1 }, { key: 'aliq_cofins', label: 'Alíq. COFINS', tipo: 'number', span: 1 },
      { key: 'p_cred_sn', label: 'Crédito Simples % (CSOSN 101)', tipo: 'number', span: 1 },
      { key: 'ajusta_mva', label: 'MVA ajustada', tipo: 'checkbox', span: 1 },
      { key: 'credita_icms', label: 'Credita ICMS', tipo: 'checkbox', span: 1 }, { key: 'credita_pis_cofins', label: 'Credita PIS/COFINS', tipo: 'checkbox', span: 1 },
      { key: 'ativo', label: 'Ativa', tipo: 'checkbox', span: 1 },
    ]} />
)

// Subconta herda da conta superior (o código sem o último nível: 1.1.03 → 1.1) o grupo — que o backend exige igual —, a
// natureza e a linha da DRE; a tela preenche isso ao digitar o código. Continua editável e a validação segue no backend.
export function PlanoContas() {
  const [contas, setContas] = useState<any[]>([])
  useEffect(() => { api('/contabil/contas').then(setContas).catch(() => undefined) }, [])
  const aoMudar = (campo: string, valor: any, f: Record<string, any>) => {
    if (campo !== 'codigo') return undefined
    const partes = String(valor ?? '').trim().split('.').filter(Boolean)
    if (partes.length < 2) return undefined
    const pai = contas.find(c => c.codigo === partes.slice(0, -1).join('.') && c.id !== f.id)
    if (!pai) return undefined
    return { grupo: pai.grupo, natureza: pai.natureza, ...(pai.grupo_dre ? { grupo_dre: pai.grupo_dre } : {}) }
  }
  return <CadastroPlanoContas aoMudar={aoMudar} />
}

const CadastroPlanoContas = ({ aoMudar }: { aoMudar: (campo: string, valor: any, f: Record<string, any>) => Record<string, any> | undefined }) => (
  <Cadastro titulo="Plano de contas" endpoint="/contabil/contas" aoMudar={aoMudar} padrao={{ tipo: 'ANALITICA', natureza: 'DEVEDORA', grupo: 'ATIVO', ativo: true }}
    colunas={[{ key: 'codigo', label: 'Código', formato: (v, r) => <span style={{ paddingLeft: (r.nivel - 1) * 14, fontWeight: r.tipo === 'SINTETICA' ? 600 : 400 }}>{v}</span> },
      { key: 'descricao', label: 'Descrição' }, { key: 'tipo', label: 'Tipo' }, { key: 'natureza', label: 'Natureza' },
      { key: 'grupo', label: 'Grupo' }, { key: 'grupo_dre', label: 'DRE' }]}
    campos={[{ key: 'codigo', label: 'Código (níveis separados por ponto)', obrigatorio: true, span: 1,
      ajuda: 'Grupo, natureza e linha da DRE vêm da conta superior (1.1 para 1.1.03), que precisa ser sintética.' },
      { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'tipo', label: 'Tipo', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['SINTETICA', 'Sintética'], ['ANALITICA', 'Analítica']) },
      { key: 'natureza', label: 'Natureza', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['DEVEDORA', 'Devedora'], ['CREDORA', 'Credora']) },
      { key: 'grupo', label: 'Grupo', tipo: 'select', obrigatorio: true, opcoes: op(['ATIVO', 'Ativo'], ['PASSIVO', 'Passivo'],
        ['PATRIMONIO_LIQUIDO', 'Patrimônio líquido'], ['RECEITA', 'Receita'], ['CUSTO', 'Custo'], ['DESPESA', 'Despesa']) },
      { key: 'grupo_dre', label: 'Linha da DRE', tipo: 'select', opcoes: op(['RECEITA_BRUTA', 'Receita bruta'], ['DEDUCOES', 'Deduções'],
        ['CUSTOS', 'Custos'], ['DESPESAS_OPERACIONAIS', 'Despesas operacionais'], ['RESULTADO_FINANCEIRO', 'Resultado financeiro'], ['IR_CSLL', 'IR/CSLL']) },
      { key: 'codigo_referencial', label: 'Código referencial (ECD)' },
      { key: 'exige_centro_custo', label: 'Exige centro de custo', tipo: 'checkbox' }, { key: 'ativo', label: 'Ativa', tipo: 'checkbox' }]} />
)

export const Historicos = () => (
  <Cadastro titulo="Históricos padrão" endpoint="/contabil/historicos" padrao={{}}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'texto', label: 'Texto' }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'texto', label: 'Texto', obrigatorio: true, span: 3 }]} />
)

const CAMPOS_EVENTO = op(...['TOTAL', 'PRODUTOS', 'CUSTO', 'ICMS', 'ICMS_ST', 'IPI', 'PIS', 'COFINS', 'DIFAL', 'FRETE', 'DESCONTO',
  'ICMS_CREDITO', 'PIS_CREDITO', 'COFINS_CREDITO'].map(c => [c, c] as [string, string]))
const PARAMS = op(...['CLIENTES', 'FORNECEDORES'].map(c => [c, c] as [string, string]))

export const EventosContabeis = () => (
  <Cadastro titulo="Eventos de integração contábil" endpoint="/contabil/eventos" semBusca padrao={{ sequencia: 1, historico: '{tipo} {numero} - {parceiro}' }}
    colunas={[{ key: 'tipo_movimento_id', label: 'Tipo de movimento' }, { key: 'sequencia', label: 'Seq.' }, { key: 'campo', label: 'Valor' },
      { key: 'conta_debito_id', label: 'Débito', formato: (v, r) => r.debito_parametro ?? v },
      { key: 'conta_credito_id', label: 'Crédito', formato: (v, r) => r.credito_parametro ?? v }]}
    campos={[{ key: 'tipo_movimento_id', label: 'Tipo de movimento', obrigatorio: true, fonte: fonte('/movimentos/tipos') },
      { key: 'sequencia', label: 'Sequência', tipo: 'number', span: 1 },
      { key: 'campo', label: 'Valor do documento', tipo: 'select', obrigatorio: true, span: 1, opcoes: CAMPOS_EVENTO },
      { key: 'conta_debito_id', label: 'Conta de débito', fonte: contaAnalitica },
      { key: 'debito_parametro', label: 'ou parâmetro de débito', tipo: 'select', opcoes: PARAMS },
      { key: 'conta_credito_id', label: 'Conta de crédito', fonte: contaAnalitica },
      { key: 'credito_parametro', label: 'ou parâmetro de crédito', tipo: 'select', opcoes: PARAMS },
      { key: 'historico', label: 'Histórico ({tipo} {numero} {parceiro})', span: 4 }]} />
)

export const GruposPatrimoniais = () => (
  <Cadastro titulo="Grupos patrimoniais" endpoint="/patrimonio/grupos" padrao={{}}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'taxa_anual', label: 'Taxa anual %', num: true }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 2 },
      { key: 'taxa_anual', label: 'Taxa de depreciação anual %', tipo: 'number', obrigatorio: true, span: 1 },
      { key: 'conta_ativo_id', label: 'Conta do ativo', fonte: contaAnalitica },
      { key: 'conta_depreciacao_acumulada_id', label: 'Conta depreciação acumulada', fonte: contaAnalitica },
      { key: 'conta_despesa_id', label: 'Conta despesa de depreciação', fonte: contaAnalitica }]} />
)

export const Cargos = () => (
  <Cadastro titulo="Cargos" endpoint="/folha/cargos" padrao={{ piso_salarial: 0 }}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'cbo', label: 'CBO' },
      { key: 'piso_salarial', label: 'Piso', num: true, formato: brl }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'cbo', label: 'CBO (6 dígitos)', obrigatorio: true, span: 1 }, { key: 'piso_salarial', label: 'Piso salarial', tipo: 'number', span: 1 }]} />
)

export const EventosFolha = () => (
  <Cadastro titulo="Eventos da folha (verbas)" endpoint="/folha/eventos" semBusca somenteLeitura={r => r.sistema}
    padrao={{ tipo: 'PROVENTO', forma: 'VALOR', fator: 1, incide_inss: true, incide_irrf: true, incide_fgts: true }}
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'tipo', label: 'Tipo' }, { key: 'forma', label: 'Forma' },
      { key: 'fator', label: 'Fator', num: true }, { key: 'incide_inss', label: 'INSS', formato: simNao }, { key: 'incide_irrf', label: 'IRRF', formato: simNao },
      { key: 'incide_fgts', label: 'FGTS', formato: simNao }, { key: 'sistema', label: 'Sistema', formato: simNao }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 },
      { key: 'tipo', label: 'Tipo', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['PROVENTO', 'Provento'], ['DESCONTO', 'Desconto'], ['INFORMATIVO', 'Informativo']) },
      { key: 'forma', label: 'Forma de cálculo', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['VALOR', 'Valor informado'], ['HORA', 'Horas x valor-hora x fator'],
        ['DIA', 'Dias x salário/30 x fator'], ['PERCENTUAL', '% do salário x fator']) },
      { key: 'fator', label: 'Fator (ex.: 1,5)', tipo: 'number', span: 1 },
      { key: 'incide_inss', label: 'Incide INSS', tipo: 'checkbox', span: 1 }, { key: 'incide_irrf', label: 'Incide IRRF', tipo: 'checkbox', span: 1 },
      { key: 'incide_fgts', label: 'Incide FGTS', tipo: 'checkbox', span: 1 }, { key: 'incide_dsr', label: 'Gera DSR', tipo: 'checkbox', span: 1 }]} />
)

export const Feriados = () => (
  <Cadastro titulo="Feriados estaduais e municipais" endpoint="/folha/feriados" semBusca padrao={{}}
    colunas={[{ key: 'data', label: 'Data', formato: dataBR }, { key: 'descricao', label: 'Descrição' }]}
    campos={[{ key: 'data', label: 'Data', tipo: 'date', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 3 }]} />
)

export const Funcionarios = () => (
  <Cadastro titulo="Funcionários" endpoint="/folha/funcionarios" somenteLeitura={r => r.situacao === 'DEMITIDO'}
    padrao={{ sexo: 'M', tipo_contrato: 'INDETERMINADO', tipo_salario: 'MENSALISTA', horas_mensais: 220, dependentes_irrf: 0,
      vale_transporte: 0, percentual_adiantamento: 0, insalubridade_grau: '0', saldo_fgts_anterior: 0 }}
    colunas={[{ key: 'matricula', label: 'Matrícula' }, { key: 'nome', label: 'Nome' }, { key: 'cargo_id', label: 'Cargo' },
      { key: 'data_admissao', label: 'Admissão', formato: dataBR }, { key: 'salario', label: 'Salário', num: true, formato: brl },
      { key: 'situacao', label: 'Situação' }]}
    campos={[{ key: 'matricula', label: 'Matrícula', obrigatorio: true, span: 1 }, { key: 'nome', label: 'Nome', obrigatorio: true, span: 3 },
      { key: 'cpf', label: 'CPF', obrigatorio: true, span: 1 }, { key: 'pis', label: 'PIS/PASEP/NIT', obrigatorio: true, span: 1 },
      { key: 'data_nascimento', label: 'Nascimento', tipo: 'date', obrigatorio: true, span: 1 },
      { key: 'sexo', label: 'Sexo', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['M', 'Masculino'], ['F', 'Feminino']) },
      { key: 'data_admissao', label: 'Admissão', tipo: 'date', obrigatorio: true, span: 1 },
      { key: 'tipo_contrato', label: 'Contrato', tipo: 'select', obrigatorio: true, span: 1, opcoes: op(['INDETERMINADO', 'Prazo indeterminado'], ['EXPERIENCIA', 'Experiência'], ['APRENDIZ', 'Aprendiz']) },
      { key: 'data_fim_experiencia', label: 'Fim da experiência', tipo: 'date', span: 1 },
      { key: 'cargo_id', label: 'Cargo', obrigatorio: true, span: 1, fonte: fonte('/folha/cargos') },
      { key: 'departamento_id', label: 'Departamento', obrigatorio: true, fonte: fonte('/folha/departamentos') },
      { key: 'tipo_salario', label: 'Tipo de salário', tipo: 'select', span: 1, opcoes: op(['MENSALISTA', 'Mensalista'], ['HORISTA', 'Horista (valor-hora)']) },
      { key: 'salario', label: 'Salário', tipo: 'number', obrigatorio: true, span: 1 },
      { key: 'horas_mensais', label: 'Horas mensais', tipo: 'number', span: 1 },
      { key: 'dependentes_irrf', label: 'Dependentes IRRF', tipo: 'number', span: 1 },
      { key: 'vale_transporte', label: 'Custo mensal do VT', tipo: 'number', span: 1 },
      { key: 'percentual_adiantamento', label: 'Adiantamento %', tipo: 'number', span: 1 },
      { key: 'insalubridade_grau', label: 'Insalubridade', tipo: 'select', numerico: true, span: 1, opcoes: op([0, 'Não'], [10, 'Mínimo 10%'], [20, 'Médio 20%'], [40, 'Máximo 40%']) },
      { key: 'periculosidade', label: 'Periculosidade 30%', tipo: 'checkbox', span: 1 },
      { key: 'banco', label: 'Banco', span: 1 }, { key: 'agencia', label: 'Agência', span: 1 }, { key: 'conta', label: 'Conta', span: 1 },
      { key: 'saldo_fgts_anterior', label: 'Saldo FGTS anterior (implantação)', tipo: 'number', span: 1 }]} />
)

export const TiposDocumento = () => (
  <Cadastro titulo="Tipos de documento (financeiro)" endpoint="/financeiro/tipos-documento" padrao={{ aplicacao: 'AMBOS', ativo: true }} semBusca
    colunas={[{ key: 'codigo', label: 'Código' }, { key: 'descricao', label: 'Descrição' }, { key: 'aplicacao', label: 'Aplicação' },
      { key: 'ativo', label: 'Ativo', formato: simNao }]}
    campos={[{ key: 'codigo', label: 'Código', obrigatorio: true, span: 1 }, { key: 'descricao', label: 'Descrição', obrigatorio: true, span: 2 },
      { key: 'aplicacao', label: 'Aplicação', tipo: 'select', span: 1, opcoes: op(['AMBOS', 'Ambos'], ['PAGAR', 'Pagar'], ['RECEBER', 'Receber']) },
      { key: 'ativo', label: 'Ativo', tipo: 'checkbox' }]} />
)

const PARAMS_FIN: [string, string, 'number' | 'checkbox' | 'select'][] = [
  ['juros_mes_padrao', 'Juros padrão ao mês (%)', 'number'], ['multa_padrao', 'Multa padrão (%)', 'number'],
  ['dias_carencia_padrao', 'Dias de carência', 'number'], ['calcula_encargos', 'Sugerir juros/multa na baixa', 'checkbox'],
  ['fluxo_por_previsao', 'Fluxo de caixa pela previsão de baixa', 'checkbox'],
  ['contabiliza_baixa_por', 'Data de contabilização da baixa', 'select'],
  ['permite_baixa_futura', 'Permitir baixa com data futura', 'checkbox'], ['exige_natureza', 'Exigir natureza no título', 'checkbox'],
  ['aprova_estorno', 'Estorno de baixa exige aprovação', 'checkbox'],
  ['aprova_acordo', 'Renegociação (acordo) exige aprovação', 'checkbox'],
  ['aprova_baixa_lote', 'Baixa em lote exige aprovação', 'checkbox'],
  ['aprova_titulo_acima', 'Título manual acima deste valor exige aprovação (vazio = não exige)', 'number'],
  ['bloquear_duplicidade', 'Bloquear título possivelmente duplicado (senão só alerta)', 'checkbox'],
]

export function ParametrosFinanceiros() {
  const [p, setP] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  useEffect(() => { api('/financeiro/parametros').then(setP).catch(e => setErro(e.message)) }, [])
  const salvar = async (e: React.FormEvent) => {
    e.preventDefault()
    setMsg(''); setErro('')
    try {
      const corpo = { ...p, juros_mes_padrao: Number(p.juros_mes_padrao), multa_padrao: Number(p.multa_padrao),
        dias_carencia_padrao: Number(p.dias_carencia_padrao),
        aprova_titulo_acima: p.aprova_titulo_acima === '' || p.aprova_titulo_acima == null ? null : Number(p.aprova_titulo_acima) }
      await api('/financeiro/parametros', { method: 'PUT', body: corpo })
      setMsg('Parâmetros salvos.')
    } catch (e: any) { setErro(e.message) }
  }
  if (!p) return <div className="topo"><h1>Parâmetros do financeiro</h1></div>
  return (
    <>
      <div className="topo"><h1>Parâmetros do financeiro</h1></div>
      {erro && <div className="erro">{erro}</div>}{msg && <div className="ok">{msg}</div>}
      <form className="card form" style={{ maxWidth: 680 }} onSubmit={salvar}>
        {PARAMS_FIN.map(([k, label, tipo]) => tipo === 'checkbox' ? (
          <label key={k} className="span2 check"><input type="checkbox" checked={!!p[k]} onChange={e => setP({ ...p, [k]: e.target.checked })} />{label}</label>
        ) : tipo === 'select' ? (
          <label key={k} className="span2">{label}
            <select value={p[k]} onChange={e => setP({ ...p, [k]: e.target.value })}>
              <option value="DATA_BAIXA">Data da baixa</option><option value="DATA_ATUAL">Data atual do sistema</option></select></label>
        ) : (
          <label key={k} className="span2">{label}<input type="number" step="0.0001" value={p[k] ?? ''} onChange={e => setP({ ...p, [k]: e.target.value })} /></label>
        ))}
        <div className="span4 botoes"><button className="primario">Salvar</button></div>
      </form>
    </>
  )
}
