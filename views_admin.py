"""HTML for the administrator screen (mirrors templates/admin/dashboard.html)."""

from security import fmt
from views_common import esc


def dashboard_body(users, staff_members, skills, audit, roles):
    user_rows = "".join(
        """
            <tr>
              <td class="fw-semibold">{username}</td>
              <td><span class="badge bg-secondary text-uppercase">{role}</span></td>
              <td class="small">{staff}</td>
              <td class="small text-body-secondary">{created}</td>
            </tr>""".format(
            username=esc(user["username"]),
            role=esc(user["role"]),
            staff=esc(user["staff_name"]) if user["staff_name"] else "&mdash;",
            created=fmt(user["created_at"], "%d %b %Y"),
        )
        for user in users
    )

    audit_rows = "".join(
        """
            <tr>
              <td class="small text-nowrap">{when}</td>
              <td class="small">{actor}</td>
              <td class="small">{action}</td>
              <td class="small text-body-secondary">{detail}</td>
            </tr>""".format(
            when=fmt(entry["created_at"], "%d %b %H:%M"),
            actor=esc(entry["actor_name"]),
            action=esc(entry["action"]),
            detail=esc(entry["detail"] or ""),
        )
        for entry in audit
    ) or '<tr><td colspan="4" class="small text-body-secondary">No audit entries yet.</td></tr>'

    return """
<h1 class="h3 mb-1">Administration</h1>
<p class="text-body-secondary small">Accounts, skills and the audit trail.</p>

<div class="row g-4 mt-1">
  <div class="col-xl-7">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">User accounts</div>
      <div class="table-responsive">
        <table class="table table-sm mb-0 align-middle">
          <thead class="table-light"><tr><th>Username</th><th>Role</th><th>Linked staff</th><th>Created</th></tr></thead>
          <tbody>{user_rows}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header bg-white section-title">Audit trail (latest 25)</div>
      <div class="table-responsive">
        <table class="table table-sm mb-0">
          <thead class="table-light"><tr><th>When</th><th>Actor</th><th>Action</th><th>Detail</th></tr></thead>
          <tbody>{audit_rows}</tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="col-xl-5">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">Create an account</div>
      <div class="card-body">
        <form method="post" action="/admin/users/new">
          <div class="mb-2"><label class="form-label small" for="username">Username</label>
            <input class="form-control" id="username" name="username" required></div>
          <div class="mb-2"><label class="form-label small" for="password">Password</label>
            <input class="form-control" id="password" name="password" type="password" required></div>
          <div class="mb-2"><label class="form-label small" for="role">Role</label>
            <select class="form-select" id="role" name="role">{role_options}</select></div>
          <div class="mb-3"><label class="form-label small" for="staff_id">Link to staff member (optional)</label>
            <select class="form-select" id="staff_id" name="staff_id">
              <option value="">No link</option>{staff_options}
            </select></div>
          <button class="btn btn-primary w-100">Create account</button>
        </form>
      </div>
    </div>

    <div class="card">
      <div class="card-header bg-white section-title">Skills</div>
      <div class="card-body">
        <div class="mb-3">{skill_badges}</div>
        <form method="post" action="/admin/skills/new" class="d-flex gap-2">
          <input class="form-control form-control-sm" name="name" placeholder="New skill name" required>
          <button class="btn btn-sm btn-outline-primary text-nowrap">Add skill</button>
        </form>
      </div>
    </div>
  </div>
</div>""".format(
        user_rows=user_rows,
        audit_rows=audit_rows,
        role_options="".join('<option value="{r}">{r}</option>'.format(r=role) for role in roles),
        staff_options="".join(
            '<option value="{id}">{name}</option>'.format(id=s["id"], name=esc(s["full_name"]))
            for s in staff_members
        ),
        skill_badges="".join(
            '<span class="badge bg-light text-dark border me-1 mb-1">{}</span>'.format(esc(s["name"]))
            for s in skills
        ),
    )
