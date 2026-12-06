const loginForm = document.getElementById('loginForm');
const registerForm = document.getElementById('registerForm');
const formMsg = document.getElementById('formMsg');

if (loginForm) {
  loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = loginForm.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const d = await api('/api/auth/login', {
        method: 'POST',
        json: { username: loginForm.username.value, password: loginForm.password.value },
      });
      setSession(d);
      location.href = d.role === 'admin' ? '/admin' : '/chat';
    } catch (err) {
      showMsg(formMsg, err.message, false);
      btn.disabled = false;
    }
  });
}

if (registerForm) {
  const codeField = document.getElementById('adminCodeField');
  const patientFields = document.getElementById('patientFields');
  registerForm.querySelectorAll('input[name=role]').forEach((r) =>
    r.addEventListener('change', () => {
      const staff = registerForm.role.value === 'admin';
      codeField.hidden = !staff;
      patientFields.hidden = staff;
    })
  );

  registerForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (registerForm.password.value !== registerForm.confirm.value) {
      showMsg(formMsg, 'Passwords do not match', false);
      return;
    }
    const btn = registerForm.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const d = await api('/api/auth/register', {
        method: 'POST',
        json: {
          username: registerForm.username.value,
          password: registerForm.password.value,
          role: registerForm.role.value,
          full_name: registerForm.full_name.value,
          phone: registerForm.phone.value,
          admin_code: registerForm.admin_code.value,
        },
      });
      showMsg(formMsg, d.message, true);
      setTimeout(() => { location.href = '/login'; }, 1200);
    } catch (err) {
      showMsg(formMsg, err.message, false);
      btn.disabled = false;
    }
  });
}
