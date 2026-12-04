import { FileX2, Images, Search, ShieldCheck, Timer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { get, type ImageItem } from '../api'
import { Alert, Empty, fmtDate, ImageResult, Loading, ORIGIN, PageHead, Pill, shortId, type Tone } from '../ui'

// Storage state of the binary (RN-STO): the image row, hash and analyses stay even after the binary goes
const STORAGE: Record<string, { label: string; tone: Tone; icon: typeof Timer; note: string; kpi: string }> = {
  TEMPORARY: { label: 'Temporária', tone: 'teal', icon: Timer, kpi: 'teal', note: 'Binário guardado no armazenamento temporário do projeto.' },
  PERMANENT: { label: 'Evidência permanente', tone: 'purple', icon: ShieldCheck, kpi: 'purple', note: 'Original preservado como evidência.' },
  DELETED: { label: 'Binário removido', tone: 'neutral', icon: FileX2, kpi: '', note: 'Registro, hash e análises permanecem no banco.' },
}

export default function ImagesPage() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const [images, setImages] = useState<ImageItem[]>()
  const [error, setError] = useState<string>()
  const [q, setQ] = useState('')
  const [storage, setStorage] = useState('')
  const [origin, setOrigin] = useState('')

  useEffect(() => {
    setImages(undefined)
    get<ImageItem[]>(`/projects/${projectId}/images`).then(setImages).catch((e: Error) => setError(e.message))
  }, [projectId])

  const term = q.trim().toLowerCase()
  const shown = (images ?? []).filter((i) =>
    (!storage || i.storage_status === storage) && (!origin || i.origin === origin) &&
    (!term || `${i.original_filename ?? ''} ${shortId(i.id, 'IMG')} ${i.sha256}`.toLowerCase().includes(term)))

  return (
    <>
      <PageHead
        title="Imagens / Evidências"
        lead="Acervo do projeto pelo estado de armazenamento. A identidade da imagem, o hash e as análises permanecem mesmo depois de o binário ser removido."
      />
      {error && <Alert tone="red">{error}</Alert>}
      {!images && !error && <Loading />}
      {images && (
        <>
          <div className="kpis">
            {Object.entries(STORAGE).map(([key, s]) => (
              <button key={key} type="button" className={`kpi ${s.kpi === 'purple' ? 'purple' : ''}${storage === key ? ' selected' : ''}`}
                style={s.kpi === 'teal' ? { background: 'var(--teal-bg)', borderColor: 'var(--teal-line)' } : s.kpi ? undefined : { background: 'var(--subtle)' }}
                onClick={() => setStorage(storage === key ? '' : key)} aria-pressed={storage === key}>
                <span className="kpi-label" style={{ justifyContent: 'flex-start', gap: 7 }}><s.icon size={15} />{s.label}</span>
                <div className="kpi-value">{images.filter((i) => i.storage_status === key).length.toLocaleString('pt-BR')}</div>
                <div className="kpi-note">{s.note}</div>
              </button>
            ))}
          </div>

          <div className="card table-card">
            <div className="chips" style={{ padding: '16px 20px', borderBottom: '1px solid var(--line-2)' }}>
              <div className="search" style={{ width: 280 }}>
                <Search size={16} />
                <input type="search" placeholder="Buscar por arquivo, identificador ou hash" value={q} onChange={(e) => setQ(e.target.value)}
                  aria-label="Buscar imagem" style={{ height: 36, borderRadius: 999 }} />
              </div>
              <select className="filter" value={storage} onChange={(e) => setStorage(e.target.value)} aria-label="Armazenamento">
                <option value="">Armazenamento: todos</option>
                {Object.entries(STORAGE).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
              </select>
              <select className="filter" value={origin} onChange={(e) => setOrigin(e.target.value)} aria-label="Origem">
                <option value="">Origem: todas</option>
                {Object.entries(ORIGIN).map(([k, o]) => <option key={k} value={k}>{o.label}</option>)}
              </select>
            </div>
            {shown.length === 0 ? (
              <Empty icon={Images} title={images.length ? 'Nenhuma imagem neste filtro' : 'Nenhuma imagem ainda'} />
            ) : (
              <table>
                <thead>
                  <tr><th>Imagem</th><th className="hide-sm">Origem</th><th className="hide-sm">Capturada</th><th>Análise</th><th>Armazenamento</th><th className="hide-sm">SHA-256</th></tr>
                </thead>
                <tbody>
                  {shown.map((i) => {
                    const o = ORIGIN[i.origin]
                    const s = STORAGE[i.storage_status]
                    return (
                      <tr key={i.id} className="link" onClick={() => navigate(`/projetos/${projectId}/imagens/${i.id}`)}>
                        <td>
                          <div className="person">
                            <span className={`thumb${i.storage_status === 'DELETED' ? '' : ' teal'}`} style={i.storage_status === 'DELETED' ? { background: 'var(--subtle)', border: '1px dashed var(--line)' } : undefined} />
                            <div><b><Link to={`/projetos/${projectId}/imagens/${i.id}`} onClick={(e) => e.stopPropagation()}>{i.original_filename ?? 'Imagem sem nome'}</Link></b><small className="mono">{shortId(i.id, 'IMG')}</small></div>
                          </div>
                        </td>
                        <td className="hide-sm"><span style={{ display: 'inline-flex', gap: 7, alignItems: 'center' }}><o.icon size={15} color="var(--muted)" />{o.label}</span></td>
                        <td className={`mono hide-sm${i.captured_at ? '' : ' faint'}`}>{fmtDate(i.captured_at)}</td>
                        <td><ImageResult img={i} /></td>
                        <td>{s && <Pill tone={s.tone} icon={s.icon}>{s.label}</Pill>}</td>
                        <td className="mono faint hide-sm" title={i.sha256}>{i.sha256.slice(0, 4)}…{i.sha256.slice(-4)}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </>
  )
}
