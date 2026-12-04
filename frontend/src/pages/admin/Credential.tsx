import { Copy, KeyRound, Smartphone } from 'lucide-react'
import { useState } from 'react'

/** D-04: the device credential is returned once and only its hash stays on the server (RN-DEV-19). */
export function Credential({ secret }: { secret: string }) {
  const [copied, setCopied] = useState<string>()
  const link = `${location.origin}/dispositivo#cred=${encodeURIComponent(secret)}`
  const copy = (text: string, what: string) => navigator.clipboard?.writeText(text).then(() => setCopied(what))
  return (
    <div className="alert amber" role="alert">
      <KeyRound size={18} />
      <div className="grow stack" style={{ gap: 10 }}>
        <strong>Credencial de acesso</strong>
        <code className="secret" style={{ wordBreak: 'break-all', fontSize: 13.5 }}>{secret}</code>
        <p>Para usar um celular como este dispositivo, abra o link de pareamento no celular.{location.hostname === 'localhost'
          ? ' No celular, troque "localhost" pelo endereço do PC na rede (o "Network" que aparece no terminal do PWA).' : ''}</p>
        <p>Esta credencial é exibida uma única vez e não pode ser recuperada depois. Se for perdida, gere uma nova na tela do dispositivo; a anterior é invalidada.</p>
        <div className="choices">
          <button type="button" className="btn sm" onClick={() => copy(secret, 'credencial')}>
            <Copy size={14} />{copied === 'credencial' ? 'Credencial copiada' : 'Copiar credencial'}
          </button>
          <button type="button" className="btn sm" onClick={() => copy(link, 'link')}>
            <Smartphone size={14} />{copied === 'link' ? 'Link copiado' : 'Copiar link de pareamento'}
          </button>
        </div>
      </div>
    </div>
  )
}
