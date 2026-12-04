import { Archive, ArchiveRestore, CheckCircle2, XCircle, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router'
import { PROJECT_STATUS, send } from '../api'
import { useShell } from '../Layout'
import { Alert, Loading, PageHead, Pill, PROJECT_TONE } from '../ui'

// P15: Ativo ↔ Arquivado; Ativo ou Arquivado → Concluído ou Cancelado (definitivos)
const ACTIONS: { to: string; from: string[]; title: string; icon: LucideIcon; text: string; button: string; final?: boolean; danger?: boolean }[] = [
  { to: 'ARCHIVED', from: ['ACTIVE'], title: 'Arquivar', icon: Archive, button: 'Arquivar projeto',
    text: 'Pausa novas entradas de imagem e o reprocessamento. Consulta, revisão de ocorrências existentes e equipe continuam disponíveis. Pode ser reativado depois.' },
  { to: 'ACTIVE', from: ['ARCHIVED'], title: 'Reativar', icon: ArchiveRestore, button: 'Reativar projeto',
    text: 'Volta a aceitar imagens novas.' },
  { to: 'COMPLETED', from: ['ACTIVE', 'ARCHIVED'], title: 'Concluir', icon: CheckCircle2, button: 'Concluir projeto', final: true,
    text: 'Encerra as alocações de dispositivo automaticamente. Exige nenhuma ocorrência aguardando revisão. Estado definitivo: bloqueia imagens, análises e revisões.' },
  { to: 'CANCELLED', from: ['ACTIVE', 'ARCHIVED'], title: 'Cancelar', icon: XCircle, button: 'Cancelar projeto', final: true, danger: true,
    text: 'Encerra as alocações de dispositivo automaticamente. Exige nenhuma ocorrência aguardando revisão. Estado definitivo — use apenas quando o projeto não seguirá adiante.' },
]

export default function ProjectStatus() {
  const { projectId } = useParams()
  const { project, reloadProjects } = useShell()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  if (!project) return <Loading />
  const options = ACTIONS.filter((a) => a.from.includes(project.status))

  async function go(to: string, label: string, final?: boolean) {
    if (!confirm(`${label}?${final ? ' Esta mudança é definitiva.' : ''}`)) return
    setBusy(true)
    setError(undefined)
    try {
      await send('POST', `/projects/${projectId}/status`, { status: to })
      await reloadProjects()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Situação do projeto" lead="Concluído e Cancelado são estados definitivos. Não há exclusão física de projeto." />
      <div className="card pad" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <span style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span className="muted">Status atual</span>
          <Pill tone={PROJECT_TONE[project.status]} dot>{PROJECT_STATUS[project.status]}</Pill>
        </span>
        <b>{project.name}</b>
      </div>
      {error && <Alert tone="red" title="A mudança não foi feita">{error}</Alert>}
      {options.length === 0 ? (
        <Alert tone="blue" title="Projeto encerrado">Este projeto está {PROJECT_STATUS[project.status].toLowerCase()} e não muda mais. Ocorrências, equipe e histórico seguem disponíveis para consulta.</Alert>
      ) : (
        <div className="status-grid">
          {options.map((a) => (
            <div key={a.to} className={`card status-card${a.danger ? ' red' : ''}`} style={a.danger ? { gridColumn: '1 / -1' } : undefined}>
              <h2><a.icon size={19} />{a.title}</h2>
              <p>{a.text}</p>
              <button type="button" className={`btn${a.danger ? ' danger' : ''}`} disabled={busy} onClick={() => void go(a.to, a.button, a.final)}>
                {a.button}
              </button>
            </div>
          ))}
        </div>
      )}
    </>
  )
}
