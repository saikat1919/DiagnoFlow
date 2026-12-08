import { useCallback, useEffect, useRef, useState } from 'react'
import { api, formatTime, fullName, localDateISO, money, qs, userName } from '../api.js'
import { Badge, Empty, ErrorBanner, Field, Pager, inputProps } from '../ui.jsx'
import { scheduleSummary } from './doctors.jsx'

const PAGE_SIZE = 20

/* ---------------- Doctor dashboard ---------------- */

export function DoctorDashboard({ user, go }) {
  const [profile, setProfile] = useState(null)
  const [today, setToday] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/doctor/me').then(setProfile).catch((e) => setError(e.message))
    api(`/doctor/appointments${qs({ appointment_date: localDateISO(0), page_size: 50 })}`)
      .then(setToday)
      .catch((e) => setError(e.message))
  }, [])

  const waiting = today ? today.filter((a) => a.status === 'booked') : []
  const seen = today ? today.filter((a) => a.status === 'completed') : []

  return (
    <div>
      <h2>Welcome, Dr. {userName(user)}</h2>
      <p className="lead">Your appointments and patients.</p>
      <ErrorBanner error={error} onClose={() => setError('')} />
      <div className="grid cols-3">
        <div className="card stat">
          <div className="label">Appointments today</div>
          <div className="value">{today ? today.length : '—'}</div>
          <button type="button" onClick={() => go('doctor-appointments')}>Open today's list</button>
        </div>
        <div className="card stat">
          <div className="label">Waiting</div>
          <div className="value">{today ? waiting.length : '—'}</div>
          <div className="sub">Not seen yet</div>
        </div>
        <div className="card stat">
          <div className="label">Seen today</div>
          <div className="value">{today ? seen.length : '—'}</div>
          <div className="sub">Prescription submitted</div>
        </div>
      </div>

      {profile ? (
        <div className="card">
          <h3>My profile</h3>
          <p>{profile.specialization}{profile.qualifications ? ` · ${profile.qualifications}` : ''}</p>
          <p className="muted">Consultation fee: {money(profile.consultation_fee)}</p>
          <p className="muted">My days and hours (set by the admin):</p>
          {profile.schedules.length === 0 ? <p className="muted">No schedule yet.</p> : (
            <ul className="sched-lines">
              {scheduleSummary(profile.schedules).map((line) => <li key={line}>{line}</li>)}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  )
}

/* ---------------- Prescription form ---------------- */

function PrescriptionForm({ appointment, onDone, onCancel }) {
  const [tests, setTests] = useState([])
  const [testFilter, setTestFilter] = useState('')
  const [selectedCodes, setSelectedCodes] = useState([])
  const [diagnosis, setDiagnosis] = useState('')
  const [notes, setNotes] = useState('')
  const [items, setItems] = useState([])
  const [draft, setDraft] = useState({ medicine_name: '', strength: '', instructions: '', quantity_prescribed: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api('/tests?page_size=100').then(setTests).catch((e) => setError(e.message))
  }, [])

  function addItem() {
    if (!draft.medicine_name.trim() || !draft.quantity_prescribed) {
      setError('Enter the medicine name and the quantity.')
      return
    }
    setError('')
    setItems([...items, draft])
    setDraft({ medicine_name: '', strength: '', instructions: '', quantity_prescribed: '' })
  }

  function toggleTest(code) {
    setSelectedCodes((codes) => (codes.includes(code) ? codes.filter((c) => c !== code) : [...codes, code]))
  }

  async function submit(e) {
    e.preventDefault()
    setError('')
    if (items.length === 0 && selectedCodes.length === 0) {
      setError('Add at least one medicine or one test.')
      return
    }
    setBusy(true)
    try {
      await api(`/doctor/appointments/${appointment.id}/prescription`, {
        method: 'POST',
        body: {
          diagnosis: diagnosis.trim() || null,
          notes: notes.trim() || null,
          items: items.map((it) => ({
            medicine_name: it.medicine_name.trim(),
            strength: it.strength.trim() || null,
            instructions: it.instructions.trim() || null,
            quantity_prescribed: Number(it.quantity_prescribed),
          })),
          test_codes: selectedCodes,
        },
      })
      onDone()
    } catch (e2) {
      setError(e2.message)
    } finally {
      setBusy(false)
    }
  }

  const visibleTests = tests.filter((t) => {
    const text = testFilter.trim().toLowerCase()
    return !text || t.test_name.toLowerCase().includes(text) || t.test_code.toLowerCase().includes(text)
  })

  return (
    <div className="card">
      <h3>Prescription for {fullName(appointment.patient)}</h3>
      <p className="muted">
        {appointment.patient.patient_no} · {appointment.patient.age} years · {appointment.patient.sex} · {appointment.patient.phone_number}
      </p>
      <ErrorBanner error={error} onClose={() => setError('')} />
      <form onSubmit={submit}>
        <div className="form-grid">
          <Field label="Diagnosis"><textarea rows={2} {...inputProps(diagnosis, setDiagnosis)} /></Field>
          <Field label="Advice / notes"><textarea rows={2} {...inputProps(notes, setNotes)} /></Field>
        </div>

        <h3>Medicines</h3>
        <div className="form-grid">
          <Field label="Medicine name"><input value={draft.medicine_name} onChange={(e) => setDraft({ ...draft, medicine_name: e.target.value })} /></Field>
          <Field label="Strength"><input value={draft.strength} onChange={(e) => setDraft({ ...draft, strength: e.target.value })} placeholder="e.g. 500mg" /></Field>
          <Field label="How to take"><input value={draft.instructions} onChange={(e) => setDraft({ ...draft, instructions: e.target.value })} placeholder="e.g. 1 tablet 3 times a day" /></Field>
          <Field label="Total quantity"><input type="number" min="1" value={draft.quantity_prescribed} onChange={(e) => setDraft({ ...draft, quantity_prescribed: e.target.value })} /></Field>
        </div>
        <button type="button" onClick={addItem}>Add medicine</button>
        {items.length ? (
          <ul>
            {items.map((it, i) => (
              <li key={i}>
                {it.medicine_name} {it.strength} — {it.quantity_prescribed}
                {it.instructions ? ` (${it.instructions})` : ''}{' '}
                <button type="button" className="link-btn" onClick={() => setItems(items.filter((_, n) => n !== i))}>Remove</button>
              </li>
            ))}
          </ul>
        ) : null}

        <h3 style={{ marginTop: 18 }}>Tests</h3>
        <div className="form-grid">
          <Field label="Find a test"><input value={testFilter} onChange={(e) => setTestFilter(e.target.value)} placeholder="Name or code" /></Field>
        </div>
        <div className="check-list" style={{ maxHeight: 180, overflowY: 'auto' }}>
          {visibleTests.map((t) => (
            <label key={t.test_code}>
              <input type="checkbox" checked={selectedCodes.includes(t.test_code)} onChange={() => toggleTest(t.test_code)} />
              {t.test_code} — {t.test_name}
            </label>
          ))}
        </div>
        {selectedCodes.length ? <p className="muted">Selected: {selectedCodes.join(', ')}</p> : null}

        <div className="row-actions" style={{ marginTop: 16 }}>
          <button type="submit" className="primary" disabled={busy}>{busy ? 'Saving…' : 'Submit prescription'}</button>
          <button type="button" onClick={onCancel}>Cancel</button>
        </div>
        <p className="muted">After you submit, the patient sees the prescription in his account and the front desk gets a copy.</p>
      </form>
    </div>
  )
}

/* ---------------- Doctor: appointments ---------------- */

export function DoctorAppointmentsView() {
  const [date, setDate] = useState(localDateISO(0))
  const [rows, setRows] = useState([])
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [active, setActive] = useState(null)

  // If the date is changed quickly, an older answer can arrive after a newer one.
  // Each request gets a number, and only the newest request may update the screen.
  const latestRequest = useRef(0)

  const load = useCallback(async () => {
    const myRequest = ++latestRequest.current
    setLoading(true)
    setError('')
    try {
      const data = await api(`/doctor/appointments${qs({ appointment_date: date, page, page_size: PAGE_SIZE })}`)
      if (myRequest === latestRequest.current) setRows(data)
    } catch (e) {
      if (myRequest === latestRequest.current) setError(e.message)
    } finally {
      if (myRequest === latestRequest.current) setLoading(false)
    }
  }, [date, page])

  useEffect(() => { load() }, [load])

  return (
    <div>
      <h2>My appointments</h2>
      <p className="lead">Patients in the order of their time slots.</p>
      <ErrorBanner error={error} onClose={() => setError('')} />
      {notice ? (
        <div className="ok-banner" role="status">
          <span>{notice}</span>
          <button type="button" className="link-btn" onClick={() => setNotice('')}>Dismiss</button>
        </div>
      ) : null}

      {active ? (
        <PrescriptionForm
          appointment={active}
          onCancel={() => setActive(null)}
          onDone={() => {
            setActive(null)
            setNotice('Prescription submitted. The appointment is now completed.')
            load()
          }}
        />
      ) : null}

      <div className="card">
        <div className="toolbar">
          <Field label="Date"><input type="date" value={date} onChange={(e) => { setDate(e.target.value); setPage(1) }} /></Field>
        </div>
        {loading ? <p className="muted">Loading…</p> : rows.length === 0 ? <Empty text="No appointments on this date." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Time</th><th>Patient</th><th>Age / sex</th><th>Phone</th><th>Fee</th><th>Status</th><th></th></tr></thead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id}>
                    <td>{formatTime(a.slot_start)}</td>
                    <td>{fullName(a.patient)}<div className="muted">{a.patient.patient_no}</div></td>
                    <td>{a.patient.age} / {a.patient.sex}</td>
                    <td>{a.patient.phone_number}</td>
                    <td><Badge value={a.fee_paid ? 'paid' : 'unpaid'} /></td>
                    <td><Badge value={a.status} /></td>
                    <td>
                      {a.status === 'booked' ? (
                        <button type="button" className="small primary" onClick={() => setActive(a)}>Write prescription</button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pager page={page} setPage={setPage} hasMore={rows.length === PAGE_SIZE} />
      </div>
    </div>
  )
}

/* ---------------- Doctor: my patients ---------------- */

// The visit the doctor is seeing: the nearest booked visit from today on,
// or else the most recent booked visit in the past.
// The server sends visits newest first, so booked[0] is the most recent one.
function pickVisitToPrescribe(visits) {
  const today = localDateISO(0)
  const booked = visits.filter((v) => v.status === 'booked')
  const upcoming = booked
    .filter((v) => v.appointment_date >= today)
    .sort((a, b) => a.appointment_date.localeCompare(b.appointment_date))
  if (upcoming.length) return upcoming[0]
  return booked[0] || null
}

export function DoctorPatientsView() {
  const [rows, setRows] = useState([])
  const [page, setPage] = useState(1)
  const [input, setInput] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [detail, setDetail] = useState(null)
  const [writing, setWriting] = useState(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api(`/doctor/patients${qs({ q: search, page, page_size: PAGE_SIZE })}`)
      .then((data) => { if (!cancelled) setRows(data) })
      .catch((e) => { if (!cancelled) setError(e.message) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [search, page])

  async function openPatient(patientId) {
    setError('')
    setWriting(null)
    try {
      setDetail(await api(`/doctor/patients/${patientId}`))
    } catch (e) {
      setError(e.message)
    }
  }

  const visitToPrescribe = detail ? pickVisitToPrescribe(detail.visits) : null

  return (
    <div>
      <h2>My patients</h2>
      <p className="lead">Everyone who has booked an appointment with you.</p>
      <ErrorBanner error={error} onClose={() => setError('')} />
      {notice ? (
        <div className="ok-banner" role="status">
          <span>{notice}</span>
          <button type="button" className="link-btn" onClick={() => setNotice('')}>Dismiss</button>
        </div>
      ) : null}

      {detail ? (
        <>
        <div className="card">
          <h3>{fullName(detail.patient)}</h3>
          <p className="muted">
            {detail.patient.patient_no} · {detail.patient.age} years · {detail.patient.sex} · {detail.patient.phone_number}
          </p>
          <h3>Visits with you</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Time</th><th>Status</th></tr></thead>
              <tbody>
                {detail.visits.map((v) => (
                  <tr key={v.id}>
                    <td>{v.appointment_date}</td>
                    <td>{formatTime(v.slot_start)} – {formatTime(v.slot_end)}</td>
                    <td><Badge value={v.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="row-actions" style={{ marginTop: 12 }}>
            {visitToPrescribe ? (
              <button
                type="button"
                className="primary"
                onClick={() => setWriting({ id: visitToPrescribe.id, patient: detail.patient })}
              >
                Write prescription
              </button>
            ) : null}
            <button type="button" onClick={() => { setDetail(null); setWriting(null) }}>Close</button>
          </div>
          {visitToPrescribe ? (
            <p className="muted">
              The prescription is saved for the visit on {visitToPrescribe.appointment_date}, {formatTime(visitToPrescribe.slot_start)}.
            </p>
          ) : (
            <p className="muted">There is no booked appointment to write a prescription for.</p>
          )}
        </div>
        {writing ? (
          <PrescriptionForm
            appointment={writing}
            onCancel={() => setWriting(null)}
            onDone={() => {
              setWriting(null)
              setNotice('Prescription submitted. The appointment is now completed.')
              openPatient(detail.patient.id)
            }}
          />
        ) : null}
        </>
      ) : null}

      <div className="card">
        <form
          className="toolbar"
          onSubmit={(e) => { e.preventDefault(); setPage(1); setSearch(input.trim()) }}
        >
          <Field label="Search by name, phone or patient number">
            <input value={input} onChange={(e) => setInput(e.target.value)} />
          </Field>
          <button type="submit">Search</button>
        </form>
        {loading ? <p className="muted">Loading…</p> : rows.length === 0 ? <Empty text="No patients found." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Patient</th><th>Age / sex</th><th>Phone</th><th>Visits</th><th>Last visit</th><th></th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.patient.id}>
                    <td>{fullName(r.patient)}<div className="muted">{r.patient.patient_no}</div></td>
                    <td>{r.patient.age} / {r.patient.sex}</td>
                    <td>{r.patient.phone_number}</td>
                    <td>{r.total_visits}</td>
                    <td>{r.last_visit_date}</td>
                    <td><button type="button" className="small" onClick={() => openPatient(r.patient.id)}>Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pager page={page} setPage={setPage} hasMore={rows.length === PAGE_SIZE} />
      </div>
    </div>
  )
}