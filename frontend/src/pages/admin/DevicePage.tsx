import { ArrowRightCircle, CircleSlash, KeyRound, Layers, Power } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { get, post, send, type DeviceCreated, type DeviceDetail } from '../../api'
import { AllocationActions } from '../../DeviceActions'
import { useShell } from '../../Layout'
import { Alert, ago, DEVICE_TYPE, DeviceState, END_REASON, fmtDate, Loading, PageHead, shortId } from '../../ui'
import { Credential } from './Credential'

export default function DevicePage() {
  const { deviceId } = useParams()
  const { projects } = useShell()
  const [d, setD] = useState<DeviceDetail>()
  const [secret, setSecret] = useState<string>()
  const [target, setTarget] = useState('')
  const [error, setError] = useState<string>()

  const load = useCallback(() => get<DeviceDetail>(`/devices/${deviceId}`).then(setD).catch((e: Error) => setError(e.message)), [deviceId])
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

  if (!d) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  const t = DEVICE_TYPE[d.type]
  const active = d.registration_status === 'ACTIVE'
  const allocatable = (projects ?? []).filter((p) => p.organization_id === d.organization_id && p.status === 'ACTIVE')

  return (
    <>
      <PageHead
        back={{ to: '/admin/dispositivos', label: 'Inventário de Dispositivos' }}
        title={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 14 }}><span className="icon-tile"><t.icon size={20} /></span>{d.name ?? d.code}<DeviceState d={d} /></span>}
        meta={<span className="mono">{d.code} · {d.organization_name}</span>}
      />
      {error && <Alert tone="red">{error}</Alert>}
      {secret && <Credential secret={secret} />}

      <div className="split">
        <div className="stack">
          <div className="card pad stack">
            <h2>Informações do dispositivo</h2>
            <dl className="facts">
              <div><dt>Tipo</dt><dd>{t.label}</dd></div>
              <div><dt>Cadastrado em</dt><dd>{fmtDate(d.created_at, false)}</dd></div>
              <div><dt>Última comunicação</dt><dd className="mono">{ago(d.last_seen_at)}</dd></div>
              <div>
                <dt>Nome</dt>
                <dd>
                  {active ? (
                    <input defaultValue={d.name ?? ''} aria-label="Nome do dispositivo" style={{ height: 34, maxWidth: 240 }}
                      onBlur={(e) => e.target.value.trim() !== (d.name ?? '') && e.target.value.trim() &&
                        run(() => send('PATCH', `/devices/${d.id}`, { name: e.target.value.trim() }))} />
                  ) : d.name ?? '—'}
                </dd>
              </div>
              {active && (
                <div>
                  <dt>Estado operacional</dt>
                  <dd>
                    <select value={d.operational_status} aria-label="Estado operacional" style={{ height: 34, width: 'auto' }}
                      onChange={(e) => run(() => send('PATCH', `/devices/${d.id}`, { operational_status: e.target.value }))}>
                      <option value="OPERATIONAL">Operacional</option>
                      <option value="MAINTENANCE">Manutenção</option>
                      {d.operational_status === 'UNAVAILABLE' && <option value="UNAVAILABLE" disabled>Indisponível</option>}
                    </select>
                  </dd>
                </div>
              )}
            </dl>
            <div className="prev" style={{ justifyContent: 'space-between' }}>
              <span style={{ display: 'inline-flex', gap: 8, alignItems: 'center' }}>
                <KeyRound size={15} />
                {d.credential_active ? `Credencial ativa desde ${fmtDate(d.credential_issued_at)}` : 'Credencial revogada'}
              </span>
              {active && (
                <button type="button" className="btn sm"
                  onClick={() => confirm('Gerar uma credencial nova? A atual para de funcionar na hora.') &&
                    run(async () => setSecret((await post<DeviceCreated>(`/devices/${d.id}/credential`, {})).credential))}>
                  Gerar nova credencial
                </button>
              )}
            </div>
          </div>

          <div className="card pad stack">
            <h2>Alocação atual</h2>
            {d.allocation ? (
              <>
                <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}><Layers size={16} /><b>{d.allocation.project_name}</b></div>
                <p className="muted"><span className="mono">{shortId(d.allocation.id, 'ALC')}</span> · desde {fmtDate(d.allocation.allocated_at)} · por {d.allocation.allocated_by}</p>
                <AllocationActions device={d} projects={projects ?? []} onChanged={load} />
              </>
            ) : active ? (
              <>
                <p className="muted">Sem alocação vigente. O dispositivo não coleta imagens até ser alocado.</p>
                {d.operational_status !== 'OPERATIONAL' ? <Alert tone="amber">Só dispositivos operacionais podem ser alocados.</Alert>
                  : allocatable.length === 0 ? <Alert tone="amber">Não há projeto ativo em {d.organization_name}.</Alert> : (
                    <div className="choices">
                      <select value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Projeto" style={{ width: 'auto', minWidth: 240 }}>
                        <option value="" disabled>Projeto de destino…</option>
                        {allocatable.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                      </select>
                      <button type="button" className="btn primary" disabled={!target}
                        onClick={() => run(() => post(`/projects/${target}/devices`, { device_id: d.id }))}>Alocar</button>
                    </div>
                  )}
              </>
            ) : <p className="muted">Dispositivo inativo: não pode ser alocado.</p>}
          </div>

          {active && (
            <div className="card status-card red">
              <h2><Power size={19} />Inativar dispositivo</h2>
              <p>Encerra a alocação vigente e revoga a credencial. O histórico e as imagens já recebidas são mantidos.</p>
              <button type="button" className="btn danger" style={{ background: '#fff' }}
                onClick={() => confirm(`Inativar ${d.code}? A credencial para de funcionar na hora.`) &&
                  run(() => send('PATCH', `/devices/${d.id}`, { registration_status: 'INACTIVE' }))}>
                Inativar dispositivo
              </button>
            </div>
          )}
        </div>

        <div className="card pad stack">
          <div className="eyebrow">Histórico de alocações</div>
          {d.history.length === 0 ? <p className="muted">Nunca foi alocado.</p> : (
            <ol className="timeline">
              {d.history.flatMap((a) => [
                ...(a.deallocated_at ? [{ key: `${a.id}-end`, at: a.deallocated_at, icon: CircleSlash, tone: '',
                  title: `Alocação ${END_REASON[a.end_reason ?? ''] ?? 'encerrada'} · ${a.project_name}`, by: a.deallocated_by }] : []),
                { key: a.id, at: a.allocated_at, icon: ArrowRightCircle, tone: 'teal', title: `Alocado a ${a.project_name}`, by: a.allocated_by },
              ]).map((h) => (
                <li key={h.key}>
                  <span className={`tl-icon ${h.tone}`}><h.icon size={15} /></span>
                  <div><b>{h.title}</b><span className="when">{fmtDate(h.at)}</span><div className="muted" style={{ fontSize: 13 }}>{h.by}</div></div>
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>
    </>
  )
}
