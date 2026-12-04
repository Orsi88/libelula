import { Building2, Clock, Cpu, Images, ScanSearch, UploadCloud, UserRoundSearch } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { get, PROJECT_STATUS, type ImageItem, type OccurrenceItem } from '../api'
import { useShell } from '../Layout'
import { Alert, Empty, fmtDate, ImageResult, Loading, OCC_STATUS, PageHead, Pill, PROJECT_TONE, shortId } from '../ui'

const PENDING = ['RECEIVED', 'QUEUED', 'PROCESSING']
const DAY = 24 * 60 * 60 * 1000

export default function Overview() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const { project } = useShell()
  const [images, setImages] = useState<ImageItem[]>()
  const [occ, setOcc] = useState<OccurrenceItem[]>()
  const [error, setError] = useState<string>()

  useEffect(() => {
    setImages(undefined)
    Promise.all([get<ImageItem[]>(`/projects/${projectId}/images`), get<OccurrenceItem[]>(`/projects/${projectId}/occurrences`)])
      .then(([i, o]) => { setImages(i); setOcc(o) })
      .catch((e: Error) => setError(e.message))
  }, [projectId])

  if (error) return <Alert tone="red">{error}</Alert>
  if (!project || !images || !occ) return <Loading />

  const count = (s: string) => images.filter((i) => i.processing_status === s).length
  const pending = images.filter((i) => PENDING.includes(i.processing_status))
  const lastDay = images.filter((i) => Date.now() - new Date(i.received_at).getTime() < DAY).length
  const awaiting = occ.filter((o) => o.status === 'AWAITING_REVIEW').length
  const failed = count('FAILED')
  const model = images.find((i) => i.analysis)?.analysis?.model
  const canSend = project.can_upload && project.status === 'ACTIVE'

  return (
    <>
      <PageHead
        title="Visão Geral"
        meta={<>
          <Pill tone={PROJECT_TONE[project.status]} dot>{PROJECT_STATUS[project.status]}</Pill>
          <span className="mono"><Clock size={14} />{project.timezone}</span>
          <span><Building2 size={14} />{project.organization_name}</span>
        </>}
        actions={canSend && <Link className="btn primary" to={`/projetos/${projectId}/enviar`}><UploadCloud size={17} />Enviar imagens</Link>}
      />

      {awaiting > 0 && (
        <Alert tone="purple" title={`${awaiting} ocorrência${awaiting > 1 ? 's' : ''} aguardando revisão humana`}
          action={<Link className="btn sm" to={`/projetos/${projectId}/ocorrencias`}>Abrir ocorrências</Link>}>
          Indicações produzidas pelo modelo. Necessitam avaliação humana antes de qualquer conclusão.
        </Alert>
      )}

      <div className="kpis">
        <div className="kpi">
          <span className="kpi-label">Imagens recebidas <Images size={17} color="var(--teal)" /></span>
          <div className="kpi-value">{images.length.toLocaleString('pt-BR')}</div>
          <div className="kpi-note">{lastDay} nas últimas 24 h</div>
        </div>
        <div className="kpi">
          <span className="kpi-label">Pendentes no pipeline <Cpu size={17} color="var(--blue)" /></span>
          <div className="kpi-value">{pending.length}</div>
          <div className="pipe" aria-hidden><div style={{ width: images.length ? `${(pending.length / images.length) * 100}%` : 0 }} /></div>
          <div className="kpi-note">{count('RECEIVED')} sem modelo · {count('QUEUED')} na fila · {count('PROCESSING')} processando{failed ? ` · ${failed} com falha` : ''}</div>
        </div>
        <div className="kpi">
          <span className="kpi-label">Possíveis anomalias <ScanSearch size={17} color="var(--purple)" /></span>
          <div className="kpi-value" style={{ color: 'var(--purple)' }}>{occ.length}</div>
          <div className="kpi-note">indicações do modelo{model ? ` ${model}` : ''}</div>
        </div>
        <button type="button" className="kpi purple" onClick={() => navigate(`/projetos/${projectId}/ocorrencias`)}>
          <span className="kpi-label">Aguardando revisão <UserRoundSearch size={17} /></span>
          <div className="kpi-value">{awaiting}</div>
          <div className="kpi-note">decisão humana pendente</div>
        </button>
      </div>

      <div className="split">
        <div className="card">
          <div className="card-head">
            <h2>Últimas imagens recebidas</h2>
            <Link to={`/projetos/${projectId}/imagens`} style={{ fontWeight: 600 }}>Ver todas</Link>
          </div>
          {images.length === 0 ? (
            <Empty icon={Images} title="Nenhuma imagem ainda">
              {canSend ? <>Comece em <Link to={`/projetos/${projectId}/enviar`}>Enviar imagens</Link>.</> : 'As imagens enviadas ao projeto aparecem aqui.'}
            </Empty>
          ) : (
            <table>
              <tbody>
                {images.slice(0, 6).map((i) => (
                  <tr key={i.id} className="link" onClick={() => navigate(`/projetos/${projectId}/imagens/${i.id}`)}>
                    <td>
                      <div className="person">
                        <span className="thumb teal" />
                        <div><b>{i.original_filename ?? 'Imagem sem nome'}</b><small className="mono">{shortId(i.id, 'IMG')} · recebida {fmtDate(i.received_at)}</small></div>
                      </div>
                    </td>
                    <td style={{ textAlign: 'right' }}><ImageResult img={i} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card pad stack">
          <h2>Revisão humana</h2>
          <dl className="facts">
            {Object.entries(OCC_STATUS).map(([s, { label, icon: Icon }]) => (
              <div key={s}><dt style={{ display: 'flex', gap: 8, alignItems: 'center' }}><Icon size={15} />{label}</dt><dd className="mono">{occ.filter((o) => o.status === s).length}</dd></div>
            ))}
          </dl>
          <Alert>O modelo só indica possíveis anomalias. Confirmar ou descartar é sempre uma decisão humana registrada no histórico.</Alert>
        </div>
      </div>
    </>
  )
}
