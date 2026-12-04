import { Layers, Search, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { PROJECT_STATUS, ROLE_LABEL } from '../api'
import { useShell } from '../Layout'
import { useSession } from '../session'
import { Alert, Empty, Loading, PageHead, Pill, PROJECT_TONE } from '../ui'

export default function Projects() {
  const { me } = useSession()
  const { projects } = useShell()
  const [q, setQ] = useState('')

  if (!projects) return <Loading />
  const term = q.trim().toLowerCase()
  const shown = projects.filter((p) => !term || `${p.name} ${p.organization_name}`.toLowerCase().includes(term))

  return (
    <>
      <PageHead
        title="Seus Projetos"
        lead={me?.is_admin ? 'Como Admin, você vê todos os projetos de todas as organizações.' : 'Projetos aos quais você tem acesso.'}
        actions={me?.is_admin && <Link className="btn" to="/admin/organizacoes">Criar projeto em uma organização</Link>}
      />
      {projects.length > 0 && (
        <div className="search" style={{ maxWidth: 360 }}>
          <Search size={16} />
          <input type="search" placeholder="Buscar projeto" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Buscar projeto" />
        </div>
      )}

      {projects.length === 0 ? (
        <div className="card">
          <Empty icon={Layers} title="Nenhum projeto acessível">
            {me?.is_admin ? <>Crie o primeiro em <Link to="/admin/organizacoes">Organizações</Link>.</> : 'Peça a um Responsável ou Admin para incluir você em uma equipe.'}
          </Empty>
        </div>
      ) : (
        <div className="project-grid">
          {shown.map((p) => (
            <article key={p.id} className="card project-card">
              <div className="top">
                <span className="icon-tile"><Layers size={20} /></span>
                <div>
                  <h2>{p.name}</h2>
                  <p className="muted">{p.role ? ROLE_LABEL[p.role] : 'Admin'} · {p.organization_name}</p>
                </div>
              </div>
              <div className="tags">
                <Pill tone={PROJECT_TONE[p.status]} dot>{PROJECT_STATUS[p.status]}</Pill>
                <span className="mono faint">{p.timezone}</span>
              </div>
              <Link className="btn primary" to={`/projetos/${p.id}/visao-geral`}>Abrir projeto</Link>
            </article>
          ))}
          {shown.length === 0 && <p className="muted">Nenhum projeto com “{q}”.</p>}
        </div>
      )}

      {!me?.is_admin && (
        <Alert tone="blue" title="Escopo por Projeto">
          Você vê apenas os projetos nos quais possui papel. Pertencer à organização não dá acesso automático aos projetos dela.
        </Alert>
      )}
    </>
  )
}
