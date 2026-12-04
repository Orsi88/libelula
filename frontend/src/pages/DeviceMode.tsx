import { Camera, CircleAlert, CircleCheck, Eye, Pause, Play, Unplug } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import type { CollectionVersion } from '../api'
import { describeCollection, Pill } from '../ui'

// The phone acts as a helmet camera: no user login, only the device credential (MOBILE_TEST).
const KEY = 'libelula.device'

type Me = {
  code: string; name: string | null; type: string; project_id: string | null; project_name: string | null
  project_status: string | null; timezone: string | null; allocated_at: string | null; server_time: string
  collection: { days_of_week: number[]; window_start: string; window_end: string; interval_seconds: number } | null
}
type LogLine = { at: Date; ok: boolean; text: string }

async function call<T>(path: string, credential: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api/device${path}`, { ...init, headers: { 'X-Device-Credential': credential } })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Erro ${res.status}`)
  return body as T
}

/** Day (ISO 1-7) and HH:MM:SS now in the project's time zone; the same check the API repeats (P31). */
function localNow(tz: string) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
    timeZone: tz, weekday: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date()).map((p) => [p.type, p.value]))
  const day = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].indexOf(parts.weekday) + 1
  return { day, time: `${parts.hour}:${parts.minute}:${parts.second}` }
}
const inWindow = (me: Me) => {
  if (!me.collection || !me.timezone) return false
  const { day, time } = localNow(me.timezone)
  return me.collection.days_of_week.includes(day) && me.collection.window_start <= time && time < me.collection.window_end
}

function Pair({ onPaired }: { onPaired: (c: string) => void }) {
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const c = String(new FormData(e.currentTarget).get('credential') ?? '').trim()
    if (c) onPaired(c)
  }
  return (
    <form onSubmit={submit} className="card form-panel">
      <h2>Parear este celular</h2>
      <p className="muted">Abra aqui o link de pareamento copiado na tela da credencial do dispositivo, ou cole a credencial abaixo.</p>
      <label className="field">Credencial do dispositivo<input name="credential" placeholder="cred_…" autoComplete="off" required /></label>
      <button type="submit" className="btn primary">Parear</button>
    </form>
  )
}

export default function DeviceMode() {
  const [credential, setCredential] = useState<string | null>(() => localStorage.getItem(KEY))
  const [me, setMe] = useState<Me>()
  const [error, setError] = useState<string>()
  const [running, setRunning] = useState(false)
  const [log, setLog] = useState<LogLine[]>([])
  const [now, setNow] = useState(Date.now())
  const video = useRef<HTMLVideoElement>(null)
  const stream = useRef<MediaStream | null>(null)
  const wake = useRef<{ release: () => Promise<void> } | null>(null)
  const geo = useRef<GeolocationPosition | null>(null)
  const last = useRef(0)
  const busy = useRef(false)

  // Pairing link: /dispositivo#cred=… (the fragment never reaches the server); kept on the phone, then removed from the URL
  useEffect(() => {
    const m = location.hash.match(/cred=([^&]+)/)
    if (m) {
      localStorage.setItem(KEY, decodeURIComponent(m[1]))
      setCredential(decodeURIComponent(m[1]))
      history.replaceState(null, '', location.pathname)
    }
  }, [])

  const refresh = useCallback(async () => {
    if (!credential) return
    try {
      setMe(await call<Me>('/me', credential))
      setError(undefined)
    } catch (err) {
      setError((err as Error).message)
    }
  }, [credential])
  useEffect(() => {
    void refresh()
    const t = setInterval(refresh, 60_000) // heartbeat: keeps "última comunicação" fresh and picks up schedule changes
    return () => clearInterval(t)
  }, [refresh])

  const addLog = (ok: boolean, text: string) => setLog((l) => [{ at: new Date(), ok, text }, ...l].slice(0, 12))

  const capture = useCallback(async () => {
    const v = video.current
    if (!v || !credential || busy.current || !v.videoWidth) return
    busy.current = true
    last.current = Date.now()
    try {
      const canvas = document.createElement('canvas')
      canvas.width = v.videoWidth
      canvas.height = v.videoHeight
      canvas.getContext('2d')!.drawImage(v, 0, 0)
      const blob = await new Promise<Blob>((ok, fail) => canvas.toBlob((b) => (b ? ok(b) : fail(new Error('falha ao gerar a foto'))), 'image/jpeg', 0.9))
      const body = new FormData()
      body.append('file', blob, 'captura.jpg')
      body.append('captured_at', new Date().toISOString())
      const g = geo.current?.coords
      if (g) {
        body.append('latitude', g.latitude.toFixed(6))
        body.append('longitude', g.longitude.toFixed(6))
        body.append('accuracy_m', g.accuracy.toFixed(1))
      }
      const r = await call<{ status: string; analysis_queued: boolean }>('/images', credential, { method: 'POST', body })
      addLog(true, r.status === 'duplicate' ? 'Já recebida' : r.analysis_queued ? 'Recebida · na fila de análise' : 'Recebida · aguardando modelo')
    } catch (err) {
      addLog(false, (err as Error).message)
    } finally {
      busy.current = false
    }
  }, [credential])

  // Clock: every second, capture when inside the window and the interval has passed
  useEffect(() => {
    const t = setInterval(() => {
      setNow(Date.now())
      if (running && me?.collection && inWindow(me) && Date.now() - last.current >= me.collection.interval_seconds * 1000) void capture()
    }, 1000)
    return () => clearInterval(t)
  }, [running, me, capture])

  async function start() {
    setError(undefined)
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1920 } }, audio: false })
      if (video.current) {
        video.current.srcObject = stream.current
        await video.current.play()
      }
      const nav = navigator as Navigator & { wakeLock?: { request: (t: 'screen') => Promise<{ release: () => Promise<void> }> } }
      wake.current = (await nav.wakeLock?.request('screen').catch(() => null)) ?? null
      navigator.geolocation?.watchPosition((p) => (geo.current = p), () => undefined, { enableHighAccuracy: true })
      last.current = 0
      setRunning(true)
    } catch (err) {
      setError(window.isSecureContext
        ? `Não foi possível abrir a câmera: ${(err as Error).message}`
        : 'A câmera só funciona em conexão segura. Abra esta página pelo endereço https:// do PC.')
    }
  }

  function stop() {
    stream.current?.getTracks().forEach((t) => t.stop())
    void wake.current?.release()
    setRunning(false)
  }
  useEffect(() => () => stop(), [])

  function unpair() {
    stop()
    localStorage.removeItem(KEY)
    setCredential(null)
    setMe(undefined)
  }

  const open = me ? inWindow(me) : false
  const c = me?.collection
  const nextIn = running && open && c ? Math.max(0, Math.ceil((last.current + c.interval_seconds * 1000 - now) / 1000)) : null

  return (
    <div className="app">
      <header className="topbar">
        <span className="logo"><span className="logo-mark"><Eye size={17} /></span>Libélula · modo dispositivo</span>
        <span className="spacer" />
        {me && <Pill tone={running ? 'green' : 'neutral'} dot>{running ? 'Coletando' : 'Parado'}</Pill>}
      </header>
      <main className="main" style={{ maxWidth: 720, margin: '0 auto', width: '100%' }}>
        {!credential ? <Pair onPaired={(cr) => { localStorage.setItem(KEY, cr); setCredential(cr) }} /> : (
          <>
            {error && <div className="alert red" role="alert"><CircleAlert size={17} /><div className="grow">{error}</div></div>}
            {me && (
              <div className="card pad stack">
                <div className="eyebrow">Dispositivo</div>
                <h2>{me.name ?? me.code} <span className="mono faint" style={{ fontSize: 13 }}>{me.code}</span></h2>
                <dl className="facts">
                  <div><dt>Projeto</dt><dd>{me.project_name ?? 'Sem alocação vigente'}</dd></div>
                  <div><dt>Coleta</dt><dd className="mono">{c ? describeCollection(c as CollectionVersion) : 'Não definida'}</dd></div>
                  {me.timezone && <div><dt>Fuso</dt><dd className="mono">{me.timezone}</dd></div>}
                  <div><dt>Agora</dt><dd>{open ? <Pill tone="green" dot>Dentro da janela</Pill> : <Pill tone="amber" dot>Fora da janela</Pill>}</dd></div>
                </dl>
                {!me.project_name && <div className="alert amber"><CircleAlert size={17} /><div className="grow">Este dispositivo não está alocado. Peça ao Responsável do projeto para alocá-lo.</div></div>}
              </div>
            )}

            <div className="card" style={{ overflow: 'hidden' }}>
              <div className="evidence" style={{ aspectRatio: '4 / 3', borderRadius: 0 }}>
                <video ref={video} playsInline muted style={{ width: '100%', height: '100%', objectFit: 'cover', display: running ? 'block' : 'none', background: '#0b2130' }} />
                {!running && <span className="tag"><Camera size={13} /> Câmera desligada</span>}
                {nextIn !== null && <span className="tag bl">próxima captura em {nextIn} s</span>}
              </div>
              <div className="card-foot">
                {running ? (
                  <>
                    <button type="button" className="btn" onClick={stop}><Pause size={16} />Parar</button>
                    <button type="button" className="btn primary" disabled={!open} onClick={() => void capture()}><Camera size={16} />Capturar agora</button>
                  </>
                ) : (
                  <button type="button" className="btn primary lg" disabled={!me?.project_name || !c} onClick={start}><Play size={17} />Iniciar coleta</button>
                )}
              </div>
            </div>

            <div className="card pad stack">
              <div className="eyebrow">Envios recentes</div>
              {log.length === 0 ? <p className="muted">Nenhum envio ainda. Fora da janela, nada é capturado.</p> : (
                <ul className="rules">
                  {log.map((l, i) => (
                    <li key={i} style={{ color: l.ok ? 'var(--ink-2)' : 'var(--red)' }}>
                      {l.ok ? <CircleCheck size={16} /> : <CircleAlert size={16} color="var(--red)" />}
                      <span><span className="mono">{l.at.toLocaleTimeString('pt-BR')}</span> · {l.text}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="choices">
              <button type="button" className="btn ghost sm" onClick={unpair}><Unplug size={14} />Desparear este celular</button>
            </div>
          </>
        )}
      </main>
    </div>
  )
}
