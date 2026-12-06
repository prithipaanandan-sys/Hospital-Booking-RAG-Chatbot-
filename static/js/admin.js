const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
const fmt = (iso) => new Date(iso).toLocaleString();
const todayLocal = () => {
  const d = new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
};

/* ---------- tabs ---------- */
document.querySelectorAll('.tab').forEach((t) =>
  t.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('active', x === t));
    document.querySelectorAll('.panel').forEach((p) => { p.hidden = p.id !== 'panel-' + t.dataset.tab; });
    if (t.dataset.tab === 'appointments') loadAppointments();
    if (t.dataset.tab === 'doctors') loadDoctors();
    if (t.dataset.tab === 'patients') loadPatients();
  })
);

/* ---------- appointments ---------- */
const apptBody = document.getElementById('apptBody');
const apptMsg = document.getElementById('apptMsg');
const fromDate = document.getElementById('fromDate');
fromDate.value = todayLocal();

async function loadAppointments() {
  apptMsg.hidden = true;
  try {
    const q = '?from=' + encodeURIComponent(fromDate.value || todayLocal()) +
      (document.getElementById('statusFilter').value ? '&status=' + document.getElementById('statusFilter').value : '');
    const { appointments } = await api('/api/admin/appointments' + q);
    apptBody.replaceChildren();
    document.getElementById('apptEmpty').hidden = appointments.length > 0;
    appointments.forEach((a) => {
      const tr = el('tr');
      const patient = el('td'); patient.append(el('div', a.patient), el('div', a.phone, 'muted'));
      const doctor = el('td'); doctor.append(el('div', a.doctor), el('div', a.department, 'muted'));
      const when = el('td'); when.append(el('div', a.date_label), el('div', a.time_label, 'muted'));
      const status = el('td'); status.append(el('span', a.status, 'badge' + (a.status === 'cancelled' ? ' admin' : '')));
      const act = el('td');
      if (a.status === 'booked') {
        const b = el('button', 'Cancel', 'btn btn-danger');
        b.addEventListener('click', async () => {
          if (!confirm('Cancel #' + a.id + ' for ' + a.patient + '?')) return;
          try { await api('/api/admin/appointments/' + a.id, { method: 'DELETE' }); loadAppointments(); }
          catch (err) { showMsg(apptMsg, err.message, false); }
        });
        act.append(b);
      }
      tr.append(when, patient, doctor, status, act);
      apptBody.append(tr);
    });
  } catch (err) { showMsg(apptMsg, err.message, false); }
}
document.getElementById('refreshAppts').addEventListener('click', loadAppointments);
document.getElementById('statusFilter').addEventListener('change', loadAppointments);
fromDate.addEventListener('change', loadAppointments);

/* ---------- doctors and weekly schedules ---------- */
const docMsg = document.getElementById('docMsg');
const slotSelect = document.getElementById('docSlot');

function doctorCard(d) {
  const card = el('div', undefined, 'card');
  const head = el('div', undefined, 'row');
  head.append(el('strong', d.name), el('span', d.department + ' · ' + d.slot_minutes + ' min slots', 'muted'), el('div', undefined, 'spacer'));
  const rm = el('button', 'Remove doctor', 'btn btn-danger');
  rm.addEventListener('click', async () => {
    if (!confirm('Remove ' + d.name + '? Patients will no longer see this doctor.')) return;
    try { await api('/api/admin/doctors/' + d.id, { method: 'DELETE' }); loadDoctors(); }
    catch (err) { showMsg(docMsg, err.message, false); }
  });
  head.append(rm);
  card.append(head);

  const pills = el('div', undefined, 'pills');
  if (!d.schedules.length) pills.append(el('span', 'No weekly times yet. Add one below.', 'muted'));
  d.schedules.forEach((s) => {
    const pill = el('span', s.day + ' ' + s.start + '–' + s.end, 'pill');
    const x = el('button', '×', 'pill-x');
    x.title = 'Remove';
    x.addEventListener('click', async () => {
      try { await api('/api/admin/schedules/' + s.id, { method: 'DELETE' }); loadDoctors(); }
      catch (err) { showMsg(docMsg, err.message, false); }
    });
    pill.append(x);
    pills.append(pill);
  });
  card.append(pills);

  const form = el('div', undefined, 'form-row');
  const day = el('select');
  DAYS.forEach((n, i) => { const o = el('option', n); o.value = i; day.append(o); });
  const start = el('input'); start.type = 'time'; start.value = '09:00';
  const end = el('input'); end.type = 'time'; end.value = '13:00';
  const add = el('button', 'Add time', 'btn btn-ghost');
  add.addEventListener('click', async () => {
    try {
      await api('/api/admin/doctors/' + d.id + '/schedules', {
        method: 'POST', json: { weekday: day.value, start: start.value, end: end.value },
      });
      loadDoctors();
    } catch (err) { showMsg(docMsg, err.message, false); }
  });
  [day, start, end, add].forEach((x) => { const f = el('div', undefined, 'field'); f.append(x); form.append(f); });
  card.append(form);
  return card;
}

async function loadDoctors() {
  try {
    const { doctors, slot_choices } = await api('/api/admin/doctors');
    if (!slotSelect.options.length) {
      slot_choices.forEach((m) => { const o = el('option', m + ' minutes'); o.value = m; if (m === 30) o.selected = true; slotSelect.append(o); });
    }
    const list = document.getElementById('doctorList');
    list.replaceChildren();
    doctors.forEach((d) => list.append(doctorCard(d)));
  } catch (err) { showMsg(docMsg, err.message, false); }
}

document.getElementById('addDoctor').addEventListener('click', async () => {
  try {
    await api('/api/admin/doctors', { method: 'POST', json: {
      name: document.getElementById('docName').value,
      department: document.getElementById('docDept').value,
      slot_minutes: slotSelect.value,
    } });
    document.getElementById('docName').value = '';
    showMsg(docMsg, 'Doctor added. Now add the weekly times below.', true);
    loadDoctors();
  } catch (err) { showMsg(docMsg, err.message, false); }
});

/* ---------- patients ---------- */
async function loadPatients() {
  const { patients } = await api('/api/admin/patients');
  const body = document.getElementById('patientsBody');
  body.replaceChildren();
  patients.forEach((p) => {
    const tr = el('tr');
    ['full_name', 'phone', 'username'].forEach((k) => tr.append(el('td', p[k])));
    tr.append(el('td', String(p.booked)), el('td', fmt(p.created_at)));
    body.append(tr);
  });
}

loadAppointments();
