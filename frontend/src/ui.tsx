import {
  Camera, Check, CheckCircle2, CircleAlert, Clock, CloudOff, Eye, Scale, HardHat, History, Info, Loader, ScanSearch, Smartphone, TriangleAlert, UploadCloud, UserCheck, UserX,
  type LucideIcon,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import type { CollectionVersion, Device, ImageItem } from './api'

export type Tone = 'green' | 'red' | 'purple' | 'amber' | 'blue' | 'teal' | 'neutral'

export const initials = (name: string) =>
  name.split(/\s+/).filter(Boolean).map((w) => w[0]).filter((_, i, a) => i === 0 || i === a.length - 1).join('').toUpperCase()

export const pct = (v: string | null) => (v ? `${Math.round(Number(v) * 100)}%` : '—')
export const shortId = (id: string, prefix: string) => `${prefix}-${id.slice(0, 6).toUpperCase()}`
export const fmtDate = (iso: string | null, withTime = true) =>
  iso ? new Date(iso).toLocaleString('pt-BR', withTime ? { dateStyle: 'short', timeStyle: 'short' } : { dateStyle: 'short' }) : 'Não rastreado'

export function Pill({ tone = 'neutral', icon: Icon, dot, children }: { tone?: Tone; icon?: LucideIcon; dot?: boolean; children: ReactNode }) {
  return (
    <span className={`pill ${tone}`}>
      {dot && <span className="dot" />}
      {Icon && <Icon size={13} />}
      {children}
    </span>
  )
}

const ALERT_ICON: Record<Tone, LucideIcon> = {
  green: CheckCircle2, red: CircleAlert, purple: Info, amber: TriangleAlert, blue: Info, teal: Info, neutral: Info,
}
export function Alert({ tone = 'neutral', title, children, action }: { tone?: Tone; title?: ReactNode; children?: ReactNode; action?: ReactNode }) {
  const Icon = ALERT_ICON[tone]
  return (
    <div className={`alert ${tone}`} role={tone === 'red' ? 'alert' : undefined}>
      <Icon size={17} />
      <div className="grow">
        {title && <strong>{title}</strong>}
        {children}
      </div>
      {action}
    </div>
  )
}

export function PageHead({ title, lead, meta, actions, back }: {
  title: ReactNode; lead?: ReactNode; meta?: ReactNode; actions?: ReactNode; back?: { to: string; label: string }
}) {
  return (
    <div>
      {back && <Link className="back" to={back.to}>← {back.label}</Link>}
      <div className="page-head">
        <div>
          <h1>{title}</h1>
          {meta && <div className="meta">{meta}</div>}
          {lead && <p className="lead">{lead}</p>}
        </div>
        {actions && <div className="actions">{actions}</div>}
      </div>
    </div>
  )
}

export const Loading = () => <p className="loading" role="status">Carregando…</p>

export function Empty({ icon: Icon = Eye, title, children }: { icon?: LucideIcon; title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <Icon size={28} />
      <h3>{title}</h3>
      {children && <p>{children}</p>}
    </div>
  )
}

// Occurrence status (RN-OCC): tone and icon as in the prototype
export const OCC_STATUS: Record<string, { label: string; tone: Tone; icon: LucideIcon }> = {
  AWAITING_REVIEW: { label: 'Aguardando revisão', tone: 'purple', icon: Clock },
  CONFIRMED: { label: 'Confirmada', tone: 'red', icon: UserCheck },
  DISCARDED: { label: 'Descartada', tone: 'neutral', icon: UserX },
  REVIEWED_CONFIRMED: { label: 'Revista e confirmada', tone: 'red', icon: History },
  REVIEWED_DISCARDED: { label: 'Revista e descartada', tone: 'neutral', icon: History },
}
export function OccStatus({ status }: { status: string }) {
  const s = OCC_STATUS[status] ?? { label: status, tone: 'neutral' as Tone, icon: Info }
  return <Pill tone={s.tone} icon={s.icon}>{s.label}</Pill>
}

export const PROJECT_TONE: Record<string, Tone> = { ACTIVE: 'green', ARCHIVED: 'amber', COMPLETED: 'blue', CANCELLED: 'red' }

/** Result of an image in the pipeline (P-01/P-03): the latest analysis, or where the image is waiting. */
export function ImageResult({ img }: { img: ImageItem }) {
  const a = img.analysis
  if (img.processing_status === 'FAILED') return <Pill tone="red" icon={CircleAlert}>Falha na análise</Pill>
  if (a?.status === 'SUCCEEDED')
    return a.is_possible_anomaly
      ? <Pill tone="purple" icon={ScanSearch}>Possível anomalia</Pill>
      : <Pill tone="green" icon={Check}>Sem anomalia</Pill>
  if (img.processing_status === 'PROCESSING') return <Pill tone="blue" icon={Loader}>Processando</Pill>
  if (img.processing_status === 'QUEUED') return <Pill icon={Clock}>Na fila</Pill>
  return <Pill>{a ? 'Sem análise' : 'Aguardando modelo'}</Pill>
}

export const ORIGIN: Record<ImageItem['origin'], { label: string; icon: LucideIcon }> = {
  UPLOAD: { label: 'Upload manual', icon: UploadCloud },
  APP_CAPTURE: { label: 'Captura PWA', icon: Camera },
  AUTOMATIC_DEVICE: { label: 'Dispositivo', icon: HardHat },
}

/** O-06: analyses of the same image that disagree. Both stay; neither changes the human decision (P21). */
export function DivergenceNote({ analyses }: { analyses: { status: string; is_possible_anomaly: boolean | null }[] }) {
  const results = new Set(analyses.filter((a) => a.status === 'SUCCEEDED').map((a) => a.is_possible_anomaly))
  if (results.size < 2) return null
  return (
    <div className="alert" style={{ alignItems: 'flex-start' }}>
      <Scale size={17} />
      <div className="grow">
        <strong>Análises divergentes</strong>
        Análises desta imagem chegaram a resultados diferentes. Todas ficam registradas; a divergência não reabre a ocorrência nem invalida a revisão. O limiar de cada versão é parte do resultado e explica parte da diferença.
      </div>
    </div>
  )
}

/** P24: the original never leaves the server; the screen shows a reduced copy. */
export const NoDownload = () => (
  <span title="A tela mostra uma cópia reduzida. O original fica guardado no servidor."><CloudOff size={15} /> Download do original indisponível</span>
)

export const DEVICE_TYPE: Record<Device['type'], { label: string; icon: LucideIcon }> = {
  HELMET_CAMERA: { label: 'Câmera de capacete', icon: HardHat },
  MOBILE_TEST: { label: 'Dispositivo móvel de teste', icon: Smartphone },
}

export function DeviceState({ d }: { d: Pick<Device, 'registration_status' | 'operational_status'> }) {
  if (d.registration_status !== 'ACTIVE') return <Pill dot>Inativo</Pill>
  if (d.operational_status === 'MAINTENANCE') return <Pill tone="amber" dot>Manutenção</Pill>
  if (d.operational_status === 'UNAVAILABLE') return <Pill tone="red" dot>Indisponível</Pill>
  return <Pill tone="green" dot>Operacional</Pill>
}

/** "há 6 min" style; null = the device never talked to the system. */
export function ago(iso: string | null) {
  if (!iso) return 'Nunca'
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000)
  if (m < 1) return 'agora'
  if (m < 60) return `há ${m} min`
  if (m < 60 * 24) return `há ${Math.round(m / 60)} h`
  return `há ${Math.round(m / 1440)} dia${m < 2880 ? '' : 's'}`
}

export const DAYS = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'] // ISO 1..7
export const INTERVALS: [number, string][] = [[10, '10 s'], [30, '30 s'], [60, '1 min'], [300, '5 min'], [600, '10 min'], [1800, '30 min']]
const hhmm = (t: string) => t.slice(0, 5)
/** "Seg–Sex · 08:00–17:00 · a cada 30 s" */
export function describeCollection(v: CollectionVersion) {
  const d = [...v.days_of_week].sort()
  const contiguous = d.every((x, i) => i === 0 || x === d[i - 1] + 1)
  const days = d.length === 7 ? 'Todos os dias' : contiguous && d.length > 2 ? `${DAYS[d[0] - 1]}–${DAYS[d.at(-1)! - 1]}` : d.map((x) => DAYS[x - 1]).join(', ')
  const every = INTERVALS.find(([s]) => s === v.interval_seconds)?.[1] ?? `${v.interval_seconds} s`
  return `${days} · ${hhmm(v.window_start)}–${hhmm(v.window_end)} · a cada ${every}`
}

export const END_REASON: Record<string, string> = {
  RELEASED: 'encerrada', TRANSFERRED: 'transferida', DEVICE_INACTIVATED: 'encerrada pela inativação', PROJECT_CLOSED: 'encerrada com o projeto',
}
