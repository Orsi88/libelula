import { Plus } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { get, send, type UserRow } from '../../api'
import { useSession } from '../../session'
import { Alert, initials, Loading, PageHead, Pill } from '../../ui'
import { TemporaryPassword } from './TemporaryPassword'

export default function Users() {
  const { me } = useSession()
  const [users, setUsers] = useState<UserRow[]>()
  const [error, setError] = useState<string>()
  const [issued, setIssued] = useState<UserRow>()
  const [creating, setCreating] = useState(false)

  const load = () => get<UserRow[]>('/users').then(setUsers).catch((e: Error) => setError(e.message))
  useEffect(() => {
    void load()
  }, [])

  async function act(run: () => Promise<UserRow>) {
    setError(undefined)
    try {
      const user = await run()
      if (user?.temporary_password) setIssued(user)
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const data = new FormData(e.currentTarget)
    void act(async () => {
      const user = await send<UserRow>('POST', '/users', {
        email: data.get('email'), name: data.get('name'), is_admin: data.get('is_admin') === 'on',
      })
      setCreating(false)
      return user
    })
  }

  const patch = (u: UserRow, body: object) => act(() => send<UserRow>('PATCH', `/users/${u.id}`, body))

  return (
    <>
      <PageHead
        title="Usuários"
        lead="Não existe cadastro público. Somente Admin cadastra, inativa e reativa usuários, e atribui ou remove o perfil Admin."
        actions={<button type="button" className="btn primary" onClick={() => setCreating(!creating)}><Plus size={17} />Cadastrar usuário</button>}
      />
      {issued && <TemporaryPassword user={issued} onClose={() => setIssued(undefined)} />}
      {error && <Alert tone="red">{error}</Alert>}

      {creating && (
        <form onSubmit={create} className="card form-panel" aria-label="Novo usuário">
          <h2>Cadastrar usuário</h2>
          <div className="form-row">
            <label className="field">Nome<input name="name" required autoFocus /></label>
            <label className="field">E-mail<input name="email" type="email" required /></label>
            <label className="check"><input name="is_admin" type="checkbox" /> Perfil Admin</label>
          </div>
          <p className="muted">Uma senha temporária é gerada e aparece uma única vez. Depois, vincule a pessoa a uma organização.</p>
          <div className="choices">
            <button type="submit" className="btn primary">Cadastrar</button>
            <button type="button" className="btn" onClick={() => setCreating(false)}>Cancelar</button>
          </div>
        </form>
      )}

      {!users && !error && <Loading />}
      {users && (
        <div className="card table-card">
          <table>
            <thead><tr><th>Usuário</th><th>Organizações</th><th>Perfil</th><th>Status</th><th style={{ textAlign: 'right' }}>Ações</th></tr></thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td><div className="person"><span className="avatar light">{initials(u.name)}</span><div><b>{u.name}{u.id === me?.id && ' (você)'}</b><small>{u.email}</small></div></div></td>
                  <td className={u.organizations.length ? '' : 'faint'}>{u.organizations.join(' · ') || 'Nenhuma'}</td>
                  <td>{u.is_admin ? <Pill tone="teal">Admin</Pill> : <span className="faint">—</span>}</td>
                  <td>
                    {u.status !== 'ACTIVE' ? <Pill dot>Inativo</Pill>
                      : u.must_change_password ? <Pill tone="amber" dot>Senha temporária</Pill>
                        : <Pill tone="green" dot>Ativo</Pill>}
                  </td>
                  <td>
                    <div className="row-actions">
                      {u.status === 'ACTIVE' ? (
                        <>
                          <button type="button" className="btn sm" onClick={() => patch(u, { is_admin: !u.is_admin })}>
                            {u.is_admin ? 'Remover Admin' : 'Tornar Admin'}
                          </button>
                          <button type="button" className="btn sm danger"
                            onClick={() => confirm(`Inativar ${u.name}? A pessoa perde o acesso na hora.`) && patch(u, { status: 'INACTIVE' })}>
                            Inativar
                          </button>
                        </>
                      ) : (
                        <button type="button" className="btn sm"
                          onClick={() => confirm(`Reativar ${u.name}? Uma senha temporária nova será gerada.`) && patch(u, { status: 'ACTIVE' })}>
                          Reativar
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
