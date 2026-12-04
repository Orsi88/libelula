import {
  Activity, Building2, Camera, Check, CheckCircle2, CircleAlert, Clock, Copy, FileImage, FolderOpen, Fingerprint, Layers,
  UploadCloud, Weight, X, XCircle,
} from 'lucide-react'
import { useState, type DragEvent } from 'react'
import { Link, useParams } from 'react-router'
import { request, type UploadResult } from '../api'
import { useShell } from '../Layout'
import { Alert, Loading, PageHead, Pill } from '../ui'

const MAX_BYTES = 20 * 1024 * 1024 // RN-IMG-06, the same limit the API applies
const TYPES = ['image/jpeg', 'image/png']
type Origin = 'APP_CAPTURE' | 'UPLOAD'
type Picked = { file: File; origin: Origin; problem?: string }
type Row = UploadResult & { size: number }

const mb = (n: number) =>
  n < 1024 * 1024 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1024 / 1024).toFixed(1).replace('.', ',')} MB`
const check = (file: File) =>
  !TYPES.includes(file.type) ? 'Formato não aceito · envie JPEG ou PNG' : file.size > MAX_BYTES ? 'Acima do limite de 20 MB por arquivo' : undefined

export default function Upload() {
  const { projectId } = useParams()
  const { project } = useShell()
  const [picked, setPicked] = useState<Picked[]>([])
  const [rows, setRows] = useState<Row[]>()
  const [over, setOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()

  // Copy the FileList now: the input is cleared right after, before React runs the updater
  function add(files: FileList | null, origin: Origin) {
    const added = Array.from(files ?? []).map((file) => ({ file, origin, problem: check(file) }))
    setPicked((list) => [...list, ...added])
  }

  function drop(e: DragEvent) {
    e.preventDefault()
    setOver(false)
    add(e.dataTransfer.files, 'UPLOAD')
  }

  // One request per origin (APP_CAPTURE for the camera, UPLOAD for chosen files, RN-IMG-01); the API answers per file
  async function send() {
    const valid = picked.filter((p) => !p.problem)
    setBusy(true)
    setError(undefined)
    try {
      const out: Row[] = []
      const local: Row[] = picked.filter((p) => p.problem).map((p) => ({
        filename: p.file.name, status: 'rejected', image_id: null, reason: p.problem!, analysis_queued: false, size: p.file.size,
      }))
      for (const origin of ['APP_CAPTURE', 'UPLOAD'] as Origin[]) {
        const group = valid.filter((p) => p.origin === origin)
        if (group.length === 0) continue
        const body = new FormData()
        group.forEach((p) => body.append('files', p.file))
        body.append('origin', origin)
        const res = (await (await request(`/projects/${projectId}/images`, { method: 'POST', body })).json()) as UploadResult[]
        out.push(...res.map((r, i) => ({ ...r, size: group[i]?.file.size ?? 0 })))
      }
      setRows([...out, ...local])
      setPicked([])
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (!project) return <Loading />

  if (rows) {
    const n = (s: UploadResult['status']) => rows.filter((r) => r.status === s).length
    return (
      <>
        <PageHead title="Resultado do envio" lead="O lote foi processado arquivo por arquivo. Rejeições individuais não invalidam o restante do lote." />
        <div className="kpis">
          <div className="kpi green">
            <span className="kpi-label">Recebidas <CheckCircle2 size={17} /></span>
            <div className="kpi-value">{n('accepted')}</div>
            <div className="kpi-note">{rows.some((r) => r.status === 'accepted' && !r.analysis_queued) ? 'aguardando um modelo ativo' : 'na fila de análise'}</div>
          </div>
          <div className="kpi">
            <span className="kpi-label">Ignoradas <Fingerprint size={17} /></span>
            <div className="kpi-value">{n('duplicate')}</div>
            <div className="kpi-note">duplicidade por hash</div>
          </div>
          <div className="kpi red">
            <span className="kpi-label">Rejeitadas <XCircle size={17} /></span>
            <div className="kpi-value">{n('rejected')}</div>
            <div className="kpi-note">formato ou tamanho</div>
          </div>
        </div>
        <div className="card table-card">
          <table>
            <thead><tr><th>Arquivo</th><th>Tamanho</th><th>Resultado</th><th>Registro</th></tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <td>{r.filename}</td>
                  <td className="mono">{mb(r.size)}</td>
                  <td>
                    {r.status === 'accepted' && <Pill tone="green" icon={Check}>Recebida</Pill>}
                    {r.status === 'duplicate' && <Pill icon={Copy}>Ignorada</Pill>}
                    {r.status === 'rejected' && <Pill tone="red" icon={X}>Rejeitada</Pill>}
                  </td>
                  <td className="muted">
                    {r.status === 'accepted' && (r.analysis_queued ? 'Enfileirada para análise' : 'Recebida · aguardando um modelo ativo')}
                    {r.status === 'duplicate' && 'Mesmo SHA-256 de uma imagem já enviada · nada foi duplicado'}
                    {r.status === 'rejected' && r.reason}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="card-foot">
            <span>Reenviar o mesmo arquivo não cria imagem nova: o lote é idempotente por hash.</span>
            <div className="choices">
              <button type="button" className="btn" onClick={() => setRows(undefined)}>Enviar outro lote</button>
              <Link className="btn primary" to={`/projetos/${projectId}/ocorrencias`}><Activity size={16} />Ver ocorrências</Link>
            </div>
          </div>
        </div>
      </>
    )
  }

  const valid = picked.filter((p) => !p.problem)
  const total = valid.reduce((s, p) => s + p.file.size, 0)
  return (
    <>
      <PageHead
        title="Enviar imagens"
        lead="Envio manual em lote para o projeto. Cada arquivo aceito passa a existir como imagem do projeto e entra na fila de análise; nada é analisado no momento do envio."
      />
      <div className="split">
        <div className="stack">
          <div className={`drop${over ? ' over' : ''}`} onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)} onDrop={drop}>
            <span className="drop-icon"><UploadCloud size={26} /></span>
            <h2>Arraste os arquivos aqui</h2>
            <p>JPEG ou PNG · até 20 MB por arquivo</p>
            <div className="choices">
              <label className="btn primary">
                <FolderOpen size={17} /> Selecionar arquivos
                <input type="file" accept="image/jpeg,image/png" multiple hidden onChange={(e) => { add(e.target.files, 'UPLOAD'); e.target.value = '' }} />
              </label>
              <label className="btn">
                <Camera size={17} /> Tirar foto
                <input type="file" accept="image/jpeg,image/png" capture="environment" hidden onChange={(e) => { add(e.target.files, 'APP_CAPTURE'); e.target.value = '' }} />
              </label>
            </div>
          </div>

          {picked.length > 0 && (
            <div className="card">
              <div className="card-head">
                <h2 style={{ display: 'flex', alignItems: 'center', gap: 10 }}>Arquivos selecionados <span className="count">{picked.length}</span></h2>
                <button type="button" className="btn ghost sm" onClick={() => setPicked([])}>Limpar lista</button>
              </div>
              <table>
                <tbody>
                  {picked.map((p, i) => (
                    <tr key={i}>
                      <td>
                        <div className="person">
                          <span className="thumb teal" />
                          <span>{p.file.name}{p.origin === 'APP_CAPTURE' && <small><Camera size={12} /> Captura pelo app</small>}</span>
                        </div>
                      </td>
                      <td className="mono">{mb(p.file.size)}</td>
                      <td>{p.problem ? <span title={p.problem}><Pill tone="red" icon={CircleAlert}>Fora das regras</Pill></span> : <Pill icon={Check}>Pronto para envio</Pill>}</td>
                      <td style={{ width: 40 }}>
                        <button type="button" className="icon-btn" aria-label={`Remover ${p.file.name}`} onClick={() => setPicked((l) => l.filter((_, j) => j !== i))}><X size={16} /></button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="card-foot">
                <span>
                  {valid.length} arquivo{valid.length === 1 ? '' : 's'} válido{valid.length === 1 ? '' : 's'} · <span className="mono">{mb(total)}</span>
                  {picked.length > valid.length && ` · ${picked.length - valid.length} será(ão) rejeitado(s)`}
                </span>
                <div className="choices">
                  <button type="button" className="btn" onClick={() => setPicked([])}>Cancelar</button>
                  <button type="button" className="btn primary" disabled={busy || valid.length === 0} onClick={send}>
                    <UploadCloud size={17} />{busy ? 'Enviando…' : 'Enviar lote'}
                  </button>
                </div>
              </div>
            </div>
          )}
          {error && <Alert tone="red">{error}</Alert>}
        </div>

        <div className="stack">
          <div className="card pad stack">
            <div className="eyebrow">Destino do lote</div>
            <ul className="rules">
              <li><Building2 size={16} /><b>{project.organization_name}</b></li>
              <li><Layers size={16} /><b>{project.name}</b></li>
              <li><Clock size={16} /><span className="mono">{project.timezone}</span></li>
            </ul>
          </div>
          <div className="card pad stack">
            <div className="eyebrow">Regras aplicadas no recebimento</div>
            <ul className="rules">
              <li><FileImage size={16} />Somente JPEG e PNG (conferido pelo conteúdo)</li>
              <li><Weight size={16} />Máximo de 20 MB por arquivo</li>
              <li><Fingerprint size={16} />Duplicidade por SHA-256 é ignorada, sem erro</li>
            </ul>
          </div>
          <Alert>A data de captura vem do EXIF quando existir, no fuso do projeto. Sem EXIF, a imagem fica marcada como captura não rastreada e apenas o recebimento é registrado.</Alert>
        </div>
      </div>
    </>
  )
}
