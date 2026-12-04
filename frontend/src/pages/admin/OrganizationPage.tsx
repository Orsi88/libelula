import { Building2, Layers, Plus, Power } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { get, PROJECT_STATUS, send, type Org, type OrgMember, type Project, type UserRow } from '../../api'
import { useShell } from '../../Layout'
import { Alert, Empty, fmtDate, initials, Loading, PageHead, Pill, PROJECT_TONE } from '../../ui'

const ZONES = Intl.supportedValuesOf('timeZone')

export default function OrganizationPage() {
  const { orgId } = useParams()
  const navigate = useNavigate()
  const { reloadProjects } = useShell()
  const [org, setOrg] = useState<Org>()
  const [members, setMembers] = useState<OrgMember[]>([])
  const [users, setUsers] = useState<UserRow[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState<string>()

  const load = useCallback(async () => {
    try {
      const [orgs, m, u, p] = await Promise.all([
        get<Org[]>('/organizations'), get<OrgMember[]>(`/organizations/${orgId}/members`),
        get<UserRow[]>('/users'), get<Project[]>('/projects'),
      ])
      setOrg(orgs.find((o) => o.id === orgId))
      setMembers(m)
      setUsers(u)
      setProjects(p.filter((x) => x.organization_id === orgId))
    } catch (err) {
      setError((err as Error).message)
    }
  }, [orgId])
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

  async function createProject(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const d = new FormData(e.currentTarget)
    setError(undefined)
    try {
      const p = await send<Project>('POST', '/projects', {
        organization_id: orgId, name: d.get('name'), timezone: d.get('timezone'), responsavel_id: d.get('responsavel_id'),
      })
      await reloadProjects()
      navigate(`/projetos/${p.id}/equipe`)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  if (!org) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  const linked = new Set(members.map((m) => m.user_id))
  const candidates = users.filter((u) => u.status === 'ACTIVE' && !linked.has(u.id))
  const activeMembers = members.filter((m) => m.status === 'ACTIVE')
  const active = org.status === 'ACTIVE'

  return (
    <>
      <PageHead
        back={{ to: '/admin/organizacoes', label: 'Organizações' }}
        title={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 14 }}><span className="icon-tile"><Building2 size={20} /></span>{org.name}{active ? <Pill tone="green" dot>Ativa</Pill> : <Pill dot>Inativa</Pill>}</span>}
        actions={active && <button type="button" className="btn primary" onClick={() => setCreating(!creating)}><Plus size={17} />Criar projeto</button>}
      />
      {error && <Alert tone="red">{error}</Alert>}

      {creating && (
        <form onSubmit={createProject} className="card form-panel" aria-label="Novo projeto">
          <h2>Novo projeto em {org.name}</h2>
          <div className="form-row">
            <label className="field">Nome<input name="name" required autoFocus /></label>
            <label className="field">
              Fuso horário
              <select name="timezone" defaultValue="America/Sao_Paulo">{ZONES.map((z) => <option key={z} value={z}>{z}</option>)}</select>
            </label>
            <label className="field">
              Primeiro Responsável
              <select name="responsavel_id" required defaultValue="">
                <option value="" disabled>Escolha…</option>
                {activeMembers.map((m) => <option key={m.user_id} value={m.user_id}>{m.name}</option>)}
              </select>
            </label>
          </div>
          {activeMembers.length === 0 && <Alert tone="amber">Vincule alguém à organização para ser o Responsável.</Alert>}
          <div className="choices">
            <button type="submit" className="btn primary" disabled={activeMembers.length === 0}>Criar projeto</button>
            <button type="button" className="btn" onClick={() => setCreating(false)}>Cancelar</button>
          </div>
        </form>
      )}

      <div className="split">
        <div className="stack">
          <div className="card table-card">
            <div className="card-head"><h2>Usuários vinculados</h2><span className="count">{members.length}</span></div>
            {members.length === 0 ? <Empty title="Ninguém vinculado ainda">Use o painel ao lado para vincular pessoas.</Empty> : (
              <table>
                <thead><tr><th>Usuário</th><th>Desde</th><th></th></tr></thead>
                <tbody>
                  {members.map((m) => (
                    <tr key={m.user_id}>
                      <td><div className="person"><span className="avatar light">{initials(m.name)}</span><div><b>{m.name}{m.status !== 'ACTIVE' && ' (inativo)'}</b><small>{m.email}</small></div></div></td>
                      <td>{fmtDate(m.since, false)}</td>
                      <td><div className="row-actions">
                        <button type="button" className="btn sm"
                          onClick={() => confirm(`Encerrar o vínculo de ${m.name} com ${org.name}?`) && run(() => send('DELETE', `/organizations/${orgId}/members/${m.user_id}`))}>
                          Encerrar
                        </button>
                      </div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="card table-card">
            <div className="card-head"><h2>Projetos</h2><span className="count">{projects.length}</span></div>
            {projects.length === 0 ? <Empty icon={Layers} title="Nenhum projeto ainda" /> : (
              <table>
                <tbody>
                  {projects.map((p) => (
                    <tr key={p.id} className="link" onClick={() => navigate(`/projetos/${p.id}/visao-geral`)}>
                      <td><div className="person"><span className="icon-tile"><Layers size={18} /></span><Link to={`/projetos/${p.id}/visao-geral`}><b>{p.name}</b></Link></div></td>
                      <td className="mono faint">{p.timezone}</td>
                      <td><Pill tone={PROJECT_TONE[p.status]} dot>{PROJECT_STATUS[p.status]}</Pill></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className={`card status-card${active ? ' red' : ''}`}>
            <h2><Power size={19} />{active ? 'Inativar organização' : 'Reativar organização'}</h2>
            <p>{active
              ? 'Organização inativa não pode ser usada como contexto operacional por Responsável ou Visualizador. Consulta administrativa e projetos existentes permanecem intactos.'
              : 'A organização volta a poder ser usada por seus membros.'}</p>
            <button type="button" className={`btn${active ? ' danger' : ' primary'}`}
              onClick={() => (!active || confirm(`Inativar ${org.name}?`)) && run(() => send('PATCH', `/organizations/${orgId}`, { status: active ? 'INACTIVE' : 'ACTIVE' }))}>
              {active ? 'Inativar organização' : 'Reativar organização'}
            </button>
          </div>
        </div>

        <div className="card pad stack">
          <div className="eyebrow">Vincular usuário à organização</div>
          {candidates.length === 0 && <p className="muted">Todos os usuários ativos já estão vinculados. Cadastre pessoas em <Link to="/admin/usuarios">Usuários</Link>.</p>}
          {candidates.map((u) => (
            <div key={u.id} className="prev" style={{ background: '#fff', justifyContent: 'space-between' }}>
              <div className="person"><span className="avatar light">{initials(u.name)}</span><div><b style={{ color: 'var(--ink)' }}>{u.name}</b><small>{u.email}</small></div></div>
              <button type="button" className="btn primary sm" onClick={() => run(() => send('POST', `/organizations/${orgId}/members`, { user_id: u.id }))}>Vincular</button>
            </div>
          ))}
          <Alert>Somente Admin cria ou encerra vínculos. Quem ainda está em alguma equipe precisa sair dela antes de ser desvinculado.</Alert>
        </div>
      </div>
    </>
  )
}
