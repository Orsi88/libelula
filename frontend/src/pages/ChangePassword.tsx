import { KeyRound } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { post } from '../api'
import { useSession } from '../session'
import { Alert, Pill } from '../ui'
import { AuthFrame } from './Login'

export default function ChangePassword() {
  const { me, reload } = useSession()
  const navigate = useNavigate()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const forced = me?.must_change_password

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    if (form.get('new_password') !== form.get('confirm')) return setError('As senhas novas não são iguais.')
    setBusy(true)
    setError(undefined)
    try {
      await post('/auth/change-password', {
        current_password: form.get('current_password'),
        new_password: form.get('new_password'),
      })
      await reload()
      navigate('/')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame>
      <form onSubmit={submit}>
        {forced && <span><Pill tone="amber" icon={KeyRound}>Senha temporária em uso</Pill></span>}
        <h2>{forced ? 'Defina sua nova senha' : 'Trocar senha'}</h2>
        <p className="lead">{forced ? 'A troca é obrigatória antes do primeiro uso normal do sistema.' : 'Informe a senha atual e escolha a nova.'}</p>
        <label className="field">
          {forced ? 'Senha temporária' : 'Senha atual'}
          <input name="current_password" type="password" autoComplete="current-password" required autoFocus />
        </label>
        <label className="field">
          Nova senha
          <input name="new_password" type="password" autoComplete="new-password" required />
        </label>
        <label className="field">
          Confirmar nova senha
          <input name="confirm" type="password" autoComplete="new-password" required />
        </label>
        {error && <Alert tone="red">{error}</Alert>}
        <button type="submit" className="btn primary lg" disabled={busy}>{busy ? 'Salvando…' : forced ? 'Definir senha e entrar' : 'Salvar nova senha'}</button>
        {!forced && <Link to="/" className="btn ghost">Voltar</Link>}
      </form>
    </AuthFrame>
  )
}
