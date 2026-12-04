import { Clock, History, ScanSearch, Search, UserCheck, UserX } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { get, type OccurrenceItem } from '../api'
import { Alert, Empty, fmtDate, Loading, OccStatus, PageHead, pct, shortId } from '../ui'

// Filter groups: "Revistas" are the corrected ones (RN-OCC-07)
const GROUPS = {
  ALL: { label: 'Todas', match: () => true },
  AWAITING_REVIEW: { label: 'Aguardando revisão', match: (s: string) => s === 'AWAITING_REVIEW' },
  CONFIRMED: { label: 'Confirmadas', match: (s: string) => s === 'CONFIRMED' },
  DISCARDED: { label: 'Descartadas', match: (s: string) => s === 'DISCARDED' },
  REVIEWED: { label: 'Revistas', match: (s: string) => s.startsWith('REVIEWED_') },
} as const
type Group = keyof typeof GROUPS

const KPIS: { key: Group; icon: typeof Clock; tone?: string }[] = [
  { key: 'AWAITING_REVIEW', icon: Clock, tone: 'purple' },
  { key: 'CONFIRMED', icon: UserCheck },
  { key: 'DISCARDED', icon: UserX },
  { key: 'REVIEWED', icon: History },
]

export default function Occurrences() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const group = (params.get('status') ?? 'AWAITING_REVIEW') as Group
  const [items, setItems] = useState<OccurrenceItem[]>()
  const [error, setError] = useState<string>()
  const [q, setQ] = useState('')

  useEffect(() => {
    setItems(undefined)
    get<OccurrenceItem[]>(`/projects/${projectId}/occurrences`).then(setItems).catch((e: Error) => setError(e.message))
  }, [projectId])

  const setGroup = (g: Group) => setParams({ status: g })
  const term = q.trim().toLowerCase()
  const shown = (items ?? [])
    .filter((o) => (GROUPS[group] ?? GROUPS.ALL).match(o.status))
    .filter((o) => !term || `${o.original_filename ?? ''} ${shortId(o.id, 'OCC')}`.toLowerCase().includes(term))
    .reverse() // newest first

  return (
    <>
      <PageHead
        title="Ocorrências"
        lead="Cada ocorrência nasce de uma indicação do modelo e permanece como possível anomalia até a decisão humana. O status reflete a revisão, não a análise."
      />
      {error && <Alert tone="red">{error}</Alert>}
      {!items && !error && <Loading />}
      {items && (
        <>
          <div className="kpis">
            {KPIS.map(({ key, icon: Icon, tone }) => (
              <button key={key} type="button" className={`kpi ${tone ?? ''} ${group === key ? 'selected' : ''}`} onClick={() => setGroup(key)}>
                <span className="kpi-label"><span style={{ display: 'inline-flex', gap: 7, alignItems: 'center' }}><Icon size={15} />{GROUPS[key].label}</span></span>
                <div className="kpi-value">{items.filter((o) => GROUPS[key].match(o.status)).length}</div>
              </button>
            ))}
          </div>

          <div className="chips">
            <div className="search" style={{ width: 240 }}>
              <Search size={16} />
              <input type="search" placeholder="Buscar por código ou arquivo" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Buscar ocorrência" style={{ height: 36, borderRadius: 999 }} />
            </div>
            {(Object.keys(GROUPS) as Group[]).map((g) => (
              <button key={g} type="button" className={`chip${group === g ? ' on' : ''}`} onClick={() => setGroup(g)} aria-pressed={group === g}>
                {GROUPS[g].label}
              </button>
            ))}
          </div>

          <div className="card table-card">
            {shown.length === 0 ? (
              <Empty icon={ScanSearch} title={group === 'AWAITING_REVIEW' ? 'Nenhuma ocorrência aguardando revisão' : 'Nenhuma ocorrência neste filtro'}>
                {group === 'AWAITING_REVIEW' && 'Quando o modelo indicar uma possível anomalia, ela aparece aqui para a sua decisão.'}
              </Empty>
            ) : (
              <table>
                <thead>
                  <tr><th>Ocorrência · arquivo</th><th>Confiança</th><th className="hide-sm">Detectada</th><th>Status da revisão</th><th className="hide-sm">Decisões</th></tr>
                </thead>
                <tbody>
                  {shown.map((o) => (
                    <tr key={o.id} className="link" onClick={() => navigate(`/projetos/${projectId}/ocorrencias/${o.id}`)}>
                      <td>
                        <div className="person">
                          <span className="thumb" />
                          <div>
                            <b><Link to={`/projetos/${projectId}/ocorrencias/${o.id}`} onClick={(e) => e.stopPropagation()}>{o.original_filename ?? 'Imagem sem nome'}</Link></b>
                            <small className="mono">{shortId(o.id, 'OCC')}</small>
                          </div>
                        </div>
                      </td>
                      <td>
                        <div className="bar">
                          <div className="track"><div className="fill" style={{ width: pct(o.confidence) }} /></div>
                          <span>{pct(o.confidence)}</span>
                        </div>
                      </td>
                      <td className="mono hide-sm">{fmtDate(o.created_at)}</td>
                      <td><OccStatus status={o.status} /></td>
                      <td className={`hide-sm${o.reviews ? '' : ' faint'}`}>{o.reviews ? `${o.reviews} registrada${o.reviews > 1 ? 's' : ''}` : 'Nenhuma decisão registrada'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </>
  )
}
