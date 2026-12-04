import { CalendarClock, Plus } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useParams } from 'react-router'
import { get, send, type Collection } from '../api'
import { Alert, DAYS, describeCollection, Empty, fmtDate, INTERVALS, Loading, PageHead, Pill } from '../ui'

/** D-08: publishing closes the version in force and opens a new one (RN-COL-05). */
function NewVersion({ projectId, c, onDone, onCancel }: { projectId: string; c: Collection; onDone: (c: Collection) => void; onCancel: () => void }) {
  const base = c.current
  const [days, setDays] = useState<number[]>(base?.days_of_week ?? [1, 2, 3, 4, 5])
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const toggle = (d: number) => setDays((l) => (l.includes(d) ? l.filter((x) => x !== d) : [...l, d]))

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    if (!days.length) return setError('Escolha ao menos um dia da semana.')
    if (String(f.get('start')) >= String(f.get('end'))) return setError('A janela termina antes de começar; ela não pode atravessar a meia-noite.')
    setBusy(true)
    setError(undefined)
    try {
      onDone(await send<Collection>('POST', `/projects/${projectId}/collection`, {
        days_of_week: days, window_start: f.get('start'), window_end: f.get('end'), interval_seconds: Number(f.get('interval')),
      }))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="card form-panel">
      <h2>{base ? 'Nova versão da coleta' : 'Primeira versão da coleta'}</h2>
      <p className="muted">Publicar cria uma nova versão vigente{base ? ' e encerra a atual agora' : ''}. Nenhuma captura já registrada é alterada.</p>
      <div style={{ display: 'grid', gap: 6 }}>
        <b style={{ fontSize: 13.5 }}>Dias da semana</b>
        <div className="chips">
          {DAYS.map((label, i) => (
            <button key={label} type="button" className={`chip${days.includes(i + 1) ? ' on' : ''}`} aria-pressed={days.includes(i + 1)} onClick={() => toggle(i + 1)}>{label}</button>
          ))}
        </div>
      </div>
      <div className="form-row">
        <label className="field">Início da janela<input name="start" type="time" required defaultValue={base?.window_start.slice(0, 5) ?? '08:00'} /></label>
        <label className="field">Fim da janela<input name="end" type="time" required defaultValue={base?.window_end.slice(0, 5) ?? '17:00'} /></label>
        <label className="field">
          Intervalo entre capturas
          <select name="interval" defaultValue={base?.interval_seconds ?? 30}>
            {INTERVALS.map(([s, l]) => <option key={s} value={s}>a cada {l}</option>)}
          </select>
        </label>
      </div>
      <p className="faint" style={{ fontSize: 12.5 }}>Horários no fuso {c.timezone}. Fora da janela ou nos dias não marcados, nenhuma captura automática é agendada.</p>
      {error && <Alert tone="red">{error}</Alert>}
      <div className="choices">
        <button type="submit" className="btn primary" disabled={busy}>{busy ? 'Publicando…' : 'Publicar nova versão'}</button>
        <button type="button" className="btn" onClick={onCancel}>Cancelar</button>
      </div>
    </form>
  )
}

export default function CollectionPage() {
  const { projectId } = useParams()
  const [c, setC] = useState<Collection>()
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState<string>()

  const load = useCallback(() => get<Collection>(`/projects/${projectId}/collection`).then(setC).catch((e: Error) => setError(e.message)), [projectId])
  useEffect(() => {
    void load()
  }, [load])

  if (!c) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  return (
    <>
      <PageHead
        title="Coleta"
        lead="Janela e frequência de coleta automática dos dispositivos alocados a este projeto. A agenda não liga o equipamento; depende de dispositivo ativo dentro da janela."
        actions={c.can_edit && !editing && <button type="button" className="btn primary" onClick={() => setEditing(true)}><Plus size={17} />{c.current ? 'Nova versão' : 'Definir coleta'}</button>}
      />
      {editing && <NewVersion projectId={projectId!} c={c} onCancel={() => setEditing(false)} onDone={(n) => { setC(n); setEditing(false) }} />}

      {(c.current || !editing) && <div className="card pad stack">
        {c.current ? (
          <>
            <span style={{ display: 'flex', gap: 10, alignItems: 'center' }}><h2>Versão vigente</h2><Pill tone="green" dot>Vigente</Pill></span>
            <p className="mono" style={{ fontSize: 15 }}>{describeCollection(c.current)}</p>
            <dl className="facts">
              <div><dt>Vigente desde</dt><dd>{fmtDate(c.current.valid_from)}</dd></div>
              <div><dt>Definida por</dt><dd>{c.current.created_by}</dd></div>
              <div><dt>Fuso</dt><dd className="mono">{c.timezone}</dd></div>
            </dl>
          </>
        ) : (
          <Empty icon={CalendarClock} title="Coleta ainda não definida">
            {c.can_edit ? 'Defina os dias, a janela e o intervalo para os dispositivos alocados coletarem automaticamente.' : 'O Responsável do projeto ainda não definiu a coleta automática.'}
          </Empty>
        )}
      </div>}

      {c.versions.length > 0 && (
        <div className="card table-card">
          <div className="card-head"><h2>Versões da coleta</h2><span className="count">{c.versions.length}</span></div>
          <table>
            <thead><tr><th>Versão</th><th>Janela</th><th className="hide-sm">Vigência</th><th className="hide-sm">Definida por</th></tr></thead>
            <tbody>
              {c.versions.map((v, i) => (
                <tr key={v.id}>
                  <td className="mono">v{c.versions.length - i}</td>
                  <td className="mono">{describeCollection(v)}</td>
                  <td className="hide-sm">{fmtDate(v.valid_from)} – {v.valid_to ? fmtDate(v.valid_to) : <Pill tone="green" dot>vigente</Pill>}</td>
                  <td className="hide-sm">{v.created_by}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
