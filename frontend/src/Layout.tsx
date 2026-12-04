import {
  Building2, CalendarClock, ChevronDown, HardHat, ChevronsUpDown, Eye, Images, KeyRound, Layers, LayoutDashboard, LogOut, ScanSearch, Settings, UploadCloud, Users, UserCog,
} from 'lucide-react'
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation, useMatch, useNavigate } from 'react-router'
import { get, logout, ROLE_LABEL, type OccurrenceItem, type Project } from './api'
import { useSession } from './session'
import { initials } from './ui'

type Shell = { projects: Project[] | undefined; project: Project | undefined; reloadProjects: () => Promise<void> }
const ShellCtx = createContext<Shell>({ projects: undefined, project: undefined, reloadProjects: async () => undefined })
export const useShell = () => useContext(ShellCtx)

/** Closes a popover menu on outside click or Escape. */
function usePopover() {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const away = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false)
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', away)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', away)
      document.removeEventListener('keydown', esc)
    }
  }, [open])
  return { open, setOpen, ref }
}

function NavItem({ to, icon: Icon, children, badge, end }: { to: string; icon: typeof Eye; children: ReactNode; badge?: number; end?: boolean }) {
  return (
    <NavLink to={to} end={end} className="navlink">
      <Icon size={17} />
      {children}
      {!!badge && <span className="badge">{badge}</span>}
    </NavLink>
  )
}

export default function Layout() {
  const { me, reload } = useSession()
  const navigate = useNavigate()
  const location = useLocation()
  const projectId = useMatch('/projetos/:projectId/*')?.params.projectId
  const [projects, setProjects] = useState<Project[]>()
  const [awaiting, setAwaiting] = useState(0)
  const projMenu = usePopover()
  const userMenu = usePopover()

  const reloadProjects = useCallback(async () => {
    setProjects(await get<Project[]>('/projects').catch(() => []))
  }, [])
  useEffect(() => {
    void reloadProjects()
  }, [reloadProjects])

  // Badge of occurrences awaiting human review; refreshed on every navigation (a review changes it)
  useEffect(() => {
    if (!projectId) return
    get<OccurrenceItem[]>(`/projects/${projectId}/occurrences?status=AWAITING_REVIEW`)
      .then((list) => setAwaiting(list.length))
      .catch(() => setAwaiting(0))
  }, [projectId, location.pathname])

  useEffect(() => {
    projMenu.setOpen(false)
    userMenu.setOpen(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname])

  const project = projects?.find((p) => p.id === projectId)

  async function leave() {
    await logout()
    await reload()
    navigate('/entrar')
  }

  const base = `/projetos/${projectId}`
  return (
    <ShellCtx.Provider value={{ projects, project, reloadProjects }}>
      <div className="app">
        <header className="topbar">
          <Link to="/" className="logo"><span className="logo-mark"><Eye size={17} /></span>Libélula</Link>

          {project && (
            <span className="ctx org" title="Organização do projeto">
              <Building2 size={16} />
              <span><small>Organização</small><b>{project.organization_name}</b></span>
            </span>
          )}

          {project && (
            <div className="menu-wrap" ref={projMenu.ref}>
              <button type="button" className="ctx" aria-expanded={projMenu.open} onClick={() => projMenu.setOpen(!projMenu.open)}>
                <Layers size={16} />
                <span><small>Projeto</small><b>{project.name}</b></span>
                <ChevronsUpDown size={15} />
              </button>
              {projMenu.open && (
                <div className="menu" role="menu">
                  <div className="eyebrow">Trocar de projeto</div>
                  {projects?.map((p) => (
                    <button key={p.id} type="button" role="menuitem" className={`menu-item${p.id === projectId ? ' on' : ''}`}
                      onClick={() => navigate(`/projetos/${p.id}/visao-geral`)}>
                      <Layers size={16} />
                      <span>{p.name}<small>{p.organization_name}</small></span>
                    </button>
                  ))}
                  <hr />
                  <button type="button" className="menu-item" onClick={() => navigate('/')}>Ver todos os projetos</button>
                </div>
              )}
            </div>
          )}

          <span className="spacer" />

          <div className="menu-wrap" ref={userMenu.ref}>
            <button type="button" className="user-btn" aria-expanded={userMenu.open} onClick={() => userMenu.setOpen(!userMenu.open)}>
              <span className="avatar">{initials(me?.name ?? '?')}</span>
              <span className="name">{me?.name.split(' ')[0]}</span>
              <ChevronDown size={15} />
            </button>
            {userMenu.open && (
              <div className="menu right" role="menu">
                <div className="eyebrow">
                  {me?.name}<br /><span style={{ textTransform: 'none', letterSpacing: 0, fontWeight: 400 }}>{me?.email}</span>
                </div>
                <button type="button" className="menu-item" onClick={() => navigate('/trocar-senha')}><KeyRound size={16} />Trocar senha</button>
                <hr />
                <button type="button" className="menu-item" onClick={leave}><LogOut size={16} />Sair</button>
              </div>
            )}
          </div>
        </header>

        <div className="body">
          <nav className="sidenav" aria-label="Navegação">
            {projectId && (
              <section>
                <div className="eyebrow">Projeto</div>
                <NavItem to={`${base}/visao-geral`} icon={LayoutDashboard}>Visão Geral</NavItem>
                <NavItem to={`${base}/ocorrencias`} icon={ScanSearch} badge={awaiting}>Ocorrências</NavItem>
                <NavItem to={`${base}/imagens`} icon={Images}>Imagens / Evidências</NavItem>
                {project?.can_upload && project.status === 'ACTIVE' && (
                  <NavItem to={`${base}/enviar`} icon={UploadCloud}>Enviar imagens</NavItem>
                )}
                <NavItem to={`${base}/dispositivos`} icon={HardHat}>Dispositivos</NavItem>
                <NavItem to={`${base}/coleta`} icon={CalendarClock}>Coleta</NavItem>
                <NavItem to={`${base}/equipe`} icon={Users}>Equipe</NavItem>
                {project?.can_manage && <NavItem to={`${base}/situacao`} icon={Settings}>Situação do projeto</NavItem>}
              </section>
            )}
            <section>
              <div className="eyebrow">Global</div>
              <NavItem to="/" icon={Layers} end>Projetos</NavItem>
            </section>
            {me?.is_admin && (
              <section>
                <div className="eyebrow">Administração</div>
                <NavItem to="/admin/organizacoes" icon={Building2}>Organizações</NavItem>
                <NavItem to="/admin/usuarios" icon={UserCog}>Usuários</NavItem>
                <NavItem to="/admin/dispositivos" icon={HardHat}>Dispositivos</NavItem>
              </section>
            )}
            <div className="note">
              {me?.is_admin
                ? 'Admin: escopo global. Executa também as ações do Responsável.'
                : project?.role
                  ? `Seu papel neste projeto: ${ROLE_LABEL[project.role]}.`
                  : 'Você vê apenas os projetos nos quais tem papel.'}
            </div>
          </nav>
          <main className="main">
            <Outlet />
          </main>
        </div>
      </div>
    </ShellCtx.Provider>
  )
}
