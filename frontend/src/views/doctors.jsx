import { useCallback, useEffect, useState } from 'react'
import { api, DAY_DISPLAY_ORDER, DAY_NAMES, doctorName, formatTime, money, qs } from '../api.js'
import { Badge, Empty, ErrorBanner, Field, Pager, inputProps } from '../ui.jsx'

const PAGE_SIZE = 20

/* ---------------- Schedule helpers ---------------- */

// [{weekday: 5, start_time: '10:00:00', end_time: '13:00:00'}, ...]
// -> ['Saturday: 10:00 AM–1:00 PM, 2:00 PM–6:00 PM', ...]
export function scheduleSummary(schedules) {
  const byDay = {}
  for (const s of schedules || []) {
    if (!byDay[s.weekday]) byDay[s.weekday] = []
    byDay[s.weekday].push(`${formatTime(s.start_time)}–${formatTime(s.end_time)}`)
  }
  return DAY_DISPLAY_ORDER
    .filter((d) => byDay[d])
    .map((d) => `${DAY_NAMES[d]}: ${byDay[d].join(', ')}`)
}

// The editor keeps 7 days (index 0 = Monday ... 6 = Sunday).
// Each day has a morning session and an optional afternoon session,
// so the lunch break is simply the gap between them.
function emptyDays() {
  return Array.from({ length: 7 }, () => ({
    works: false,
    s1Start: '10:00',
    s1End: '13:00',
    hasS2: true,
    s2Start: '14:00',
    s2End: '18:00',
  }))
}

function daysFromSchedules(schedules) {
  const days = emptyDays()
  for (let d = 0; d < 7; d++) {
    const sessions = (schedules || [])
      .filter((s) => s.weekday === d)
      .sort((a, b) => String(a.start_time).localeCompare(String(b.start_time)))
    if (sessions.length === 0) continue
    days[d].works = true
    days[d].s1Start = String(sessions[0].start_time).slice(0, 5)
    days[d].s1End = String(sessions[0].end_time).slice(0, 5)
    if (sessions[1]) {
      days[d].hasS2 = true
      days[d].s2Start = String(sessions[1].start_time).slice(0, 5)
      days[d].s2End = String(sessions[1].end_time).slice(0, 5)
    } else {
      days[d].hasS2 = false
    }
  }
  return days
}

function schedulesFromDays(days) {
  const list = []
  days.forEach((day, weekday) => {
    if (!day.works) return
    list.push({ weekday, start_time: day.s1Start, end_time: day.s1End })
    if (day.hasS2) list.push({ weekday, start_time: day.s2Start, end_time: day.s2End })
  })
  return list
}

function ScheduleEditor({ days, setDays }) {
  function change(weekday, patch) {
    setDays(days.map((d, i) => (i === weekday ? { ...d, ...patch } : d)))
  }

  return (
    <div>
      {DAY_DISPLAY_ORDER.map((weekday) => {
        const day = days[weekday]
        return (
          <div className="week-row" key={weekday}>
            <label>
              <input type="checkbox" checked={day.works} onChange={(e) => change(weekday, { works: e.target.checked })} />
              {DAY_NAMES[weekday]}
            </label>
            {day.works ? (
              <div className="sessions">
                <input type="time" aria-label="Start" value={day.s1Start} onChange={(e) => change(weekday, { s1Start: e.target.value })} />
                <span className="sep">to</span>
                <input type="time" aria-label="End" value={day.s1End} onChange={(e) => change(weekday, { s1End: e.target.value })} />
                <label style={{ fontWeight: 400 }}>
                  <input type="checkbox" checked={day.hasS2} onChange={(e) => change(weekday, { hasS2: e.target.checked })} />
                  After lunch
                </label>
                {day.hasS2 ? (
                  <>
                    <input type="time" aria-label="Start after lunch" value={day.s2Start} onChange={(e) => change(weekday, { s2Start: e.target.value })} />
                    <span className="sep">to</span>
                    <input type="time" aria-label="End after lunch" value={day.s2End} onChange={(e) => change(weekday, { s2End: e.target.value })} />
                  </>
                ) : null}
              </div>
            ) : <span className="muted">Not working</span>}
          </div>
        )
      })}
    </div>
  )
}

/* ---------------- Admin: manage doctors ---------------- */

const EMPTY_FORM = {
  first_name: '',
  last_name: '',
  mobile_number: '',
  email: '',
  password: '',
  specialization: '',
  qualifications: '',
  bio: '',
  consultation_fee: '500',
}

export function DoctorsAdminView() {
  const [rows, setRows] = useState([])
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [days, setDays] = useState(emptyDays())

  const [selected, setSelected] = useState(null)
  const [edit, setEdit] = useState(null)
  const [editDays, setEditDays] = useState(emptyDays())

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setRows(await api(`/admin/doctors${qs({ page, page_size: PAGE_SIZE })}`))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [page])

  useEffect(() => { load() }, [load])

  function setField(name) {
    return (value) => setForm((f) => ({ ...f, [name]: value }))
  }

  async function createDoctor(e) {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      const created = await api('/admin/doctors', {
        method: 'POST',
        body: {
          first_name: form.first_name.trim(),
          last_name: form.last_name.trim(),
          mobile_number: form.mobile_number.trim(),
          email: form.email.trim(),
          password: form.password,
          specialization: form.specialization.trim(),
          qualifications: form.qualifications.trim() || null,
          bio: form.bio.trim() || null,
          consultation_fee: form.consultation_fee,
          schedules: schedulesFromDays(days),
        },
      })
      setNotice(`Doctor account created for ${doctorName(created)}. He can log in with his mobile number.`)
      setForm(EMPTY_FORM)
      setDays(emptyDays())
      setShowCreate(false)
      load()
    } catch (e2) {
      setError(e2.message)
    }
  }

  function openDoctor(d) {
    setSelected(d)
    setEdit({
      specialization: d.specialization,
      qualifications: d.qualifications || '',
      bio: d.bio || '',
      consultation_fee: String(d.consultation_fee),
    })
    setEditDays(daysFromSchedules(d.schedules))
    setNotice('')
  }

  function applyUpdated(updated, message) {
    setSelected(updated)
    setRows((rs) => rs.map((r) => (r.id === updated.id ? updated : r)))
    setNotice(message)
  }

  async function saveDetails(e) {
    e.preventDefault()
    setError('')
    try {
      const updated = await api(`/admin/doctors/${selected.id}`, {
        method: 'PATCH',
        body: {
          specialization: edit.specialization.trim(),
          qualifications: edit.qualifications.trim() || null,
          bio: edit.bio.trim() || null,
          consultation_fee: edit.consultation_fee,
        },
      })
      applyUpdated(updated, 'Doctor details saved.')
    } catch (e2) {
      setError(e2.message)
    }
  }

  async function saveSchedule() {
    setError('')
    try {
      const updated = await api(`/admin/doctors/${selected.id}/schedule`, {
        method: 'PUT',
        body: { schedules: schedulesFromDays(editDays) },
      })
      applyUpdated(updated, 'Weekly schedule saved. Appointments that are already booked keep their times.')
    } catch (e2) {
      setError(e2.message)
    }
  }

  async function toggleActive() {
    setError('')
    try {
      const updated = await api(`/admin/doctors/${selected.id}`, {
        method: 'PATCH',
        body: { is_active: !selected.is_active },
      })
      applyUpdated(updated, updated.is_active ? 'Doctor activated.' : 'Doctor deactivated. He cannot log in and patients cannot book him.')
    } catch (e2) {
      setError(e2.message)
    }
  }

  return (
    <div>
      <h2>Doctors</h2>
      <p className="lead">Only the admin can create doctor accounts. Set each doctor's weekly days and hours here.</p>
      <ErrorBanner error={error} onClose={() => setError('')} />
      {notice ? (
        <div className="ok-banner" role="status">
          <span>{notice}</span>
          <button type="button" className="link-btn" onClick={() => setNotice('')}>Dismiss</button>
        </div>
      ) : null}

      <div className="card">
        <div className="row-actions">
          <button type="button" className="primary" onClick={() => setShowCreate(!showCreate)}>
            {showCreate ? 'Close' : 'Add a doctor'}
          </button>
        </div>
        {showCreate ? (
          <form onSubmit={createDoctor} style={{ marginTop: 14 }}>
            <h3>New doctor</h3>
            <div className="form-grid">
              <Field label="First name"><input required {...inputProps(form.first_name, setField('first_name'))} /></Field>
              <Field label="Last name"><input required {...inputProps(form.last_name, setField('last_name'))} /></Field>
              <Field label="Mobile number" hint="He logs in with this"><input required {...inputProps(form.mobile_number, setField('mobile_number'))} /></Field>
              <Field label="Email"><input required type="email" {...inputProps(form.email, setField('email'))} /></Field>
              <Field label="Temporary password" hint="At least 8 characters"><input required type="password" minLength={8} autoComplete="new-password" {...inputProps(form.password, setField('password'))} /></Field>
              <Field label="Specialization"><input required placeholder="e.g. Cardiology" {...inputProps(form.specialization, setField('specialization'))} /></Field>
              <Field label="Qualifications"><input placeholder="e.g. MBBS, FCPS" {...inputProps(form.qualifications, setField('qualifications'))} /></Field>
              <Field label="Consultation fee (BDT)"><input required type="number" min="0" {...inputProps(form.consultation_fee, setField('consultation_fee'))} /></Field>
            </div>
            <Field label="Short bio (optional)"><textarea rows={2} {...inputProps(form.bio, setField('bio'))} /></Field>
            <h3 style={{ marginTop: 16 }}>Weekly schedule</h3>
            <p className="muted">Each patient gets a 20-minute slot. The gap between the two sessions is the lunch break.</p>
            <ScheduleEditor days={days} setDays={setDays} />
            <div style={{ marginTop: 14 }}>
              <button type="submit" className="primary">Create doctor account</button>
            </div>
          </form>
        ) : null}
      </div>

      <div className="card">
        {loading ? <p className="muted">Loading…</p> : rows.length === 0 ? <Empty text="No doctors yet." /> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Doctor</th><th>Specialization</th><th>Fee</th><th>Days and hours</th><th>Status</th><th></th></tr></thead>
              <tbody>
                {rows.map((d) => (
                  <tr key={d.id}>
                    <td>
                      <strong>{doctorName(d)}</strong>
                      <div className="muted">{d.user.mobile_number}</div>
                    </td>
                    <td>{d.specialization}</td>
                    <td>{money(d.consultation_fee)}</td>
                    <td>
                      {d.schedules.length === 0 ? <span className="muted">No schedule</span> : (
                        <ul className="sched-lines">
                          {scheduleSummary(d.schedules).map((line) => <li key={line}>{line}</li>)}
                        </ul>
                      )}
                    </td>
                    <td><Badge value={d.is_active ? 'active' : 'inactive'} /></td>
                    <td><button type="button" className="small" onClick={() => openDoctor(d)}>Manage</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pager page={page} setPage={setPage} hasMore={rows.length === PAGE_SIZE} />
      </div>

      {selected && edit ? (
        <div className="card">
          <h3>{doctorName(selected)} — <Badge value={selected.is_active ? 'active' : 'inactive'} /></h3>
          <form onSubmit={saveDetails}>
            <div className="form-grid">
              <Field label="Specialization"><input required {...inputProps(edit.specialization, (v) => setEdit({ ...edit, specialization: v }))} /></Field>
              <Field label="Qualifications"><input {...inputProps(edit.qualifications, (v) => setEdit({ ...edit, qualifications: v }))} /></Field>
              <Field label="Consultation fee (BDT)"><input required type="number" min="0" {...inputProps(edit.consultation_fee, (v) => setEdit({ ...edit, consultation_fee: v }))} /></Field>
            </div>
            <Field label="Short bio"><textarea rows={2} {...inputProps(edit.bio, (v) => setEdit({ ...edit, bio: v }))} /></Field>
            <div className="row-actions" style={{ marginTop: 10 }}>
              <button type="submit" className="primary">Save details</button>
              <button type="button" className={selected.is_active ? 'danger' : ''} onClick={toggleActive}>
                {selected.is_active ? 'Deactivate doctor' : 'Activate doctor'}
              </button>
              <button type="button" onClick={() => { setSelected(null); setEdit(null) }}>Close</button>
            </div>
          </form>

          <h3 style={{ marginTop: 20 }}>Weekly schedule</h3>
          <p className="muted">Changing the schedule does not move appointments that are already booked.</p>
          <ScheduleEditor days={editDays} setDays={setEditDays} />
          <div style={{ marginTop: 12 }}>
            <button type="button" className="primary" onClick={saveSchedule}>Save schedule</button>
          </div>
        </div>
      ) : null}
    </div>
  )
}