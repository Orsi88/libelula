import { HardHat, Plus, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { get, type Device } from '../../api'
import { Alert, ago, DEVICE_TYPE, DeviceState, Empty, Loading, PageHead, shortId } from '../../ui'

const STATES: Record<string, (d: Device) => boolean> = {
  OPERATIONAL: (d) => d.registration_status === 'ACTIVE' && d.operational_status === 'OPERATIONAL',
  MAINTENANCE: (d) => d.registration_status === 'ACTIVE' && d.operational_status === 'MAINTENANCE',
  INACTIVE: (d) => d.registration_status !== 'ACTIVE',
  FREE: (d) => d.registration_status === 'ACTIVE' && !d.allocation,
}

export default function Devices() {
  const navigate = useNavigate()
  const [devices, setDevices] = useState<Device[]>()
  const [error, setError] = useState<string>()
  const [q, setQ] = useState('')
  const [state, setState] = useState('')
  const [org, setOrg] = useState('')

  useEffect(() => {
    get<Device[]>('/devices').then(setDevices).catch((e: Error) => setError(e.message))
  }, [])

  const orgs = [...new Map((devices ?? []).map((d) => [d.organization_id, d.organization_name])).entries()]
  const term = q.trim().toLowerCase()
  const shown = (devices ?? []).filter((d) =>
    (!state || STATES[state](d)) && (!org || d.organization_id === org) &&
    (!term || `${d.code} ${d.name ?? ''}`.toLowerCase().includes(term)))

  return (
    <>
      <PageHead
        title="Inventário de Dispositivos"
        lead="Todos os dispositivos cadastrados, alocados ou não a um projeto. Cadastro e credencial de acesso são administrados aqui, fora do contexto de um projeto."
        actions={<Link className="btn primary" to="/admin/dispositivos/novo"><Plus size={17} />Cadastrar dispositivo</Link>}
      />
      {error && <Alert tone="red">{error}</Alert>}
      {!devices && !error && <Loading />}
      {devices && (
        <div className="card table-card">
          <div className="chips" style={{ padding: '16px 20px', borderBottom: '1px solid var(--line-2)' }}>
            <div className="search" style={{ width: 260 }}>
              <Search size={16} />
              <input type="search" placeholder="Buscar por identificador ou nome" value={q} onChange={(e) => setQ(e.target.value)}
                aria-label="Buscar dispositivo" style={{ height: 36, borderRadius: 999 }} />
            </div>
            <select className="filter" value={state} onChange={(e) => setState(e.target.value)} aria-label="Estado">
              <option value="">Estado: todos</option>
              <option value="OPERATIONAL">Operacional</option>
              <option value="MAINTENANCE">Manutenção</option>
              <option value="INACTIVE">Inativo</option>
              <option value="FREE">Sem alocação</option>
            </select>
            {orgs.length > 1 && (
              <select className="filter" value={org} onChange={(e) => setOrg(e.target.value)} aria-label="Organização">
                <option value="">Organização: todas</option>
                {orgs.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            )}
          </div>
          {shown.length === 0 ? (
            <Empty icon={HardHat} title={devices.length ? 'Nenhum dispositivo neste filtro' : 'Nenhum dispositivo cadastrado'}>
              {!devices.length && 'Cadastre o primeiro para gerar a credencial e alocá-lo a um projeto.'}
            </Empty>
          ) : (
            <table>
              <thead>
                <tr><th>Dispositivo</th><th className="hide-sm">Tipo</th><th>Estado</th><th>Alocação atual</th><th className="hide-sm">Última comunicação</th></tr>
              </thead>
              <tbody>
                {shown.map((d) => {
                  const t = DEVICE_TYPE[d.type]
                  return (
                    <tr key={d.id} className="link" onClick={() => navigate(`/admin/dispositivos/${d.id}`)}>
                      <td>
                        <div className="person">
                          <span className="icon-tile"><t.icon size={18} /></span>
                          <div><b><Link to={`/admin/dispositivos/${d.id}`} onClick={(e) => e.stopPropagation()}>{d.name ?? d.code}</Link></b><small className="mono">{d.code}{orgs.length > 1 ? ` · ${d.organization_name}` : ''}</small></div>
                        </div>
                      </td>
                      <td className="hide-sm">{t.label}</td>
                      <td><DeviceState d={d} /></td>
                      <td>
                        {d.allocation
                          ? <div><div>{d.allocation.project_name}</div><small className="mono faint">{shortId(d.allocation.id, 'ALC')}</small></div>
                          : <span className="faint">Sem alocação vigente</span>}
                      </td>
                      <td className="mono faint hide-sm">{ago(d.last_seen_at)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          )}
        </div>
      )}
    </>
  )
}
