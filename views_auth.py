"""Login page."""

import ui


def login_page(flash=None):
    body = """
<div class="login-shell">
  <div class="login-art">
    <div>
      <div style="display:flex;align-items:center;gap:10px">
        <div class="brand-mark" style="background:rgba(255,255,255,.18);box-shadow:none">
          {heart}
        </div>
        <div style="font-weight:700;font-size:18px">CareShift</div>
      </div>
      <h1>Staff workload and<br>fatigue risk, in one place.</h1>
      <p>CareShift helps an emergency department supervise workload, estimate operational
        fatigue risk, assign tasks with evidence, and keep every decision on the record.</p>
      <ul>
        <li>Estimated operational fatigue risk for every staff member</li>
        <li>Ranked recommendations with the reasons behind them</li>
        <li>Supervisor approval before any assignment</li>
        <li>Break and assistance requests with a real lifecycle</li>
      </ul>
    </div>
    <div class="foot">
      Academic prototype. The demonstration dataset is simulated. FRI is an operational
      estimate, not a medical assessment.
    </div>
  </div>
  <div class="login-panel">
    <div class="login-card">
      {flash}
      <h2>Sign in</h2>
      <div class="sub">Use one of the demo accounts below.</div>
      <form method="post" action="/login">
        <div class="field" style="margin-bottom:14px">
          <label class="lbl" for="username">Username</label>
          <input class="input" id="username" name="username" autocomplete="username" required
                 autofocus>
        </div>
        <div class="field" style="margin-bottom:18px">
          <label class="lbl" for="password">Password</label>
          <input class="input" id="password" name="password" type="password"
                 autocomplete="current-password" required>
        </div>
        <button class="btn btn-primary btn-block">Sign in</button>
      </form>
      <div class="card" style="margin-top:22px;box-shadow:none">
        <div class="card-body" style="padding:16px">
          <div class="lbl" style="margin-bottom:8px">Demo accounts</div>
          <table class="demo-table">
            <tr><td>Supervisor</td><td class="mono">supervisor</td><td class="mono">super123</td></tr>
            <tr><td>Nurse (Sara)</td><td class="mono">nurse1</td><td class="mono">nurse123</td></tr>
            <tr><td>Nurse (Mona)</td><td class="mono">nurse2</td><td class="mono">nurse123</td></tr>
            <tr><td>Nurse (Youssef)</td><td class="mono">nurse3</td><td class="mono">nurse123</td></tr>
            <tr><td>Administrator</td><td class="mono">admin</td><td class="mono">admin123</td></tr>
          </table>
        </div>
      </div>
    </div>
  </div>
</div>""".format(heart=ui.icon("heart", 18), flash=ui.flash_messages(flash or []))
    return ui.standalone("Sign in", body)
