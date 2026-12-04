import { Check, Eye, RefreshCw, ScanSearch, Save, ShieldCheck, Sparkles, TriangleAlert, UserCheck, UserX, X } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { AuthImage } from '../AuthImage'
import { get, post, type Analysis, type OccurrenceDetail } from '../api'
import { useShell } from '../Layout'
import { Alert, DivergenceNote, fmtDate, Loading, NoDownload, OCC_STATUS, OccStatus, PageHead, pct, shortId } from '../ui'

function AnalysisBox({ a }: { a: Analysis }) {
  const done = a.status === 'SUCCEEDED'
  const anomaly = done && a.is_possible_anomaly
  return (
    <div className={`analysis${anomaly ? '' : ' neutral'}`}>
      <div className="head">
        <span>{done ? (anomaly ? 'Possível anomalia identificada' : 'Sem anomalia indicada') : `Análise ${a.status.toLowerCase()}`}</span>
        <b>{pct(a.confidence)}</b>
      </div>
      <div className="track"><div style={{ width: pct(a.confidence) }} /></div>
      <dl className="facts">
        <div><dt>Classe técnica</dt><dd>{a.predicted_label ?? '—'}</dd></div>
        <div><dt>ModelVersion</dt><dd>{a.model}</dd></div>
        <div><dt>Limiar aplicado</dt><dd>{Number(a.threshold).toFixed(2).replace('.', ',')}</dd></div>
        <div><dt>Solicitada em</dt><dd>{fmtDate(a.requested_at)}</dd></div>
      </dl>
    </div>
  )
}

function ReviewForm({ o, onDone }: { o: OccurrenceDetail; onDone: (o: OccurrenceDetail) => void }) {
  const last = o.reviews.at(-1)
  const correction = !!last
  const [decision, setDecision] = useState<string>()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    if (!decision) return setError('Escolha uma decisão.')
    const justification = String(new FormData(form).get('justification') ?? '').trim()
    setBusy(true)
    setError(undefined)
    try {
      onDone(await post<OccurrenceDetail>(`/occurrences/${o.id}/reviews`, { decision, justification: justification || null }))
      setDecision(undefined)
      form.reset()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const keep = (d: string) => (correction && last.decision === d ? 'Manter ' : '')
  return (
    <form onSubmit={submit} className={`card pad decision${correction ? ' correction' : ''}`}>
      <div className="decision-head">
        {correction ? <TriangleAlert size={20} /> : <ScanSearch size={20} color="var(--teal)" />}
        <div>
          <h2>{correction ? 'Corrigir revisão' : 'Registrar decisão'}</h2>
          <p className="muted" style={{ marginTop: 4 }}>
            {correction
              ? 'A decisão anterior não é apagada. A correção cria um novo registro no histórico, com autor, data e justificativa, e o status passa a indicar que houve revisão.'
              : 'A indicação do modelo não é diagnóstico. Confirme se há anomalia na estrutura ou descarte a indicação.'}
          </p>
        </div>
      </div>
      {correction && (
        <div className="field" style={{ display: 'grid', gap: 6 }}>
          <b style={{ fontSize: 13.5 }}>Decisão anterior</b>
          <div className="prev"><OccStatus status={last.decision} /> {last.reviewed_by} · {fmtDate(last.reviewed_at)}</div>
        </div>
      )}
      <div style={{ display: 'grid', gap: 6 }}>
        <b style={{ fontSize: 13.5 }}>{correction ? 'Nova decisão' : 'Decisão'}</b>
        <div className="choices" role="radiogroup">
          <button type="button" role="radio" aria-checked={decision === 'CONFIRMED'} className={`choice confirm${decision === 'CONFIRMED' ? ' on' : ''}`} onClick={() => setDecision('CONFIRMED')}>
            <Check size={16} /> {keep('CONFIRMED') ? 'Manter confirmada' : 'Confirmar anomalia'}
          </button>
          <button type="button" role="radio" aria-checked={decision === 'DISCARDED'} className={`choice discard${decision === 'DISCARDED' ? ' on' : ''}`} onClick={() => setDecision('DISCARDED')}>
            <X size={16} /> {keep('DISCARDED') ? 'Manter descartada' : 'Descartar indicação'}
          </button>
        </div>
      </div>
      <label className="field">
        <span>Justificativa · {correction ? <span className="req">obrigatória</span> : <span className="faint">opcional</span>}</span>
        <textarea name="justification" rows={3} required={correction}
          placeholder={correction ? 'Explique o que mudou desde a decisão anterior.' : 'Ex.: fissura visível na face norte, abertura aparente.'} />
        {correction && <small>Sem justificativa a correção não é registrada. O texto integra o histórico.</small>}
      </label>
      {error && <Alert tone="red">{error}</Alert>}
      <div className="choices">
        <button type="submit" className="btn primary" disabled={busy}><Save size={16} />{busy ? 'Registrando…' : correction ? 'Registrar correção' : 'Registrar decisão'}</button>
      </div>
    </form>
  )
}

export default function OccurrencePage() {
  const { projectId, occurrenceId } = useParams()
  const { project } = useShell()
  const [o, setO] = useState<OccurrenceDetail>()
  const [error, setError] = useState<string>()

  useEffect(() => {
    get<OccurrenceDetail>(`/occurrences/${occurrenceId}`).then(setO).catch((e: Error) => setError(e.message))
  }, [occurrenceId])

  if (!o) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  const latest = o.analyses.at(-1)
  const older = o.analyses.slice(0, -1).reverse()

  // History: analyses, the occurrence itself and the reviews, oldest first
  const history = [
    ...o.analyses.map((a) => ({
      at: a.requested_at, icon: ScanSearch, tone: 'purple',
      title: `Análise ${a.status === 'SUCCEEDED' ? 'concluída' : a.status.toLowerCase()}${a.is_possible_anomaly ? ` · possível anomalia (${pct(a.confidence)})` : ''}`,
      by: a.model, text: undefined as string | null | undefined,
    })),
    { at: o.created_at, icon: Sparkles, tone: '', title: 'Ocorrência criada · aguardando revisão humana', by: 'Sistema', text: undefined },
    ...o.reviews.map((r) => ({
      at: r.reviewed_at, icon: r.decision === 'CONFIRMED' ? UserCheck : UserX, tone: r.decision === 'CONFIRMED' ? 'red' : 'teal',
      title: `${r.sequence > 1 ? 'Correção · ' : ''}${OCC_STATUS[r.decision]?.label ?? r.decision}`, by: r.reviewed_by, text: r.justification,
    })),
  ].sort((a, b) => a.at.localeCompare(b.at))

  return (
    <>
      <PageHead
        back={{ to: `/projetos/${projectId}/ocorrencias`, label: 'Ocorrências' }}
        title={o.original_filename ?? 'Imagem sem nome'}
        meta={<span className="mono">{shortId(o.id, 'OCC')} · imagem {shortId(o.image_id, 'IMG')}</span>}
        actions={<>
          <OccStatus status={o.status} />
          {project?.can_review && project.status === 'ACTIVE' && (
            <Link className="btn" to={`/projetos/${projectId}/imagens/${o.image_id}?reprocessar=1`}><RefreshCw size={16} />Reprocessar imagem</Link>
          )}
        </>}
      />
      <div className="split">
        <div className="stack">
          <div className="card">
            <div className="evidence">
              {o.image_available ? <AuthImage imageId={o.image_id} alt={`Imagem ${o.original_filename ?? ''}`} /> : <span className="tag">Arquivo da imagem removido</span>}
              <span className="tag tl"><ShieldCheck size={13} /> Evidência</span>
              {o.captured_at && <span className="tag bl">{fmtDate(o.captured_at)}</span>}
            </div>
            <div className="evidence-foot"><span><Eye size={15} /> Visualização permitida conforme acesso</span><NoDownload /></div>
          </div>

          <div className="card pad stack">
            <div className="eyebrow">Análise da IA</div>
            {latest ? <AnalysisBox a={latest} /> : <p className="muted">Nenhuma análise registrada.</p>}
            <DivergenceNote analyses={o.analyses} />
            {older.length > 0 && (
              <details>
                <summary className="muted" style={{ cursor: 'pointer' }}>Análises anteriores ({older.length})</summary>
                <div className="stack" style={{ marginTop: 12 }}>{older.map((a) => <AnalysisBox key={a.id} a={a} />)}</div>
              </details>
            )}
            <Alert tone="purple">Indicação produzida por modelo de visão computacional. Não constitui diagnóstico estrutural. Classificação em nível de imagem, sem região demarcada.</Alert>
          </div>

          {o.can_review
            ? <ReviewForm o={o} onDone={setO} />
            : <Alert tone="blue" title="Somente leitura">
                {project && ['COMPLETED', 'CANCELLED'].includes(project.status)
                  ? 'Projeto encerrado: ocorrências e histórico seguem consultáveis, mas não recebem novas revisões.'
                  : 'Seu papel permite consultar a ocorrência e o histórico, sem decidir. Responsável e Admin revisam.'}
              </Alert>}
        </div>

        <div className="stack">
          <div className="card pad stack">
            <div className="eyebrow">Dados da captura</div>
            <dl className="facts">
              <div><dt>Imagem</dt><dd className="mono"><Link to={`/projetos/${projectId}/imagens/${o.image_id}`}>{shortId(o.image_id, 'IMG')}</Link></dd></div>
              <div><dt>Arquivo</dt><dd>{o.original_filename ?? '—'}</dd></div>
              <div><dt>Capturada em</dt><dd>{fmtDate(o.captured_at)}</dd></div>
              <div><dt>Recebida em</dt><dd>{fmtDate(o.received_at)}</dd></div>
              <div><dt>Localização</dt><dd>{o.latitude ? `${Number(o.latitude).toFixed(5)} / ${Number(o.longitude).toFixed(5)}` : 'Não informada'}</dd></div>
            </dl>
          </div>
          <div className="card pad stack">
            <div className="eyebrow">Histórico da ocorrência</div>
            <ol className="timeline">
              {history.map((h, i) => (
                <li key={i}>
                  <span className={`tl-icon ${h.tone}`}><h.icon size={15} /></span>
                  <div>
                    <b>{h.title}</b>
                    <span className="when">{fmtDate(h.at)}</span>
                    <div className="muted" style={{ fontSize: 13 }}>{h.by}</div>
                    {h.text && <q>{h.text}</q>}
                  </div>
                </li>
              ))}
            </ol>
            <p className="faint" style={{ fontSize: 12, borderTop: '1px solid var(--line-2)', paddingTop: 12 }}>
              Registros de decisão não são editados nem removidos. Cada correção acrescenta uma entrada.
            </p>
          </div>
        </div>
      </div>
    </>
  )
}
