import { ArrowRight, Eye, ScanEye } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { post, saveSession } from '../api'
import { useSession } from '../session'
import { Alert } from '../ui'

/** Split screen of the prototype (A-01/A-04): navy panel with the mascot, form on the right. */
export function AuthFrame({ children }: { children: ReactNode }) {
  return (
    <div className="auth">
      <aside className="auth-art">
        <div className="logo"><span className="logo-mark"><Eye size={19} /></span>Libélula</div>
        <span className="kicker"><ScanEye size={14} /> Monitoramento estrutural</span>
        <h1>Facilitando o Monitoramento da sua Obra</h1>
        <p>Coleta de imagens por organização e projeto, análise assíncrona por visão computacional e revisão humana registrada.</p>
        <img src="/mascote.webp" alt="Mascote libélula com capacete e câmera" />
      </aside>
      <main className="auth-form">{children}</main>
    </div>
  )
}

type Tokens = { access_token: string; refresh_token: string; must_change_password: boolean }

export default function Login() {
  const { reload } = useSession()
  const navigate = useNavigate()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setBusy(true)
    setError(undefined)
    try {
      const t = await post<Tokens>('/auth/login', { email: form.get('email'), password: form.get('password') }, false)
      saveSession(t.access_token, t.refresh_token)
      await reload()
      navigate(t.must_change_password ? '/trocar-senha' : '/')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame>
      <form onSubmit={submit}>
        <h2>Entrar no Libélula</h2>
        <p className="lead">Use o e-mail e a senha da sua conta.</p>
        <label className="field">
          E-mail
          <input name="email" type="email" autoComplete="username" placeholder="nome@empresa.com.br" required autoFocus />
          <span className="hint">Não existe cadastro público. Contas são criadas por um administrador.</span>
        </label>
        <label className="field">
          Senha
          <input name="password" type="password" autoComplete="current-password" required />
        </label>
        {error && <Alert tone="red">{error}</Alert>}
        <button type="submit" className="btn primary lg" disabled={busy}>
          {busy ? 'Entrando…' : <>Entrar <ArrowRight size={17} /></>}
        </button>
      </form>
    </AuthFrame>
  )
}
