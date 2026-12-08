import { useState } from 'react'
import { api, login } from '../api.js'
import { ErrorBanner, Field, inputProps } from '../ui.jsx'

// Public sign-up: anyone can create a patient account for himself.
// The server always makes it a patient account, so there is no role field.
export function SignupPage({ onSignedUp, onBack }) {
  const [form, setForm] = useState({
    first_name: '',
    last_name: '',
    mobile_number: '',
    sex: 'male',
    age: '',
    email: '',
    password: '',
    confirm: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function setField(name) {
    return (value) => setForm((f) => ({ ...f, [name]: value }))
  }

  async function submit(e) {
    e.preventDefault()
    setError('')
    if (form.password !== form.confirm) {
      setError('The two passwords do not match.')
      return
    }
    setBusy(true)
    try {
      await api('/auth/signup', {
        method: 'POST',
        body: {
          first_name: form.first_name.trim(),
          last_name: form.last_name.trim(),
          mobile_number: form.mobile_number.trim(),
          sex: form.sex,
          age: Number(form.age),
          password: form.password,
          email: form.email.trim() || null,
        },
      })
      // account created: log in straight away
      await login(form.mobile_number.trim(), form.password)
      onSignedUp()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-card" style={{ width: 'min(520px, 100%)' }}>
        <h1>Create your account</h1>
        <p>Register as a patient to book doctor appointments and see your prescriptions and reports.</p>
        <ErrorBanner error={error} onClose={() => setError('')} />
        <form onSubmit={submit}>
          <div className="form-grid">
            <Field label="First name"><input required {...inputProps(form.first_name, setField('first_name'))} /></Field>
            <Field label="Last name"><input required {...inputProps(form.last_name, setField('last_name'))} /></Field>
            <Field label="Mobile number" hint="You will use this to log in">
              <input required autoComplete="username" {...inputProps(form.mobile_number, setField('mobile_number'))} />
            </Field>
            <Field label="Email (optional)"><input type="email" {...inputProps(form.email, setField('email'))} /></Field>
            <Field label="Sex">
              <select value={form.sex} onChange={(e) => setField('sex')(e.target.value)}>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
              </select>
            </Field>
            <Field label="Age"><input required type="number" min="0" max="120" {...inputProps(form.age, setField('age'))} /></Field>
            <Field label="Password" hint="At least 8 characters">
              <input required type="password" minLength={8} autoComplete="new-password" {...inputProps(form.password, setField('password'))} />
            </Field>
            <Field label="Confirm password">
              <input required type="password" minLength={8} autoComplete="new-password" {...inputProps(form.confirm, setField('confirm'))} />
            </Field>
          </div>
          <button type="submit" className="primary" disabled={busy} style={{ width: '100%' }}>
            {busy ? 'Creating account…' : 'Create account'}
          </button>
        </form>
        <p className="link-row">
          Already have an account?{' '}
          <button type="button" className="link-btn" onClick={onBack}>Sign in</button>
        </p>
      </div>
    </div>
  )
}