import {
  Link,
  useLocation,
  useNavigate,
  useSearchParams,
} from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Card, Field, api, form, useAction } from './shared'
import type { User } from './types'
export function Auth({ forced = false }: { forced?: boolean }) {
  const loc = useLocation(),
    navigate = useNavigate(),
    [query] = useSearchParams(),
    action = useAction(),
    client = useQueryClient()
  const mode = forced ? 'login' : loc.pathname.slice(1),
    titles: Record<string, string> = {
      login: 'Sign in',
      register: 'Create an account',
      forgot: 'Recover your account',
      resend: 'Resend verification email',
      reset: 'Set a new password',
      verify: 'Verify your email',
    }
  return (
    <div className="auth-wrap">
      <Card title={titles[mode] || 'Sign in'}>
        <form
          className="work-form"
          key={mode}
          onSubmit={(e) => {
            const f = form(e)
            void action.run(async () => {
              if (mode === 'login') {
                const user = await api<User>('/auth/login', 'POST', f)
                client.clear()
                client.setQueryData(['/me'], user)
                if (!forced) navigate('/dashboard')
                return { message: 'Signed in.' }
              }
              if (mode === 'verify') {
                await api('/auth/verify', 'POST', { token: query.get('token') || '' })
                navigate('/login', { replace: true, state: { emailVerified: true } })
                return
              }
              if (mode === 'reset')
                return api('/auth/' + mode, 'POST', {
                  ...f,
                  token: query.get('token') || '',
                })
              return api('/auth/' + mode, 'POST', f)
            })
          }}
        >
          {mode === 'login' && loc.state?.emailVerified && (
            <p className="saved" role="status">Email verified. Sign in to FeeRoute.</p>
          )}
          {mode === 'register' && (
            <>
              <Field label="Name" name="name" />
              <Field label="Account type" name="role" initial="student">
                <option value="student">Student</option>
                <option value="parent">Parent or sponsor</option>
              </Field>
            </>
          )}
          {['register', 'login', 'forgot', 'resend'].includes(mode) && (
            <Field label="Email" type="email" name="email" />
          )}
          {['register', 'login', 'reset'].includes(mode) && (
            <Field
              label={
                mode === 'login'
                  ? 'Password'
                  : 'Password (at least 12 characters)'
              }
              type="password"
              name="password"
            />
          )}
          {mode === 'verify' && (
            <p>Confirm the email address used to register this account.</p>
          )}
          <button disabled={action.busy} className="primary">
            {titles[mode]}
          </button>
          {action.feedback}
        </form>
        <div className="text-links">
          {mode !== 'login' && <Link to="/login">Sign in</Link>}
          {['login', 'register', 'verify'].includes(mode) && (
            <Link to="/resend">Resend verification email</Link>
          )}
          {mode === 'login' && (
            <>
              <Link to="/register">Create an account</Link>
              <Link to="/forgot">Forgot password?</Link>
            </>
          )}
        </div>
      </Card>
    </div>
  )
}
