"""Administrator pages."""

from security import fmt
from ui import (
    availability_badges,
    badge,
    button,
    card,
    donut,
    esc,
    page_head,
    stat_card,
    table,
)


def dashboard(counts, role_counts, audit, staff_rows):
    cards = "".join([
        stat_card("Total accounts", counts["total"], "all roles", "users", "blue"),
        stat_card("Active accounts", counts["active"], "able to sign in", "check", "green"),
        stat_card("Inactive accounts", counts["inactive"], "sign-in blocked", "shield", "orange"),
        stat_card("Staff members", counts["staff"], "staff records", "users", "purple"),
        stat_card("Skills", counts["skills"], "defined in the system", "layers", "grey"),
    ])
    role_chart = donut(
        [("Supervisors", role_counts["supervisor"], "blue"),
         ("Medical staff", role_counts["staff"], "green"),
         ("Administrators", role_counts["admin"], "purple")],
        center_value=str(sum(role_counts.values())),
        center_label="accounts",
    )
    audit_rows = [
        ['<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %H:%M")),
         "<td>{}</td>".format(esc(row["actor_name"] or "system")),
         "<td>{}</td>".format(esc(row["action"])),
         '<td class="sub">{}</td>'.format(esc(row["detail"] or ""))]
        for row in audit[:8]
    ]
    staff_table = [
        ["<td>{}</td>".format(esc(row["full_name"])),
         '<td class="sub">{}</td>'.format(esc(row["job_title"])),
         "<td>{}</td>".format(availability_badges(row)),
         "<td>{}</td>".format(
             badge("Active", "green") if row["account_active"]
             else badge("No active account", "grey"))]
        for row in staff_rows
    ]
    body = page_head("Administration", "Accounts, staff profiles, roles and skills.")
    body += '<div class="grid grid-3" style="margin-bottom:20px">{}</div>'.format(cards)
    body += """
    <div class="grid grid-2-1">
      <div>
        {staff}
        {audit}
      </div>
      {roles}
    </div>""".format(
        staff=card("Staff profiles",
                   table(["Name", "Job title", "Availability", "Account"], staff_table,
                         "No staff records", "", "users"),
                   actions=button("Manage", "/admin/staff", "secondary", small=True)),
        audit=card("Recent activity",
                   table(["When", "User", "Action", "Details"], audit_rows,
                         "No activity yet", "", "audit"),
                   actions=button("Full audit log", "/admin/audit", "secondary", small=True)),
        roles=card("Accounts by role", role_chart),
    )
    return body


def users(users_list, staff_members):
    rows = []
    for row in users_list:
        rows.append([
            "<td>{}</td>".format(
                '<div class="who">{}</div><div class="sub">{}</div>'.format(
                    esc(row["username"]),
                    fmt(row["created_at"], "created %d %b %Y"))),
            "<td>{}</td>".format(badge(row["role"], {
                "supervisor": "blue", "staff": "green", "admin": "purple"}.get(row["role"], "grey"))),
            '<td class="sub">{}</td>'.format(esc(row["staff_name"]) if row["staff_name"] else "&mdash;"),
            "<td>{}</td>".format(badge("Active", "green") if row["is_active"]
                                 else badge("Inactive", "grey")),
            '<td><div class="row-actions">'
            '<form method="post" action="/admin/users/{id}/toggle">'
            '<button class="btn btn-secondary btn-sm">{action}</button></form>'
            "</div></td>".format(
                id=row["id"],
                action="Deactivate" if row["is_active"] else "Activate"),
        ])
    options = "".join(
        '<option value="{id}">{name}</option>'.format(id=staff["id"], name=esc(staff["full_name"]))
        for staff in staff_members
    )
    body = page_head("User management", "Create accounts, assign roles, activate or deactivate.")
    body += """
    <div class="grid grid-2-1">
      {list}
      {form}
    </div>""".format(
        list=card("Accounts",
                  table(["Account", "Role", "Linked staff", "State", ""], rows,
                        "No accounts", "", "users")),
        form=card("Create an account", """
          <form method="post" action="/admin/users/new">
            <div class="field" style="margin-bottom:12px">
              <label class="lbl" for="username">Username</label>
              <input class="input" id="username" name="username" required>
            </div>
            <div class="field" style="margin-bottom:12px">
              <label class="lbl" for="password">Password</label>
              <input class="input" id="password" name="password" type="password" required
                     minlength="6">
            </div>
            <div class="field" style="margin-bottom:12px">
              <label class="lbl" for="role">Role</label>
              <select class="input" id="role" name="role">
                <option value="staff">Medical staff</option>
                <option value="supervisor">Supervisor</option>
                <option value="admin">Administrator</option>
              </select>
            </div>
            <div class="field" style="margin-bottom:16px">
              <label class="lbl" for="staff_id">Link to staff member (optional)</label>
              <select class="input" id="staff_id" name="staff_id">
                <option value="">No link</option>{options}
              </select>
            </div>
            <button class="btn btn-primary btn-block">Create account</button>
          </form>
          <div class="help" style="margin-top:10px">Password hashes are never displayed
            anywhere in the interface.</div>""".format(options=options)),
    )
    return body


def staff_profiles(rows):
    table_rows = [
        ["<td>{}</td>".format(esc(row["full_name"])),
         '<td class="sub">{}</td>'.format(esc(row["job_title"])),
         '<td class="sub">{}</td>'.format(esc(row["phone"]) if row["phone"] else "&mdash;"),
         "<td>{}</td>".format(availability_badges(row)),
         '<td class="sub">{}</td>'.format(esc(row["username"] or "no account")),
         "<td>{}</td>".format(badge("Active", "green") if row["account_active"] else badge("Inactive", "grey"))]
        for row in rows
    ]
    body = page_head("Staff profiles", "Read-only view for administration. Supervisors edit "
                                       "the operational details.")
    body += card("All staff",
                 table(["Name", "Job title", "Phone", "Availability", "Account", "State"],
                       table_rows, "No staff records", "", "users"))
    return body


def roles(role_counts, permissions):
    rows = [
        ["<td>{}</td>".format(esc(role)),
         '<td class="num">{}</td>'.format(role_counts.get(role, 0)),
         '<td class="sub">{}</td>'.format(esc(description))]
        for role, description in permissions
    ]
    body = page_head("Role management", "The three roles are fixed in this prototype; this page "
                                        "shows what each one is allowed to do.")
    body += card("Roles", table(["Role", "Accounts", "Permissions"], rows,
                                "No roles", "", "shield"))
    body += card("Permission matrix", """
      <div class="table-wrap">
        <table class="data">
          <thead><tr><th>Capability</th><th>Supervisor</th><th>Medical staff</th>
            <th>Administrator</th></tr></thead>
          <tbody>
            <tr><td>View department dashboard</td><td>Yes</td><td>No</td><td>No</td></tr>
            <tr><td>Manage staff and shifts</td><td>Yes</td><td>No</td><td>No</td></tr>
            <tr><td>Create tasks and confirm assignments</td><td>Yes</td><td>No</td><td>No</td></tr>
            <tr><td>Approve or reject break requests</td><td>Yes</td><td>No</td><td>No</td></tr>
            <tr><td>Update own task status</td><td>No</td><td>Yes</td><td>No</td></tr>
            <tr><td>Request a break or assistance</td><td>No</td><td>Yes</td><td>No</td></tr>
            <tr><td>Manage accounts and skills</td><td>No</td><td>No</td><td>Yes</td></tr>
          </tbody>
        </table>
      </div>""")
    return body


def skills(skills_list):
    rows = [
        ["<td>{}</td>".format(esc(row["name"])),
         '<td class="num">{}</td>'.format(row["staff_count"]),
         '<td class="num">{}</td>'.format(row["task_count"])]
        for row in skills_list
    ]
    body = page_head("Skills management", "Skills link staff to the tasks they can be "
                                          "recommended for.")
    body += """
    <div class="grid grid-2-1">
      {list}
      {form}
    </div>""".format(
        list=card("Skills", table(["Skill", "Staff with this skill", "Tasks requiring it"], rows,
                                  "No skills", "Add the first skill.", "layers")),
        form=card("Add a skill", """
          <form method="post" action="/admin/skills/new">
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="name">Skill name</label>
              <input class="input" id="name" name="name" required>
            </div>
            <button class="btn btn-primary btn-block">Add skill</button>
          </form>"""),
    )
    return body
