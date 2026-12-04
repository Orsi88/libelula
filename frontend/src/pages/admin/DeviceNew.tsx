import { CheckCircle2, HardHat, Smartphone } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { get, send, type DeviceCreated, type Org } from '../../api'
import { Alert, Loading, PageHead } from '../../ui'
import { Credential } from './Credential'

export default function DeviceNew() {
  const [orgs, setOrgs] = useState<Org[]>()
  const [type, setType] = useState<'HELMET_CAMERA' | 'MOBILE_TEST'>('HELMET_CAMERA')
  const [created, setCreated] = useState<DeviceCreated>()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    get<Org[]>('/organizations').then((o) => setOrgs(o.filter((x) => x.status === 'ACTIVE'))).catch((e: Error) => setError(e.message))
  }, [])

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const d = new FormData(e.currentTarget)
    setBusy(true)
    setError(undefined)
    try {
      setCreated(await send<DeviceCreated>('POST', '/devices', {
        organization_id: d.get('organization_id'), name: String(d.get('name') ?? '').trim() || null, type,
      }))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (created) {
    const dev = created.device
    return (
      <>
        <PageHead back={{ to: '/admin/dispositivos', label: 'Inventário de Dispositivos' }}
          title={<span style={{ display: 'inline-flex', gap: 12, alignItems: 'center' }}><CheckCircle2 size={26} color="var(--green-dot)" />Dispositivo cadastrado</span>}
          meta={<span className="mono">{dev.code}{dev.name ? ` · ${dev.name}` : ''} · {dev.organization_name}</span>} />
        <Alert tone="blue">Ainda sem alocação a um projeto. Ele não coletará imagens até ser alocado.</Alert>
        <Credential secret={created.credential} />
        <div className="choices">
          <Link className="btn" to="/admin/dispositivos">Voltar ao inventário</Link>
          <Link className="btn primary" to={`/admin/dispositivos/${dev.id}`}>Abrir o dispositivo</Link>
        </div>
      </>
    )
  }

  if (!orgs) return error ? <Alert tone="red">{error}</Alert> : <Loading />
  return (
    <>
      <PageHead back={{ to: '/admin/dispositivos', label: 'Inventário de Dispositivos' }} title="Cadastro de Dispositivo"
        lead="O identificador (DEV-000000) é gerado pelo sistema, em sequência dentro da organização. O nome pode ser alterado depois." />
      <form onSubmit={submit} className="card form-panel" style={{ maxWidth: 720 }}>
        <div className="form-row">
          <label className="field">
            Organização
            <select name="organization_id" required defaultValue={orgs.length === 1 ? orgs[0].id : ''}>
              <option value="" disabled>Escolha…</option>
              {orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
            </select>
          </label>
          <label className="field">
            Nome do dispositivo <small>opcional</small>
            <input name="name" placeholder="Ex.: Capacete 04" />
          </label>
        </div>
        <div className="field" style={{ display: 'grid', gap: 6 }}>
          <b style={{ fontSize: 13.5 }}>Tipo</b>
          <div className="choices" role="radiogroup">
            {([['HELMET_CAMERA', 'Câmera de capacete', HardHat], ['MOBILE_TEST', 'Dispositivo móvel de teste (PWA)', Smartphone]] as const).map(([v, label, Icon]) => (
              <button key={v} type="button" role="radio" aria-checked={type === v} className={`chip${type === v ? ' on' : ''}`} onClick={() => setType(v)}>
                <Icon size={15} />{label}
              </button>
            ))}
          </div>
        </div>
        <Alert>O cadastro apenas registra o dispositivo na organização. Ele só passa a coletar depois de alocado a um projeto. A credencial gerada aparece uma única vez, na tela seguinte.</Alert>
        {error && <Alert tone="red">{error}</Alert>}
        <div className="choices">
          <button type="submit" className="btn primary" disabled={busy || orgs.length === 0}>{busy ? 'Cadastrando…' : 'Cadastrar e gerar credencial'}</button>
          <Link className="btn" to="/admin/dispositivos">Cancelar</Link>
        </div>
        {orgs.length === 0 && <Alert tone="amber">Não há organização ativa. Crie uma em Organizações.</Alert>}
      </form>
    </>
  )
}
