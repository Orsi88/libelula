import { ArrowRightLeft, Unplug } from 'lucide-react'
import { useState } from 'react'
import { post, type Device, type Project } from './api'
import { Alert } from './ui'

/** D-06: transfer to another project (rights on both, P27) or release back to the inventory. */
export function AllocationActions({ device, projects, onChanged }: { device: Device; projects: Project[]; onChanged: () => void }) {
  const [mode, setMode] = useState<'transfer' | 'release'>()
  const [target, setTarget] = useState('')
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const current = device.allocation
  if (!current) return null
  // Targets the user manages in the same organization; the API checks the origin too
  const targets = projects.filter((p) => p.organization_id === device.organization_id && p.status === 'ACTIVE' && p.can_manage && p.id !== current.project_id)

  async function run(path: string, body: object) {
    setBusy(true)
    setError(undefined)
    try {
      await post(path, body)
      setMode(undefined)
      onChanged()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="stack" style={{ gap: 12 }}>
      {!mode && (
        <div className="choices">
          <button type="button" className="btn sm" onClick={() => setMode('transfer')}><ArrowRightLeft size={14} />Transferir</button>
          <button type="button" className="btn sm danger" onClick={() => setMode('release')}><Unplug size={14} />Encerrar alocação</button>
        </div>
      )}
      {mode === 'transfer' && (
        <div className="prev" style={{ display: 'grid', gap: 10, background: '#fff' }}>
          <b style={{ color: 'var(--ink)' }}>Transferir para outro projeto</b>
          <span>A alocação atual é encerrada e uma nova é criada no projeto escolhido. Imagens já recebidas ficam com {current.project_name}.</span>
          {targets.length === 0 ? <Alert tone="amber">Não há outro projeto ativo desta organização sob a sua gestão.</Alert> : (
            <select value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Projeto de destino">
              <option value="" disabled>Projeto de destino…</option>
              {targets.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          )}
          <div className="choices">
            <button type="button" className="btn primary sm" disabled={busy || !target} onClick={() => run(`/devices/${device.id}/transfer`, { project_id: target })}>Confirmar transferência</button>
            <button type="button" className="btn sm" onClick={() => setMode(undefined)}>Cancelar</button>
          </div>
        </div>
      )}
      {mode === 'release' && (
        <div className="prev" style={{ display: 'grid', gap: 10, background: 'var(--red-bg)', borderColor: 'var(--red-line)', color: 'var(--red)' }}>
          <b>Encerrar alocação</b>
          <span>O dispositivo volta ao inventário sem projeto. Imagens já recebidas permanecem vinculadas a {current.project_name}; o histórico não é apagado.</span>
          <div className="choices">
            <button type="button" className="btn danger sm" style={{ background: '#fff' }} disabled={busy} onClick={() => run(`/devices/${device.id}/release`, {})}>Encerrar alocação agora</button>
            <button type="button" className="btn sm" onClick={() => setMode(undefined)}>Cancelar</button>
          </div>
        </div>
      )}
      {error && <Alert tone="red">{error}</Alert>}
    </div>
  )
}
