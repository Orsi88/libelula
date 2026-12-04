import { CalendarClock, HardHat, Plus, Radio } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { get, post, type Collection, type Device } from '../api'
import { AllocationActions } from '../DeviceActions'
import { useShell } from '../Layout'
import { useSession } from '../session'
import { Alert, ago, describeCollection, DEVICE_TYPE, DeviceState, Empty, fmtDate, Loading, PageHead, Pill, shortId } from '../ui'

/** D-05 and D-11: choose one of the organization's free devices. */
function AllocatePanel({ projectId, onDone, onCancel }: { projectId: string; onDone: () => void; onCancel: () => void }) {
  const { me } = useSession()
  const [free, setFree] = useState<Device[]>()
  const [chosen, setChosen] = useState('')
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    get<Device[]>(`/projects/${projectId}/available-devices`).then(setFree).catch((e: Error) => setError(e.message))
  }, [projectId])

  async function confirm() {
    setBusy(true)
    setError(undefined)
    try {
      await post(`/projects/${projectId}/devices`, { device_id: chosen })
      onDone()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (!free) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  if (free.length === 0)
    return (
      <div className="card pad stack">
        <Empty icon={HardHat} title="Nenhum dispositivo disponível">
          Todos os dispositivos desta organização já estão alocados, em manutenção ou inativos. {me?.is_admin ? 'Cadastre um novo ou encerre uma alocação existente.' : 'Peça a um Admin para cadastrar um novo, ou encerre uma alocação existente.'}
        </Empty>
        <div className="choices" style={{ justifyContent: 'center' }}>
          <button type="button" className="btn" onClick={onCancel}>Voltar</button>
          {me?.is_admin && <Link className="btn primary" to="/admin/dispositivos/novo">Cadastrar dispositivo</Link>}
        </div>
      </div>
    )
  return (
    <div className="card form-panel">
      <h2>Alocar a este projeto</h2>
      <p className="muted">Um dispositivo só pode estar alocado a um projeto por vez. A coleta vigente deste projeto passa a valer para ele assim que a alocação for confirmada.</p>
      <div className="stack" style={{ gap: 8 }} role="radiogroup" aria-label="Dispositivo disponível">
        {free.map((d) => {
          const t = DEVICE_TYPE[d.type]
          return (
            <button key={d.id} type="button" role="radio" aria-checked={chosen === d.id} onClick={() => setChosen(d.id)}
              className={`menu-item${chosen === d.id ? ' on' : ''}`} style={{ border: '1px solid var(--line)' }}>
              <t.icon size={17} /><span>{d.name ?? d.code}<small className="mono">{d.code} · {t.label}</small></span>
            </button>
          )
        })}
      </div>
      <Alert>A alocação vale a partir de agora; imagens capturadas antes não são atribuídas retroativamente a este projeto.</Alert>
      {error && <Alert tone="red">{error}</Alert>}
      <div className="choices">
        <button type="button" className="btn primary" disabled={!chosen || busy} onClick={confirm}>Confirmar alocação</button>
        <button type="button" className="btn" onClick={onCancel}>Cancelar</button>
      </div>
    </div>
  )
}

export default function ProjectDevices() {
  const { projectId } = useParams()
  const { project, projects } = useShell()
  const [devices, setDevices] = useState<Device[]>()
  const [collection, setCollection] = useState<Collection>()
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState<string>()

  const load = useCallback(async () => {
    try {
      const [d, c] = await Promise.all([get<Device[]>(`/projects/${projectId}/devices`), get<Collection>(`/projects/${projectId}/collection`)])
      setDevices(d)
      setCollection(c)
    } catch (err) {
      setError((err as Error).message)
    }
  }, [projectId])
  useEffect(() => {
    void load()
  }, [load])

  if (!project || !devices || !collection) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  const canAllocate = project.can_manage && project.status === 'ACTIVE'

  return (
    <>
      <PageHead
        title="Dispositivos do Projeto"
        lead="Dispositivos alocados a este projeto agora. Cadastro e credenciais ficam no Inventário de Dispositivos, com o Admin."
        actions={canAllocate && !adding && <button type="button" className="btn primary" onClick={() => setAdding(true)}><Plus size={17} />Alocar dispositivo</button>}
      />
      {error && <Alert tone="red">{error}</Alert>}
      {adding && <AllocatePanel projectId={projectId!} onCancel={() => setAdding(false)} onDone={() => { setAdding(false); void load() }} />}

      <div className="card table-card">
        {devices.length === 0 ? (
          <Empty icon={HardHat} title="Nenhum dispositivo alocado">Sem dispositivo alocado, o projeto só recebe imagens enviadas pelo app.</Empty>
        ) : (
          <table>
            <thead><tr><th>Dispositivo</th><th className="hide-sm">Tipo</th><th>Estado</th><th className="hide-sm">Alocado desde</th><th className="hide-sm">Última comunicação</th>{project.can_manage && <th />}</tr></thead>
            <tbody>
              {devices.map((d) => {
                const t = DEVICE_TYPE[d.type]
                return (
                  <tr key={d.id}>
                    <td><div className="person"><span className="icon-tile"><t.icon size={18} /></span><div><b>{d.name ?? d.code}</b><small className="mono">{d.code} · {shortId(d.allocation!.id, 'ALC')}</small></div></div></td>
                    <td className="hide-sm">{t.label}</td>
                    <td><DeviceState d={d} /></td>
                    <td className="hide-sm">{fmtDate(d.allocation!.allocated_at, false)}</td>
                    <td className="mono faint hide-sm">{ago(d.last_seen_at)}</td>
                    {project.can_manage && <td style={{ minWidth: 220 }}><AllocationActions device={d} projects={projects ?? []} onChanged={load} /></td>}
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      <div className="card pad" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <div className="stack" style={{ gap: 6 }}>
          <span style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
            <h2>Coleta vigente</h2>
            {collection.current ? <Pill tone="green" icon={Radio}>Definida</Pill> : <Pill tone="amber">Não definida</Pill>}
          </span>
          <span className="mono">{collection.current ? describeCollection(collection.current) : 'Sem janela de coleta automática.'}</span>
          <small className="faint">Horários no fuso {collection.timezone}. A agenda não liga o equipamento; depende de dispositivo ativo dentro da janela.</small>
        </div>
        <Link className="btn" to={`/projetos/${projectId}/coleta`}><CalendarClock size={16} />{collection.can_edit ? 'Gerenciar coleta' : 'Ver coleta'}</Link>
      </div>
    </>
  )
}
