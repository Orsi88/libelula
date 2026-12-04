import { Building2, Plus } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { get, send, type Org } from '../../api'
import { Alert, Empty, Loading, PageHead, Pill } from '../../ui'

export default function Organizations() {
  const navigate = useNavigate()
  const [orgs, setOrgs] = useState<Org[]>()
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState<string>()

  const load = () => get<Org[]>('/organizations').then(setOrgs).catch((e: Error) => setError(e.message))
  useEffect(() => {
    void load()
  }, [])

  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    setError(undefined)
    try {
      const org = await send<Org>('POST', '/organizations', { name: new FormData(form).get('name') })
      navigate(`/admin/organizacoes/${org.id}`)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <>
      <PageHead
        title="Organizações"
        lead="Empresas ou instituições que agrupam pessoas e projetos. Somente Admin cria, inativa e reativa organizações."
        actions={<button type="button" className="btn primary" onClick={() => setCreating(!creating)}><Plus size={17} />Nova organização</button>}
      />
      {error && <Alert tone="red">{error}</Alert>}
      {creating && (
        <form onSubmit={create} className="card form-panel" aria-label="Nova organização">
          <h2>Nova organização</h2>
          <div className="form-row">
            <label className="field">Nome<input name="name" required autoFocus /></label>
            <div className="choices">
              <button type="submit" className="btn primary">Criar organização</button>
              <button type="button" className="btn" onClick={() => setCreating(false)}>Cancelar</button>
            </div>
          </div>
        </form>
      )}
      {!orgs && !error && <Loading />}
      {orgs && (
        <div className="card table-card">
          {orgs.length === 0 ? (
            <Empty icon={Building2} title="Nenhuma organização ainda">Crie a primeira para vincular pessoas e abrir projetos.</Empty>
          ) : (
            <table>
              <thead><tr><th>Organização</th><th>Pessoas</th><th>Projetos</th><th>Status</th></tr></thead>
              <tbody>
                {orgs.map((o) => (
                  <tr key={o.id} className="link" onClick={() => navigate(`/admin/organizacoes/${o.id}`)}>
                    <td><div className="person"><span className="icon-tile"><Building2 size={18} /></span><b>{o.name}</b></div></td>
                    <td className="mono">{o.members}</td>
                    <td className="mono">{o.projects}</td>
                    <td>{o.status === 'ACTIVE' ? <Pill tone="green" dot>Ativa</Pill> : <Pill dot>Inativa</Pill>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </>
  )
}
