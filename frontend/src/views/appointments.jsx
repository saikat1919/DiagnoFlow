import { useCallback, useEffect, useRef, useState } from 'react'
import { api, doctorName, formatTime, fullName, localDateISO, money, qs } from '../api.js'
import { Badge, Empty, ErrorBanner, Field, Pager } from '../ui.jsx'
import { scheduleSummary } from './doctors.jsx'

const PAGE_SIZE = 20
const MAX_DAYS_AHEAD = 7

/* ---------------- Patient: book an appointment ---------------- */

export function BookAppointmentView() {
  const [doctors, setDoctors] = useState([])
  const [specializations, setSpecializations] = useState([])
  const [specialization, setSpecialization] = useState('')
  const [nameInput, setNameInput] = useState('')
  const [nameSearch, setNameSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [doctor, setDoctor] = useState(null)
  const [date, setDate] = useState(localDateISO(1))
  const [availability, setAvailability] = useState(null)
  const [booked, setBooked] = useState(null)
  const [busy, setBusy] = useState(false)

  const loadDoctors = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api(`/doctors${qs({ q: nameSearch, specialization, page_size: 100 })}`)
      setDoctors(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [nameSearch, specialization])

  useEffect(() => { loadDoctors() }, [loadDoctors])

  useEffect(() => {
    api('/doctors/specializations').then(setSpecializations).catch(() => {})
  }, [])

  // Every time the doctor or the date changes, ask the server what would happen
  useEffect(() => {
    setAvailability(null)
    if (!doctor || !date) return
    let cancelled = false
    api(`/appointments/availability${qs({ doctor_id: doctor.id, appointment_date: date })}`)
      .then((a) => { if (!cancelled) { setAvailability(a); setError('') } })
      .catch((e) => { if (!cancelled) setError(e.message) })
    return () => { cancelled = true }
  }, [doctor, date])

  async function book() {
    setBusy(true)
    setError('')
    try {
      const result = await api('/appointments', {
        method: 'POST',
        body: { doctor_id: doctor.id, appointment_date: date },
      })
      setBooked(result)
      setDoctor(null)
    } catch (e) {
      setError(e.message)
      // the slot may have just been taken: show the fresh answer
      try {
        setAvailability(await api(`/appointments/availability${qs({ doctor_id: doctor.id, appointment_date: date })}`))
      } catch {
        // ignore, the error above is enough
      }
    } finally {
      setBusy(false)
    }
  }

  if (booked) {
    return (
      <div>
        <h2>Appointment booked</h2>
        <div className="card">
          <div className="slot-box ok">
            <div className="muted">Please come to the diagnostic centre at</div>
            <div className="slot-time">{formatTime(booked.slot_start)} – {formatTime(booked.slot_end)}</div>
            <div>{booked.appointment_date}</div>
          </div>
          <p>
            <strong>{doctorName(booked.doctor)}</strong> — {booked.doctor.specialization}
          </p>
          <p className="muted">
            Consultation fee: {money(booked.consultation_fee)}. Please pay it at the front desk when you arrive.
            This time is an estimate: if earlier patients take longer, you may wait a little.
          </p>
          <button type="button" className="primary" onClick={() => setBooked(null)}>Book another appointment</button>
        </div>
      </div>
    )
  }

  return (
    <div>
      <h2>Book an appointment</h2>
      <p className="lead">Choose a doctor and a date. The system gives you the next free time slot.</p>
      <ErrorBanner error={error} onClose={() => setError('')} />

      {doctor ? (
        <div className="card">
          <h3>{doctorName(doctor)} — {doctor.specialization}</h3>
          <ul className="sched-lines">
            {scheduleSummary(doctor.schedules).map((line) => <li key={line}>{line}</li>)}
          </ul>
          <div className="form-grid" style={{ marginTop: 14 }}>
            <Field label="Appointment date" hint={`Up to ${MAX_DAYS_AHEAD} days ahead`}>
              <input
                type="date"
                value={date}
                min={localDateISO(0)}
                max={localDateISO(MAX_DAYS_AHEAD)}
                onChange={(e) => setDate(e.target.value)}
              />
            </Field>
          </div>

          {!availability ? <p className="muted">Checking…</p> : availability.is_available ? (
            <div className="slot-box ok">
              <div className="muted">Your expected time</div>
              <div className="slot-time">
                {formatTime(availability.expected_slot_start)} – {formatTime(availability.expected_slot_end)}
              </div>
              <div className="muted">{availability.free_slots} of {availability.total_slots} slots still free on this day</div>
            </div>
          ) : (
            <div className="slot-box no">{availability.message}</div>
          )}

          <div className="row-actions">
            <button
              type="button"
              className="primary"
              disabled={busy || !availability || !availability.is_available}
              onClick={book}
            >
              {busy ? 'Booking…' : 'Confirm booking'}
            </button>
            <button type="button" onClick={() => setDoctor(null)}>Back to doctors</button>
          </div>
        </div>
      ) : (
        <div className="card">
          <form
            className="toolbar"
            onSubmit={(e) => { e.preventDefault(); setNameSearch(nameInput.trim()) }}
          >
            <Field label="Search by doctor name">
              <input value={nameInput} onChange={(e) => setNameInput(e.target.value)} placeholder="e.g. Alim" />
            </Field>
            <Field label="Specialization">
              <select value={specialization} onChange={(e) => setSpecialization(e.target.value)}>
                <option value="">All</option>
                {specializations.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </Field>
            <button type="submit">Search</button>
          </form>

          {loading ? <p className="muted">Loading…</p> : doctors.length === 0 ? <Empty text="No doctors found." /> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Doctor</th><th>Specialization</th><th>Fee</th><th>Days and hours</th><th></th></tr></thead>
                <tbody>
                  {doctors.map((d) => (
                    <tr key={d.id}>
                      <td>
                        <strong>{doctorName(d)}</strong>
                        {d.qualifications ? <div className="muted">{d.qualifications}</div> : null}
                      </td>
                      <td>{d.specialization}</td>
                      <td>{money(d.consultation_fee)}</td>
                      <td>
                        {d.schedules.length === 0 ? <span className="muted">No schedule yet</span> : (
                          <ul className="sched-lines">
                            {scheduleSummary(d.schedules).map((line) => <li key={line}>{line}</li>)}
                          </ul>
                        )}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="small primary"
                          disabled={d.schedules.length === 0}
                          onClick={() => { setDoctor(d); setDate(localDateISO(1)) }}
                        >
                          Choose
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/* ---------------- Patient: my appointments ---------------- */

export function MyAppointmentsView({ go }) {
  const [rows, setRows] = useState([])
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api(`/appointments/me${qs({ page, page_size: PAGE_SIZE })}`)
      .then((data) => { if (!cancelled) setRows(data) })
      .catch((e) => { if (!cancelled) setError(e.message) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [page])

  return (
    <div>
      <h2>My appointments</h2>
      <p className="lead">Your booked and past doctor visits, with your expected arrival time.</p>
      <ErrorBanner error={error} onClose={() => setError('')} />
      <div className="card">
        <div className="row-actions" style={{ marginBottom: 12 }}>
          <button type="button" className="primary" onClick={() => go('book')}>Book a new appointment</button>
        </div>
        {loading ? <p className="muted">Loading…</p> : rows.length === 0 ? <Empty text="You have no appointments yet." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Expected time</th><th>Doctor</th><th>Fee</th><th>Fee paid</th><th>Status</th></tr></thead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id}>
                    <td>{a.appointment_date}</td>
                    <td>{formatTime(a.slot_start)} – {formatTime(a.slot_end)}</td>
                    <td>{doctorName(a.doctor)}<div className="muted">{a.doctor.specialization}</div></td>
                    <td>{money(a.consultation_fee)}</td>
                    <td><Badge value={a.fee_paid ? 'paid' : 'unpaid'} /></td>
                    <td><Badge value={a.status} /></td>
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

/* ---------------- Receptionist / admin: all appointments ---------------- */

export function ReceptionAppointmentsView() {
  const [rows, setRows] = useState([])
  const [doctors, setDoctors] = useState([])
  const [date, setDate] = useState(localDateISO(0))
  const [doctorId, setDoctorId] = useState('')
  const [feeFilter, setFeeFilter] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/doctors?page_size=100').then(setDoctors).catch(() => {})
  }, [])

    // If a filter is changed quickly, an older answer can arrive after a newer one.
  // Each request gets a number, and only the newest request may update the screen.
  const latestRequest = useRef(0)

  const load = useCallback(async () => {
    const myRequest = ++latestRequest.current
    setLoading(true)
    setError('')
    try {
      const data = await api(`/appointments${qs({
        appointment_date: date,
        doctor_id: doctorId,
        fee_paid: feeFilter,
        page,
        page_size: PAGE_SIZE,
      })}`)
      if (myRequest === latestRequest.current) setRows(data)
    } catch (e) {
      if (myRequest === latestRequest.current) setError(e.message)
    } finally {
      if (myRequest === latestRequest.current) setLoading(false)
    }
  }, [date, doctorId, feeFilter, page])

  useEffect(() => { load() }, [load])

  async function markPaid(a) {
    setError('')
    try {
      await api(`/appointments/${a.id}/fee-paid`, { method: 'PATCH' })
      load()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div>
      <h2>Doctor appointments</h2>
      <p className="lead">Collect the consultation fee at the front desk, then mark it as paid.</p>
      <ErrorBanner error={error} onClose={() => setError('')} />
      <div className="card">
        <div className="toolbar">
          <Field label="Date"><input type="date" value={date} onChange={(e) => { setDate(e.target.value); setPage(1) }} /></Field>
          <Field label="Doctor">
            <select value={doctorId} onChange={(e) => { setDoctorId(e.target.value); setPage(1) }}>
              <option value="">All doctors</option>
              {doctors.map((d) => <option key={d.id} value={d.id}>{doctorName(d)}</option>)}
            </select>
          </Field>
          <Field label="Consultation fee">
            <select value={feeFilter} onChange={(e) => { setFeeFilter(e.target.value); setPage(1) }}>
              <option value="">All</option>
              <option value="false">Unpaid</option>
              <option value="true">Paid</option>
            </select>
          </Field>
        </div>

        {loading ? <p className="muted">Loading…</p> : rows.length === 0 ? <Empty text="No appointments for this filter." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Time</th><th>Patient</th><th>Phone</th><th>Doctor</th><th>Fee</th><th>Fee paid</th><th>Status</th><th></th></tr></thead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id}>
                    <td>{formatTime(a.slot_start)}</td>
                    <td>{fullName(a.patient)}<div className="muted">{a.patient.patient_no}</div></td>
                    <td>{a.patient.phone_number}</td>
                    <td>{doctorName(a.doctor)}</td>
                    <td>{money(a.consultation_fee)}</td>
                    <td><Badge value={a.fee_paid ? 'paid' : 'unpaid'} /></td>
                    <td><Badge value={a.status} /></td>
                    <td>
                      {a.fee_paid ? null : (
                        <button type="button" className="small primary" onClick={() => markPaid(a)}>Mark fee paid</button>
                      )}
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