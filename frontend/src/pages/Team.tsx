import { Building2, ShieldCheck, UserCog, UserPlus } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { get, ROLE_LABEL, send, type TeamMember, type UserOption } from '../api'
import { useShell } from '../Layout'
import { Alert, fmtDate, initials, Loading, PageHead, Pill } from '../ui'

const OTHER: Record<string, string> = { RESPONSAVEL: 'VISUALIZADOR', VISUALIZADOR: 'RESPONSAVEL' }

export default function Team() {
  const { projectId } = useParams()
  const { project } = useShell()
  const [team, setTeam] = useState<TeamMember[]>()
  const [options, setOptions] = useState<UserOption[]>([])
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState<string>()

  const editable = !!project?.can_manage && (project.status === 'ACTIVE' || project.status === 'ARCHIVED')
  const load = useCallback(async () => {
    try {
      setTeam(await get<TeamMember[]>(`/projects/${projectId}/members`))
      if (editable) setOptions(await get<UserOption[]>(`/projects/${projectId}/eligible-users`))
    } catch (err) {
      setError((err as Error).message)
    }
  }, [projectId, editable])
  useEffect(() => {
    void load()
  }, [load])

  async function run(action: () => Promise<unknown>) {
    setError(undefined)
    try {
      await action()
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const d = new FormData(e.currentTarget)
    void run(async () => {
      await send('POST', `/projects/${projectId}/members`, { user_id: d.get('user_id'), role: d.get('role') })
      setAdding(false)
    })
  }

  if (!project || !team) return error ? <Alert tone="red">{error}</Alert> : <Loading />

  return (
    <>
      <PageHead
        title="Equipe do Projeto"
        lead="Usuários com papel neste projeto. Cada pessoa possui um único papel efetivo por projeto: Responsável ou Visualizador."
        actions={editable && (
          <>
            <Link className="btn" to={`/projetos/${projectId}/situacao`}>Situação do projeto</Link>
            <button type="button" className="btn primary" onClick={() => setAdding(!adding)}><UserPlus size={17} />Adicionar membro</button>
          </>
        )}
      />
      {error && <Alert tone="red">{error}</Alert>}
      {!editable && project.can_manage && <Alert tone="blue" title="Somente leitura">Projeto encerrado: a equipe não muda mais.</Alert>}

      {adding && (
        <form onSubmit={add} className="card form-panel" aria-label="Adicionar membro">
          <h2>Adicionar membro</h2>
          {options.length === 0 ? (
            <Alert tone="amber">Todas as pessoas vinculadas a {project.organization_name} já estão na equipe. Novas pessoas são vinculadas à organização por um Admin.</Alert>
          ) : (
            <div className="form-row">
              <label className="field">
                Pessoa
                <select name="user_id" required defaultValue="">
                  <option value="" disabled>Escolha…</option>
                  {options.map((u) => <option key={u.id} value={u.id}>{u.name} ({u.email})</option>)}
                </select>
              </label>
              <label className="field">
                Papel
                <select name="role" defaultValue="VISUALIZADOR">
                  {Object.entries(ROLE_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </label>
              <div className="choices">
                <button type="submit" className="btn primary">Adicionar</button>
                <button type="button" className="btn" onClick={() => setAdding(false)}>Cancelar</button>
              </div>
            </div>
          )}
        </form>
      )}

      <div className="card table-card">
        <table>
          <thead><tr><th>Membro</th><th>Papel</th><th>Desde</th>{editable && <th style={{ textAlign: 'right' }}>Ações</th>}</tr></thead>
          <tbody>
            {team.map((m) => (
              <tr key={m.user_id}>
                <td><div className="person"><span className="avatar">{initials(m.name)}</span><div><b>{m.name}</b><small>{m.email}</small></div></div></td>
                <td><Pill tone={m.role === 'RESPONSAVEL' ? 'teal' : 'neutral'}>{ROLE_LABEL[m.role]}</Pill></td>
                <td>{fmtDate(m.since, false)}</td>
                {editable && (
                  <td>
                    <div className="row-actions">
                      <button type="button" className="btn sm"
                        onClick={() => confirm(`Tornar ${m.name} ${ROLE_LABEL[OTHER[m.role]]}?`) &&
                          run(() => send('PATCH', `/projects/${projectId}/members/${m.user_id}`, { role: OTHER[m.role] }))}>
                        Tornar {ROLE_LABEL[OTHER[m.role]]}
                      </button>
                      <button type="button" className="btn sm danger"
                        onClick={() => confirm(`Remover ${m.name} da equipe?`) && run(() => send('DELETE', `/projects/${projectId}/members/${m.user_id}`))}>
                        Remover
                      </button>
                    </div>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card pad stack">
        <h2>Regras de papel</h2>
        <ul className="rules">
          <li><ShieldCheck size={16} />Um projeto Ativo ou Arquivado sempre precisa de ao menos um Responsável ativo.</li>
          <li><UserCog size={16} />Cada pessoa tem um único papel por vez neste projeto. Trocar o papel guarda o histórico.</li>
          <li><Building2 size={16} />Só é possível adicionar quem já pertence a {project.organization_name}.</li>
        </ul>
      </div>
    </>
  )
}
