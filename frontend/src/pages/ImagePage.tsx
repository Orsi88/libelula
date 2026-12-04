import { CheckCircle2, CircleAlert, Clock, Eye, FileQuestion, FileX2, Loader, RefreshCw, ScanSearch, ShieldCheck, Timer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { AuthImage } from '../AuthImage'
import { get, post, type ImageAnalysis, type ImageDetail } from '../api'
import { useShell } from '../Layout'
import { Alert, DivergenceNote, fmtDate, Loading, NoDownload, OccStatus, ORIGIN, PageHead, pct, Pill, shortId, type Tone } from '../ui'

const PROCESSING: Record<string, { label: string; tone: Tone; icon: typeof Clock }> = {
  RECEIVED: { label: 'Recebida · aguardando modelo', tone: 'neutral', icon: Clock },
  QUEUED: { label: 'Na fila', tone: 'neutral', icon: Clock },
  PROCESSING: { label: 'Processando', tone: 'blue', icon: Loader },
  PROCESSED: { label: 'Processada', tone: 'green', icon: CheckCircle2 },
  FAILED: { label: 'Falha no processamento', tone: 'red', icon: CircleAlert },
}
const STORAGE: Record<string, { label: string; tone: Tone; icon: typeof Timer }> = {
  TEMPORARY: { label: 'Temporária', tone: 'teal', icon: Timer },
  PERMANENT: { label: 'Evidência permanente', tone: 'purple', icon: ShieldCheck },
  DELETED: { label: 'Binário removido', tone: 'neutral', icon: FileX2 },
}
const threshold = (t: string) => Number(t).toFixed(2).replace('.', ',')
const kb = (n: number) => (n < 1024 * 1024 ? `${Math.round(n / 1024)} KB` : `${(n / 1024 / 1024).toFixed(1).replace('.', ',')} MB`)

/** One analysis as in P-04: the latest highlighted, earlier ones grey and kept ("preservada", RN-AI-13). */
function AnalysisRow({ a, latest }: { a: ImageAnalysis; latest: boolean }) {
  const line = <p className="mono faint" style={{ fontSize: 11.5 }}>{a.predicted_label && `classe: ${a.predicted_label} · `}{a.model} · limiar {threshold(a.threshold)} · {fmtDate(a.finished_at ?? a.requested_at)}</p>
  if (a.status === 'FAILED')
    return (
      <div className="analysis" style={{ borderColor: 'var(--red-line)', background: 'var(--red-bg)' }}>
        <div className="head" style={{ color: 'var(--red)' }}><span>Falha na análise{latest ? '' : ' · anterior'}</span></div>
        <p style={{ color: 'var(--red)', fontSize: 13, margin: '8px 0' }}>{a.error_message ?? 'Sem mensagem de erro registrada.'}</p>
        {line}
      </div>
    )
  if (a.status !== 'SUCCEEDED')
    return <div className="analysis neutral"><div className="head" style={{ color: 'var(--muted)' }}><span>{a.status === 'RUNNING' ? 'Analisando…' : 'Na fila de análise'}</span></div>{line}</div>
  const grey = !latest
  return (
    <div className={`analysis${a.is_possible_anomaly && !grey ? '' : ' neutral'}`} style={grey ? { background: 'var(--subtle)' } : undefined}>
      <div className="head" style={grey ? { color: 'var(--muted)' } : undefined}>
        <span>{grey ? 'Análise anterior · preservada' : a.is_possible_anomaly ? 'Possível anomalia identificada' : 'Sem anomalia indicada'}</span>
        <b>{pct(a.confidence)}</b>
      </div>
      <div className="track"><div style={{ width: pct(a.confidence), ...(grey ? { background: 'var(--faint)' } : {}) }} /></div>
      {line}
    </div>
  )
}

/** Same refusals as the API (P20, P22, P25); the API has the last word. */
function refusal(img: ImageDetail, projectStatus: string | undefined) {
  if (projectStatus !== 'ACTIVE') return 'Projeto arquivado, concluído ou cancelado não aceita reprocessamento.'
  if (img.storage_status === 'DELETED') return 'O arquivo desta imagem foi removido; reenvie o mesmo arquivo para reprocessar.'
  if (!img.active_model) return 'Não há versão de modelo ativa para reprocessar.'
  if (['QUEUED', 'RUNNING'].includes(img.analyses[0]?.status ?? '')) return 'Esta imagem já tem uma análise na fila ou em andamento.'
  return undefined
}

/** O-05: confirmation before a new analysis with the active version (P19). */
function ReprocessPanel({ img, projectStatus, onDone, onCancel }: {
  img: ImageDetail; projectStatus: string | undefined; onDone: (i: ImageDetail) => void; onCancel: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const blocked = refusal(img, projectStatus)
  const current = img.analyses.find((a) => a.status === 'SUCCEEDED')

  async function confirm() {
    setBusy(true)
    setError(undefined)
    try {
      onDone(await post<ImageDetail>(`/images/${img.id}/reprocess`, {}))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card pad decision">
      <div className="decision-head">
        <RefreshCw size={20} color="var(--teal)" />
        <div>
          <h2>Reprocessar imagem</h2>
          <p className="muted" style={{ marginTop: 4 }}>Uma nova análise será criada com a versão ativa do modelo. A análise anterior permanece registrada e a decisão humana já tomada não é alterada.</p>
        </div>
      </div>
      <dl className="facts prev" style={{ display: 'grid' }}>
        <div><dt>Imagem</dt><dd className="mono">{shortId(img.id, 'IMG')}</dd></div>
        <div><dt>Análise atual</dt><dd className="mono">{current ? `${current.model} · ${pct(current.confidence)}` : 'Nenhuma'}</dd></div>
        <div><dt>Versão ativa do modelo</dt><dd className="mono">{img.active_model ? `${img.active_model} · limiar ${threshold(img.active_threshold!)}` : 'Nenhuma'}</dd></div>
        <div><dt>Binário</dt><dd>{img.storage_status === 'DELETED' ? 'Removido' : 'Disponível'}</dd></div>
      </dl>
      {blocked && <Alert tone="amber">{blocked}</Alert>}
      {error && <Alert tone="red">{error}</Alert>}
      <div className="choices">
        <button type="button" className="btn primary" disabled={busy || !!blocked} onClick={confirm}><RefreshCw size={16} />{busy ? 'Enviando…' : 'Confirmar reprocessamento'}</button>
        <button type="button" className="btn" onClick={onCancel}>Cancelar</button>
      </div>
    </div>
  )
}

export default function ImagePage() {
  const { projectId, imageId } = useParams()
  const { project } = useShell()
  const [img, setImg] = useState<ImageDetail>()
  const [error, setError] = useState<string>()
  const [params, setParams] = useSearchParams()
  const reprocessing = params.has('reprocessar')
  const setReprocessing = (on: boolean) => setParams(on ? { reprocessar: '1' } : {}, { replace: true })

  useEffect(() => {
    get<ImageDetail>(`/images/${imageId}`).then(setImg).catch((e: Error) => setError(e.message))
  }, [imageId])

  if (!img) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  const proc = PROCESSING[img.processing_status] ?? PROCESSING.RECEIVED
  const store = STORAGE[img.storage_status] ?? STORAGE.TEMPORARY
  const origin = ORIGIN[img.origin]
  const removed = img.storage_status === 'DELETED'
  const exif = Object.entries(img.exif_metadata ?? {}).filter(([, v]) => ['string', 'number'].includes(typeof v))

  return (
    <>
      <PageHead
        back={{ to: `/projetos/${projectId}/imagens`, label: 'Imagens / Evidências' }}
        title={img.original_filename ?? 'Imagem sem nome'}
        meta={<span className="mono">{shortId(img.id, 'IMG')}</span>}
        actions={<>
          <Pill tone={proc.tone} icon={proc.icon}>{proc.label}</Pill>
          {img.occurrence_id && <Link className="btn" to={`/projetos/${projectId}/ocorrencias/${img.occurrence_id}`}><ScanSearch size={16} />Abrir ocorrência</Link>}
          {project?.can_review && !reprocessing && <button type="button" className="btn" onClick={() => setReprocessing(true)}><RefreshCw size={16} />Reprocessar imagem</button>}
        </>}
      />

      {img.processing_status === 'FAILED' && (
        <Alert tone="red" title="A análise desta imagem falhou">A imagem continua registrada no projeto. O motivo aparece em Análises, abaixo.</Alert>
      )}
      {removed && (
        <Alert tone="amber" title="Evidência expirada">O arquivo da imagem foi removido. A identidade, o hash e as análises continuam registrados.</Alert>
      )}

      <div className="split">
        <div className="stack">
          {reprocessing && project?.can_review && (
            <ReprocessPanel img={img} projectStatus={project.status} onCancel={() => setReprocessing(false)}
              onDone={(i) => { setImg(i); setReprocessing(false) }} />
          )}
          <div className="card">
            <div className="evidence" style={{ aspectRatio: '4 / 3' }}>
              {removed ? <span className="tag"><FileX2 size={13} /> Binário removido</span> : <AuthImage imageId={img.id} alt={`Imagem ${img.original_filename ?? ''}`} />}
              <span className="tag bl"><origin.icon size={13} /> {origin.label}{img.captured_at ? ` · ${fmtDate(img.captured_at)}` : ''}</span>
            </div>
            <div className="evidence-foot"><span><Eye size={15} /> Visualização permitida conforme acesso</span><NoDownload /></div>
          </div>

          <div className="card pad stack">
            <div className="eyebrow">Análises</div>
            {img.analyses.length === 0
              ? <p className="muted">Nenhuma análise ainda. A imagem é analisada quando houver um modelo ativo.</p>
              : img.analyses.map((a, i) => <AnalysisRow key={a.id} a={a} latest={i === 0 || a.id === img.analyses.find((x) => x.status === 'SUCCEEDED')?.id} />)}
            <DivergenceNote analyses={img.analyses} />
            {img.occurrence_status && (
              <div className="prev"><span>Ocorrência:</span><OccStatus status={img.occurrence_status} /></div>
            )}
            <Alert tone="purple">Indicação produzida por modelo de visão computacional. Não constitui diagnóstico estrutural; a classificação é em nível de imagem, sem região demarcada.</Alert>
          </div>
        </div>

        <div className="stack">
          <div className="card pad stack">
            <div className="eyebrow">Identificação</div>
            <dl className="facts">
              <div><dt>Origem</dt><dd>{origin.label} · <span className="mono">{img.origin}</span></dd></div>
              <div><dt>Organização</dt><dd>{project?.organization_name ?? '—'}</dd></div>
              <div><dt>Projeto</dt><dd>{project?.name ?? '—'}</dd></div>
              <div><dt>{img.origin === 'APP_CAPTURE' ? 'Capturada por' : 'Enviada por'}</dt><dd>{img.sent_by ?? 'Não aplicável'}</dd></div>
              <div><dt>Arquivo</dt><dd className="mono">{img.mime_type} · {kb(img.size_bytes)}</dd></div>
            </dl>
          </div>

          <div className="card pad stack">
            <div className="eyebrow">Temporalidade</div>
            <dl className="facts">
              <div><dt>Capturada em</dt><dd className={`mono${img.captured_at ? '' : ' faint'}`}>{fmtDate(img.captured_at)}</dd></div>
              <div><dt>Recebida em</dt><dd className="mono">{fmtDate(img.received_at)}</dd></div>
              <div><dt>Processada em</dt><dd className={`mono${img.processed_at ? '' : ' faint'}`}>{img.processed_at ? fmtDate(img.processed_at) : '—'}</dd></div>
            </dl>
            <p className="faint" style={{ fontSize: 12, borderTop: '1px solid var(--line-2)', paddingTop: 12 }}>
              Três instantes distintos. O horário de recebimento nunca substitui o de captura.
            </p>
          </div>

          <div className="card pad stack">
            <div className="eyebrow">Localização</div>
            {img.latitude ? (
              <dl className="facts">
                <div><dt>Latitude</dt><dd className="mono">{Number(img.latitude).toFixed(6).replace('.', ',')}</dd></div>
                <div><dt>Longitude</dt><dd className="mono">{Number(img.longitude).toFixed(6).replace('.', ',')}</dd></div>
                <div><dt>Precisão</dt><dd className="mono">{img.location_accuracy_m ? `${Number(img.location_accuracy_m)} m` : 'Não informada'}</dd></div>
              </dl>
            ) : <p className="muted">Não informada pelo arquivo.</p>}
          </div>

          <div className="card pad stack">
            <div className="eyebrow">Metadados informados pelo arquivo (EXIF)</div>
            <p className="faint" style={{ fontSize: 12.5 }}>Informação fornecida pelo próprio arquivo, não verificada pelo Libélula.</p>
            {exif.length === 0 ? <span><Pill icon={FileQuestion}>Não rastreado</Pill></span> : (
              <dl className="facts" style={{ maxHeight: 240, overflowY: 'auto' }}>
                {exif.map(([k, v]) => <div key={k}><dt>{k}</dt><dd className="mono" style={{ fontSize: 12 }}>{String(v)}</dd></div>)}
              </dl>
            )}
          </div>

          <div className="card pad stack">
            <div className="eyebrow">Armazenamento</div>
            <dl className="facts">
              <div><dt>Status</dt><dd><Pill tone={store.tone} icon={store.icon}>{store.label}</Pill></dd></div>
              <div><dt>Binário</dt><dd>{removed ? 'Removido' : 'Disponível'}</dd></div>
            </dl>
            <div>
              <div className="muted" style={{ fontSize: 13.5, marginBottom: 6 }}>SHA-256</div>
              <code className="mono" style={{ display: 'block', wordBreak: 'break-all', padding: '10px 12px', border: '1px solid var(--line)', borderRadius: 10, background: 'var(--subtle)' }}>{img.sha256}</code>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}
