import { Copy, KeyRound } from 'lucide-react'
import type { UserRow } from '../../api'

/** The temporary password is returned once; there is no e-mail yet (P12), so the Admin passes it on. */
export function TemporaryPassword({ user, onClose }: { user: UserRow; onClose: () => void }) {
  return (
    <div className="alert amber" role="alert">
      <KeyRound size={18} />
      <div className="grow stack" style={{ gap: 10 }}>
        <strong>Senha temporária de {user.name} ({user.email})</strong>
        <div><code className="secret">{user.temporary_password}</code></div>
        <p>Ela aparece só agora. Repasse à pessoa; a troca é obrigatória no primeiro acesso.</p>
        <div className="choices">
          <button type="button" className="btn sm" onClick={() => navigator.clipboard?.writeText(user.temporary_password ?? '')}><Copy size={14} />Copiar</button>
          <button type="button" className="btn primary sm" onClick={onClose}>Já repassei</button>
        </div>
      </div>
    </div>
  )
}
