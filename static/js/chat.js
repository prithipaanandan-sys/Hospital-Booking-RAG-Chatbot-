/* Appointment-booking chat: buttons drive the flow, the server owns every rule. */
const root = document.getElementById('chatRoot');
const EMERGENCY = root.dataset.emergency;
const NAME = root.dataset.name;
const HOSPITAL = root.dataset.hospital;
const box = document.getElementById('messages');
const form = document.getElementById('chatForm');
const input = document.getElementById('question');
const sendBtn = document.getElementById('sendBtn');

/* ---------- safe rendering: **bold** titles and "- " bullets built with DOM nodes ---------- */
function inline(el, text) {
  text.split(/(\*\*[^*]+\*\*)/g).forEach((part) => {
    if (/^\*\*[^*]+\*\*$/.test(part)) {
      const s = document.createElement('strong');
      s.textContent = part.slice(2, -2);
      el.appendChild(s);
    } else if (part) {
      el.appendChild(document.createTextNode(part));
    }
  });
}

function renderRich(container, text) {
  let list = null;
  text.split('\n').forEach((raw) => {
    const line = raw.trim();
    if (!line) { list = null; return; }
    if (/^[-•*]\s+/.test(line)) {
      if (!list) { list = document.createElement('ul'); container.appendChild(list); }
      const li = document.createElement('li');
      inline(li, line.replace(/^[-•*]\s+/, ''));
      list.appendChild(li);
    } else {
      list = null;
      const t = document.createElement('div');
      t.className = 'title';
      inline(t, line);
      container.appendChild(t);
    }
  });
}

/* ---------- chat helpers ---------- */
function scroll() { box.scrollTop = box.scrollHeight; }

function say(text, extra) {
  const div = document.createElement('div');
  div.className = 'msg bot rich' + (extra ? ' ' + extra : '');
  renderRich(div, text);
  box.appendChild(div);
  scroll();
  return div;
}

function addUser(text) {
  const div = document.createElement('div');
  div.className = 'msg user';
  div.textContent = text;
  box.appendChild(div);
  scroll();
}

function lockChoices() {
  box.querySelectorAll('.choices:not(.locked)').forEach((g) => {
    g.classList.add('locked');
    g.querySelectorAll('button').forEach((b) => { b.disabled = true; });
  });
}

/* items: [{label, run}]. Clicking one locks the group, shows it as the user's reply, then runs. */
function choices(items, opts) {
  const wrap = document.createElement('div');
  wrap.className = 'choices' + (opts && opts.grid ? ' grid' : '');
  items.forEach((it) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'choice';
    b.textContent = it.label;
    b.addEventListener('click', () => {
      lockChoices();
      b.classList.add('picked');
      addUser(it.label);
      it.run();
    });
    wrap.appendChild(b);
  });
  box.appendChild(wrap);
  scroll();
}

async function work(fn) {
  const t = document.createElement('div');
  t.className = 'msg bot';
  t.innerHTML = '<span class="typing"><span></span><span></span><span></span></span>';
  box.appendChild(t);
  scroll();
  try { return await fn(); }
  catch (err) { say(err.message, 'error'); menu(); return null; }
  finally { t.remove(); }
}

/* ---------- main menu ---------- */
function menu(text) {
  say(text || '**How can I help you?**');
  choices([
    { label: 'Book appointment', run: startBooking },
    { label: 'My appointments', run: showMine },
    { label: 'Emergency help', run: () => showEmergency(false) },
  ]);
}

function showEmergency(alertMode) {
  say((alertMode ? '**This may be an emergency**\n' : '**Emergency help**\n') +
    '- Call **' + EMERGENCY + '** now or go to the nearest emergency room.\n' +
    '- Do not wait for an appointment.\n' +
    '- If it is not an emergency, I can book a doctor for you.');
  choices([
    { label: 'Book appointment', run: startBooking },
    { label: 'Main menu', run: () => menu() },
  ]);
}

/* ---------- booking flow: department -> doctor -> date -> time -> confirm ---------- */
const backToMenu = { label: 'Cancel', run: () => menu() };

async function startBooking() {
  const data = await work(() => api('/api/departments'));
  if (!data) return;
  if (!data.departments.length) {
    say('**No doctors available**\n- Doctors have not been set up yet. Please contact the hospital desk.');
    return menu();
  }
  say('**Which department do you need?**');
  choices(data.departments.map((d) => ({ label: d, run: () => pickDepartment(d) })).concat([backToMenu]));
}

async function pickDepartment(dep) {
  const data = await work(() => api('/api/doctors?department=' + encodeURIComponent(dep)));
  if (!data) return;
  if (!data.doctors.length) { say('No doctors found in ' + dep + '.'); return startBooking(); }
  say('**Choose a doctor in ' + dep + '**');
  choices(data.doctors.map((d) => ({ label: d.name, run: () => pickDoctor(d) }))
    .concat([{ label: 'Back', run: startBooking }]));
}

async function pickDoctor(doc) {
  const data = await work(() => api('/api/doctors/' + doc.id + '/dates'));
  if (!data) return;
  if (!data.dates.length) {
    say('**No free slots**\n- ' + doc.name + ' has no free time in the next few days.\n- Please try another doctor.');
    return pickDepartment(doc.department);
  }
  say('**Pick a date for ' + doc.name + '**');
  choices(data.dates.map((d) => ({ label: d.label + ' (' + d.free + ' free)', run: () => pickDate(doc, d) }))
    .concat([{ label: 'Back', run: () => pickDepartment(doc.department) }]));
}

async function pickDate(doc, day) {
  const data = await work(() => api('/api/doctors/' + doc.id + '/slots?date=' + day.date));
  if (!data) return;
  if (!data.slots.length) { say('That day just filled up. Please choose another date.'); return pickDoctor(doc); }
  say('**Pick a time on ' + day.label + '**');
  choices(data.slots.map((s) => ({ label: s.label, run: () => confirmBooking(doc, day, s) }))
    .concat([{ label: 'Back', run: () => pickDoctor(doc) }]), { grid: true });
}

function confirmBooking(doc, day, slot) {
  say('**Please confirm**\n- Doctor: ' + doc.name + ' (' + doc.department + ')\n- Date: ' + day.label +
    '\n- Time: ' + slot.label);
  choices([
    { label: 'Confirm booking', run: () => book(doc, day, slot) },
    { label: 'Change time', run: () => pickDate(doc, day) },
    backToMenu,
  ]);
}

async function book(doc, day, slot) {
  const data = await work(() => api('/api/appointments', {
    method: 'POST', json: { doctor_id: doc.id, date: day.date, time: slot.time },
  }));
  if (!data) return;
  const a = data.appointment;
  say('**Booked!**\n- Reference: #' + a.id + '\n- Doctor: ' + a.doctor + ' (' + a.department + ')\n- When: ' +
    a.date_label + ', ' + a.time_label + '\n- Please arrive 10 minutes early.');
  menu('**Anything else?**');
}

/* ---------- my appointments / cancel ---------- */
const line = (a) => '- #' + a.id + ' · ' + a.date_label + ' · ' + a.time_label + ' · ' + a.doctor + ' (' + a.department + ')';

async function showMine() {
  const data = await work(() => api('/api/appointments/mine'));
  if (!data) return;
  const list = data.appointments;
  if (!list.length) { say('**My appointments**\n- You have no appointments yet.'); return menu(); }
  const upcoming = list.filter((a) => a.can_cancel);
  const earlier = list.filter((a) => !a.can_cancel).slice(0, 5);
  let text = '**My appointments**';
  if (upcoming.length) text += '\n**Upcoming**\n' + upcoming.map(line).join('\n');
  if (earlier.length) text += '\n**Earlier**\n' + earlier.map((a) => line(a) + (a.status === 'cancelled' ? ' · cancelled' : '')).join('\n');
  say(text);
  choices(upcoming.map((a) => ({ label: 'Cancel #' + a.id, run: () => askCancel(a) }))
    .concat([{ label: 'Main menu', run: () => menu() }]));
}

function askCancel(a) {
  say('**Cancel this appointment?**\n' + line(a));
  choices([
    { label: 'Yes, cancel it', run: () => doCancel(a) },
    { label: 'No, keep it', run: () => menu() },
  ]);
}

async function doCancel(a) {
  const ok = await work(() => api('/api/appointments/' + a.id, { method: 'DELETE' }));
  if (!ok) return;
  say('**Cancelled**\n- Appointment #' + a.id + ' has been cancelled.');
  menu();
}

/* ---------- typed messages ---------- */
function route(intent) {
  switch (intent) {
    case 'emergency': return showEmergency(true);
    case 'book': return startBooking();
    case 'my': case 'cancel': return showMine();
    case 'greeting': return menu('**Hello ' + NAME + '!**\n- How can I help you today?');
    case 'thanks': return menu('**You are welcome!**\n- Is there anything else?');
    default: return menu('**I can help with appointments**\n- Book a doctor, see your bookings, or cancel one.');
  }
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;
  input.value = '';
  lockChoices();
  addUser(text);
  sendBtn.disabled = true;
  const data = await work(() => api('/api/intent', { method: 'POST', json: { text } }));
  sendBtn.disabled = false;
  if (data) route(data.intent);
  input.focus();
});

/* ---------- start ---------- */
say('**Hello ' + NAME + '!**\n- I can book a doctor appointment at ' + HOSPITAL + ' for you.');
menu('**What would you like to do?**');
